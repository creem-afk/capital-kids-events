# Capital Area Family Events Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a mobile-first shared website that gathers, validates, and displays Seoul, Gyeonggi, and Incheon events suitable for elementary-school children.

**Architecture:** A Python pipeline collects public APIs and permitted official pages into SQLite, validates and merges records, and exports a static JSON feed. A React/TypeScript Vite application consumes that feed and is published as a static site; GitHub Actions runs collection, tests, build, and deployment each morning.

**Tech Stack:** Python 3.11, Pydantic 2, HTTPX, Beautiful Soup 4, pytest, React 19, TypeScript 5, Vite 7, Vitest, Testing Library, Playwright, SQLite, GitHub Actions, GitHub Pages

## Global Constraints

- Collect only Seoul, Gyeonggi, and Incheon events suitable for elementary-school children or families including elementary-school children.
- Include free and paid public and private events, but never bypass login, access controls, robots rules, or site terms.
- Never perform automatic booking, payment, or seat reservation.
- Run the collector daily at 05:30 Asia/Seoul.
- Show only `official` and `booking_verified` events; hide `needs_review` events.
- Preserve stale data for transient failures, but hide a source after three consecutive failures.
- Abort publication when visible event count drops by 50% or more from the previous successful export.
- Remove ended events from the public feed after seven days while preserving history in SQLite.
- Collect no user personal data; favorites stay in browser local storage.
- The site must work at 360 CSS pixels wide and require no login.

---

## Planned File Structure

```text
pyproject.toml                         Python package and test dependencies
.env.example                          Public API key names and schedule settings
src/capital_events/models.py          Canonical event and source-run models
src/capital_events/normalize.py       Title, grade, price, region normalization
src/capital_events/dedupe.py          Duplicate keys and trusted-field merging
src/capital_events/repository.py      SQLite persistence and source health
src/capital_events/export.py          Public JSON export and safety guard
src/capital_events/sources/base.py    Source adapter protocol and HTTP policy
src/capital_events/sources/culture.py Culture Portal API adapter
src/capital_events/sources/seoul.py   Seoul reservation/culture API adapters
src/capital_events/sources/configured_html.py Permitted official HTML adapter
src/capital_events/source_catalog.yaml Initial institution source catalog
src/capital_events/pipeline.py        Failure-isolated collection orchestration
src/capital_events/cli.py             init-db, collect, export, run commands
tests/fixtures/                        Fixed API/HTML responses
tests/                                Pipeline unit and integration tests
web/package.json                      Web dependencies and commands
web/src/types.ts                      JSON feed types
web/src/data.ts                       Feed loading and derived booking status
web/src/filters.ts                    Pure filtering and sorting functions
web/src/components/                   Dashboard, calendar, filters, event cards
web/src/favorites.ts                  Local-storage favorite IDs
web/src/App.tsx                       Main mobile-first application
web/src/styles.css                    Responsive visual system
web/public/data/events.json           Generated or fixture public feed
web/tests/                             Vitest component tests
web/e2e/                              Playwright mobile flow tests
.github/workflows/verify.yml          Python and web checks
.github/workflows/daily-publish.yml   05:30 KST collection and Pages deploy
README.md                              Setup, keys, collection, source addition, deploy
```

### Task 1: Canonical Event Model and Python Package

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `src/capital_events/__init__.py`
- Create: `src/capital_events/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces: `Event`, `EventSession`, `TrustStatus`, `BookingStatus`, `PriceType`, `SourceRun` Pydantic models.
- Produces: `Event.public_dict() -> dict[str, object]` for export tasks.

- [ ] **Step 1: Write model validation tests**

```python
from datetime import datetime
import pytest
from pydantic import ValidationError
from capital_events.models import Event, TrustStatus

def test_event_rejects_booking_after_event():
    with pytest.raises(ValidationError):
        Event(
            id="source:1", title="과학 체험", category="science",
            region="서울", district="용산구", venue="박물관",
            event_start=datetime.fromisoformat("2026-09-01T10:00:00+09:00"),
            event_end=datetime.fromisoformat("2026-09-01T12:00:00+09:00"),
            booking_open=datetime.fromisoformat("2026-09-02T09:00:00+09:00"),
            source_name="기관", source_url="https://example.org/event/1",
            trust_status=TrustStatus.OFFICIAL,
        )

