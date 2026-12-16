import hashlib
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


PMLR_BASE = "https://proceedings.mlr.press/"


def find_pmlr_volume(index_html: str, keywords: list[str], year: int) -> str | None:
    """Find the PMLR volume slug (e.g. 'v235') matching venue keywords and year."""
    soup = BeautifulSoup(index_html, "lxml")
    year_str = str(year)
    for li in soup.find_all("li"):
        text = li.get_text(" ", strip=True)
        if year_str not in text:
            continue
        if any(kw.lower() in text.lower() for kw in keywords):
            # Avoid matching workshops when looking for main conference
            if "workshop" in text.lower():
                continue
            a = li.find("a", href=True)
            if a:
                href = a["href"].strip().strip("/")
                if re.match(r"^v\d+$", href):
                    return href
    return None


def parse_pmlr_volume_html(
    html: str,
    venue: str,
    year: int,
    volume_slug: str,
    limit: int | None = None,
) -> list[CrawledPaper]:
    soup = BeautifulSoup(html, "lxml")
    papers: list[CrawledPaper] = []
    seen: set[str] = set()
    vol_base = urljoin(PMLR_BASE, f"{volume_slug}/")

    for div in soup.select("div.paper"):
        title_p = div.find("p", class_="title")
        if not title_p:
            continue
        title = title_p.get_text(" ", strip=True).strip()
        if not title:
            continue

        auth_span = div.find("span", class_="authors")
        authors = []
        if auth_span:
            authors = [a.strip() for a in auth_span.get_text(" ", strip=True).split(",") if a.strip()]

        detail_url = ""
        pdf_url = ""
        links_p = div.find("p", class_="links")
        if links_p:
            for a in links_p.find_all("a", href=True):
                t_low = a.get_text(" ", strip=True).lower()
                href = a["href"].strip()
                if "abs" in t_low or href.endswith(".html"):
                    detail_url = urljoin(vol_base, href)
                elif "pdf" in t_low or href.lower().endswith(".pdf"):
                    if "supp" not in t_low and "supp" not in href.lower():
                        pdf_url = urljoin(vol_base, href)

        slug = (detail_url or pdf_url).rstrip("/").split("/")[-1]
        slug = re.sub(r"\.(html|pdf)$", "", slug, flags=re.I)
        ext_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", slug).strip("_")[:120]
        if not ext_id:
            ext_id = f"{venue}_{year}_{hashlib.sha1(title.encode()).hexdigest()[:12]}"
        if ext_id in seen:
            continue
        seen.add(ext_id)

        papers.append(
            CrawledPaper(
                venue=venue,
                year=year,
                external_id=ext_id,
                title=title,
                authors=authors,
                detail_url=detail_url,
                pdf_url=pdf_url,
                version_type="camera_ready",
            )
        )
        if limit is not None and len(papers) >= limit:
            break

    return papers


async def fetch_pmlr_abstract(client: httpx.AsyncClient, detail_url: str) -> str:
    if not detail_url:
        return ""
    resp = await client.get(detail_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    abs_div = soup.find("div", id="abstract")
    if not abs_div:
        return ""
    return re.sub(r"\s+", " ", abs_div.get_text(" ", strip=True)).strip()


class PMLRAdapter(ConferenceAdapter):
    def __init__(
        self,
        venue_key: str,
        venue_name: str,
        match_keywords: list[str],
        recommended_years: list[int],
    ):
        self.venue_key = venue_key
        self.venue_name = venue_name
        self.match_keywords = match_keywords
        self.description = f"Official {venue_key} Camera-Ready proceedings via PMLR (proceedings.mlr.press)."
        self.recommended_years = recommended_years

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        async with httpx.AsyncClient(
            timeout=max(60.0, settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            idx_resp = await client.get(PMLR_BASE)
            idx_resp.raise_for_status()
            vol = find_pmlr_volume(idx_resp.text, self.match_keywords, year)
            if not vol:
                raise RuntimeError(
                    f"Could not find a PMLR volume for {self.venue_key} {year} on proceedings.mlr.press."
                )
            vol_resp = await client.get(f"{PMLR_BASE}{vol}/")
            vol_resp.raise_for_status()

        papers = parse_pmlr_volume_html(
            vol_resp.text,
            venue=self.venue_key,
            year=year,
            volume_slug=vol,
            limit=limit,
        )
        if not papers:
            raise RuntimeError(f"No papers parsed for {self.venue_key} {year} ({vol}).")
        return papers
