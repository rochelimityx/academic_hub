from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AcademicHub API"
    app_version: str = "0.1.0"
    app_env: str = "development"

    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'academic_hub.db').as_posix()}"
    google_credentials_path: str = str(PROJECT_ROOT / "secrets" / "credentials.json")
    google_token_path: str = str(PROJECT_ROOT / "secrets" / "token.json")
    llm_config_path: str = str(PROJECT_ROOT / "secrets" / "llm_config.json")
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    google_drive_root_folder: str = "AcademicHub"
    google_oauth_redirect_uri: str = "http://127.0.0.1:8000/api/drive/callback"

    frontend_url: str = "http://localhost:5173"
    sync_concurrency: int = 3
    temp_download_dir: str = str(PROJECT_ROOT / "data" / "tmp")
    http_timeout_seconds: float = 60.0

    @property
    def data_dir(self) -> Path:
        path = PROJECT_ROOT / "data"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def secrets_dir(self) -> Path:
        path = PROJECT_ROOT / "secrets"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def temp_dir(self) -> Path:
        path = Path(self.temp_download_dir)
        if not path.is_absolute():
            path = (PROJECT_ROOT / "backend" / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def credentials_file(self) -> Path:
        path = Path(self.google_credentials_path)
        if not path.is_absolute():
            path = (PROJECT_ROOT / "backend" / path).resolve()
        return path

    @property
    def token_file(self) -> Path:
        path = Path(self.google_token_path)
        if not path.is_absolute():
            path = (PROJECT_ROOT / "backend" / path).resolve()
        return path

    @property
    def llm_config_file(self) -> Path:
        path = Path(self.llm_config_path)
        if not path.is_absolute():
            path = (PROJECT_ROOT / "backend" / path).resolve()
        return path


settings = Settings()
