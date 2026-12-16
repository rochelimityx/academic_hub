import hashlib
import re
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


def _extract_openreview_id(paper_url: str) -> str:
    m = re.search(r"[?&]id=([A-Za-z0-9_-]+)", paper_url or "")
    return m.group(1) if m else ""


class ICLRAdapter(ConferenceAdapter):
    venue_key = "ICLR"
    venue_name = "International Conference on Learning Representations"
    description = "Official ICLR accepted papers (Oral/Spotlight/Poster) with full abstracts via iclr.cc."
    recommended_years = [2025, 2024, 2023, 2022]

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        url = f"https://iclr.cc/static/virtual/data/iclr-{year}-orals-posters.json"
        async with httpx.AsyncClient(
            timeout=max(60.0, settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                raise RuntimeError(
                    f"ICLR {year} JSON index unavailable (HTTP {resp.status_code} at {url})."
                )
            data = resp.json()

        results = data.get("results") or []
        papers: list[CrawledPaper] = []
        seen: set[str] = set()

        for item in results:
            title = str(item.get("name") or "").strip()
            if not title:
                continue

            authors_raw = item.get("authors") or []
            authors = [
                str(a.get("fullname") or a.get("name") or "").strip()
                for a in authors_raw
                if isinstance(a, dict) and (a.get("fullname") or a.get("name"))
            ]
            abstract = re.sub(r"\s+", " ", str(item.get("abstract") or "")).strip()
            paper_url = str(item.get("paper_url") or "").strip()
            pdf_url = str(item.get("paper_pdf_url") or "").strip()
            or_id = _extract_openreview_id(paper_url)
            if not pdf_url and or_id:
                pdf_url = f"https://openreview.net/pdf?id={or_id}"

            virtual_rel = str(item.get("virtualsite_url") or "").strip()
            detail_url = (
                f"https://iclr.cc{virtual_rel}"
                if virtual_rel.startswith("/")
                else (paper_url or virtual_rel)
            )

            ext_id = or_id or f"ICLR_{year}_{item.get('id') or hashlib.sha1(title.encode()).hexdigest()[:12]}"
            if ext_id in seen:
                continue
            seen.add(ext_id)

            papers.append(
                CrawledPaper(
                    venue="ICLR",
                    year=year,
                    external_id=ext_id[:120],
                    title=title,
                    authors=authors,
                    abstract=abstract,
                    detail_url=detail_url,
                    pdf_url=pdf_url,
                    version_type="camera_ready",
                )
            )
            if limit is not None and len(papers) >= limit:
                break

        if not papers:
            raise RuntimeError(f"No papers found for ICLR {year}.")
        return papers