def test_public_dict_omits_internal_fields(valid_event):
    result = valid_event.public_dict()
    assert "source_payload" not in result
    assert result["trust_status"] == "official"
```

- [ ] **Step 2: Run the tests and confirm the missing-package failure**

Run: `python -m pytest tests/test_models.py -v`

Expected: FAIL because `capital_events.models` does not exist.

- [ ] **Step 3: Add package configuration and minimal models**

Create `pyproject.toml` with Python `>=3.11`, runtime dependencies `pydantic>=2.9,<3`, `httpx>=0.27,<1`, `beautifulsoup4>=4.12,<5`, `PyYAML>=6,<7`, `python-dotenv>=1,<2`, and development dependencies `pytest>=8,<9`, `pytest-asyncio>=0.24,<1`, `respx>=0.21,<1`, `ruff>=0.8,<1`.

Implement enums with exact values:

```python
class TrustStatus(StrEnum):
    OFFICIAL = "official"
    BOOKING_VERIFIED = "booking_verified"
    NEEDS_REVIEW = "needs_review"

class BookingStatus(StrEnum):
    UPCOMING = "upcoming"
    OPEN = "open"
    CLOSING_SOON = "closing_soon"
    CLOSED = "closed"
    CANCELLED = "cancelled"
```

Implement `Event` with the fields in the design document, timezone-aware datetime validation, allowed regions `{서울, 경기, 인천}`, HTTP(S) URL validation, and `public_dict()` that excludes raw source payloads and internal failure counters.

- [ ] **Step 4: Run model tests**

Run: `python -m pytest tests/test_models.py -v`

Expected: PASS.

- [ ] **Step 5: Commit the model boundary**

Run: `git add pyproject.toml .env.example src/capital_events tests/test_models.py`

Run: `git commit -m "feat: define canonical event model"`

### Task 2: Normalization, Grade Classification, and Deduplication

**Files:**
- Create: `src/capital_events/normalize.py`
- Create: `src/capital_events/dedupe.py`
- Test: `tests/test_normalize.py`
- Test: `tests/test_dedupe.py`

**Interfaces:**
- Consumes: `Event` and `TrustStatus` from Task 1.
- Produces: `normalize_title(text: str) -> str`, `classify_grade_tags(text: str) -> set[str]`, `normalize_region(address: str) -> tuple[str, str]`, `dedupe_key(event: Event) -> str`, `merge_events(events: list[Event]) -> Event`.

- [ ] **Step 1: Write normalization tests**

```python
from capital_events.normalize import classify_grade_tags, normalize_title

def test_classifies_elementary_grade_ranges():
    assert classify_grade_tags("초등 1~3학년") == {"lower_elementary"}
    assert classify_grade_tags("초등학생 가족") == {"all_elementary", "family"}

def test_normalizes_title_for_duplicate_matching():
    assert normalize_title("[무료] 2026 과학 체험!") == "과학 체험"
```

- [ ] **Step 2: Write merge-priority tests**

```python
from capital_events.dedupe import merge_events

def test_official_source_wins_conflicting_summary(official_event, booking_event):
    merged = merge_events([booking_event, official_event])
    assert merged.summary == official_event.summary
    assert merged.booking_url == booking_event.booking_url
