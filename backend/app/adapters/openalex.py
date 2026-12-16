import hashlib
import re
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    pairs: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            pairs.append((int(pos), word))
    if not pairs:
        return ""
    pairs.sort(key=lambda x: x[0])
    return re.sub(r"\s+", " ", " ".join(w for _, w in pairs)).strip()


class OpenAlexAdapter(ConferenceAdapter):
    """Fetches conference papers + abstracts + open-access PDF links from OpenAlex (used for IEEE ICRA/IROS)."""

    def __init__(
        self,
        venue_key: str,
        venue_name: str,
        source_id: str,
        recommended_years: list[int],
    ):
        self.venue_key = venue_key
        self.venue_name = venue_name
        self.source_id = source_id
        self.description = (
            f"{venue_key} metadata & abstracts via OpenAlex (auto-links open-access/arXiv PDFs where available)."
        )
        self.recommended_years = recommended_years

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        papers: list[CrawledPaper] = []
        seen: set[str] = set()
        page = 1
        per_page = 200

        async with httpx.AsyncClient(
            timeout=max(60.0, settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1 (mailto:academichub@example.com)"},
        ) as client:
            while True:
                if limit is not None and len(papers) >= limit:
                    break
                params = {
                    "filter": f"primary_location.source.id:{self.source_id},publication_year:{year}",
                    "per-page": str(min(per_page, limit - len(papers)) if limit else per_page),
                    "page": str(page),
                }
                resp = await client.get("https://api.openalex.org/works", params=params)
                if resp.status_code != 200:
                    raise RuntimeError(
                        f"OpenAlex query failed for {self.venue_key} {year} (HTTP {resp.status_code}): {resp.text[:250]}"
                    )
                data = resp.json()
                results = data.get("results") or []
                if not results:
                    break

                for w in results:
                    title = str(w.get("title") or "").strip()
                    if not title:
                        continue
                    authors = [
                        str((au.get("author") or {}).get("display_name") or "").strip()
                        for au in (w.get("authorships") or [])
                        if isinstance(au, dict) and (au.get("author") or {}).get("display_name")
                    ]
                    abstract = reconstruct_abstract(w.get("abstract_inverted_index"))
                    doi = str(w.get("doi") or "").strip()
                    primary_loc = w.get("primary_location") or {}
                    best_oa = w.get("best_oa_location") or {}
                    oa_info = w.get("open_access") or {}

                    pdf_url = str(
                        best_oa.get("pdf_url")
                        or primary_loc.get("pdf_url")
                        or oa_info.get("oa_url")
                        or ""
                    ).strip()
                    detail_url = doi or str(primary_loc.get("landing_page_url") or w.get("id") or "").strip()

                    oa_id = str(w.get("id") or "").rstrip("/").split("/")[-1]
                    ext_id = oa_id or f"{self.venue_key}_{year}_{hashlib.sha1(title.encode()).hexdigest()[:12]}"
                    if ext_id in seen:
                        continue
                    seen.add(ext_id)

                    papers.append(
                        CrawledPaper(
                            venue=self.venue_key,
                            year=year,
                            external_id=ext_id[:120],
                            title=title,
                            authors=authors,
                            abstract=abstract,
                            detail_url=detail_url,
                            pdf_url=pdf_url,
                            version_type="open_access" if pdf_url else "metadata_only",
                        )
                    )
                    if limit is not None and len(papers) >= limit:
                        break

                if len(results) < per_page:
                    break
                page += 1
                if page > 25:
                    break

        if not papers:
            raise RuntimeError(f"No papers found for {self.venue_key} {year} in OpenAlex.")
        return papers
