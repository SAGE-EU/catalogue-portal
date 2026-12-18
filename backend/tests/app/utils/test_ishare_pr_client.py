# pylint: disable=missing-function-docstring, use-implicit-booleaness-not-comparison, protected-access, missing-function-docstring
"""ishare Participant Registry Client Tests"""

from app.schemas.party_registry import PartyListItem
from app.settings import settings
from app.utils.ishare_pr_client import IShareParticipantRegistryClient


def test_extract_party_list_from_v211_parties_info_payload():
    client = IShareParticipantRegistryClient(settings)
    party = {"party_id": "did:ishare:EU.NL.NTRNL-example"}

    assert client._extract_party_list({"parties_info": {"data": [party]}}) == [party]


def test_extract_pagination_from_registry_metadata():
    client = IShareParticipantRegistryClient(settings)
    result = client._extract_pagination(
        {
            "parties_info": {
                "currentPage": 2,
                "pageSize": 20,
                "totalPages": 4,
                "totalCount": 73,
            }
        },
        requested_page=1,
        requested_size=20,
        item_count=20,
    )
    assert result == {
        "current_page": 2,
        "page_size": 20,
        "total_pages": 4,
        "total_count": 73,
    }


def test_extract_pagination_from_legacy_registry_metadata():
    result = IShareParticipantRegistryClient._extract_pagination(
        {"parties_info": {"pageCount": 1, "count": 10, "total_count": 15}},
        requested_page=1,
        requested_size=20,
        item_count=10,
    )
    assert result == {
        "current_page": 1,
        "page_size": 20,
        "total_pages": 2,
        "total_count": 15,
    }


async def test_connector_capabilities_issuer_validation_is_disabled_by_default(
    monkeypatch,
):
    client = IShareParticipantRegistryClient(settings)
    observed = {}

    async def fake_get_capabilities(url, expected_issuer):
        observed["expected_issuer"] = expected_issuer
        return {"capabilitiesInfo": {"publicServices": []}}

    monkeypatch.setattr(client, "get_capabilities", fake_get_capabilities)
    item = PartyListItem(
        party_id="connector-party-id",
        role="ServiceProvider",
        status="Active",
        capability_url="https://connector.example/capabilities",
    )
    await client._enrich_connector_item(item)
    assert observed["expected_issuer"] is None


async def test_connector_capabilities_issuer_validation_can_be_enabled(monkeypatch):
    enabled_settings = settings.model_copy(
        update={"ISHARE_CONNECTOR_VALIDATE_CAPABILITIES_ISSUER": True}
    )
    client = IShareParticipantRegistryClient(enabled_settings)
    observed = {}

    async def fake_get_capabilities(url, expected_issuer):
        observed["expected_issuer"] = expected_issuer
        return {"capabilitiesInfo": {"publicServices": []}}

    monkeypatch.setattr(client, "get_capabilities", fake_get_capabilities)
    item = PartyListItem(
        party_id="connector-party-id",
        role="ServiceProvider",
        status="Active",
        capability_url="https://connector.example/capabilities",
    )
    await client._enrich_connector_item(item)
    assert observed["expected_issuer"] == "connector-party-id"


def test_build_service_provider_list_item_from_v211_party_shape():
    client = IShareParticipantRegistryClient(settings)
    party = {
        "adherence": {"status": "Active"},
        "party_id": "did:ishare:EU.NL.NTRNL-example",
        "party_name": "Example Data Connector",
        "capability_url": "https://idp.example.com/capabilities",
        "agreements": [{"dataspace_id": "EU.DSP.SAGE"}],
        "additional_info": {"tags": "sage-data-connector"},
        "roles": [
            {
                "role": "ServiceProvider",
                "start_date": "2026-01-01T00:00:00.000Z",
                "end_date": "2027-01-01T00:00:00.000Z",
            },
            {"role": "ServiceConsumer"},
            {"role": "IdentityProvider"},
            {"role": "ExpiredRole", "end_date": "2020-01-01T00:00:00.000Z"},
        ],
    }

    item = client._to_party_list_item(
        party,
        role="ServiceProvider",
        data_space_id="EU.DSP.SAGE",
        tag="sage-data-connector",
    )

    assert item is not None
    assert item.party_id == "did:ishare:EU.NL.NTRNL-example"
    assert item.name == "Example Data Connector"
    assert item.capability_url == "https://idp.example.com/capabilities"
    assert item.data_space_id == "EU.DSP.SAGE"
    assert item.tag == "sage-data-connector"
    assert item.ishare_roles == [
        "ServiceProvider",
        "ServiceConsumer",
        "IdentityProvider",
    ]


def test_exclude_inactive_party_from_idp_list():
    client = IShareParticipantRegistryClient(settings)

    assert (
        client._to_party_list_item(
            {
                "adherence": {"status": "Inactive"},
                "party_id": "did:ishare:EU.NL.NTRNL-example",
                "roles": [{"role": "ServiceProvider"}],
            },
            role="ServiceProvider",
        )
        is None
    )


