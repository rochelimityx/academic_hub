import hashlib
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup, Tag
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


ECVA_BASE_URL = "https://www.ecva.net/"
ECVA_PAPERS_URL = "https://www.ecva.net/papers.php"
ECCV_VIRTUAL_BASE_URL = "https://eccv.ecva.net/"
ECCV_VIRTUAL_PAPERS_URL_TEMPLATE = ECCV_VIRTUAL_BASE_URL + "virtual/{year}/papers.html"


def _slugify_external_id(pdf_url: str, title: str, year: int) -> str:
    if pdf_url:
        filename = pdf_url.rstrip("/").split("/")[-1]
        stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("_")
        if stem:
            return stem[:120]
    digest = hashlib.sha1(f"ECCV:{year}:{title}".encode("utf-8")).hexdigest()[:16]
    return f"ECCV_{year}_{digest}"


def parse_ecva_proceedings_html(html: str, year: int, limit: int | None = None) -> list[CrawledPaper]:
    soup = BeautifulSoup(html, "lxml")
    year_marker = f"eccv_{year}"
    papers: list[CrawledPaper] = []
    seen_ids: set[str] = set()

    for dt in soup.find_all("dt", class_="ptitle"):
        title_link = dt.find("a")
        if not title_link:
            continue
        detail_href = title_link.get("href", "").strip()
        if year_marker not in detail_href.lower():
            continue

        title = title_link.get_text(" ", strip=True).strip()
        if not title:
            continue
        detail_url = urljoin(ECVA_BASE_URL, detail_href)

        authors: list[str] = []
        pdf_url = ""
        supp_url = ""
        bibtex = ""

        sibling = dt.find_next_sibling()
        while isinstance(sibling, Tag) and sibling.name != "dt":
            if sibling.name == "dd":
                links = sibling.find_all("a")
                has_paper_links = any(
                    (a.get_text(" ", strip=True).lower() in ("pdf", "supp", "supplementary", "bibtex"))
                    or (a.get("href", "").lower().endswith(".pdf"))
                    for a in links
                )
                if not has_paper_links and not authors:
                    raw_auth = sibling.get_text(" ", strip=True)
                    authors = [a.strip() for a in raw_auth.split(",") if a.strip()]
                else:
                    for a in links:
                        t_low = a.get_text(" ", strip=True).lower()
                        href = a.get("href", "").strip()
                        if not href:
                            continue
                        if t_low == "pdf" or (href.lower().endswith(".pdf") and "supp" not in href.lower()):
                            pdf_url = urljoin(ECVA_BASE_URL, href)
                        elif "supp" in t_low or "supp" in href.lower():
                            supp_url = urljoin(ECVA_BASE_URL, href)
                    bib_div = sibling.find("div", class_="bibref")
                    if bib_div:
                        bibtex = bib_div.get_text("\n", strip=True)
            sibling = sibling.find_next_sibling()

        external_id = _slugify_external_id(pdf_url, title, year)
        if external_id in seen_ids:
            continue
        seen_ids.add(external_id)

        papers.append(
            CrawledPaper(
                venue="ECCV",
                year=year,
                external_id=external_id,
                title=title,
                authors=authors,
                detail_url=detail_url,
                pdf_url=pdf_url,
                supp_url=supp_url,
                bibtex=bibtex,
                version_type="camera_ready",
            )
        )
        if limit is not None and len(papers) >= limit:
            break

    return papers


async def fetch_ecva_abstract(client: httpx.AsyncClient, detail_url: str) -> str:
    if not detail_url:
        return ""
    if "eccv.ecva.net/virtual/" in detail_url.lower():
        _, abstract = await fetch_eccv_virtual_detail(client, detail_url)
        return abstract
    resp = await client.get(detail_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    abs_div = soup.find("div", id="abstract")
    if not abs_div:
        return ""
    return re.sub(r"\s+", " ", abs_div.get_text(" ", strip=True)).strip()


def parse_eccv_virtual_papers_html(html: str, year: int, limit: int | None = None) -> list[CrawledPaper]:
    soup = BeautifulSoup(html, "lxml")
    prefix = f"/virtual/{year}/poster/"
    papers: list[CrawledPaper] = []
    seen_ids: set[str] = set()

    for li in soup.find_all("li"):
        a = li.find("a", href=True)
        if not a:
            continue
        href = a["href"].strip()
        if not href.startswith(prefix):
            continue
        title = a.get_text(" ", strip=True).strip()
        if not title:
            continue

        poster_id = href.rstrip("/").split("/")[-1]
        external_id = f"ECCV_{year}_{poster_id}"
        if external_id in seen_ids:
            continue
        seen_ids.add(external_id)

        papers.append(
            CrawledPaper(
                venue="ECCV",
                year=year,
                external_id=external_id,
                title=title,
                authors=[],
                detail_url=urljoin(ECCV_VIRTUAL_BASE_URL, href),
                pdf_url="",
                supp_url="",
                bibtex="",
                version_type="camera_ready",
            )
        )
        if limit is not None and len(papers) >= limit:
            break

    return papers


def parse_eccv_virtual_detail_html(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "lxml")

    pdf_url = ""
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().endswith(".pdf"):
            pdf_url = urljoin(ECCV_VIRTUAL_BASE_URL, href)
            break

    abstract = ""
    abs_div = soup.find("div", class_="abstract-text") or soup.find("div", class_="abstract-section")
    if abs_div:
        abstract = re.sub(r"\s+", " ", abs_div.get_text(" ", strip=True)).strip()

    return pdf_url, abstract


async def fetch_eccv_virtual_detail(client: httpx.AsyncClient, detail_url: str) -> tuple[str, str]:
    if not detail_url:
        return "", ""
    resp = await client.get(detail_url)
    resp.raise_for_status()
    return parse_eccv_virtual_detail_html(resp.text)


class ECVAAdapter(ConferenceAdapter):
    venue_key = "ECCV"
    venue_name = "European Conference on Computer Vision"
    description = "Official ECCV Camera-Ready proceedings via ECVA Open Access."
    recommended_years = [2026, 2024, 2022, 2020, 2018]

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        async with httpx.AsyncClient(
            timeout=max(60.0, settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            if year >= 2026:
                resp = await client.get(ECCV_VIRTUAL_PAPERS_URL_TEMPLATE.format(year=year))
                resp.raise_for_status()
                papers = parse_eccv_virtual_papers_html(resp.text, year=year, limit=limit)
                if not papers:
                    raise RuntimeError(f"No papers found for ECCV {year} on eccv.ecva.net.")
                return papers

            resp = await client.get(ECVA_PAPERS_URL)
            resp.raise_for_status()
        papers = parse_ecva_proceedings_html(resp.text, year=year, limit=limit)
        if not papers:
            raise RuntimeError(
                f"No papers found for ECCV {year} on ecva.net (ECCV is biennial: 2018, 2020, 2022, 2024, 2026)."
            )
        return papers
