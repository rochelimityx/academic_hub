from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.schemas.paper import DriveStatusOut
from app.services.drive_service import drive_service


router = APIRouter(prefix="/drive", tags=["drive"])


@router.get("/status", response_model=DriveStatusOut)
def get_drive_status() -> DriveStatusOut:
    return DriveStatusOut(**drive_service.get_status())


@router.get("/auth-url")
def get_drive_auth_url() -> dict[str, str]:
    try:
        url = drive_service.create_auth_url()
        return {"auth_url": url}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to build OAuth URL: {exc}") from exc


@router.get("/callback")
def drive_oauth_callback(
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
) -> RedirectResponse:
    if error:
        return RedirectResponse(url=f"{settings.frontend_url}/?tab=settings&drive_error={error}")
    if not code:
        return RedirectResponse(url=f"{settings.frontend_url}/?tab=settings&drive_error=missing_code")
    try:
        drive_service.exchange_code(code)
        return RedirectResponse(url=f"{settings.frontend_url}/?tab=settings&drive_connected=1")
    except Exception as exc:
        return RedirectResponse(url=f"{settings.frontend_url}/?tab=settings&drive_error={str(exc)[:120]}")


@router.post("/disconnect")
def disconnect_drive() -> dict[str, bool]:
    drive_service.disconnect()
    return {"disconnected": True}
