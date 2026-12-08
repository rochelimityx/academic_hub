import hashlib
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup, Tag
import httpx

from app.adapters.base import ConferenceAdapter, CrawledPaper
from app.core.config import settings


CVF_BASE_URL = "https://openaccess.thecvf.com/"


def _slugify_external_id(pdf_url: str, title: str, venue: str, year: int) -> str:
    if pdf_url:
        filename = pdf_url.rstrip("/").split("/")[-1]
        stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("_")
        if stem:
            return stem[:120]
    digest = hashlib.sha1(f"{venue}:{year}:{title}".encode("utf-8")).hexdigest()[:16]
    return f"{venue}_{year}_{digest}"


def parse_cvf_proceedings_html(
    html: str,
    venue: str,
    year: int,
    limit: int | None = None,
) -> list[CrawledPaper]:
    """Parse CVF Open Access proceedings HTML (e.g. CVPR2024?day=all) into CrawledPaper items."""
    soup = BeautifulSoup(html, "lxml")
    content_div = soup.find("div", id="content") or soup
    dl = content_div.find("dl") or soup.find("dl")
    if not dl:
        return []

    papers: list[CrawledPaper] = []
    seen_ids: set[str] = set()

    dt_nodes = dl.find_all("dt", class_="ptitle")
    for dt in dt_nodes:
        title_link = dt.find("a")
        title = (title_link.get_text(" ", strip=True) if title_link else dt.get_text(" ", strip=True)).strip()
        if not title:
            continue

        detail_href = title_link.get("href", "") if title_link else ""
        detail_url = urljoin(CVF_BASE_URL, detail_href) if detail_href else ""

        # Collect following <dd> siblings until the next <dt>
        authors: list[str] = []
        pdf_url = ""
        supp_url = ""
        bibtex = ""

        sibling = dt.find_next_sibling()
        while isinstance(sibling, Tag) and sibling.name != "dt":
            if sibling.name == "dd":
                # Authors dd typically contains <form class="authsearch"> or <a> tags
                auth_forms = sibling.find_all("form", class_="authsearch")
                if auth_forms:
                    for form in auth_forms:
                        anchor = form.find("a")
                        name = anchor.get_text(" ", strip=True) if anchor else form.get_text(" ", strip=True)
                        if name:
                            authors.append(name)
                else:
                    # Links dd contains pdf, supp, arXiv, bibtex
                    for anchor in sibling.find_all("a"):
                        text_lower = anchor.get_text(" ", strip=True).lower()
                        href = anchor.get("href", "").strip()
                        if not href:
                            continue
                        if text_lower == "pdf" or href.lower().endswith("_paper.pdf"):
                            pdf_url = urljoin(CVF_BASE_URL, href)
                        elif text_lower == "supp" or href.lower().endswith("_supp.pdf"):
                            supp_url = urljoin(CVF_BASE_URL, href)

                    bib_div = sibling.find("div", class_="bibref")
                    if bib_div:
                        bibtex = bib_div.get_text("\n", strip=True)
            sibling = sibling.find_next_sibling()

        external_id = _slugify_external_id(pdf_url, title, venue, year)
        if external_id in seen_ids:
            continue
        seen_ids.add(external_id)

        papers.append(
            CrawledPaper(
                venue=venue,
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


def parse_cvf_abstract_html(html: str) -> str:
    """Extract the abstract text from a CVF Open Access paper detail page."""
    soup = BeautifulSoup(html, "lxml")
    abs_div = soup.find("div", id="abstract")
    if not abs_div:
        return ""
    text = abs_div.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


async def fetch_cvf_abstract(client: httpx.AsyncClient, detail_url: str) -> str:
    if not detail_url:
        return ""
    resp = await client.get(detail_url)
    resp.raise_for_status()
    return parse_cvf_abstract_html(resp.text)


class CVFAdapter(ConferenceAdapter):
    def __init__(self, venue_key: str, venue_name: str, recommended_years: list[int]):
        self.venue_key = venue_key
        self.venue_name = venue_name
        self.description = f"Official {venue_key} Camera-Ready proceedings via CVF Open Access."
        self.recommended_years = recommended_years

    async def fetch_papers(self, year: int, limit: int | None = None) -> list[CrawledPaper]:
        candidate_urls = [
            f"{CVF_BASE_URL}{self.venue_key}{year}?day=all",
            f"{CVF_BASE_URL}{self.venue_key}{year}",
        ]
        headers = {
            "User-Agent": "AcademicHub/0.1 (+https://github.com/local/academic-hub)",
            "Accept": "text/html,application/xhtml+xml",
        }

        last_error: str | None = None
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            headers=headers,
        ) as client:
            for url in candidate_urls:
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        papers = parse_cvf_proceedings_html(resp.text, self.venue_key, year, limit=limit)
                        if papers:
                            return papers
                except httpx.HTTPError as exc:
                    last_error = str(exc)

        if last_error:
            raise RuntimeError(f"Failed to fetch {self.venue_key} {year} from CVF Open Access: {last_error}")
        raise RuntimeError(
            f"No papers found for {self.venue_key} {year} on CVF Open Access. "
            "Check that proceedings for this year are published on openaccess.thecvf.com."
        )
