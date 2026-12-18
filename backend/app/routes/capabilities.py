"""Public iSHARE capabilities endpoint for the SAGE portal."""

from urllib.parse import urljoin

from fastapi import APIRouter, HTTPException

from app.settings import settings
from app.utils.ishare_pr_client import (
    IShareConfigurationError,
    IShareParticipantRegistryClient,
)

router = APIRouter()


@router.get("/capabilities", name="capabilities")
async def capabilities():
    """Return the portal's iSHARE capabilities token."""
    if not settings.ISHARE_CLIENT_ID:
        raise HTTPException(
            status_code=503, detail="ISHARE_CLIENT_ID is not configured"
        )
    if not settings.ISHARE_PARTICIPANT_DID:
        raise HTTPException(
            status_code=503, detail="ISHARE_PARTICIPANT_DID is not configured"
        )

    try:
        token = IShareParticipantRegistryClient(settings).build_capabilities_token(
            _portal_capabilities_info()
        )
    except IShareConfigurationError as err:
        raise HTTPException(status_code=503, detail=str(err)) from err

    return {"capabilitiesToken": token}


def _portal_capabilities_info() -> dict:
    portal_url = str(settings.UI_BASE_URL).rstrip("/")
    capabilities_url = urljoin(str(settings.BACKEND_BASE_URL), "/capabilities")
    return {
        "publicServices": [
            {
                "identifier": "catalog",
                "title": "SAGE Federated Catalogue",
                "description": "SAGE data catalogue",
                "endpointURL": portal_url,
                "status": "active",
                "serviceType": "dataspace-defined",
                "version": {"capabilityVersion": "1.0"},
                "methods": ["GET"],
            },
            {
                "identifier": "get-capabilities-token",
                "title": "iSHARE Capabilities",
                "description": "Retrieves iSHARE capabilities",
                "endpointURL": capabilities_url,
                "status": "active",
                "serviceType": "framework-defined",
                "version": {"capabilityVersion": "1.0"},
                "methods": ["GET"],
            },
        ]
    }