async def test_refresh_connector_items_excludes_revoked_full_party_record(monkeypatch):
    client = IShareParticipantRegistryClient(settings)
    items = [
        PartyListItem(
            party_id="EU.EORI.EE47058509",
            name="Reverse Resources OU",
            role="ServiceProvider",
            status="Active",
            capability_url="https://connector.example/capabilities",
            data_space_id=settings.ISHARE_CONNECTOR_DATASPACE_ID,
            tag=settings.ISHARE_CONNECTOR_TAG,
        )
    ]

    async def fake_get_party_record(party_id):
        assert party_id == "EU.EORI.EE47058509"
        return {
            "party_id": "EU.EORI.EE47058509",
            "party_name": "Reverse Resources OU",
            "capability_url": "https://connector.example/capabilities",
            "adherence": {"status": "Revoked"},
            "agreements": [{"dataspace_id": settings.ISHARE_CONNECTOR_DATASPACE_ID}],
            "additional_info": {"tags": settings.ISHARE_CONNECTOR_TAG},
            "registrar_id": settings.ISHARE_CONNECTOR_REGISTRAR_ID,
            "roles": [{"role": "ServiceProvider"}],
        }

    monkeypatch.setattr(client, "get_party_record", fake_get_party_record)

    await client._refresh_connector_items_from_party_records(items)

    assert items == []


def _v3_caps(services):
    return {"capabilitiesInfo": {"publicServices": services}}


def test_extract_associated_idp_party_id_from_v3_auth_registry():
    client = IShareParticipantRegistryClient(settings)
    caps = _v3_caps(
        [
            {
                "identifier": "associated-idp",
                "status": "active",
                "authRegistry": {"partyId": "did:ishare:EU.NL.NTRNL-idp"},
            }
        ]
    )
    assert client.extract_associated_idp_party_id(caps) == "did:ishare:EU.NL.NTRNL-idp"


def test_resolve_v3_service_identifiers_explicitly():
    client = IShareParticipantRegistryClient(settings)
    services = [
        {
            "identifier": identifier,
            "endpointURL": f"https://example.test/{identifier.replace(' ', '-')}",
            "status": "active",
        }
        for identifier in (
            "connector-dsp",
            "connector-public",
            "dsp",
            "dashboard",
            "catalog",
            "identity-hub-did",
            "get-capabilities-token",
            "oidc authorize",
            "oidc token",
            "oidc user info",
        )
    ]
    caps = _v3_caps(services)
    expected = {
        "dsp": "dsp",
        "connector-dsp": "connector-dsp",
        "connector-public": "connector-public",
        "dashboard": "dashboard",
        "catalog": "catalog",
        "identity-hub-did": "identity-hub-did",
        "capabilities": "get-capabilities-token",
        "authorize": "oidc-authorize",
        "token": "oidc-token",
        "user info": "oidc-user-info",
    }
    for hint, path in expected.items():
        assert (
            client.resolve_service_endpoint(caps, hint)
            == f"https://example.test/{path}"
        )


def test_v3_token_endpoint_on_user_info_is_not_user_info_endpoint():
    client = IShareParticipantRegistryClient(settings)
    caps = _v3_caps(
        [
            {
                "identifier": "oidc user info",
                "endpointURL": "https://idp.test/userinfo",
                "tokenEndpoint": "https://idp.test/token",
                "status": "active",
            }
        ]
    )
    assert (
        client.resolve_service_endpoint(caps, "user info")
        == "https://idp.test/userinfo"
    )
    assert client.resolve_service_endpoint(caps, "token") == "https://idp.test/token"


def test_active_service_preferred_and_deprecated_only_rejected():
    client = IShareParticipantRegistryClient(settings)
    caps = _v3_caps(
        [
            {
                "identifier": "dashboard",
                "endpointURL": "https://old.test",
                "status": "deprecated",
            },
            {
                "identifier": "dashboard",
                "endpointURL": "https://active.test",
                "status": "active",
            },
        ]
    )
    assert client.resolve_service_endpoint(caps, "dashboard") == "https://active.test"
    caps["capabilitiesInfo"]["publicServices"].pop()
    import pytest

    from app.utils.ishare_pr_client import IShareParticipantRegistryError

    with pytest.raises(IShareParticipantRegistryError, match="deprecated"):
        client.resolve_service_endpoint(caps, "dashboard")


def test_restricted_and_missing_optional_capability_fields():
    client = IShareParticipantRegistryClient(settings)
    caps = {
        "capabilitiesInfo": {
            "publicServices": [],
            "restrictedServices": [
                {
                    "identifier": "catalog",
                    "endpointURL": "https://catalog.test",
                    "status": "active",
                }
            ],
        }
    }
    assert client.resolve_service_endpoint(caps, "catalog") is None
    assert (
        client.resolve_service_endpoint(
            caps, "catalog", access_token="valid-access-token"
        )
        == "https://catalog.test"
    )
    assert client.resolve_service_endpoint(_v3_caps([]), "dashboard") is None


def test_malformed_capabilities_are_rejected():
    client = IShareParticipantRegistryClient(settings)
    import pytest

    from app.utils.ishare_pr_client import IShareParticipantRegistryError

    with pytest.raises(IShareParticipantRegistryError):
        client.resolve_service_endpoint({"capabilitiesInfo": []}, "dashboard")