```

- [ ] **Step 3: Run both tests and confirm failure**

Run: `python -m pytest tests/test_normalize.py tests/test_dedupe.py -v`

Expected: FAIL because normalization and deduplication functions are missing.

- [ ] **Step 4: Implement deterministic normalization and merging**

Strip bracketed sales labels, year prefixes, punctuation, and repeated whitespace from titles. Parse Korean expressions for grades 1–6, `저학년`, `고학년`, `초등학생`, and `가족`. Build the duplicate key from normalized title, normalized venue, local event date, and organizer. Merge fields in trust order `official > booking_verified > needs_review`, while allowing a verified booking source to supply `booking_url`, price, capacity, and booking status.

- [ ] **Step 5: Run normalization and deduplication tests**

Run: `python -m pytest tests/test_normalize.py tests/test_dedupe.py -v`

Expected: PASS.

- [ ] **Step 6: Commit normalization and merging**

Run: `git add src/capital_events/normalize.py src/capital_events/dedupe.py tests/test_normalize.py tests/test_dedupe.py`

Run: `git commit -m "feat: normalize and merge event records"`

### Task 3: SQLite Repository, Source Health, and Safe Export

**Files:**
- Create: `src/capital_events/repository.py`
- Create: `src/capital_events/export.py`
- Test: `tests/test_repository.py`
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: `Event`, `SourceRun`, and `merge_events()`.
- Produces: `EventRepository(db_path: Path)`, `upsert_events(events: Iterable[Event])`, `record_source_run(run: SourceRun)`, `record_export(count: int, generated_at: datetime)`, `visible_events(now: datetime) -> list[Event]`, `export_public_feed(repository, output_path, now) -> ExportResult`.

- [ ] **Step 1: Write repository health tests**

```python
def test_three_failures_hide_source(repository, official_event):
    repository.upsert_events([official_event])
    for _ in range(3):
        repository.record_source_failure("museum")
    assert repository.visible_events(official_event.last_checked_at) == []
```

- [ ] **Step 2: Write export safety tests**

```python
import pytest
from datetime import timedelta
from capital_events.export import UnsafeExportDrop

def test_export_rejects_fifty_percent_drop(repository_with_nine_events, tmp_path, now):
    repository_with_nine_events.record_export(count=20, generated_at=now - timedelta(days=1))
    with pytest.raises(UnsafeExportDrop):
        export_public_feed(repository_with_nine_events, tmp_path / "events.json", now)
```

- [ ] **Step 3: Run tests and confirm failure**

Run: `python -m pytest tests/test_repository.py tests/test_export.py -v`

Expected: FAIL because repository and export modules are missing.

- [ ] **Step 4: Implement schema and transactional upserts**

Use built-in `sqlite3` with tables `events`, `event_sources`, `source_runs`, and `exports`. Use JSON columns for sessions and grade tags. Store datetimes as ISO 8601 strings with offsets. `visible_events()` must exclude `needs_review`, cancelled events, events ended more than seven days ago, and records belonging only to a source with three consecutive failures.

- [ ] **Step 5: Implement atomic feed export**

Write JSON to `events.json.tmp`, validate schema and count, then replace `events.json` atomically. Reject publication when `new_count <= previous_count * 0.5` and `previous_count >= 10`. Include top-level `generated_at`, `event_count`, `source_health`, and `events`.

- [ ] **Step 6: Run persistence and export tests**

Run: `python -m pytest tests/test_repository.py tests/test_export.py -v`

Expected: PASS.

- [ ] **Step 7: Commit repository and export guard**

Run: `git add src/capital_events/repository.py src/capital_events/export.py tests/test_repository.py tests/test_export.py`

Run: `git commit -m "feat: persist and safely export events"`

### Task 4: Source Adapter Framework and Initial Real Sources

**Files:**
- Create: `src/capital_events/sources/__init__.py`
- Create: `src/capital_events/sources/base.py`
- Create: `src/capital_events/sources/culture.py`
- Create: `src/capital_events/sources/seoul.py`
- Create: `src/capital_events/sources/configured_html.py`
- Create: `src/capital_events/source_catalog.yaml`
- Create: `tests/fixtures/culture_period.xml`
- Create: `tests/fixtures/seoul_reservations.json`
- Create: `tests/fixtures/official_event_list.html`
- Test: `tests/sources/test_culture.py`
- Test: `tests/sources/test_seoul.py`
- Test: `tests/sources/test_configured_html.py`

**Interfaces:**
- Produces: `SourceAdapter` protocol with `name: str` and `async collect(now: datetime) -> list[Event]`.
- Produces: `HttpPolicy.get(url, *, params) -> httpx.Response` enforcing HTTPS where supported, 15-second timeout, two retries, descriptive user agent, and per-host request spacing.
- Consumes: `Event`, normalization helpers, API keys from environment.

- [ ] **Step 1: Write fixture-based Culture Portal adapter test**

```python
@pytest.mark.asyncio
async def test_culture_adapter_maps_elementary_event(culture_adapter, respx_mock):
    respx_mock.get(culture_adapter.endpoint).mock(
        return_value=httpx.Response(200, content=fixture_bytes("culture_period.xml"))
    )
    events = await culture_adapter.collect(NOW)
    assert events[0].region == "서울"
    assert "all_elementary" in events[0].grade_tags
    assert events[0].trust_status.value == "official"
