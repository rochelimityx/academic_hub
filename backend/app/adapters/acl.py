import hashlib
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


ACL_BASE = "https://aclanthology.org/"


def parse_acl_event_html(
    html: str,
    venue: str,
    year: int,
    limit: int | None = None,
) -> list[CrawledPaper]:
    soup = BeautifulSoup(html, "lxml")
    papers: list[CrawledPaper] = []
    seen: set[str] = set()

    for pdf_a in soup.find_all("a", href=True):
        if pdf_a.get("aria-label") != "Open PDF":
            continue
        pdf_href = pdf_a["href"].strip()
        if not pdf_href.lower().endswith(".pdf"):
            continue
        pdf_url = urljoin(ACL_BASE, pdf_href)

        # Skip whole-volume proceedings PDFs (e.g. 2024.acl-long.0.pdf)
        stem = pdf_url.rstrip("/").split("/")[-1].removesuffix(".pdf")
        if stem.endswith(".0"):
            continue

        row = pdf_a.find_parent("div", class_="d-sm-flex")
        if not row:
            continue

        title_a = None
        for cand in row.find_all("a", href=True):
            if stem in cand["href"] and not cand["href"].lower().endswith((".pdf", ".bib")):
                title_a = cand
                break
        if not title_a:
            continue

        title = title_a.get_text(" ", strip=True).strip()
        if not title:
            continue
        detail_url = urljoin(ACL_BASE, title_a["href"].strip())

        authors = [
            a.get_text(" ", strip=True)
            for a in row.find_all("a", href=True)
            if "/people/" in a["href"] and a.get_text(strip=True)
        ]

        # ACL Anthology often embeds abstract collapse divs right after the row
        abstract = ""
        abs_id = f"abstract-{stem.replace('.', '--')}"
        abs_div = soup.find("div", id=abs_id)
        if abs_div:
            abstract = re.sub(r"\s+", " ", abs_div.get_text(" ", strip=True)).strip()

        ext_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem)[:120] or f"{venue}_{year}_{hashlib.sha1(title.encode()).hexdigest()[:12]}"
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
                abstract=abstract,
                detail_url=detail_url,
                pdf_url=pdf_url,
                version_type="camera_ready",
            )
        )
        if limit is not None and len(papers) >= limit:
            break

    return papers


async def fetch_acl_abstract(client: httpx.AsyncClient, detail_url: str) -> str:
    if not detail_url:
        return ""
    resp = await client.get(detail_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    abs_div = soup.select_one("div.acl-abstract span") or soup.select_one("div.acl-abstract")
    if not abs_div:
        return ""
    text = re.sub(r"^Abstract\s*", "", abs_div.get_text(" ", strip=True))
    return re.sub(r"\s+", " ", text).strip()


class ACLAnthologyAdapter(ConferenceAdapter):
    def __init__(self, venue_key: str, venue_name: str, event_slug: str, recommended_years: list[int]):
        self.venue_key = venue_key
        self.venue_name = venue_name
        self.event_slug = event_slug
        self.description = f"Official {venue_key} Camera-Ready proceedings & abstracts via ACL Anthology."
        self.recommended_years = recommended_years

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        url = f"{ACL_BASE}events/{self.event_slug}-{year}/"
        async with httpx.AsyncClient(
            timeout=max(60.0, settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                raise RuntimeError(f"{self.venue_key} {year} not found on ACL Anthology (HTTP {resp.status_code}).")
        papers = parse_acl_event_html(resp.text, venue=self.venue_key, year=year, limit=limit)
        if not papers:
            raise RuntimeError(f"No papers parsed for {self.venue_key} {year} from {url}.")
        return papers
