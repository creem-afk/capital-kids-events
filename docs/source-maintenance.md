# 공식 행사 출처 유지보수

기관 웹페이지 출처는 API보다 쉽게 바뀌므로 “공식 사이트”라는 이유만으로 즉시 켜지 않습니다. 이용 허용, 공개 정보 범위, 선택자, 날짜 형식과 원문 링크를 모두 확인한 뒤 한 출처씩 활성화합니다.

## 추가 전 확인

1. 주소가 기관의 공식 `https://` 사이트인지 확인합니다.
2. 이용약관·저작권·robots 정책과 공개 API 존재 여부를 확인합니다. API가 있으면 API를 우선합니다.
3. 로그인, CAPTCHA, 우회 접속이나 과도한 호출이 필요하면 추가하지 않습니다.
4. 행사명·공개 일정·장소·대상·공식 링크만 수집합니다. 신청자 이름, 연락처, 잔여석 조회에 필요한 세션 정보 등 개인정보는 저장하지 않습니다.
5. 기본 HTTP 정책의 재시도·시간 제한을 사용하고 하루 한 번만 수집합니다.

## YAML 항목 예시

`src/capital_events/source_catalog.yaml`의 `sources` 아래에 추가합니다.

```yaml
  - name: 서울시립과학관
    source_key: seoul-science
    list_url: https://science.seoul.go.kr/main
    item_selector: .program-list li
    title_selector: .title
    link_selector: a
    date_selector: .date
    target_selector: .target
    venue_selector: .place
    region: 서울
    district: 노원구
    enabled: false
```

`source_key`는 영문 소문자와 하이픈으로 고유하게 유지합니다. 처음에는 반드시 `enabled: false`입니다. 목록 1개 항목 안에서 제목·링크·행사 기간·대상·장소가 각각 하나씩 선택되어야 합니다. 현재 파서는 행사 기간을 `YYYY-MM-DD ~ YYYY-MM-DD` 형식에서 읽습니다.

## 고정 샘플과 선택자 테스트

1. 브라우저 개발자 도구에서 공개 행사 목록의 최소 HTML 조각 한두 건만 저장합니다.
2. 광고, 추적 스크립트, 사용자 정보와 불필요한 본문은 제거합니다.
3. `tests/fixtures/<source_key>_event_list.html`에 저장합니다.
4. `tests/sources/test_<source_key>.py`에서 `PermittedHtmlAdapter.parse()`를 호출해 제목, 지역, 날짜, 원문 HTTPS 링크를 검사합니다.

예시:

```python
def test_source_fixture_is_still_parseable(config, fixture_html, now):
    events = PermittedHtmlAdapter(config).parse(fixture_html, now)
    assert len(events) >= 1
    assert events[0].source_url.startswith("https://")
    assert events[0].region in {"서울", "경기", "인천"}
```

고정 샘플 테스트가 통과한 뒤 실제 페이지를 한 번만 시험 수집해 결과를 공식 화면과 대조합니다. 행사 대상이 초등 가족 범위로 올바르게 걸러지고 신청 링크가 기관 도메인인지 확인한 후에만 `enabled: true`로 바꿉니다.

## 페이지가 바뀌었을 때

선택자가 하나도 맞지 않거나 필수 필드가 빠지면 수집기는 조용히 빈 목록을 만들지 않고 실패합니다. 다음 순서로 처리합니다.

1. 해당 항목을 즉시 `enabled: false`로 바꿉니다.
2. 공식 페이지에서 새 구조와 이용 정책을 다시 확인합니다.
3. 개인 정보가 없는 새 최소 HTML 샘플로 교체합니다.
4. 선택자 테스트와 전체 테스트를 통과시킵니다.
5. 실제 결과를 원문과 대조한 후 다시 활성화합니다.

## 출처 제거

기관이 수집을 금지했거나 페이지가 폐쇄·로그인화되면 YAML 항목을 삭제하고 관련 고정 샘플·테스트도 함께 제거합니다. 데이터베이스의 과거 행사는 출처가 3회 연속 실패하면 공개에서 자동으로 숨겨집니다. 이미 공개된 JSON은 다음 정상 수집·내보내기에서 갱신되며, 급격한 건수 감소 안전장치가 작동하면 원인을 확인한 뒤 다시 게시합니다.