```

- [ ] **Step 2: Write Seoul reservation mapping test**

```python
@pytest.mark.asyncio
async def test_seoul_adapter_uses_reception_dates(seoul_adapter, respx_mock):
    respx_mock.get(seoul_adapter.endpoint).mock(
        return_value=httpx.Response(200, json=fixture_json("seoul_reservations.json"))
    )
    event = (await seoul_adapter.collect(NOW))[0]
    assert event.booking_open.isoformat() == "2026-08-17T09:00:00+09:00"
    assert event.booking_url.startswith("https://")
```

- [ ] **Step 3: Write permitted HTML parser test**

```python
def test_configured_html_requires_source_link(html_adapter):
    events = html_adapter.parse(fixture_text("official_event_list.html"), NOW)
    assert events[0].source_url == "https://example.org/events/42"
    assert events[0].trust_status.value == "official"
```

- [ ] **Step 4: Run source tests and confirm failure**

Run: `python -m pytest tests/sources -v`

Expected: FAIL because adapters are missing.

- [ ] **Step 5: Implement API adapters and guarded HTTP policy**

Implement Culture Portal `/period2`, Seoul public reservation, and Seoul cultural events mapping. Missing API keys must skip that adapter with a structured `SourceUnavailable` result rather than fail the entire run. Filter records to the capital area and retain only items whose official target text or title/description indicates elementary children or families.

- [ ] **Step 6: Implement configured official-page adapters**

Define YAML entries with exact fields `name`, `list_url`, `item_selector`, `title_selector`, `link_selector`, `date_selector`, `target_selector`, `region`, and `trust_status`. Seed the catalog with publicly accessible official list pages for the National Museum of Korea, Children's Museum, Gwacheon National Science Museum, Seoul Children's Museum, Seoul Science Center, Gyeonggi Children's Museum, Incheon Children's Science Museum, and Camp Market. If selectors stop matching, return a source failure; never guess event details from an unrelated page.

- [ ] **Step 7: Run source tests**

Run: `python -m pytest tests/sources -v`

Expected: PASS.

- [ ] **Step 8: Commit adapters and source catalog**

Run: `git add src/capital_events/sources src/capital_events/source_catalog.yaml tests/fixtures tests/sources`

Run: `git commit -m "feat: collect initial capital area event sources"`

### Task 5: Failure-Isolated Pipeline and CLI

**Files:**
- Create: `src/capital_events/pipeline.py`
- Create: `src/capital_events/cli.py`
- Test: `tests/test_pipeline.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: source adapters, `EventRepository`, `merge_events()`, `export_public_feed()`.
- Produces: `run_pipeline(settings: Settings, adapters: Sequence[SourceAdapter], now: datetime) -> PipelineReport`.
- Produces CLI commands: `python -m capital_events.cli init-db`, `collect`, `export`, and `run`.

- [ ] **Step 1: Write failure-isolation test**

```python
@pytest.mark.asyncio
async def test_failed_source_does_not_block_successful_source(settings, now):
    report = await run_pipeline(settings, [FailingAdapter(), GoodAdapter()], now)
    assert report.sources_failed == 1
    assert report.sources_succeeded == 1
    assert report.events_written == 1
```

- [ ] **Step 2: Write CLI smoke test**

```python
def test_run_command_exports_feed(tmp_path):
    exit_code = main(["run", "--demo", "--root", str(tmp_path)])
    assert exit_code == 0
    assert (tmp_path / "web/public/data/events.json").exists()
```

- [ ] **Step 3: Run pipeline tests and confirm failure**

Run: `python -m pytest tests/test_pipeline.py tests/test_cli.py -v`

Expected: FAIL because orchestration and CLI are missing.

- [ ] **Step 4: Implement concurrent, bounded collection**

