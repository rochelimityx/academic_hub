from fastapi.testclient import TestClient

from app.adapters.cvf import parse_cvf_abstract_html
from app.main import app
from app.services.llm_service import extract_json_payload


SAMPLE_CVF_DETAIL_HTML = """
<html><body>
  <div id="content">
    <div id="papertitle">Fast 3D Gaussian Splatting</div>
    <div id="abstract">
      We present a real-time dynamic scene reconstruction method
      built on 3D Gaussian Splatting with temporal deformation fields.
    </div>
  </div>
</body></html>
"""


def test_parse_cvf_abstract_html():
    abstract = parse_cvf_abstract_html(SAMPLE_CVF_DETAIL_HTML)
    assert "real-time dynamic scene reconstruction" in abstract
    assert "3D Gaussian Splatting" in abstract


def test_extract_json_payload_variants():
    assert extract_json_payload('{"matched_ids": [1, 2]}') == {"matched_ids": [1, 2]}
    fenced = 'Here is the result:\n```json\n{"results": [{"id": 5, "score": 9, "reason": "高度相关"},],}\n```'
    parsed = extract_json_payload(fenced)
    assert parsed["results"][0]["id"] == 5
    assert parsed["results"][0]["score"] == 9
    single_quoted = "{'matched_ids': [10, 20]}"
    assert extract_json_payload(single_quoted) == {"matched_ids": [10, 20]}


def test_ai_config_and_runs_api():
    with TestClient(app) as client:
        r_cfg = client.get("/api/ai/config")
        assert r_cfg.status_code == 200
        body = r_cfg.json()
        assert "configured" in body
        assert "base_url" in body
        assert "model" in body

        r_runs = client.get("/api/ai/runs")
        assert r_runs.status_code == 200
        assert isinstance(r_runs.json(), list)
