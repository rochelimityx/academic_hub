import io
import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import google_auth_httplib2
import httplib2
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

from app.core.config import settings


def _detect_proxy_url() -> str | None:
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            ) as key:
                enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
                if int(enabled) == 1:
                    server, _ = winreg.QueryValueEx(key, "ProxyServer")
                    server = str(server).strip()
                    if server:
                        if "=" in server:
                            # e.g. "http=127.0.0.1:7897;https=127.0.0.1:7897"
                            parts = dict(item.split("=", 1) for item in server.split(";") if "=" in item)
                            server = parts.get("https") or parts.get("http") or server
                        if not server.startswith(("http://", "https://", "socks")):
                            server = f"http://{server}"
                        return server
        except Exception:
            pass
    return None


def _ensure_proxy_env() -> str | None:
    proxy_url = _detect_proxy_url()
    if proxy_url:
        os.environ.setdefault("HTTP_PROXY", proxy_url)
        os.environ.setdefault("HTTPS_PROXY", proxy_url)
    return proxy_url


def _build_httplib2_http(timeout: int = 15) -> httplib2.Http:
    proxy_url = _ensure_proxy_env()
    if proxy_url:
        try:
            proxy_info = httplib2.proxy_info_from_url(proxy_url)
            return httplib2.Http(timeout=timeout, proxy_info=proxy_info)
        except Exception:
            pass
    return httplib2.Http(timeout=timeout)


DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]


def _sanitize_filename(name: str, max_len: int = 120) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name)
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._ ")
    return (cleaned or "paper")[:max_len]


