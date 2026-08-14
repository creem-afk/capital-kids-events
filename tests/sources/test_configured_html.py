from pathlib import Path

import pytest

from capital_events.sources.configured_html import HtmlSourceConfig, PermittedHtmlAdapter

FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.fixture
def html_adapter():
    return PermittedHtmlAdapter(
        HtmlSourceConfig(
            name="어린이박물관",
            source_key="children-museum",
            list_url="https://example.org/programs",
            item_selector=".event-card",
            title_selector=".event-title",
            link_selector=".event-link",
            date_selector=".event-date",
            target_selector=".event-target",
            venue_selector=".event-venue",
            region="서울",
            district="용산구",
        )
    )


def test_configured_html_requires_source_link(html_adapter, now):
    """Catches losing the official source link needed for user verification."""
    events = html_adapter.parse(
        (FIXTURES / "official_event_list.html").read_text(encoding="utf-8"),
        now,
    )
    assert len(events) == 1
    assert str(events[0].source_url) == "https://example.org/events/42"
    assert events[0].trust_status.value == "official"
    assert events[0].grade_tags == {"upper_elementary", "family"}


def test_configured_html_fails_when_selectors_stop_matching(html_adapter, now):
    """Catches guessing event details after an official page layout change."""
    with pytest.raises(ValueError, match="선택자"):
        html_adapter.parse("<html><body>개편된 페이지</body></html>", now)
