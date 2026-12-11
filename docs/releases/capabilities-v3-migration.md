# iSHARE capabilities v3 migration

## Purpose and affected flows

The portal now reads the iSHARE v3 `capabilitiesToken` response and its signed `capabilitiesInfo` claim. Connector discovery still uses the Participant Registry `/parties` and `/connect/token` flows; connector enrichment reads the dashboard service; connector login resolves the associated IDP and its OIDC endpoints, then keeps the existing state, nonce, session and authorization-code handling. The portal's `/capabilities` endpoint now publishes a v3 token.

## v3 services used

The portal maps logical needs to exact service identifiers: `dashboard` supplies the connector dashboard; `oidc authorize` supplies the IDP authorization URL; `oidc token` supplies the token URL, with `tokenEndpoint` on `oidc user info` as the defined fallback; `oidc user info` resolves only its `endpointURL`. The distinct `connector-dsp`, `connector-public`, `catalog`, and `identity-hub-did` identifiers are available through exact lookup and are never conflated. `get-capabilities-token` is published by this portal for `/capabilities`. A deprecated matching service is rejected unless an active matching entry exists. Existing dashboard URL overrides take precedence.

Connector and IDP capability requests use the exact `capability_url` published by the Participant Registry. The live v3 connectors already return v3 from those advertised URLs; blindly adding `/v3.0/capabilities` breaks tenant-specific routes and returned errors during the live check. The satellite remains explicitly source-tagged and its advertised `/capabilities` URL is not rewritten. Legacy v2 public service records are normalized for endpoint lookup and marked v2 in the connector API response.

## Environment and deployment

Start the local backend from `backend/` with Python 3.14 and `uv`:

```bash
uv run --env-file .env uvicorn app.main:app --reload
```

