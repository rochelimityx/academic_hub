import httpx
from fastapi.testclient import TestClient

from app.adapters.cvf import parse_cvf_proceedings_html
from app.main import _normalize_proxy_env, app


SAMPLE_CVF_HTML = """
<html><body><div id="content"><dl>
  <dt class="ptitle"><a href="/content/CVPR2024/html/Doe_Awesome_Vision_CVPR_2024_paper.html">Awesome Vision Model</a></dt>
  <dd>
    <form class="authsearch"><a href="#">Jane Doe</a></form>,
    <form class="authsearch"><a href="#">John Smith</a></form>
  </dd>
  <dd>
    [<a href="/content/CVPR2024/papers/Doe_Awesome_Vision_CVPR_2024_paper.pdf">pdf</a>]
    [<a href="/content/CVPR2024/supplemental/Doe_Awesome_Vision_CVPR_2024_supp.pdf">supp</a>]
    <div class="bibref">@InProceedings{Doe_2024_CVPR, author = {Doe, Jane}, title = {Awesome Vision Model}}</div>
  </dd>
</dl></div></body></html>
"""


def test_parse_cvf_proceedings_html():
    papers = parse_cvf_proceedings_html(SAMPLE_CVF_HTML, venue="CVPR", year=2024)
    assert len(papers) == 1
    p = papers[0]
    assert p.venue == "CVPR"
    assert p.year == 2024
    assert p.title == "Awesome Vision Model"
    assert p.authors == ["Jane Doe", "John Smith"]
    assert p.pdf_url == "https://openaccess.thecvf.com/content/CVPR2024/papers/Doe_Awesome_Vision_CVPR_2024_paper.pdf"
    assert p.supp_url.endswith("_supp.pdf")
    assert "@InProceedings{Doe_2024_CVPR" in p.bibtex
    assert p.external_id == "Doe_Awesome_Vision_CVPR_2024_paper"


def test_api_health_and_venues():
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_venues = client.get("/api/venues")
        assert r_venues.status_code == 200
        keys = [v["key"] for v in r_venues.json()]
        assert "CVPR" in keys


def test_normalize_socks_proxy_env(monkeypatch):
    monkeypatch.setenv("all_proxy", "socks://127.0.0.1:7897/")
    monkeypatch.setenv("ALL_PROXY", "SOCKS://127.0.0.1:7897/")
    _normalize_proxy_env()
    assert httpx.Client()._mounts is not None
    import os

    assert os.environ["all_proxy"] == "socks5://127.0.0.1:7897/"
    assert os.environ["ALL_PROXY"] == "socks5://127.0.0.1:7897/"