Run at most four adapters concurrently. Catch `SourceUnavailable`, parse errors, HTTP errors, and unexpected exceptions per adapter. Record every run, merge successful events, upsert in one transaction, then export only when repository validation passes. `PipelineReport` must include started/finished timestamps, source success/failure counts, event new/changed/cancelled counts, duplicates merged, and export outcome.

- [ ] **Step 5: Implement CLI and deterministic demo source**

Use `argparse` from the standard library and expose `main(argv: Sequence[str] | None = None) -> int`. `--demo` must collect a fixed set of six realistic capital-area events without network or API keys, allowing the full website to run immediately. The default `run` command loads `.env` with `python-dotenv`, registered API adapters, and the YAML source catalog.

- [ ] **Step 6: Run pipeline and CLI tests**

Run: `python -m pytest tests/test_pipeline.py tests/test_cli.py -v`

Expected: PASS.

- [ ] **Step 7: Generate the first feed**

Run: `python -m capital_events.cli run --demo --root .`

Expected: `web/public/data/events.json` exists with six visible events and a healthy demo source.

- [ ] **Step 8: Commit pipeline and CLI**

Run: `git add src/capital_events/pipeline.py src/capital_events/cli.py tests/test_pipeline.py tests/test_cli.py web/public/data/events.json`

Run: `git commit -m "feat: run failure-isolated event pipeline"`

### Task 6: Mobile Web Shell, Feed Loading, and Filters

**Files:**
- Create: `web/package.json`
- Create: `web/tsconfig.json`
- Create: `web/vite.config.ts`
- Create: `web/index.html`
- Create: `web/src/main.tsx`
- Create: `web/src/types.ts`
- Create: `web/src/data.ts`
- Create: `web/src/filters.ts`
- Create: `web/src/App.tsx`
- Create: `web/src/styles.css`
- Test: `web/tests/filters.test.ts`
- Test: `web/tests/App.test.tsx`

**Interfaces:**
- Consumes: `/data/events.json` with Task 3's public schema.
- Produces: `loadFeed(): Promise<EventFeed>`, `filterEvents(events, filters, now): PublicEvent[]`, and the responsive `App`.

- [ ] **Step 1: Write filter tests**

```typescript
it("filters by region, grade, free price, and open booking", () => {
  const result = filterEvents(events, {
    region: "서울", district: "all", grade: "lower_elementary",
    price: "free", category: "all", booking: "open", query: ""
  }, now);
  expect(result.map(event => event.id)).toEqual(["demo:science"]);
});
```

- [ ] **Step 2: Write feed-state component tests**

```typescript
it("shows generated time and source warning", async () => {
  render(<App initialFeed={feedWithOneFailedSource} />);
  expect(screen.getByText(/마지막 갱신/)).toBeVisible();
  expect(screen.getByText(/일부 출처 확인 지연/)).toBeVisible();
});
```

- [ ] **Step 3: Run web tests and confirm failure**

Run from `web/`: `npm install`

Run from `web/`: `npm test -- --run`

Expected: FAIL because the application files are missing.

- [ ] **Step 4: Implement typed feed loading and pure filters**

Parse ISO timestamps as `Date` only at the display boundary. Derive `upcoming`, `open`, `closing_soon`, and `closed` against Asia/Seoul; `closing_soon` means the booking close time is within seven days. Apply all selected filters with AND semantics and sort by booking-open urgency, then event date.

- [ ] **Step 5: Implement the mobile shell**

Build a 360-pixel-first layout with a compact title, last-updated badge, today-opening strip, this-week-closing strip, month navigation, filter drawer, and result count. Use Korean labels and semantic buttons, visible keyboard focus, a minimum 44-pixel tap target, and no horizontal scroll. Render remote images only when `image_url` is present and approved by the source; otherwise use a local category illustration so uncertain image rights never block a card.

- [ ] **Step 6: Run tests and production build**

Run from `web/`: `npm test -- --run`

Run from `web/`: `npm run build`

Expected: all tests PASS and `web/dist/index.html` exists.

- [ ] **Step 7: Commit the web shell**

Run: `git add web`

Run: `git commit -m "feat: add mobile event dashboard shell"`