Prepare deployment values from [the staging connector environment](https://gitlab.pcss.pl/daisd-public/dpi-pipelines/psnc-edc-mvds/psnc-edc-mvds/-/blob/develop/requests/EDC%20PSNC/environments/BST2%20SAGE%20Staging.yml?ref_type=heads) and [the production connector environment](https://gitlab.pcss.pl/daisd-public/dpi-pipelines/psnc-edc-mvds/psnc-edc-mvds/-/blob/develop/requests/EDC%20PSNC/environments/BST2%20SAGE%20Production.yml?ref_type=heads). Safe portal templates are [staging](../../.env.staging.example) and [production](../../.env.production.example). These GitLab files describe connector infrastructure and do not establish the portal's registered iSHARE identity, key/certificate, backend callback URL, production Solr, or dashboard overrides.

`ISHARE_PARTICIPANT_DID` is now required to publish capabilities. Obtain it from the portal participant's iSHARE registration. Confirm `ISHARE_CLIENT_ID`, assertion ISS/SUB, certificate chain and private key as one registered identity. Never put private keys, credentials, or real `.env` files in Git.

## Security and verification

JWT signatures continue to be verified using the signed token's `x5c` certificate, RS algorithms are restricted to RS256/384/512, and `exp`, `nbf` and configured issuer checks remain enforced. The connector OAuth flow retains its existing signed/encrypted request, state, nonce, session and code exchange behavior. Live checks below fetched public capabilities only; no live authentication against staging or production was performed.

### Live environment check (2026-12-11)

Both `https://beta.catalogue.gdds.eu/capabilities` and `https://catalogue.gdds.eu/capabilities` currently return HTTP 200 with outer `capabilities_token` and JWT claim `capabilities_info`; neither includes root `participant_did`. Both deployed portal endpoints therefore still return v2. After deploying this change, the expected portal response is outer `capabilitiesToken`, with a signed payload containing root `participant_did` and `capabilitiesInfo.publicServices`.

The staging and production connector APIs both report `total_count=18` but return 15 connector rows across pages 1 and 2 (7 on page 1, 8 on page 2). The 15 party IDs and all 15 `capability_url` values are identical between the two portal instances. Staging therefore currently discovers the production connector endpoints: for example, the beta portal returns the non-staging `sage-public-connector-sage-data-space` and `edwin-connector-sage-data-space` hosts, while the BST2 Staging YAML names `...-sage-staging-data-space` hosts. Direct requests to those published URLs yielded, in each environment's list, 9 v3 responses, 2 v2 responses and 4 unavailable endpoints (2 HTTP 404, 2 network/DNS errors). The v2 connectors were Sogelink and Utrecht University. The v3 connectors were PCSS Public Connector, EGI DEMO, Joan Test Connector, eDwin Connector, Grumets-CREAF, NTTDES, EODC, CNR UC10 V and SLU. NTTDATAUC9 and EGI Foundation returned 404; Reverse Resources OÜ and DAHA Software Oy were unreachable. The three-row mismatch between PR's `total_count` and returned records remains to be investigated. The portal/registry configuration must also be corrected or explicitly confirmed so beta staging discovers staging connectors rather than production endpoints.

The local parser then fetched the published URLs, verified JWT signatures and time claims, and resolved dashboard endpoints for all 9 v3 and 2 v2 responses. It failed only on the same 4 unavailable endpoints. Expected connector tile labels for the current 15-row API result are 9 `iSHARE v3`, 2 `iSHARE v2`, and 4 `iSHARE version unknown` until those endpoints become reachable. The v2 records remain parseable through the small legacy public-services adapter.

The v3 connector responses do not include the configured `associated-idp` service or an `authRegistry` party ID. They publish `oidc authorize` and `oidc token` URLs directly, but this login route also needs an IDP party record and its encryption certificate. End-to-end login therefore remains unverified pending an explicit connector-to-IDP mapping from the deployed registration. In addition, the optional issuer check was tested against the PR party ID: 7 of the 9 v3 tokens use a different `iss` than that party ID. Keep `ISHARE_CONNECTOR_VALIDATE_CAPABILITIES_ISSUER` at its existing false behavior unless the expected issuer mapping is confirmed; signatures and token time claims were validated during the live parser check.

Targeted verification command:

```bash
cd backend
ENVIRONMENT=test uv run --env-file .env pytest tests/app/utils/test_ishare_pr_client.py tests/app/routes/test_capabilities.py tests/app/routes/test_connector_selection_flow.py -q
```

Deployment checklist:

1. Fill every `__CONFIRM_*__` placeholder and provision secrets out of band.
2. Verify callback is `BACKEND_BASE_URL/api/web/auth/connectors/return` and UI URL matches the deployment.
3. Confirm each environment's registered portal identity, DID, certificate and key pair.
4. Confirm PR audience/participant ID, Solr endpoint, and connector dashboard overrides.
5. Deploy staging first and run a real login/discovery smoke test before production.
6. Ensure the satellite remains on its unversioned v2 `/capabilities` endpoint.

## Environment comparison

| Variable | Classification | Evidence / confirmation needed |
| --- | --- | --- |
| `ENVIRONMENT` | Staging uses `dev`; production uses `production` | The backend has no separate `staging` environment; beta staging runs the existing dev settings. |
| `BACKEND_BASE_URL` | Needs confirmation | Obtain each public API base URL; callback is derived from it. |
| `UI_BASE_URL` | Staging-specific / production-specific | Public portal URLs supplied: beta and production catalogue host. |
| `ISHARE_CLIENT_ID` | Staging value observed; production needs confirmation | Current staging `.env` says `EU.EORI.PL10101010`; verify both portal registrations. |
| `ISHARE_CLIENT_ASSERTION_ISS` | Staging value observed; production needs confirmation | Current staging `.env` matches staging client ID; verify registered assertions. |
| `ISHARE_CLIENT_ASSERTION_SUB` | Staging value observed; production needs confirmation | Current staging `.env` matches staging client ID; verify registered assertions. |
| `ISHARE_PRIVATE_KEY_PATH` | Needs confirmation | Use deployment secret storage; never use the workstation path. |
| `ISHARE_CERTIFICATE_CHAIN_PATH` | Needs confirmation | Obtain matching public chain for each registered identity. |
| `ISHARE_PARTICIPANT_DID` | Needs confirmation | New required v3 claim; get the portal participant DID from registration. |
| `ISHARE_PR_VERSION` | Staging value observed; production needs confirmation | Current `.env`: `2.1.1`; affects PR parties/token API, not capability version. |
| `ISHARE_PR_CAPABILITIES_VERSION` | Shared satellite behavior | Keep the legacy PR satellite at `v2`; connector capability version is determined by the signed response at the published URL. |
| `ISHARE_PR_PARTICIPANT_REGISTRY_ID` | Staging value observed; production needs confirmation | Current `.env` identifies `did:ishare:EU.NL.NTRPL-12345678`. |
| `ISHARE_PR_BASE_URL` | Staging value observed; production needs confirmation | Current `.env` uses `https://pr-middleware.gdds.eu`. |
| `ISHARE_PR_AUDIENCE` | Staging value observed; production needs confirmation | Current `.env` matches registry ID; confirm intended token audience. |
| `ISHARE_CONNECTOR_DATASPACE_ID` | Staging value observed; production needs confirmation | Current `.env` says `EU.DS.GND.SAGE`; connector manifests do not establish portal filters. |
| `ISHARE_CONNECTOR_TAG` | Staging value observed; production needs confirmation | Current `.env` says `connector`; confirm registry records. |
| `ISHARE_CONNECTOR_REGISTRAR_ID` | Staging value observed; production needs confirmation | Current `.env` uses the listed PR participant ID; confirm registrar in each registry. |
| `ISHARE_CONNECTOR_ACTIVE_ONLY` | Needs confirmation | Backend default is true; confirm desired discovery filtering. |
| `ISHARE_CONNECTOR_VALIDATE_CAPABILITIES_ISSUER` | Needs confirmation | Backend default is false; confirm issuer-validation policy per registered connector. |
| `ISHARE_IDP_ACTIVE_ONLY`, `ISHARE_IDP_ROLE_PARAM`, `ISHARE_IDP_ROLE_VALUE` | Current backend defaults; confirm PR filters | Current defaults: true, `role`, `ServiceProvider`. |
| `ISHARE_CAPABILITIES_TIMEOUT_SECONDS`, `ISHARE_PR_TIMEOUT_SECONDS` | Current backend defaults; confirm deployment limits | Current defaults: 15 seconds each. |
| `ISHARE_CONNECTOR_CAPABILITY_URL_OVERRIDES` | Needs confirmation | No portal overrides in either connector environment file. |
| `ISHARE_CONNECTOR_DASHBOARD_URL_OVERRIDES` | Staging-specific observed; production needs confirmation | Current `.env` has a staging dashboard override; connector YAML does not define portal dashboard URLs. |
| `ISHARE_ASSOCIATED_IDP_IDENTIFIER` | Staging value observed; production needs confirmation | Current `.env` says `associated-idp`; verify service identifier in live connector capabilities. |
| `ISHARE_AUTHORIZE_SCOPE` | Staging value observed; production needs confirmation | Current `.env` says `openid iSHARE`; confirm IDP requirements. |
| `ISHARE_AUTHORIZE_ACR_VALUES` | Staging value observed; production needs confirmation | Current `.env` has the low LoA URI; confirm registered IDP policy. |
| `ISHARE_IDP_CAPABILITY_URL_OVERRIDES` | Needs confirmation | No values supplied; inspect live IDP party records if overrides are required. |
| `ISHARE_IDP_AUTHORIZE_URL_OVERRIDES` | Needs confirmation | No values supplied; inspect v3 IDP capabilities if overrides are required. |
| `ISHARE_IDP_TOKEN_URL_OVERRIDES` | Needs confirmation | No values supplied; inspect v3 IDP capabilities if overrides are required. |
| `SOLR_URL` | Staging value observed; production needs confirmation | Supplied `.env` points to `149.156.182.2`; confirm production Solr network endpoint. |
| `COLLECTIONS_PREFIX` | Needs confirmation | Not set in supplied `.env`; confirm which Solr collections each portal should query. |
| `EOSC_COMMONS_URL` | Needs confirmation | Runtime default is SAGE Commons; supplied `.env` comments out its override. Confirm deployment URL. |
| `EOSC_COMMONS_ENV` | Staging value observed by default; production needs confirmation | Runtime default is `beta`; confirm production asset bundle environment. |
| `IS_SORT_BY_RELEVANCE` | Staging value observed; production needs confirmation | Supplied `.env` says `False`; production policy unknown. |
| `SHOW_BETA_COLLECTIONS` | Staging value observed; production needs confirmation | Supplied `.env` says `True`; production should be explicitly set. |
| `DATABASE_URI` | Needs confirmation | Confirm the separate database host, database name and credentials for each portal. |
| `OIDC_HOST`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `OIDC_ISSUER` | Needs confirmation | Confirm each portal's OIDC registration and secret from its AAI/config manager. |
| `RECOMMENDER_ENDPOINT`, `RS_URL` | Needs confirmation | Confirm whether staging and production use different recommender instances. |
| `STOMP_HOST`, `STOMP_LOGIN`, `STOMP_PASS`, `STOMP_SSL` | Needs confirmation | Confirm instance-specific broker endpoint and credentials. |
| `SENTRY_DSN` | Needs confirmation | Use the correct project DSN for each deployed instance, or leave unset. |
| `EOSC_HELPDESK_FORM_URL`, `RELATED_SERVICES_ENDPOINT`, marketplace URLs | Needs confirmation | Confirm service environment and whether shared defaults are intended. |
| `PSNC_DASHBOARD_BASE_URL`, `EOSC_EXPLORE_URL`, `KNOWLEDGE_HUB_URL` | Needs confirmation | Confirm URLs and environment ownership for each portal. |

The linked BST2 YAMLs use different staging and production hostnames for connectors, identity hubs, Keycloak, Federated Catalog and Data Space Hub. Live discovery currently returns the same production connector URLs from both portal instances, so staging-to-staging routing is not verified. The YAMLs provide no values for the portal's iSHARE identity, key/certificate, callback host, Solr endpoint or dashboard override, so those checks remain open.
