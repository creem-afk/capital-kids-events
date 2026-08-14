import json

from capital_events.cli import main


def test_run_command_exports_six_demo_events(tmp_path):
    """Catches a fresh installation requiring API keys before it can show a website."""
    exit_code = main(["run", "--demo", "--root", str(tmp_path)])
    output = tmp_path / "web/public/data/events.json"

    assert exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["event_count"] == 6
    assert {event["region"] for event in payload["events"]} == {"서울", "경기", "인천"}
    assert {event["source_kind"] for event in payload["events"]} == {"demo"}
    assert {event["trust_status"] for event in payload["events"]} == {"needs_review"}


def test_init_db_command_creates_database(tmp_path):
    """Catches setup reporting success without creating persistent storage."""
    exit_code = main(["init-db", "--root", str(tmp_path)])
    assert exit_code == 0
    assert (tmp_path / "work/capital-events.db").exists()