### Task 7: Calendar, Event Cards, and Local Favorites

**Files:**
- Create: `web/src/components/UrgentStrip.tsx`
- Create: `web/src/components/MonthCalendar.tsx`
- Create: `web/src/components/FilterPanel.tsx`
- Create: `web/src/components/EventCard.tsx`
- Create: `web/src/components/EventList.tsx`
- Create: `web/src/favorites.ts`
- Modify: `web/src/App.tsx`
- Modify: `web/src/styles.css`
- Test: `web/tests/calendar.test.tsx`
- Test: `web/tests/event-card.test.tsx`
- Test: `web/tests/favorites.test.ts`

**Interfaces:**
- Consumes: `PublicEvent[]` and filter state from Task 6.
- Produces: `loadFavoriteIds(storage: Storage) -> Set<string>`, `toggleFavorite(storage, id) -> Set<string>`, and accessible dashboard components.

- [ ] **Step 1: Write calendar distinction test**

```typescript
it("distinguishes booking-open and event-day markers", () => {
  render(<MonthCalendar month={new Date("2026-08-01")} events={[event]} />);
  expect(screen.getByLabelText("8월 17일 예약 시작 1건")).toBeVisible();
  expect(screen.getByLabelText("8월 23일 행사 1건")).toBeVisible();
});
```

- [ ] **Step 2: Write safe official-link and favorite tests**

```typescript
it("opens only the validated official booking URL", () => {
  render(<EventCard event={event} favorite={false} onFavorite={() => {}} />);
  expect(screen.getByRole("link", {name: "공식 신청"})).toHaveAttribute(
    "href", event.booking_url
  );
});
```

- [ ] **Step 3: Run component tests and confirm failure**

Run from `web/`: `npm test -- --run`

Expected: FAIL because calendar, cards, and favorites are missing.

- [ ] **Step 4: Implement calendar and urgent strips**

Use a seven-column semantic grid. Render blue booking markers and green event markers with text equivalents for assistive technology. Clicking a day filters the list without changing the URL. Urgent strips contain today-opening and seven-day-closing items only.

- [ ] **Step 5: Implement event cards and local favorites**

Cards show title, location, grade, price, booking window, event date, trust badge, last checked time, and an official-link button. Store a JSON array under `capital-events:favorites:v1`; ignore malformed storage content and prune IDs not present in the current feed.

- [ ] **Step 6: Run component tests and build**

Run from `web/`: `npm test -- --run`

Run from `web/`: `npm run build`

Expected: PASS and a successful static build.

- [ ] **Step 7: Commit the complete dashboard**

Run: `git add web/src web/tests`

Run: `git commit -m "feat: add calendar cards and favorites"`

### Task 8: End-to-End Mobile Verification and Accessibility

**Files:**
- Create: `web/playwright.config.ts`
- Create: `web/e2e/mobile-dashboard.spec.ts`
- Modify: `web/package.json`
- Modify: `web/src/styles.css`

**Interfaces:**
- Consumes: the built dashboard and demo feed.
- Produces: a repeatable Chromium mobile acceptance suite.

- [ ] **Step 1: Write the mobile acceptance test**

```typescript
test.use({ viewport: { width: 390, height: 844 } });

test("filters an event and opens its official source", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /수도권 아이행사/ })).toBeVisible();
  await page.getByRole("button", { name: "필터" }).click();
  await page.getByLabel("지역").selectOption("서울");
  await page.getByLabel("가격").selectOption("free");
  await expect(page.getByText("과학 체험 교실")).toBeVisible();
  await expect(page.locator("body")).not.toHaveCSS("overflow-x", "scroll");
});
```

- [ ] **Step 2: Run the test and confirm missing Playwright setup**

Run from `web/`: `npx playwright test`

Expected: FAIL until configuration and browser are installed.

- [ ] **Step 3: Configure Playwright and accessibility-safe styles**

Serve `npm run dev -- --host 127.0.0.1` in Playwright's `webServer`. Add scripts `test:e2e` and `test:e2e:install`. Ensure every interactive element has a visible focus ring, 44-pixel minimum target, text label, sufficient contrast, and content wrapping at 360 pixels.

