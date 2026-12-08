from app.adapters.base import ConferenceAdapter
from app.adapters.cvf import CVFAdapter


ADAPTER_REGISTRY: dict[str, ConferenceAdapter] = {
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
}


def get_adapter(venue: str) -> ConferenceAdapter:
    key = venue.strip().upper()
    if key not in ADAPTER_REGISTRY:
        supported = ", ".join(sorted(ADAPTER_REGISTRY.keys()))
        raise ValueError(f"Unsupported venue '{venue}'. Supported venues: {supported}")
    return ADAPTER_REGISTRY[key]
