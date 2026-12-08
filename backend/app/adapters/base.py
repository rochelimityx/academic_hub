from abc import ABC, abstractmethod
from pydantic import BaseModel, Field


class CrawledPaper(BaseModel):
    venue: str
    year: int
    external_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str = ""
    detail_url: str = ""
    pdf_url: str = ""
    supp_url: str = ""
    bibtex: str = ""
    version_type: str = "camera_ready"


class ConferenceAdapter(ABC):
    venue_key: str
    venue_name: str
    description: str
    recommended_years: list[int]

    @abstractmethod
    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        """Fetch camera-ready paper metadata and PDF links for a given year."""
        raise NotImplementedError