def test_capabilities_urls_use_the_registry_published_path():
    client = IShareParticipantRegistryClient(settings)
    assert (
        client._capabilities_url(
            "https://connector.test/capabilities/tenant-a", "connector"
        )
        == "https://connector.test/capabilities/tenant-a"
    )
    assert (
        client._capabilities_url("https://pr.test/capabilities", "satellite")
        == "https://pr.test/capabilities"
    )


def test_v3_capabilities_do_not_use_legacy_ishare_roles():
    client = IShareParticipantRegistryClient(settings)
    assert (
        client.extract_ishare_roles(
            {"capabilitiesInfo": {"ishare_roles": ["ServiceProvider"]}}
        )
        == []
    )


def test_satellite_v2_capabilities_are_adapted_without_url_upgrade():
    client = IShareParticipantRegistryClient(settings)
    payload = client._normalize_v2_capabilities(
        {
            "capabilities_info": {
                "supported_versions": [
                    {
                        "supported_features": [
                            {
                                "public": [
                                    {
                                        "id": "dashboard",
                                        "feature": "Dashboard",
                                        "url": "https://satellite.test/",
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }
        }
    )
    assert client._capabilities_url(
        "https://pr-middleware.gdds.eu/capabilities", "satellite"
    ) == ("https://pr-middleware.gdds.eu/capabilities")
    assert payload["_capabilities_version"] == "v2"
    assert (
        client.resolve_service_endpoint(payload, "dashboard")
        == "https://satellite.test/"
    )


def test_capabilities_token_camel_case_is_extracted_and_validated(monkeypatch):
    client = IShareParticipantRegistryClient(settings)
    observed = {}

    def fake_decode(token, expected_issuer=None):
        observed["token"] = token
        observed["issuer"] = expected_issuer
        return {"iss": "connector", "capabilitiesInfo": {"publicServices": []}}

    monkeypatch.setattr(client, "_decode_signed_jwt", fake_decode)
    result = client._decode_embedded_token({"capabilitiesToken": "a.b.c"}, "connector")
    assert observed == {"token": "a.b.c", "issuer": "connector"}
    assert result["capabilitiesInfo"] == {"publicServices": []}


def test_expected_issuer_is_required_and_must_match():
    import pytest

    from app.utils.ishare_pr_client import IShareParticipantRegistryError

    client = IShareParticipantRegistryClient(settings)
    with pytest.raises(IShareParticipantRegistryError, match="unexpected issuer"):
        client._validate_jwt_payload({"sub": "connector"}, expected_issuer="connector")
    with pytest.raises(IShareParticipantRegistryError, match="unexpected issuer"):
        client._validate_jwt_payload({"iss": "other"}, expected_issuer="connector")


def test_malformed_capabilities_token_is_rejected():
    import pytest

    from app.utils.ishare_pr_client import IShareParticipantRegistryError

    client = IShareParticipantRegistryClient(settings)
    with pytest.raises(IShareParticipantRegistryError, match="malformed"):
        client._decode_embedded_token({"capabilitiesToken": "a.b.c"})


def test_participant_did_is_read_from_jwt_root():
    client = IShareParticipantRegistryClient(settings)
    payload = {
        "participant_did": "did:web:connector.example",
        "capabilitiesInfo": {"publicServices": []},
    }
    assert client.extract_participant_did(payload) == "did:web:connector.example"
    payload["capabilitiesInfo"]["participant_did"] = "did:web:wrong-location"
    del payload["participant_did"]
    import pytest

    from app.utils.ishare_pr_client import IShareParticipantRegistryError

    with pytest.raises(IShareParticipantRegistryError, match="participant_did"):
        client.extract_participant_did(payload)


def test_expected_subject_must_match_expected_issuer():
    import pytest

    from app.utils.ishare_pr_client import IShareParticipantRegistryError

    client = IShareParticipantRegistryClient(settings)
    with pytest.raises(IShareParticipantRegistryError, match="unexpected subject"):
        client._validate_jwt_payload(
            {"iss": "connector", "sub": "another-party"},
            expected_issuer="connector",
        )


async def test_connector_item_exposes_v2_capabilities_version(monkeypatch):
    client = IShareParticipantRegistryClient(settings)
    legacy_payload = client._normalize_v2_capabilities(
        {
            "capabilities_info": {
                "supported_versions": [
                    {
                        "supported_features": [
                            {
                                "public": [
                                    {
                                        "id": "dashboard",
                                        "feature": "Dashboard",
                                        "url": "https://dashboard.example/",
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }
        }
    )

    async def fake_get_capabilities(url, expected_issuer):
        return legacy_payload

    monkeypatch.setattr(client, "get_capabilities", fake_get_capabilities)
    item = PartyListItem(
        party_id="legacy-connector",
        role="ServiceProvider",
        status="Active",
        capability_url="https://legacy.example/capabilities",
    )
    await client._enrich_connector_item(item)
    assert item.capabilities_version == "v2"
    assert item.dashboard_url == "https://dashboard.example/"