class GoogleDriveService:
    """Manages OAuth 2.0 authentication, folder hierarchy, resumable uploads, and PDF streaming."""

    def __init__(self) -> None:
        self._folder_cache: dict[tuple[str, str], str] = {}

    def credentials_present(self) -> bool:
        return settings.credentials_file.exists()

    def _load_credentials(self) -> Credentials | None:
        token_path = settings.token_file
        if not token_path.exists():
            return None
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), DRIVE_SCOPES)
        except Exception:
            return None

        if creds and creds.expired and creds.refresh_token:
            try:
                _ensure_proxy_env()
                creds.refresh(Request())
                self._save_credentials(creds)
            except Exception:
                return None

        if creds and creds.valid:
            return creds
        return None

    def _save_credentials(self, creds: Credentials) -> None:
        token_path = settings.token_file
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    def is_connected(self) -> bool:
        return self._load_credentials() is not None

    def get_status(self) -> dict[str, Any]:
        creds_present = self.credentials_present()
        creds = self._load_credentials()
        account_email: str | None = None
        error: str | None = None

        if creds is not None:
            try:
                authed_http = google_auth_httplib2.AuthorizedHttp(creds, http=_build_httplib2_http(timeout=10))
                service = build("drive", "v3", http=authed_http, cache_discovery=False)
                about = service.about().get(fields="user(emailAddress)").execute()
                account_email = about.get("user", {}).get("emailAddress")
            except Exception as exc:
                error = str(exc)

        return {
            "credentials_present": creds_present,
            "connected": creds is not None and error is None,
            "account_email": account_email,
            "root_folder": settings.google_drive_root_folder,
            "credentials_path": str(settings.credentials_file),
            "redirect_uri": settings.google_oauth_redirect_uri,
            "error": error,
        }

    def create_auth_url(self) -> str:
        if not self.credentials_present():
            raise FileNotFoundError(
                f"Google OAuth credentials.json not found at {settings.credentials_file}. "
                "Please place your OAuth 2.0 Web Client JSON there first."
            )
        flow = Flow.from_client_secrets_file(
            str(settings.credentials_file),
            scopes=DRIVE_SCOPES,
            redirect_uri=settings.google_oauth_redirect_uri,
        )
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return auth_url

    def exchange_code(self, code: str) -> None:
        if not self.credentials_present():
            raise FileNotFoundError("Google OAuth credentials.json is missing.")
        _ensure_proxy_env()
        flow = Flow.from_client_secrets_file(
            str(settings.credentials_file),
            scopes=DRIVE_SCOPES,
            redirect_uri=settings.google_oauth_redirect_uri,
        )
        flow.fetch_token(code=code)
        self._save_credentials(flow.credentials)
        self._folder_cache.clear()

    def disconnect(self) -> None:
        if settings.token_file.exists():
            settings.token_file.unlink()
        self._folder_cache.clear()

    def _get_service(self):
        creds = self._load_credentials()
        if creds is None:
            raise RuntimeError("Google Drive is not connected. Please authorize in Settings first.")
        authed_http = google_auth_httplib2.AuthorizedHttp(creds, http=_build_httplib2_http(timeout=30))
        return build("drive", "v3", http=authed_http, cache_discovery=False)

    def _get_or_create_folder(self, service, name: str, parent_id: str = "root") -> str:
        cache_key = (parent_id, name)
        if cache_key in self._folder_cache:
            return self._folder_cache[cache_key]

        escaped = name.replace("'", "\\'")
        query = (
            f"name = '{escaped}' and mimeType = 'application/vnd.google-apps.folder' "
            f"and '{parent_id}' in parents and trashed = false"
        )
        res = service.files().list(q=query, spaces="drive", fields="files(id, name)", pageSize=1).execute()
        files = res.get("files", [])
        if files:
            folder_id = files[0]["id"]
        else:
            metadata = {
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [parent_id],
            }
            created = service.files().create(body=metadata, fields="id").execute()
            folder_id = created["id"]

        self._folder_cache[cache_key] = folder_id
        return folder_id

    def ensure_venue_year_folder(self, venue: str, year: int) -> str:
        service = self._get_service()
        root_id = self._get_or_create_folder(service, settings.google_drive_root_folder, "root")
        papers_id = self._get_or_create_folder(service, "Papers", root_id)
        venue_id = self._get_or_create_folder(service, venue.upper(), papers_id)
        year_id = self._get_or_create_folder(service, str(year), venue_id)
        return year_id

    def upload_pdf(
        self,
        local_pdf: Path,
        venue: str,
        year: int,
        external_id: str,
        title: str,
    ) -> dict[str, Any]:
        service = self._get_service()
        folder_id = self.ensure_venue_year_folder(venue, year)
        filename = f"{_sanitize_filename(external_id, 60)}_{_sanitize_filename(title, 80)}.pdf"

        # Idempotent check: reuse existing file in same folder if already uploaded
        escaped = filename.replace("'", "\\'")
        query = f"name = '{escaped}' and '{folder_id}' in parents and trashed = false"
        existing = service.files().list(
            q=query,
            spaces="drive",
            fields="files(id, webViewLink, size)",
            pageSize=1,
        ).execute().get("files", [])
        if existing:
            item = existing[0]
            return {
                "file_id": item["id"],
                "web_view_link": item.get("webViewLink", f"https://drive.google.com/file/d/{item['id']}/view"),
            }

        file_metadata = {
            "name": filename,
            "parents": [folder_id],
            "appProperties": {
                "academic_hub_venue": venue.upper(),
                "academic_hub_year": str(year),
                "academic_hub_external_id": external_id[:100],
            },
        }
        media = MediaFileUpload(str(local_pdf), mimetype="application/pdf", resumable=True)
        uploaded = service.files().create(
            body=file_metadata,
            media_body=media,
            fields="id, webViewLink",
        ).execute()

        file_id = uploaded["id"]
        return {
            "file_id": file_id,
            "web_view_link": uploaded.get("webViewLink", f"https://drive.google.com/file/d/{file_id}/view"),
        }

    def download_pdf_bytes(self, file_id: str) -> bytes:
        service = self._get_service()
        request = service.files().get_media(fileId=file_id)
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buffer.getvalue()


drive_service = GoogleDriveService()
