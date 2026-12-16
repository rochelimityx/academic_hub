import hashlib
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


NEURIPS_BASE = "https://proceedings.neurips.cc"


def _derive_pdf_url(detail_url: str) -> str:
    if not detail_url:
        return ""
    pdf = detail_url.replace("/hash/", "/file/")
    pdf = re.sub(r"-Abstract([^/]*)\.html$", r"-Paper\1.pdf", pdf)
    if pdf == detail_url:
        pdf = pdf.replace("-Abstract.html", "-Paper.pdf")
    return pdf


def parse_neurips_proceedings_html(html: str, year: int, limit: int | None = None) -> list[CrawledPaper]:
    soup = BeautifulSoup(html, "lxml")
    items = soup.select("ul.paper-list li")
    if not items:
        items = soup.select("div.container-fluid ul li")

    papers: list[CrawledPaper] = []
    seen: set[str] = set()

    for li in items:
        a = li.find("a", href=True)
        if not a:
            continue
        href = a.get("href", "").strip()
        if "/hash/" not in href:
            continue

        title = a.get_text(" ", strip=True).strip()
        if not title:
            continue

        detail_url = urljoin(NEURIPS_BASE, href)
        pdf_url = _derive_pdf_url(detail_url)

        auth_span = li.find("span", class_="paper-authors") or li.find("i")
        authors: list[str] = []
        if auth_span:
            authors = [x.strip() for x in auth_span.get_text(" ", strip=True).split(",") if x.strip()]

        m_hash = re.search(r"/hash/([A-Za-z0-9]+)-", href)
        ext_id = (
            f"NeurIPS_{year}_{m_hash.group(1)[:24]}"
            if m_hash
            else f"NeurIPS_{year}_{hashlib.sha1(title.encode()).hexdigest()[:12]}"
        )
        if ext_id in seen:
            continue
        seen.add(ext_id)

        papers.append(
            CrawledPaper(
                venue="NeurIPS",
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


async def fetch_neurips_abstract(client: httpx.AsyncClient, detail_url: str) -> str:
    if not detail_url:
        return ""
    resp = await client.get(detail_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    for p in soup.find_all("p"):
        text = re.sub(r"\s+", " ", p.get_text(" ", strip=True)).strip()
        if len(text) > 100 and "Part of Advances in Neural Information Processing Systems" not in text:
            return text
    return ""


class NeurIPSAdapter(ConferenceAdapter):
    venue_key = "NeurIPS"
    venue_name = "Conference on Neural Information Processing Systems"
    description = "Official NeurIPS Camera-Ready proceedings via proceedings.neurips.cc."
    recommended_years = [2024, 2023, 2022, 2021, 2020]

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        url = f"{NEURIPS_BASE}/paper_files/paper/{year}"
        async with httpx.AsyncClient(
            timeout=max(60.0, settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                raise RuntimeError(f"NeurIPS {year} proceedings unavailable (HTTP {resp.status_code}).")
        papers = parse_neurips_proceedings_html(resp.text, year=year, limit=limit)
        if not papers:
            raise RuntimeError(f"No papers found for NeurIPS {year} on proceedings.neurips.cc.")
        return papers