- [ ] **Step 4: Run full web verification**

Run from `web/`: `npm test -- --run`

Run from `web/`: `npm run build`

Run from `web/`: `npx playwright test`

Expected: unit, component, build, and mobile browser checks PASS.

- [ ] **Step 5: Commit mobile acceptance coverage**

Run: `git add web`

Run: `git commit -m "test: verify mobile event browsing flow"`

### Task 9: Automated Verification, Daily Publication, and Operator Documentation

**Files:**
- Create: `.github/workflows/verify.yml`
- Create: `.github/workflows/daily-publish.yml`
- Create: `README.md`
- Create: `docs/source-maintenance.md`
- Test: `tests/test_source_catalog.py`

**Interfaces:**
- Consumes: Python CLI and Vite build commands.
- Produces: daily static deployment artifact and documented operator workflow.

- [ ] **Step 1: Write source-catalog validation test**

```python
def test_catalog_has_unique_https_sources(source_catalog):
    names = [source.name for source in source_catalog]
    assert len(names) == len(set(names))
    assert len(names) >= 8
    assert all(source.list_url.startswith("https://") for source in source_catalog)
```

- [ ] **Step 2: Run the catalog test**

Run: `python -m pytest tests/test_source_catalog.py -v`

Expected: PASS after Task 4; failure identifies missing or duplicate catalog entries.

- [ ] **Step 3: Add verification workflow**

Configure `verify.yml` for pushes and pull requests: Python 3.11 install, `python -m pytest`, `ruff check`, Node 24 setup, `npm ci`, `npm test -- --run`, `npm run build`, Playwright Chromium install, and `npx playwright test`.

- [ ] **Step 4: Add daily publication workflow**

Use cron `30 20 * * *`, which is 05:30 the next day in Asia/Seoul. Run the Python pipeline, stop on unsafe export, build the web app, upload `web/dist`, and deploy to GitHub Pages. Also allow `workflow_dispatch` and a `demo_mode` input so the site can be tested before API keys are configured. Read API credentials only from repository secrets.

- [ ] **Step 5: Write complete non-technical setup and maintenance docs**

`README.md` must explain local demo startup, public API key names, daily run, web preview, GitHub Pages deployment, and the meaning of trust/source-health badges. `docs/source-maintenance.md` must show one full YAML source entry, permitted-use checks, fixture capture, selector-change test, and removal procedure.

- [ ] **Step 6: Run end-to-end local release check**

Run: `python -m capital_events.cli run --demo --root .`

Run: `python -m pytest -q`

Run from `web/`: `npm test -- --run`

Run from `web/`: `npm run build`

Run from `web/`: `npx playwright test`

Expected: six demo events exported; all Python and web tests PASS; production site builds and passes the 390×844 mobile flow.

- [ ] **Step 7: Commit automation and documentation**

Run: `git add .github README.md docs/source-maintenance.md tests/test_source_catalog.py`

Run: `git commit -m "ci: automate daily event site publication"`

### Task 10: Final Quality Gate

**Files:**
- Modify only files required to fix failures found by this task.

**Interfaces:**
- Consumes: all previous tasks.
- Produces: a release-ready local build and evidence report.

- [ ] **Step 1: Run all Python checks**

Run: `python -m pytest -q`

Run: `python -m ruff check src tests`

Expected: both commands exit 0.

- [ ] **Step 2: Run all web checks**

Run from `web/`: `npm ci`

Run from `web/`: `npm test -- --run`

Run from `web/`: `npm run build`

Run from `web/`: `npx playwright test`

Expected: all commands exit 0.

- [ ] **Step 3: Verify generated data and static artifact**

Run: `python -m capital_events.cli run --demo --root .`

Verify: `web/public/data/events.json` contains six visible events, `generated_at`, and healthy source metadata; `web/dist/index.html` exists after rebuilding.

- [ ] **Step 4: Inspect working tree and release diff**

Run: `git status --short`

Run: `git diff --check`

Expected: no unintended files and no whitespace errors.

- [ ] **Step 5: Commit any final corrections**

Run only if Step 1–4 required corrections to tracked files: `git add -u`

Run: `git commit -m "fix: resolve release verification findings"`
