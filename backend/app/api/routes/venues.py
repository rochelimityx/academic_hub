from fastapi import APIRouter

from app.adapters.registry import ADAPTER_REGISTRY
from app.schemas.paper import VenueInfo


router = APIRouter(prefix="/venues", tags=["venues"])


@router.get("", response_model=list[VenueInfo])
def list_venues() -> list[VenueInfo]:
    return [
        VenueInfo(
            key=adapter.venue_key,
            name=adapter.venue_name,
            adapter=adapter.__class__.__name__,
            description=adapter.description,
            recommended_years=adapter.recommended_years,
            supports_camera_ready=True,
        )
        for adapter in ADAPTER_REGISTRY.values()
    ]
