from pathlib import Path

from capital_events.sources import load_html_catalog

CATALOG_PATH = Path("src/capital_events/source_catalog.yaml")


def test_catalog_has_unique_https_sources() -> None:
    source_catalog = load_html_catalog(CATALOG_PATH)
    names = [source.name for source in source_catalog]
    keys = [source.source_key for source in source_catalog]

    assert len(names) >= 8
    assert len(names) == len(set(names))
    assert len(keys) == len(set(keys))
    assert all(source.list_url.startswith("https://") for source in source_catalog)
    assert {source.region for source in source_catalog} == {"서울", "경기", "인천"}


def test_unverified_html_selectors_are_disabled() -> None:
    source_catalog = load_html_catalog(CATALOG_PATH)
    assert all(source.enabled is False for source in source_catalog)
