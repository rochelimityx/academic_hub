import httpx

from app.adapters.acl import ACLAnthologyAdapter
from app.adapters.base import ConferenceAdapter
from app.adapters.cvf import CVFAdapter
from app.adapters.ecva import ECVAAdapter, fetch_eccv_virtual_detail
from app.adapters.iclr import ICLRAdapter
from app.adapters.neurips import NeurIPSAdapter
from app.adapters.openalex import OpenAlexAdapter
from app.adapters.pmlr import PMLRAdapter


ADAPTER_REGISTRY: dict[str, ConferenceAdapter] = {
    # Computer Vision
    "CVPR": CVFAdapter(
        venue_key="CVPR",
        venue_name="IEEE/CVF Conference on Computer Vision and Pattern Recognition",
        recommended_years=[2025, 2024, 2023, 2022, 2021, 2020],
    ),
    "ICCV": CVFAdapter(
        venue_key="ICCV",
        venue_name="IEEE/CVF International Conference on Computer Vision",
        recommended_years=[2025, 2023, 2021, 2019],
    ),
    "WACV": CVFAdapter(
        venue_key="WACV",
        venue_name="IEEE/CVF Winter Conference on Applications of Computer Vision",
        recommended_years=[2025, 2024, 2023, 2022],
    ),
    "ECCV": ECVAAdapter(),
    # Machine Learning & Theory
    "ICLR": ICLRAdapter(),
    "NEURIPS": NeurIPSAdapter(),
    "ICML": PMLRAdapter(
        venue_key="ICML",
        venue_name="International Conference on Machine Learning",
        match_keywords=["International Conference on Machine Learning", "ICML"],
        recommended_years=[2025, 2024, 2023, 2022, 2021],
    ),
    "COLT": PMLRAdapter(
        venue_key="COLT",
        venue_name="Conference on Learning Theory",
        match_keywords=["Conference on Learning Theory", "COLT"],
        recommended_years=[2025, 2024, 2023, 2022, 2021],
    ),
    # Natural Language Processing
    "ACL": ACLAnthologyAdapter(
        venue_key="ACL",
        venue_name="Annual Meeting of the Association for Computational Linguistics",
        event_slug="acl",
        recommended_years=[2025, 2024, 2023, 2022, 2021],
    ),
    "EMNLP": ACLAnthologyAdapter(
        venue_key="EMNLP",
        venue_name="Conference on Empirical Methods in Natural Language Processing",
        event_slug="emnlp",
        recommended_years=[2025, 2024, 2023, 2022, 2021],
    ),
    "NAACL": ACLAnthologyAdapter(
        venue_key="NAACL",
        venue_name="Annual Conference of the North American Chapter of the ACL",
        event_slug="naacl",
        recommended_years=[2025, 2024, 2022, 2021],
    ),
    # Robotics
    "ICRA": OpenAlexAdapter(
        venue_key="ICRA",
        venue_name="IEEE International Conference on Robotics and Automation",
        source_id="S4210217939",
        recommended_years=[2025, 2024, 2023, 2022, 2021],
    ),
    "IROS": OpenAlexAdapter(
        venue_key="IROS",
        venue_name="IEEE/RSJ International Conference on Intelligent Robots and Systems",
        source_id="S4393918188",
        recommended_years=[2025, 2024, 2023, 2022, 2021],
    ),
}


def get_adapter(venue: str) -> ConferenceAdapter:
    key = venue.strip().upper()
    if key not in ADAPTER_REGISTRY:
        supported = ", ".join(sorted(ADAPTER_REGISTRY.keys()))
        raise ValueError(f"Unsupported venue '{venue}'. Supported venues: {supported}")
    return ADAPTER_REGISTRY[key]


async def resolve_paper_detail(client: httpx.AsyncClient, detail_url: str) -> tuple[str, str]:
    """Lazily resolve (pdf_url, abstract) from a paper detail page when supported."""
    low = (detail_url or "").lower()
    if "eccv.ecva.net/virtual/" in low:
        return await fetch_eccv_virtual_detail(client, detail_url)
    return "", ""
