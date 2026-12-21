from fastapi.testclient import TestClient

from app.adapters.acl import parse_acl_event_html
from app.adapters.ecva import (
    parse_eccv_virtual_detail_html,
    parse_eccv_virtual_papers_html,
    parse_ecva_proceedings_html,
)
from app.adapters.neurips import parse_neurips_proceedings_html
from app.adapters.openalex import reconstruct_abstract
from app.adapters.pmlr import find_pmlr_volume, parse_pmlr_volume_html
from app.main import app


def test_parse_ecva_html():
    html = """
    <dl>
      <dt class="ptitle"><a href="papers/eccv_2024/papers_ECCV/html/4_ECCV_2024_paper.php">ECCV Sample</a></dt>
      <dd>Alice, Bob</dd>
      <dd>[<a href="papers/eccv_2024/papers_ECCV/papers/00004.pdf">pdf</a>]</dd>
    </dl>
    """
    papers = parse_ecva_proceedings_html(html, year=2024)
    assert len(papers) == 1
    assert papers[0].venue == "ECCV"
    assert papers[0].authors == ["Alice", "Bob"]
    assert papers[0].pdf_url.endswith("/00004.pdf")


def test_parse_neurips_html():
    html = """
    <ul class="paper-list">
      <li class="conference">
        <a href="/paper_files/paper/2024/hash/abc123-Abstract-Conference.html">NeurIPS Sample</a>
        <span class="paper-authors">Jane Doe, John Roe</span>
      </li>
    </ul>
    """
    papers = parse_neurips_proceedings_html(html, year=2024)
    assert len(papers) == 1
    assert papers[0].venue == "NeurIPS"
    assert papers[0].pdf_url.endswith("/file/abc123-Paper-Conference.pdf")


def test_pmlr_volume_lookup_and_parse():
    idx = '<ul><li><a href="v235"><b>Volume 235</b></a> Proceedings of ICML 2024</li><li><a href="v247"><b>Volume 247</b></a> COLT 2024</li></ul>'
    assert find_pmlr_volume(idx, ["ICML"], 2024) == "v235"
    assert find_pmlr_volume(idx, ["COLT"], 2024) == "v247"

    vol_html = """
    <div class="paper">
      <p class="title">ICML Sample</p>
      <p class="details"><span class="authors">A, B</span></p>
      <p class="links">[<a href="https://proceedings.mlr.press/v235/sample24a.html">abs</a>][<a href="https://proceedings.mlr.press/v235/sample24a/sample24a.pdf">Download PDF</a>]</p>
    </div>
    """
    papers = parse_pmlr_volume_html(vol_html, venue="ICML", year=2024, volume_slug="v235")
    assert len(papers) == 1
    assert papers[0].pdf_url.endswith("sample24a.pdf")


def test_parse_acl_event_html():
    html = """
    <div class="d-sm-flex">
      <div class="list-button-row"><a aria-label="Open PDF" href="https://aclanthology.org/2024.acl-long.1.pdf">pdf</a></div>
      <div>
        <strong><a href="/2024.acl-long.1/">ACL Sample</a></strong>
        <a href="/people/a/alice/">Alice</a>
      </div>
    </div>
    <div id="abstract-2024--acl-long--1">This is the abstract.</div>
    """
    papers = parse_acl_event_html(html, venue="ACL", year=2024)
    assert len(papers) == 1
    assert papers[0].abstract == "This is the abstract."
    assert papers[0].authors == ["Alice"]


def test_reconstruct_openalex_abstract():
    inv = {"We": [0], "propose": [1], "robotics": [2]}
    assert reconstruct_abstract(inv) == "We propose robotics"


def test_all_13_venues_registered():
    with TestClient(app) as client:
        r = client.get("/api/venues")
        assert r.status_code == 200
        keys = {v["key"] for v in r.json()}
        expected = {"CVPR", "ICCV", "WACV", "ECCV", "ICLR", "NeurIPS", "ICML", "COLT", "ACL", "EMNLP", "NAACL", "ICRA", "IROS"}
        assert expected.issubset(keys)


def test_parse_eccv_virtual_html_and_detail():
    list_html = """
    <ul>
      <li><a href="/virtual/2026/poster/3224">3D-Aware VLMs with Implicit and Explicit Geometries</a></li>
    </ul>
    """
    papers = parse_eccv_virtual_papers_html(list_html, year=2026)
    assert len(papers) == 1
    assert papers[0].external_id == "ECCV_2026_3224"
    assert papers[0].detail_url == "https://eccv.ecva.net/virtual/2026/poster/3224"
    assert papers[0].pdf_url == ""

    detail_html = """
    <div>
      <a href="https://media.eventhosts.cc/Conferences/ECCV2026/pdfs/446.pdf">Paper PDF</a>
      <div class="abstract-text">Sample ECCV 2026 abstract text.</div>
    </div>
    """
    pdf_url, abstract = parse_eccv_virtual_detail_html(detail_html)
    assert pdf_url == "https://media.eventhosts.cc/Conferences/ECCV2026/pdfs/446.pdf"
    assert abstract == "Sample ECCV 2026 abstract text."
