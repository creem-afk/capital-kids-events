# 수도권 아이행사

서울·경기·인천의 초등학생 가족 대상 행사와 예약 시작일을 휴대폰에서 보는 작은 웹사이트입니다. 무료·유료 행사, 지역, 학년, 예약 상태를 걸러볼 수 있고 관심 행사는 해당 휴대폰에 저장됩니다.

현재 프로그램은 완성된 데모 화면과 공식 API 연결 장치를 포함합니다. `--demo`로 만든 6개 행사는 기능 확인용 샘플이며 실제 행사가 아닙니다. 실데이터 운영에는 아래 공식 API 키가 필요합니다. 기관 웹페이지용 8개 출처는 목록에 등록되어 있지만, 이용 허용과 화면 선택자를 각각 검증하기 전까지 의도적으로 꺼져 있습니다.

## 가장 빠르게 확인하기

Python 3.11과 Node.js 24가 설치된 PC에서 프로젝트 폴더를 엽니다.

```powershell
python -m pip install -e ".[dev]"
python -m capital_events.cli run --demo --root .
cd web
npm install
npm run dev -- --host 0.0.0.0
```

PC에서는 터미널에 표시되는 주소를 엽니다. 같은 와이파이의 휴대폰에서는 PC의 IPv4 주소를 확인한 뒤 `http://PC주소:5173`으로 접속합니다. 외부에서도 보려면 아래 GitHub Pages 게시가 필요합니다.

## 실제 공식 데이터 연결

프로젝트 루트에서 `.env.example`을 `.env`로 복사하고 발급받은 키를 입력합니다.

```dotenv
CULTURE_API_KEY=문화포털_공연전시_API_키
SEOUL_API_KEY=서울열린데이터광장_API_키
```

- `CULTURE_API_KEY`: 문화포털 공연·전시 정보. 전국 데이터에서 수도권 및 초등 가족 대상을 정규화합니다.
- `SEOUL_API_KEY`: 서울시 공공서비스예약 문화행사 정보.

키는 브라우저용 JSON에 포함되지 않습니다. 로컬에서는 `.env`에만 두고, GitHub에서는 저장소의 **Settings → Secrets and variables → Actions**에 같은 이름으로 저장합니다. `.env` 파일은 Git에서 제외됩니다.

실데이터를 한 번 수집하려면 다음을 실행합니다.

```powershell
python -m capital_events.cli run --root .
```

정상 실행 시 `web/public/data/events.json`이 바뀝니다. 수집 결과가 이전 공개 건수의 절반 이하로 급감하면 잘못된 빈 사이트를 게시하지 않도록 작업이 실패합니다.

## 매일 자동 갱신과 휴대폰 공유

`.github/workflows/daily-publish.yml`은 매일 한국시간 오전 5시 30분에 수집·검사·빌드 후 GitHub Pages에 게시하도록 준비되어 있습니다.

1. 이 프로젝트를 GitHub 저장소에 올립니다.
2. 저장소 **Settings → Pages → Source**를 `GitHub Actions`로 설정합니다.
3. 위의 두 API 키를 Actions secrets에 저장합니다.
4. **Actions → daily-publish → Run workflow**에서 먼저 `demo_mode=true`로 실행합니다.
5. 생성된 Pages 주소를 휴대폰에서 열고 공유합니다. 실데이터 준비 후 `demo_mode=false`로 시험 실행합니다.

로그인이 없는 공유 링크이므로 주소를 아는 사람은 누구나 볼 수 있습니다. 소수에게만 링크를 전달할 수는 있지만 접근 제한 기능은 아닙니다. 완전한 비공개 공유가 필요하면 별도의 로그인 기능이 필요합니다.

GitHub 저장소·Pages를 실제로 만드는 단계는 해당 계정 권한이 필요하며 이 코드만으로 자동 생성되지는 않습니다.

## 화면 표시의 뜻

- **공식 정보**: 공식 API 또는 검증된 기관 페이지에서 받은 행사입니다.
- **신청 확인됨**: 공식 신청 주소까지 확인된 행사입니다.
- **재확인 필요**: 데모처럼 실제 신청 전에 원문 확인이 반드시 필요한 정보입니다. 일반 실데이터는 이 상태이면 공개에서 제외됩니다.
- **일부 출처 확인 지연**: 한 출처의 최근 수집이 실패했습니다. 2회까지는 마지막 정상 정보를 유지하며 3회 연속 실패하면 해당 출처 행사를 숨깁니다.
- **마지막 확인**: 그 행사 원문을 마지막으로 확인한 시각입니다. 신청 직전에는 반드시 **공식 신청** 링크의 날짜·대상·잔여석을 다시 확인해야 합니다.

## 검사 명령

```powershell
python -m pytest -q
python -m ruff check src tests
cd web
npm test -- --run
npm run build
npm run test:e2e
```

웹 자동 검사는 390×844 휴대폰 화면에서 필터, 달력 날짜, 관심 행사, HTTPS 공식 링크와 가로 넘침을 확인합니다.

## 폴더 안내

- `src/capital_events`: 수집·정규화·중복 제거·저장·공개 JSON 생성
- `web`: 휴대폰 우선 React 웹사이트
- `tests`, `web/tests`, `web/e2e`: Python·화면·실제 브라우저 검사
- `src/capital_events/source_catalog.yaml`: 공식 기관 페이지 후보 목록
- `docs/source-maintenance.md`: 새 출처 추가와 점검 절차
- `.github/workflows`: 코드 검사와 매일 게시 자동화
