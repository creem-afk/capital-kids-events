import pytest

from capital_events.pipeline import PipelineSettings, run_pipeline
from capital_events.sources.base import SourceUnavailable


class GoodAdapter:
    name = "정상 기관"
    source_key = "good-source"

    def __init__(self, event):
        self.event = event

    async def collect(self, now):
        return [self.event.model_copy(update={"last_checked_at": now})]


class FailingAdapter:
    name = "오류 기관"
    source_key = "failing-source"

    async def collect(self, now):
        raise SourceUnavailable("점검 중")


@pytest.mark.asyncio
async def test_failed_source_does_not_block_successful_source(tmp_path, valid_event, now):
    """Catches one broken institution preventing all healthy events from publishing."""
    settings = PipelineSettings.from_root(tmp_path)
    report = await run_pipeline(
        settings,
        [FailingAdapter(), GoodAdapter(valid_event)],
        now,
    )

    assert report.sources_failed == 1
    assert report.sources_succeeded == 1
    assert report.events_written == 1
    assert report.exported is True
    assert settings.output_path.exists()


@pytest.mark.asyncio
async def test_pipeline_merges_duplicates_before_writing(
    tmp_path,
    official_event,
    booking_event,
    now,
):
    """Catches the same event appearing twice in the published website."""
    settings = PipelineSettings.from_root(tmp_path)
    report = await run_pipeline(
        settings,
        [GoodAdapter(official_event), GoodAdapter(booking_event)],
        now,
    )
    assert report.duplicates_merged == 1
    assert report.events_written == 1
