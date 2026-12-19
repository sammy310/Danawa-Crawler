# 다나와 크롤러

각종 PC부품들의 가격의 변동을 알아보기 위해서 제작했습니다

크롤링은 GitHub의 Actions를 사용하여 매일 UTP 0시(한국시간으로 9:00 AM)에 실행되도록 설정하였습니다

Actions의 큐 대기시간이 존재해 보통 10시 5~15분에 완료됩니다


## [크롤링 데이터](https://github.com/sammy310/Danawa_Crawler/tree/master/crawl_data)
- [CPU](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=CPU) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/CPU.csv)
- [그래픽카드](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=VGA) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/VGA.csv)

- [마더보드](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=MBoard) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/MBoard.csv)
- [램](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=RAM) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/RAM.csv)

- [SSD](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=SSD) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/SSD.csv)
- [HDD](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=HDD) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/HDD.csv)

- [쿨러](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Cooler) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Cooler.csv)
- [케이스](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Case) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Case.csv)
- [파워](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Power) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Power.csv)

- [모니터](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Monitor) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Monitor.csv)

- [스피커](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Speaker) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Speaker.csv)
- [헤드폰](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Headphone) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Headphone.csv)
- [이어폰](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Earphone) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Earphone.csv)
- [헤드셋](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Headset) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Headset.csv)

- [키보드](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Keyboard) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Keyboard.csv)
- [마우스](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Mouse) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Mouse.csv)

- [노트북](https://sammy310.github.io/dev/csv_viewer/csv_viewer.html?category=Laptop) / [(데이터 파일)](https://github.com/sammy310/Danawa_Crawler/blob/master/crawl_data/Laptop.csv)


---

### 제작에 사용된 것들

- Python : 3.7
- Scrapy : 2.5.1
- selenium : 3.141.0
- PyGithub : 1.51
- pytz : 2020.1
- Chromedriver : 2.40 (linux 64)


## 장애 진단 및 운영

- 정규 실행은 기존대로 UTC 00:00 (KST 09:00) 예약이며, GitHub 큐에 의해 지연될 수 있습니다.
- HTTP 401/403/429 또는 명시적인 서비스 점검 응답을 받으면 추가 재시도 및 이후 카테고리 배치를 중단합니다. 이미 완료된 카테고리만 기존 가격 이력에 반영됩니다.
- 동일한 연속 장애는 관리용 Issue 하나에 최신 결과와 실패 횟수를 갱신합니다. 전체 카테고리가 성공하면 해당 Issue를 닫습니다. 기존 날짜별 Issue는 자동 수정하지 않습니다.
- 읽기 전용 비교 진단: 로컬에서 `python -m pip install -r requirements.txt` 후 `python danawa_crawler.py --probe`를 실행합니다. Actions에서도 수동 실행 시 `probe_only`를 선택할 수 있습니다. 첫 카테고리의 일반 상품 목록 요청을 한 번만 실행하며 CSV, Issue, 커밋을 변경하지 않습니다.
- 403은 접근 거부를 나타내며 차단 정책의 세부 원인을 확정하지 않습니다. 접근 권한 및 서비스의 허용된 데이터 제공 방법을 확인하세요. 우회 요청은 하지 않습니다.
- 오프라인 회귀 테스트: `python -m unittest discover -s tests -v`.
- PR에서는 테스트만 실행하며 실제 수집이나 데이터 Push는 하지 않습니다.


### 오프라인 요청 규격 비교 (2026-12)

사이트가 브라우저에서 표시되는 것만으로 기존 AJAX POST 요청이 정상화되었다고 볼 수 없습니다.
일반 사용자 브라우저에서 정상적으로 조회한 공개 페이지의 HTML 또는 **민감정보 제거(Sanitized)** HAR를 로컬에 저장한 경우 아래 도구로 기존 정적 규격과 비교할 수 있습니다.

    python danawa_audit.py --category CPU --html category.html
    python danawa_audit.py --category CPU --har capture.har

HAR는 개발자 도구 Network에서 평소의 상품 정렬 동작을 관찰하여 내보냅니다. 캡처는 로컬에만 보관하고 GitHub에 올리지 마세요. 도구는 네트워크 요청을 보내거나 캡처된 요청을 재실행하지 않습니다. 쿠키, 인증 헤더, 요청 값 및 URL 쿼리를 출력하지 않습니다.

- `legacy_endpoint_matches`: 기존 엔드포인트와 관찰된 요청 경로가 일치하는지.
- `entry_index`: HAR 내 해당 항목의 0부터 시작하는 인덱스(주소 자체는 로컬 개발자 도구에서 확인).
- `fields`: 알려진 필드의 누락/변경 이름, 추가 필드 수. 값은 출력하지 않으며 화면 설정 차이도 변경으로 나타날 수 있습니다.
- `legacy_parser_product_count`: 저장 HTML에서 기존 파서가 해석한 상품 수. null은 파싱 실패이며 원인 확정을 의미하지 않습니다.
- 결과가 비어 있거나 비교 불가이면 증거 부족입니다. 기존 요청 규격을 자동 수정하지 않습니다.

HTTP 403은 여전히 접근 거부입니다. 오프라인에서 규격 차이를 확인하더라도 서버가 허용하는 수집 방식인지 별도로 확인해야 합니다. 정상 수집 검증 전에는 운영 수집 경로를 교체하지 않습니다.


### 신규 RSC 오프라인 파서 및 CSV 미리보기 (DC-12A/B, DC-13A)

브라우저 관찰 결과 기존 PHP AJAX 대신 Next.js Server Action 형식의 상품 목록 응답이 확인되었습니다. 신규 모듈은 **저장된 응답만** 해석하며 운영 수집 경로를 교체하지 않습니다.

    python danawa_rsc_preview.py CPU_LISTCOUNT.har --repair-mojibake --expected-page 2 --expected-size 90
    python danawa_rsc_preview.py RAM_PAGE2.har --repair-mojibake --expected-page 2 --expected-size 30 --csv-preview RAM_preview.csv
    python -m unittest discover -s tests -v

- 관찰된 Flight root action 참조 및 inline JSON 구조만 지원합니다. 일반 Flight 디코더가 아닙니다.
- 페이지 수/상품 수/대표 ID/구성 ID를 검증하며, 모르는 구조와 가격 상태는 실패 처리합니다.
- 대표 상품 1행에 표시되는 구성별 가격을 저장하는 기존 CSV 형식을 미리보기로 변환합니다. 숨겨진 구성의 가격은 출력하지 않되 기존 포매터와 동일하게 중간/끝의 빈 구간을 보존합니다.
- 기존 최저가(배송비 미포함)와 용량당 가격 및 순위 제거 후 구분자 형태를 유지하도록 설계했습니다. 실제 전체 이력과의 동등성, 순위와 숨김 표시 및 쇼핑몰별 가격 등은 추가 검증 대상입니다.
- 미리보기는 새 파일에만 쓰고 crawl_data 내부 경로는 거부합니다. 기존 데이터나 Issue는 수정하지 않습니다.
- HAR 파일 원본, 세션 정보, 요청 식별자는 저장소에 포함하지 않습니다. 테스트는 합성 데이터로 실행합니다.
- 자동화 접근 허용 여부를 확인하기 전에는 신규 네트워크 수집 코드를 추가하지 않으며 403을 우회하거나 캡처한 요청을 재생하지 않습니다.


### 가격 이력 호환성 감사 (DC-13B/C/D)

    python danawa_history_audit.py CPU_PAGE2-1.har crawl_data/CPU.csv --repair-mojibake

기존 CSV를 읽기만 하며 실제 가격 변동을 무시한 구조 비교(구성명, 순서, 순위 구분자, 단위, 상태 및 빈 구간)를 수행합니다. 동일 ID가 없는 경우 과거 CSV에 있는 구성 상품 ID를 후보로 보고하되, 가격 이력을 자동 병합하지 않습니다. 최신 기록 0과 ID 부재를 구분하고, 상품명 변경 및 페이지 내 구성 ID 충돌을 별도 보고합니다. 서로 다른 시점의 자료이므로 구조 차이는 곧바로 파서 오류를 뜻하지 않습니다. 원본 응답과 실제 가격 데이터는 커밋하지 않습니다.

2026-11-23의 CSV와 12월 브라우저 BEST 캡처를 대조했을 때 CPU 120/120, RAM 30/30, SSD 27/30의 대표 ID가 과거 CSV에 존재했습니다. 최신 관측이 있는 ID는 각각 120, 26, 24개였습니다. 숨겨진 CPU 구성 3개가 포함된 두 상품의 과거 가격 셀에서 중간/끝 빈 구간이 실제로 확인되어 기존 포매터의 구분자 규칙을 복원했습니다. 다른 카테고리, 쇼핑몰별 가격, 실제 화면 표시 순서, 자동화 접근 허용 여부 및 전체 운영 전환은 별도 검증 대상입니다.


### DC-14: 수집 계획 및 접근 경로 분리

현재 브라우저에서 확인된 Next.js Server Action은 공개 API 계약으로 검증되지 않았습니다. 다나와의 판매점 약관 개정 안내(https://help.danawa.com/noticeDetail.php?listSeq=6017039&page=1)는 서비스 운영/제휴의 API·MCP 활용을 설명하지만 일반 개발자에게 제공되는 가격 조회 API 문서는 아닙니다. 콘텐츠 이용/제휴 문의는 https://help.danawa.com/serviceHelpList.php?cate1=53 에서 확인할 수 있습니다. 실제 자동 수집 및 가격 이력 재배포 조건은 별도로 확인해야 합니다.

`danawa_catalog_collection.py`는 요청/응답을 연결한 오프라인 관측값 공급자와 독립적인 수집 계획을 제공합니다. 기존 카테고리 설정 17개 및 NEW 1페이지 → BEST 상한까지의 90개 단위 수집 순서를 유지합니다. CPU/RAM/SSD만 관측된 카테고리 매핑을 사용하며 나머지 매핑은 추정하지 않습니다.

    python danawa_collection_preview.py CPU_LISTCOUNT.har CPU_PAGE2-1.har --category CPU --repair-mojibake
    python danawa_collection_preview.py CPU_LISTCOUNT.har --category CPU --repair-mojibake --validate-complete

첫 명령은 확보된 페이지 및 누락된 필수 페이지를 보고합니다. 두 번째 명령은 현재 제공된 일부 캡처만으로는 실패하는 것이 정상입니다. BEST 첫 페이지가 없으면 전체 필요 페이지를 확정하지 않으며, 30개 캡처를 90개 캡처로 대체하지 않습니다. 같은 키의 상충된 캡처, 필터 변경, 요청/응답 페이지 불일치, BEST 페이지 간 대표 ID 중복 및 전체 수 변동, 지원되지 않은 구조를 실패로 처리합니다. 완결된 자료만 NEW 우선 중복 제거를 거친 메모리 미리보기를 생성합니다. 생산 CSV, 네트워크 및 운영 워크플로를 건드리지 않습니다.

향후 승인된 데이터 공급 경로는 PageProvider 인터페이스에 연결하고 별도 통합 검증을 거칩니다. 현재 모듈은 승인된 온라인 공급자가 구현되어 있다는 뜻이 아니며, 배포별 내부 action 식별자 탐색·재생 또는 접근 제한 우회 기능은 없습니다.


### DC-14B-3A: 최초 문서 분석

    python danawa_document_audit.py CPU_INITIAL.har --url "https://prod.danawa.com/list/?cate=112747"
    python danawa_document_audit.py CPU_INITIAL.html --html --url "https://prod.danawa.com/list/?cate=112747"

브라우저에서 정상적인 페이지 진입을 한 번 기록한 sanitized HAR의 GET 200 HTML 문서를 검사합니다. 또는 페이지 소스 보기에서 저장한 원본 HTML을 사용합니다. 프레임워크 표시, 공개 HTML의 상품 링크, 표준 JSON-LD Product/Offer 및 가격처럼 보이는 텍스트의 개수를 보고합니다. 이는 실제 상품별 가격 계약을 확정하는 파서가 아니며 HTML 링크가 화면에서 보이는지까지 보장하지 않습니다. 스크립트 실행, 내부 Server Action 식별자 탐색/호출, 네트워크 요청 및 가격 이력 변경은 수행하지 않습니다.

2026-12-16 조사: 제공된 HAR 6개에는 초기 상품 목록 GET 문서가 없습니다. 다나와 MCP 문서(https://mcp.ai.cowave.kr/docs) 검색 결과에 대량·반복 자동화 호출 미지원이 명시되어 있으므로 일괄 가격 수집 경로로 채택하지 않습니다. 공식 콘텐츠 이용안내(https://help.danawa.com/bizCenter/index.php?depth1=11) 및 일반회원 약관(https://www.danawa.com/info/provision.html)을 별도로 검토해야 합니다. 공개 페이지의 기술적 접근 가능성과 자동 수집·재배포 허용 여부는 별개의 판단입니다. 기존 403을 우회하는 대체 요청이나 자동화 탐지 회피는 구현하지 않습니다.


### DC-14B-3A: 실제 최초 HTML 관측 결과 (2026-12-16)

소유자가 제공한 CPU_INITIAL.har의 201개 요청 중 첫 번째 GET 문서는 HTTP 200, text/html, UTF-8 기준 2,016,758바이트였습니다. 상품 목록에는 일반 상품 30개(대표 ID 30개), 광고 5개 및 구성별 가격 링크 96개가 있었습니다. 일반 상품은 모두 서버 스트리밍용 hidden S:2 컨테이너에 존재하므로 기존의 일반 가시 링크 검사만으로는 상품이 없다고 오판할 수 있습니다. 공개 문서의 DOM 후보를 구분하는 진단 항목을 추가했습니다. JSON-LD는 BreadcrumbList(2개 항목) 및 ItemList(6개 항목)이며 완전한 가격 데이터가 아닙니다. 기본 정렬 BEST, 표시 개수 30/60/90을 확인했습니다. 기존 li[id^="productItem"] 요소는 없었습니다.

최초 GET으로 기본 첫 페이지의 상품 정보가 전달되는 것은 확인했으나, NEW/다음 페이지/표시 개수 변경은 기존 브라우저 캡처에서 Server Action POST로 관측되었습니다. 모든 페이지를 지원하는 공개 GET 계약은 확인되지 않았습니다. 따라서 단일 초기 문서 파싱만으로 전체 기존 수집 기능이 복원되지는 않습니다. 실제 온라인 접근 및 재배포 조건은 여전히 별도 확인이 필요합니다. 이 변경은 오프라인 진단만 확장하며 운영 코드와 가격 이력은 변경하지 않습니다.


### DC-14B-3B-1: 제한된 브라우저 진단

이전 문서 감사 모듈의 잘린 정규식과 중복 함수 본문을 복원했습니다. 새 모듈은 **자동화 접근이 허용됨을 확인한 경우에만** 선택적으로 실행합니다. 일반 브라우저를 열고 CPU 기본 페이지에서 NEW 전환 또는 90개 표시 변경 중 한 가지 조작을 수행합니다. 브라우저가 자연스럽게 생성한 응답을 관찰하며 내부 action 식별자나 인증정보를 추출·재생하지 않습니다.

    python -m pip install -r requirements.txt -r requirements-browser.txt
    python -m playwright install chromium
    python danawa_browser_probe.py --action new --confirm-permitted

별도 실행에서 `--action size90`을 선택할 수 있습니다. 기본은 화면이 표시되는 Chromium이며, 허용된 환경의 검증에 한해 `--headless` 옵션이 있습니다. 401/403/429/503, 초기 화면 불일치, 타임아웃, 요청/응답 규격 불일치에서 실패하며 자동 재시도·대체 접속은 없습니다. 성공하더라도 상품/페이지 개수만 출력하며 가격 이력에 쓰지 않습니다. PR 테스트는 합성 응답만 사용하고 Playwright 설치 및 실제 웹 접근을 요구하지 않습니다. 실제 브라우저 실행 검증, 페이지 이동, 전체 카테고리 검증 및 운영 전환은 아직 수행하지 않았습니다.


### DC-14B-3B-2: 페이지 이동 단일 진단 및 화면 일치 확인

허용된 브라우저 자동화 환경에서 기존 new / size90에 더해 --action page2를 선택할 수 있습니다. 각 실행은 독립 세션의 CPU 기본 화면에서 UI 조작 한 번만 수행합니다. 2페이지의 접근성 이름이 정확히 "2"인 일반 버튼 또는 링크가 하나라는 가정은 실제 사이트에서 아직 검증되지 않았습니다. 일치하지 않으면 실패하며 직접 요청이나 대체 접근을 수행하지 않습니다.

응답 검증 후 활성 정렬 탭, 표시 개수 및 화면에 표시된 대표 상품 ID 순서가 응답과 정확히 일치할 때만 성공으로 보고합니다. 현재는 상품 가격 자체의 DOM 동등성을 검증하지 않습니다.

로컬 Chromium을 이용한 오프라인 합성 화면 테스트는 다음과 같이 선택 실행할 수 있습니다(PowerShell). 기본 CI에는 기존 네트워크 없는 단위 테스트가 실행되며 이 브라우저 테스트는 명시적으로 활성화할 때만 실행됩니다.

    $env:DANAWA_TEST_BROWSER = '1'
    python -m unittest discover -s tests -p test_browser_dom.py -v
    Remove-Item Env:DANAWA_TEST_BROWSER

시스템 Chromium 사용 시 DANAWA_TEST_BROWSER_EXECUTABLE에 실행 파일을 지정할 수 있습니다. 실제 다나와 브라우저 접근, 연속 페이지 수집, 데이터 재배포 조건 및 운영 전환은 아직 검증되지 않았습니다.


### DC-14B-3B-4: 브라우저 CI 및 실제 진단 준비

PR에 별도의 Offline Browser Fixture 워크플로를 추가했습니다. Chromium을 설치하고 외부 웹 접근을 차단한 합성 DOM에서 NEW / 90개 / 2페이지 조작 및 순서 불일치 거부를 실제 브라우저로 확인합니다. 기존 Auto Crawler 워크플로와 생산 데이터는 변경하지 않습니다.

CPU_INITIAL.har의 원본 HTML 재검사 결과: 정렬 role=tab 및 aria-selected 상태, 30/60/90 select 옵션, 상품 제목 링크 선택자(30개)는 일치했습니다. 원본 문서에는 접근성 이름이 "2"인 버튼/링크가 존재하지 않았습니다. JavaScript 렌더링 이후의 페이지 이동 UI는 실제 화면에서 확인해야 하며 현재 2페이지 선택자는 검증되지 않았습니다.

실제 온라인 진단에는 허용된 환경에서 독립 실행하는 기존 danawa_browser_probe.py를 사용합니다. 각 단계명과 경과 시간을 stderr로 출력하여 브라우저 시작, 초기 진입, DOM 확인, UI 조작, 응답 해석, 화면 일치 검증, CSV 변환 중 어디에서 실패했는지 확인할 수 있습니다. 결과 JSON은 전체 소요 시간을 추가합니다. 승인되지 않은 자동화는 실행하지 않으며 정상 응답이나 오프라인 CI 성공은 온라인 수집 및 재배포 허용을 의미하지 않습니다. 실제 다나와 대상 자동 수집은 아직 검증하지 않았습니다.


### DC-14B-3B-5: 온라인 NEW 진단 인코딩 오류 대응

사용자의 실제 브라우저 진단은 초기 진입, 초기 DOM 및 NEW 조작까지 통과했고 3.857초의 response_decode 단계에서 Unresolved character encoding으로 중단되었습니다. 해당 로그만으로 정확한 필드나 실제 원문은 확인할 수 없습니다. 이전 오프라인 HAR 파서는 가역적인 한글 깨짐 복원 기능을 선택적으로 지원했으나 브라우저 진단에서는 활성화하지 않았습니다.

브라우저 응답은 UTF-8 strict로 해석하고, JSON 내부 필드에는 기존의 가역적인 한글 복원을 적용합니다. 정상 한글은 유지하며 대체 문자, 남아 있는 C1 문자 및 고립 surrogate는 실패 처리합니다. 오류 시 상품 ID, 필드명 및 제한된 유니코드 코드포인트만 보고합니다(원문, 헤더, 쿠키 미출력). 잘못된 바이트를 무시하거나 대체하지 않습니다. 복구가 불가능하거나 혼합 인코딩인 경우 여전히 실패할 수 있습니다. 회귀 테스트는 합성 응답 기반이며 실제 응답에서 해결되었는지는 동일 진단을 재실행해야 확인할 수 있습니다.

    git pull --ff-only
    python danawa_browser_probe.py --action new --confirm-permitted

운영 수집 및 가격 이력은 수정하지 않습니다.


### DC-14B-3B-5: 온라인 UI 조작 시간 초과 진단

두 번째 사용자 실행은 initial_dom 이후 1.984초에 ui_action에 진입했지만 response_decode 이전 TimeoutError로 중단되었습니다. 이 실행으로 인코딩 수정 성공 여부를 판단할 수 없습니다. 클릭/응답 대기 단계를 ui_click 및 response_wait로 분리하고, 조작 중 CPU 목록 POST의 요청/응답/실패 개수 및 HTTP 상태를 집계합니다. 일치하는 요청, 다른 페이지 키 및 기존 규격으로 해석할 수 없는 요청을 구분합니다. 원문 요청/헤더/쿠키/응답은 출력하지 않습니다. 접근 거부 및 기존 엄격한 요청 검증은 유지하며 시간 초과 후 자동 재시도하지 않습니다.

    git pull --ff-only
    python danawa_browser_probe.py --action new --confirm-permitted

Timeout at ui_click은 UI 조작 자체가 반환되지 않았음을, Timeout at response_wait는 조작이 반환됐지만 일치 응답이 제한 시간 내 확인되지 않았음을 나타냅니다. 이벤트 카운터는 실제 요청 발생 여부와 규격 차이의 진단 근거이며 서버 장애나 hydration 상태를 단정하지 않습니다.


### DC-14B-3B-5: 요청 식별 실패 상세 진단

세 번째 사용자 실행에서는 UI 조작이 반환되었으나 동일 목록 URL로 발생한 POST 3개와 HTTP 200 응답 3개가 모두 unrecognized로 분류되었습니다. 기존 CPU 페이지 이동 HAR에서는 실제 상품 목록 요청 1개, 부가 정보 요청 1개, 배열 인수의 보조 요청 1개를 확인했습니다. 이번 실시간 응답의 역할은 아직 확인되지 않았습니다.

요청 거부 사유와 고정된 검증 필드의 타입/제한된 값, 누락 필드, 활성 필터 이름 및 보조 상품코드 목록 존재 여부를 집계합니다. 최대 8종의 거부 프로필을 표시하며 원문, 임의 문자열, 헤더, 쿠키, 검색어, 상품코드 목록은 출력하지 않습니다. 기존 요청 검증 조건과 접근 거부 처리, 단일 UI 조작 제한 및 시간 초과 후 중단을 유지합니다. 아직 확인하지 못한 요청을 성공으로 처리하지 않습니다.

    git pull --ff-only
    python danawa_browser_probe.py --action new --confirm-permitted

실패 로그의 rejected_request_profiles를 확인하면 페이지 값 타입, 카테고리 매핑, 필터, 옵션, 인수 형태 중 어떤 조건에서 거부되었는지 구분할 수 있습니다. 실제 원인 수정 여부는 후속 관측으로 판단합니다.


### DC-14B-3B-5: 실제 NEW 및 90개 표시 성공, 페이지 이동 진단

사용자 로컬 실행 결과 NEW 첫 페이지 30개(3.250초), BEST 첫 페이지 90개(4.138초)는 요청/응답, 파싱, 화면 대표 ID 순서, CSV 미리보기까지 성공했습니다. BEST 2페이지(30개)는 ui_click에서 시간 초과되었으며 일치하는 상품 조회 요청이 없었습니다. 기존 최초 HTML에도 접근성 이름이 정확히 2인 버튼/링크가 존재하지 않았습니다. 실제 렌더링 이후의 페이지 이동 UI는 아직 확인되지 않았습니다.

    git pull --ff-only
    python danawa_browser_probe.py --action inspect-pagination --confirm-permitted

위 진단은 정상 초기 페이지를 열어 화면에 존재하는 페이지 이동 후보의 제한된 속성을 읽기만 합니다. 버튼 클릭이나 추가 페이지 이동은 하지 않습니다. 기존 page2 진단이 시간 초과하면 동일한 스냅샷을 실패 로그에 추가합니다. 원문 HTML, href, 임의 문자열 및 요청 데이터는 출력하지 않습니다. 선택자를 추정하여 변경하지 않았으며 운영 크롤러 및 가격 이력은 변경하지 않았습니다.


### DC-14B-3B-5: 목록 하단 진단

사용자의 inspect-pagination 결과에 실제 페이지 번호 또는 다음 페이지 컨트롤이 나타나지 않았습니다. 최초 HTML의 ProductListContainer 및 productListArea도 목록 컨트롤을 포함하지 않았습니다. 기존 2페이지 HAR에는 상품 응답이 있었으므로 현재 UI 구조 또는 지연 표시 여부를 확인해야 합니다.

    git pull --ff-only
    python danawa_browser_probe.py --action inspect-bottom --confirm-permitted

초기 스냅샷 후 상품 목록 하단으로 한 번 정상 스크롤하고 최대 2.5초 동안 관측하여 전후 페이지 이동 후보와 목록 위치를 출력합니다. 상품 카드 내부 버튼과 100 초과 단순 숫자 버튼을 후보에서 제외합니다. 버튼 클릭, 추가 페이지 이동, 요청 재생, 가격 이력 저장은 하지 않습니다. 사이트의 스크롤에 따른 자연스러운 요청은 발생할 수 있으며 접근 거부 시 중단합니다. 이 진단에서도 이동 컨트롤이 없으면 사용자가 일반 브라우저에서 실제 이동 UI를 확인해야 합니다. 지연 렌더링 여부는 아직 확정되지 않았습니다.


### DC-14B-3B-5: 실제 페이지 버튼 확인 및 페이지 이동 수정

사용자 inspect-bottom 결과: 스크롤 전에는 페이지 번호가 없었고 스크롤 후 페이지 1~10 버튼이 표시되었습니다. 2페이지의 접근성 이름은 "페이지 2", 현재 페이지 1의 aria-current는 page입니다. 제목 요소는 30개에서 42개로 증가했으며 추가 요소의 성격은 확인되지 않았습니다. CPU_INITIAL.har의 일반 상품 30개는 #productListArea .dnw-product-list 직계 .dnw-catalog-item이고 광고 5개는 별도 하위 컨테이너에 있음을 확인했습니다.

page2 진단은 필요할 경우 목록 하단으로 한 번 스크롤하고 현재 페이지 1 및 활성화된 페이지 2 버튼을 기다린 뒤 정확한 접근성 이름으로 한 번 클릭합니다. 응답 검증 후 현재 페이지 2 표시 및 직계 일반 상품 제목 ID의 정확한 개수/순서를 확인합니다. 추가 제목을 임의로 잘라내거나 응답 ID에 맞춰 필터링하지 않습니다. 오프라인 브라우저 fixture에 스크롤 지연 생성, 중첩 추가 상품 제외, 현재 페이지 불일치 거부를 추가했습니다. 실제 페이지 2 성공 및 추가 12개 요소의 구체적 유형은 아직 검증되지 않았습니다.

    git pull --ff-only
    python danawa_browser_probe.py --action page2 --confirm-permitted

기존 접근 거부 중단, 요청 규격 검증, 단일 클릭, 가격 이력 미기록을 유지합니다.


### DC-14B-3B-3: CPU 제한 연속 수집 미리보기

사용자의 실제 로컬 진단에서 NEW 30개(3.250초), BEST 90개(4.138초), BEST 2페이지 30개(5.297초)가 성공했습니다. page2는 현재 페이지 표시 및 대표 상품 ID 순서까지 검증했습니다. 이 결과는 GitHub Actions의 온라인 접근이나 장시간 수집 허용을 입증하지 않습니다.

새로운 danawa_browser_collection.py는 허용된 환경에서 CPU만 한 브라우저 세션으로 검증합니다. 초기 BEST 30개에서 90개로 변경(준비 관측), NEW 90개, BEST 1페이지 90개, BEST 2페이지 90개 순서입니다. 준비 관측은 결과에 합산하지 않으며 기존 collect_category의 NEW 우선 병합, 페이지 개수, BEST 중복 및 페이지 변동 검사와 연결됩니다. 최대 네 번의 UI 조작, 자동 재시도 없음, 실패한 공급자 재사용 금지, 가격 이력 미기록입니다. 전체 카테고리 및 운영 수집 기능은 추가하지 않았습니다.

    git pull --ff-only
    python danawa_browser_collection.py --confirm-permitted

성공 시 페이지별 결과와 raw_rows, unique_rows, new_best_overlap, elapsed_seconds만 보고합니다. 실제 연속 90개 페이지 조작, NEW에서 BEST 복귀, 운영 환경의 접근 가능 여부는 아직 검증되지 않았습니다.


### DC-14B-3B-3: 중복 상태 방문 제거

실제 연속 진단에서 BEST 90개 및 NEW 90개는 성공했지만 BEST 90개 재방문 시 일치 응답 없이 시간 초과되었습니다. 프런트엔드 캐시 재사용 가능성이 있으나 실제 화면 상태 또는 캐시 사용은 확인되지 않았습니다.

기존 준비 순서(BEST 90 → NEW 90 → BEST 90 → BEST 2)를 NEW 30(준비) → NEW 90 → BEST 90 → BEST 2(90)로 교체합니다. 동일 PageKey를 의도적으로 재방문하지 않으며 이전 관측을 새 응답인 것처럼 사용하지 않습니다. 준비 데이터는 병합에서 제외합니다. 각 조작은 카테고리/정렬/페이지/표시 개수와 응답 및 DOM 일치를 검증하고, 단계 로그에 정렬/페이지/크기를 명시합니다. 결과의 actions에는 included_in_preview 및 누적 elapsed_seconds를 추가합니다.

최대 네 번 조작, CPU만, BEST 두 페이지 제한, 접근 거부 중단, 자동 재시도 및 가격 이력 기록 없음은 유지합니다. NEW 상태의 90개 변경 및 새로운 순서의 BEST 복귀는 실제 환경에서 아직 검증되지 않았습니다. 동일 실행을 허용된 환경에서 재검사해야 합니다.

    git pull --ff-only
    python danawa_browser_collection.py --confirm-permitted


### DC-14B-3B-3: 초기 화면 준비 상태 검증

사용자 실행에서 초기 NEW 30 전환이 간헐적으로 실패했습니다. 상품 목록 요청은 식별되지 않았고 BEST 부가 정보 요청 형태를 포함한 보조 POST 3개만 HTTP 200으로 반환되었습니다. 초기 이벤트 처리 준비 부족은 가설이며 확정 원인이 아닙니다.

연속 미리보기에서 초기 DOM 검증 후 document.readyState=complete, BEST 30개 화면, 일반 제목 30개, 최소 1.5초 안정화 및 목록 POST 종료 후 0.75초 정숙 조건을 모두 만족해야 첫 조작을 시작합니다. 목록 요청 추적은 최초 진입 이전에 등록합니다. 제한 시간 20초를 넘기면 클릭 없이 종료합니다. 이 조건은 hydration의 직접 검증이 아닙니다. 시간 초과 시 선택 정렬, 표시 개수, 일반 제목 수, 문서 상태 및 요청 수만 추가 보고합니다. 재시도, 요청 재생, 접근 거부 완화는 하지 않습니다.

    git pull --ff-only
    python danawa_browser_collection.py --confirm-permitted

CPU 두 BEST 페이지, 최대 네 번 UI 조작, 가격 이력 미기록 정책은 유지합니다. 실제 사이트에서 안정화가 효과적인지는 아직 미검증입니다.


### DC-14B-3B-3: 초기 준비 조건 보정

사용자 실행에서 initial_settle이 20초 제한 내 완료되지 않았으며 첫 클릭은 실행되지 않았습니다. 직전 구현은 전체 document.readyState=complete와 모든 목록 POST 종료를 필수 조건으로 삼았습니다. 어떤 조건에서 실패했는지는 이전 로그에 없어 확정할 수 없습니다.

상품 중심으로 조건을 변경합니다. document.readyState=interactive 또는 complete, BEST 선택, 30개 표시, 일반 제목 정확히 30개, 유일한 표시/활성 NEW 탭을 연속 2초 동안 관측합니다. 목록 POST 정숙 0.75초를 우선하며, UI가 연속 4초 안정적이면 관련 요청 정숙 여부를 진단값으로만 남깁니다. 관련 POST 추적에는 보조 요청도 포함되므로 해당 요청이 계속 진행되어도 화면 준비 자체를 무기한 차단하지 않습니다. 이는 실제 hydration 완료의 증명이 아니고 모든 데이터 요청 검증 및 접근 거부 중단은 그대로 유지합니다. 20초 제한 시 실패한 UI 상태와 네트워크 집계를 출력합니다. 가격 이력 기록, 재시도 또는 요청 재생은 없습니다.

    git pull --ff-only
    python danawa_browser_collection.py --confirm-permitted


### DC-14B-3B-3: 초기 HTML 상품 ID 기반 준비 검증

실제 초기 준비 로그는 문서 complete, 목록 POST 3개 종료, 네트워크 정숙, NEW 탭 활성화, BEST/30 상태였지만 primary_titles=42로 실패했습니다. 최초 CPU_INITIAL.har를 재검사하여 기존 직계 제목 선택자가 30개 고유 ID를 반환함을 확인했습니다. 이후 추가된 12개 요소의 유형은 확인되지 않았습니다.

연속 수집은 같은 실행의 최초 HTTP HTML에서 정확히 30개 고유 대표 ID를 추출합니다. 렌더링 이후에는 최초 ID가 각각 한 번씩 동일한 상대 순서로 남아 있는지를 초기 준비에만 사용합니다. 추가 ID 수를 보고하며 원본 누락, 중복, 순서 변경은 실패합니다. 초기 DOM의 전체 제목 수가 30이어야 한다는 경쟁 조건을 제거합니다. 이 준비 단계는 상품 데이터를 저장하거나 검증된 수집 응답을 대체하지 않습니다. 실제 조작 이후의 기존 엄격한 전체 ID 개수/순서 검증은 유지됩니다. 합성 fixture는 12개 직접 자식이 중간 삽입되는 상황과 원본 ID 중복을 검사합니다.

    git pull --ff-only
    python danawa_browser_collection.py --confirm-permitted

실제 추가 요소의 구조 및 연속 수집 성공은 아직 검증되지 않았습니다.


### DC-14B-3B-4: CPU 기존 수집 범위 검증

사용자의 실제 연속 수집은 14.23초에 완료되었습니다. 초기 HTML 기준 30개 ID가 렌더링된 42개 제목 안에서 중복 없이 같은 상대적 순서로 유지되었고, NEW 30개 준비, NEW 90개, BEST 90개 1·2페이지가 모두 검증되었습니다. 병합 전후 270개, NEW/BEST 대표 ID 중복 0개였습니다. 단일 실행 결과이며 추가 제목 12개의 유형과 GitHub Actions 온라인 접근은 아직 확인되지 않았습니다.

CPU의 기존 CrawlingCategory.csv 설정은 BEST 4페이지입니다. 기본 2페이지 미리보기는 유지하고 명시적 --best-pages 4로만 해당 범위를 검증할 수 있습니다. CPU 외 카테고리, 4페이지 초과 및 건너뛰기 이동은 지원하지 않습니다. 현재 페이지 n 및 다음 페이지 n+1의 접근성 이름/현재 페이지 상태를 확인하고 필요한 경우 목록 하단 스크롤 후 한 번 클릭합니다. 기존 응답 검증, 페이지별 정확한 DOM ID 순서, BEST 페이지 간 중복/총량 변화 검증과 NEW 우선 병합을 유지합니다. 실제 전체 페이지 수가 제한보다 작으면 자연 종료합니다. 최대 6회 UI 조작, 자동 재시도 없음, 가격 이력 미기록입니다.

    git pull --ff-only
    python danawa_browser_collection.py --best-pages 4 --confirm-permitted

모든 페이지가 90개이면 준비 관측 제외 450개 행을 병합합니다. 회귀 테스트로 4페이지 계획, 마지막 페이지 자연 종료, 건너뛰기/범위 거부, 3·4페이지 현재 표시를 검사합니다. Offline Browser Fixture는 readiness 모듈의 BeautifulSoup 의존성을 위해 기본 requirements.txt도 설치합니다. 신규 전체 범위의 온라인 성공은 미확인입니다.


### DC-14B-3B-4: 응답 기준 DOM 검증 및 추가 제목 진단

실제 CPU 4페이지 미리보기에서 NEW 30/90 및 BEST 90 응답 파싱까지 성공했지만 BEST DOM 검증에서 실패했습니다. 최종 상태는 BEST/90, primary_titles=105, 목록 POST 대기 0개였습니다. 응답 90개가 실제 화면에 전부 존재했는지, 추가 15개가 어떤 유형인지는 기존 로그에서 확인할 수 없습니다.

단일 동작 probe의 엄격한 전체 일치는 기본값으로 유지합니다. 제한된 연속 미리보기에서만 명시적으로 추가 제목 허용 검증을 사용합니다. 모든 응답 ID가 정확히 한 번씩 동일 상대 순서로 렌더링되어야 하며, 정렬/크기/페이지 조건과 모든 선택된 링크의 유효성을 확인합니다. 응답과 일치하지 않는 유효 상품 링크는 개수만 기록하며 데이터로 수집하지 않습니다. 성공 시 actions[].dom_verification에 exact 또는 ordered_response_with_extra_titles와 예상/실제/일치/누락/중복/추가 제목 수를 기록합니다. 실패 시 동일 비교의 진단값을 ui_state.dom_comparison에 기록합니다. 이는 추가 요소의 상품 유형이나 전체 DOM의 정확 일치를 입증하지 않습니다. 데이터 원천은 이전과 동일한 검증된 RSC 응답뿐입니다. 기존 접근 거부 중단, 제한된 CPU 범위, 재시도 없음 및 가격 이력 미기록을 유지합니다.

오프라인 fixture에 90개 응답과 15개 추가 제목, 누락, 중복, 순서 변경, 잘못된 페이지 표시/링크 거부 및 exact 일치를 추가했습니다.

    git pull --ff-only
    python danawa_browser_collection.py --best-pages 4 --confirm-permitted

실제 105개 화면에서 새 검증이 성공하는지는 아직 확인되지 않았습니다.


### DC-14B-3B-4: 비정규 추가 제목 링크 분리

사용자 실행에서 BEST 90개 응답과 화면의 상대 순서가 완전히 일치했습니다(90/90, 누락 0, 중복 0, 정렬/크기 일치). 화면 제목 105개 중 나머지 15개 모두 정규 상품 URL 형식이 아니어서 기존 검증이 실패했습니다. 링크의 실제 유형은 아직 확인되지 않았습니다.

제한된 연속 미리보기의 allow_extra_titles 모드에서는 응답에 속하지 않는 비정규 링크를 검증 데이터에서 분리하고 유형별 개수만 보고합니다. 링크를 방문하거나 재해석하지 않으며, 원문 URL과 상품 코드도 출력하지 않습니다. 정규 응답 ID의 누락, 중복, 순서 불일치, 정렬/크기/페이지 불일치는 계속 실패합니다. 비정규 링크가 응답 ID를 pcode로 명시하면 모호한 링크로 분류하여 실패합니다. 단일 probe의 전체 일치 및 URL 규격 검증은 유지합니다. 새 진단 항목 invalid_link_reasons, ambiguous_expected_links를 추가합니다. 오프라인 fixture에 정규 90개와 비정규 추가 15개, 모호한 응답 ID, 엄격 모드 거부를 추가했습니다. 운영 크롤러 및 가격 이력은 변경하지 않았으며 실제 온라인 성공은 아직 미검증입니다.

    git pull --ff-only
    python danawa_browser_collection.py --best-pages 4 --confirm-permitted


### DC-14B-3C: 기존 CPU 이력 읽기 전용 감사

사용자의 실제 CPU 기존 설정 전체 실행(커밋 e4d8587)은 29.079초, NEW 90개 및 BEST 1~4페이지 360개, 병합 전 450개, 고유 440개, NEW/BEST 중복 10개로 성공했습니다. 준비 NEW 30개 제외, 전체 638개, BEST 8페이지, 6회 조작 모두 exact DOM 검증, 2~4페이지 현재 표시 확인. 가격 이력 미기록. 이번 실행에서는 조작 이후 비정규 추가 링크가 관측되지 않았으므로 새 링크 처리의 실제 적용 성공까지 입증된 것은 아닙니다.

명시적 --audit-history 옵션으로 동일한 검증된 수집 결과를 로컬 crawl_data/CPU.csv와 비교합니다. 실행 전 이력을 읽고 성공적인 수집/병합 이후에만 감사합니다. 준비 관측 제외, NEW 우선 병합 결과와 정확히 같은 행/ID인지 검증합니다. 기존 대표 ID 매칭, 미등록 ID, 상품명 변화, 최신 관측 유무, 가격 문자열의 라벨/단위/순위 표식/빈 슬롯/상태 구조, 다른 대표 그룹의 variant 충돌 및 과거 ID 후보를 보고합니다. 상세 항목은 25개로 제한하고 총량은 별도로 보고합니다. 미수집 과거 ID는 제한된 페이지 범위 외의 상품일 수 있으며 단종 판정하지 않습니다. 수치 가격 차이 자체는 구조 비교에서 제외합니다. 기존 이력 수정, 자동 ID 병합, 누락 가격 보간, 추가 온라인 요청 없음. 운영 전환과 GitHub Actions 온라인 접근은 미검증입니다.

    git pull --ff-only
    python danawa_browser_collection.py --best-pages 4 --audit-history --confirm-permitted

기존 로컬 CPU.csv가 없거나 형식이 잘못되면 브라우저 시작 전에 중단합니다. 실제 이력 비교 결과는 아직 확인되지 않았습니다.


### DC-14B-3C-2: 가격 구조 차이 분류

사용자의 CPU 수집 및 이력 감사 실행(26.573초)은 440개 고유 상품, 기존 ID 421개, 최신 관측 비교 가능 413개, 구조 일치 311개, 불일치 102개, 미등록 19개, 최신 관측 없음 8개, variant 후보 1개, 그룹 충돌 0개로 완료되었습니다. BEST 2페이지의 비정규 외부 도메인 링크 1개를 분리하고 응답 90개 전체 순서 검증도 통과했습니다. 기존 이력은 변경하지 않았습니다.

기존 CPU.csv에서 사용자 로그의 불일치 ID 12개를 확인한 결과 이전 값은 모두 가격비교예정이었습니다. 그러나 새로운 값의 구조가 이전 보고에 없어 판매 상태 전환인지 변환 규칙 차이인지는 확정할 수 없습니다.

이력 감사에 shape_change_counts(슬롯 수, 보이는 옵션 수, 숨김 슬롯, 옵션명, 순서, 순위 표식, 단위, 옵션 상태, 미분류), shape_availability_transitions(가격 있음/예정/혼합/표시 없음), shape_differences_by_source(NEW 우선 귀속), shape_examples(각 분류 최대 3개 가격 숫자 제외 구조 예시)를 추가했습니다. 변화 항목은 중복 집계될 수 있으며 원인 판정이나 자동 수정은 아닙니다. 상태 전환 집계는 불일치 상품마다 한 번만 집계합니다. 기존 비교 기준, 데이터 변환 및 수집 범위는 변경하지 않았습니다. 회귀 테스트 4개 추가. 실제 분류 결과는 다음 실행에서 확인해야 합니다.

    git pull --ff-only
    python danawa_browser_collection.py --best-pages 4 --audit-history --confirm-permitted

온라인 요청은 추가하지 않으며 가격 이력 기록 및 운영 전환도 하지 않습니다.


### DC-14B-4A: RAM/SSD 제한 미리보기

CPU 전체 범위 및 이력 감사가 반복 성공했습니다. 최신 실제 감사(27.689초)는 440개 상품, 기존 ID 일치 421개, 최신 비교 가능 413개, 구조 일치 311개, 차이 102개 중 가격비교예정→가격 있음 74개, 가격 있음→가격 있음 28개였습니다. 보고된 차이는 판매 상태/순위/옵션 구성 변화와 양립하며 일괄 포맷 오류 증거는 없지만, 과거와 현재 비교만으로 변환기의 완전한 동등성을 입증할 수는 없습니다.

기존에 HAR에서 확인한 RAM(112752/752), SSD(112760/760)만 명시적 --category 옵션으로 제한 검증할 수 있게 했습니다. CPU 기본 동작 및 최대 BEST 4페이지는 유지하고 RAM/SSD는 최대 2페이지로 제한합니다. 카테고리별 정확한 URL 및 요청 categoryCode, 응답/DOM/페이지/가격 형식 검증, 선택된 이력 파일 연결을 유지합니다. 다른 카테고리 응답이나 관측은 혼합하지 않습니다. 한 실행에 한 카테고리, 최대 네 번 UI 조작(RAM/SSD), 자동 재시도/가격 이력 기록 없음. 신규 카테고리 초기 HTML 및 UI 구조는 아직 실환경 미검증입니다.

    git pull --ff-only
    python danawa_browser_collection.py --category RAM --best-pages 2 --audit-history --confirm-permitted

RAM 성공 및 감사 검토 후 별도 실행:

    python danawa_browser_collection.py --category SSD --best-pages 2 --audit-history --confirm-permitted

접근 거부 또는 검증 실패 시 중단하며 다른 카테고리로 자동 진행하지 않습니다. 운영 워크플로는 변경하지 않았습니다.


### DC-14B-4B: SSD 대표 ID 관계 감사

RAM/SSD 제한 미리보기는 각각 10.557초/16.742초에 성공했습니다. RAM 249개 중 기존 ID 243개, 구조 비교 224개 중 일치 198개, SSD 251개 중 기존 ID 228개, 구조 비교 211개 중 일치 182개. SSD에서 기존 옵션 ID 후보가 있는 미등록 대표 10개와 공유 구성원 ID 23개가 보고되었습니다. 기존 SSD.csv에서 공유 ID 23개 중 15개가 이미 존재하며, 동일 상품명과 동일 최신 가격 문자열을 갖는 별도 대표 행 쌍이 여러 개 확인되었습니다. 과거부터 존재하는 그룹 중복 가능성이 있으나 새로운 그룹의 정확한 관계는 미확인입니다.

이력 감사에 identity_audit를 추가합니다. 공유 구성원으로 연결된 대표 그룹, 전체 구성원 집합/현재 이름/CSV 값 일치, 공통 하위 옵션의 label/price/visible/rank 차이, 과거 구성원 ID 및 동일 과거 이름/최신 값 집합, 미등록 대표의 과거 옵션 ID 후보를 보고합니다. 관계는 증거이지 병합 지시가 아닙니다. 대표 행이나 기존 이력, 변환 방식은 변경하지 않습니다. 실제 관계 보고는 허용된 환경에서 기존 SSD 2페이지 미리보기를 실행하여 확인할 수 있습니다. RAM/SSD 페이지 상한은 그대로 유지합니다.

    git pull --ff-only
    python danawa_browser_collection.py --category SSD --best-pages 2 --audit-history --confirm-permitted

사용자에게 필요한 보고 항목은 history_audit.identity_audit입니다. 신규 테스트 2개. 운영 및 외부 실행 환경은 아직 검증하지 않았습니다.


### DC-14B-4C: RAM/SSD 기존 설정 범위 및 대표 ID 보존

SSD의 실제 재검증(14.585초, 251개 고유 대표 ID)은 23개 공유 구성원이 6개 연결 그룹 및 12개 대표 ID에서 발생함을 확인했습니다. 모든 그룹의 구성원 집합, 이름, CSV 값이 일치하고 관측된 공통 하위 옵션 필드 차이가 없었습니다. 각 그룹에는 동일 이름/최신 값의 과거 행 집합도 존재합니다. 이는 현재 관측의 동등성을 나타낼 뿐 영구 ID 동등성을 증명하지 않습니다. 기존 대표 ID별 행을 보존하고 미등록 ID는 별도 행 후보로 유지합니다. 자동 병합, 삭제, 과거 이력 이동은 하지 않습니다.

기존 CrawlingCategory.csv의 CPU 4, RAM 10, SSD 5 BEST 페이지 범위를 명시적 옵션으로 검증할 수 있도록 확장합니다. 기본 2페이지는 유지합니다. 페이지 2~10의 정확한 접근성 이름을 사용하며 순차 이동, 응답/DOM 검증, 실제 페이지 수에 따른 자연 종료, 설정 상한, 접근 거부 중단은 그대로 유지합니다. 최대 12회 UI 조작이며 자동 재시도나 추가 카테고리 실행은 하지 않습니다. 기존 RAM 관측 668개 기준 BEST는 8페이지(마지막 38개), NEW 포함 최대 758행, SSD 관측 1041개 기준 BEST 5페이지, NEW 포함 540행입니다. 실제 상품 수가 변하면 결과도 달라집니다.

회귀 테스트는 RAM의 부분 마지막 페이지, SSD 상한, 두 자리 페이지 키 및 Chromium 3~10 순차 페이지 이동을 검사합니다. 가격 이력 감사와 대표 관계 감사는 유지하고 운영 워크플로와 CSV는 변경하지 않습니다. 실제 확장 범위는 아직 검증되지 않았습니다.

    git pull --ff-only
    python danawa_browser_collection.py --category RAM --best-pages 10 --audit-history --confirm-permitted

RAM 결과를 검토한 후 별도로:

    python danawa_browser_collection.py --category SSD --best-pages 5 --audit-history --confirm-permitted


### DC-14B-5A: 나머지 카테고리 계약 인벤토리

사용자의 RAM 기존 범위는 38.532초, BEST 8페이지(마지막 38개), 758행/674 고유 대표 ID/NEW·BEST 중복 84개로 성공했습니다. BEST 전체 668개와 NEW 전용 ID 6개가 함께 보존됩니다. SSD는 40.471초, BEST 5페이지, 540행/510 고유 대표 ID/중복 30개로 성공했습니다. 모든 조작의 DOM 검증은 exact였습니다. RAM 6개 연결 그룹/12 대표/18 공유 ID, SSD 11개 연결 그룹/22 대표/34 공유 ID가 확인됐습니다. 모든 연결 그룹의 관측 구성원 집합, 이름, CSV 값이 같았고 관측된 공유 하위 옵션 필드 차이는 없었습니다. 과거 이력을 합치거나 삭제할 근거로 사용하지 않습니다. CPU/RAM/SSD의 기존 수집 범위는 로컬 환경에서 검증되었지만 운영 권한 및 hosted runner 접근, 전체 가격 숫자 동등성은 별개입니다.

나머지 14개 카테고리의 내부 코드를 URL 숫자로 추정하지 않습니다. 새 danawa_category_discovery.py는 기존 CrawlingCategory.csv의 17개 인벤토리와 저장된 HAR를 대조하고 기존 요청 필터/페이지 계약과 RSC 파싱/CSV 미리보기를 적용합니다. 검토된 기존 매핑과 신규 후보, 미관측을 분리하고 충돌 시 중단합니다. 후보를 기존 레지스트리에 자동 등록하지 않으며 요청 재생, 온라인 연결, 이력 수정은 없습니다. 한 번에 여러 HAR를 검사할 수 있습니다.

    python danawa_category_discovery.py
    python danawa_category_discovery.py VGA.har HDD.har --repair-mojibake

기존 CPU/RAM/SSD HAR도 검사할 수 있습니다. 새 카테고리의 정상 UI 조작으로 저장한 sanitized HAR에서 NEW 또는 BEST 목록 응답을 확보한 뒤 후보를 검토합니다. 이 검사는 실제 UI/온라인 운영 또는 자동 수집 허가를 보장하지 않습니다. 새 오프라인 회귀 테스트 5개. 기존 브라우저 수집 허용 카테고리 및 페이지 상한은 변경하지 않습니다.


### DC-14B-5B: VGA 계약 확인 및 제한 미리보기

사용자가 제공한 VGA_NEW.har 및 VGA_PAGE2.har의 상품 목록 응답을 오프라인으로 검사했습니다. 각각 HTTP 200 text/x-component, 외부 cate=112753, 내부 categoryCode=753, NEW 1/2페이지, 30개씩, 전체 867개/29페이지였습니다. 페이지 간 대표 ID 중복 0개, 가격 등록 54개, 가격비교예정 6개, 하위 옵션 0개 및 단위 가격 없음. 기존 필터 및 가격 필드 규칙에 맞는 관측입니다. 두 번째 기록도 NEW이며 BEST 및 90개 표시, 초기 HTML과 실제 연속 UI 검증은 아직 수행하지 않았습니다. 원본 HAR, 헤더 및 요청 식별자 등은 커밋하지 않습니다.

검토된 매핑에 VGA를 추가하고 기존 공통 엔진의 명시적 --category VGA 선택을 허용합니다. 기존 설정은 BEST 10페이지지만 신규 카테고리의 실제 검증 범위는 최대 2페이지입니다. 기존 접근 거부 중단 및 모든 응답/DOM/가격 검증을 유지하며 자동 재시도, 가격 이력 갱신, 운영 실행은 하지 않습니다. 기존 CPU/RAM/SSD 설정은 변경하지 않습니다. 오프라인 발견 모듈의 미검토 후보 테스트는 아직 관측되지 않은 HDD를 합성 fixture로 사용하며, VGA의 NEW 1/2페이지 회귀 검사와 카테고리별 요청/계획 테스트를 보완합니다. 합성 HDD 코드는 실제 관측 또는 등록이 아닙니다.

    git pull --ff-only
    python danawa_browser_collection.py --category VGA --best-pages 2 --audit-history --confirm-permitted

자동 수집이 허용된 환경에서만 실행하며 실제 VGA 연속 미리보기 및 이력 감사, CI는 아직 미검증입니다.


### DC-14B-5C: VGA 기존 설정 범위

VGA 실제 제한 미리보기는 16.159초에 완료되었습니다. 네 차례 UI 조작의 응답/DOM 검증은 모두 exact였으며, NEW 90개 및 BEST 1~2페이지로 270행/257개 고유 대표 ID/13개 중복을 확보했습니다. 기존 ID 246개 일치, 미등록 ID 11개, 최신 관측 비교 가능 244개 중 가격 구조 일치 242개입니다. 구조 차이 2개 모두 가격비교예정→가격 있음으로 전환된 사례입니다. 공유 구성원 충돌 및 기존 옵션 ID 연결 후보는 없었습니다. 실제 가격 수치 동등성이나 운영 권한을 보장하는 결과는 아닙니다.

기존 설정에 맞춰 VGA의 명시적 BEST 상한을 10페이지로 확대합니다. 기본 2페이지, 기타 카테고리 상한, 기존 접근 거부 중단, 최대 12회 UI 조작, 순차 검증 및 읽기 전용 이력 감사는 유지합니다. 관측된 전체 867개 기준 BEST 마지막 10페이지는 57개이고 NEW 포함 병합 전 957행입니다. 실제 고유 대표 ID 수는 정렬 간 중복에 따라 달라집니다. 합성 회귀 테스트로 두 자리 페이지와 부분 마지막 페이지, NEW 우선 병합을 검사합니다.

    git pull --ff-only
    python danawa_browser_collection.py --category VGA --best-pages 10 --audit-history --confirm-permitted

운영 크롤러 및 가격 이력은 변경하지 않습니다. 확장 범위의 실제 온라인 실행은 아직 미검증입니다.


### DC-14B-6A/B: 전체 카테고리 계약 및 제한 미리보기

사용자가 제공한 danawa.zip의 26개 HAR(13개 카테고리별 최초 진입과 신상품순)를 오프라인으로 확인했습니다. 초기 HTML 13개에서 기존 상품 제목 selector로 정규 고유 ID 30개씩, BEST/NEW 탭과 30/60/90 표시 옵션을 확인했습니다. 신규 응답 13개는 HTTP 200, text/x-component, NEW 1페이지 30개, 전체 390개 대표 상품 및 236개 하위 옵션입니다. 기존 파서/CSV 변환기의 필드 검증 규칙을 별도 오프라인 검사에 적용했으며 표본에서 변환 실패는 없었습니다. 현재 커밋의 파서 직접 실행 및 신규 CI는 별도 확인 대상입니다. 원본 HAR, 응답 원문 및 요청 헤더는 저장소에 넣지 않습니다.

특이점: Headset 외부 cate=11252451은 내부 categoryCode=38749입니다. Speaker(cate=11252452)는 별도 검색 필터 없는 NEW 관측에서 bSearchOptionMultiCategoryYN=Y입니다. 다른 카테고리는 N입니다. 관측한 매핑 17개를 고정 레지스트리에 등록하고 Speaker에만 Y를 요구합니다. 실제 브라우저 요청 수정이나 재생은 하지 않습니다. 기존 필터, HTTP 거부 중단, 응답/DOM/가격 형식 검증 및 대표 ID 보존 정책을 유지합니다. NEW 표본만으로 BEST 또는 90개 UI 동작을 검증한 것은 아닙니다.

신규 13개 카테고리는 각각 최대 BEST 2페이지, 기존 CPU/RAM/SSD/VGA 검증 상한은 유지합니다. 전체 설정(최대 30페이지) 확장, 10→11페이지 이동 및 장시간 수집 성능은 별도 단계입니다. 자동 반복 실행, 운영 스케줄, 가격 이력 수정은 하지 않습니다. 17개 설정/매핑/계획과 Headset 및 Speaker 예외의 회귀 테스트를 추가합니다.

    git pull --ff-only
    python danawa_category_discovery.py
    python danawa_browser_collection.py --category Headset --best-pages 2 --audit-history --confirm-permitted
    python danawa_browser_collection.py --category Speaker --best-pages 2 --audit-history --confirm-permitted

허용된 환경에서만 한 카테고리씩 실행하고 접근 거부 또는 검증 실패 시 중단합니다. 나머지 신규 카테고리도 동일한 명령으로 선택할 수 있습니다. 먼저 예외 두 종류의 실제 검증을 권장합니다. 운영 접근 허용 여부 및 hosted runner 접근은 아직 확인하지 않았습니다.


### DC-14B-7A-1: 17개 카테고리 실환경 제한 검증 및 페이지 경계 진단

사용자의 Headset/Speaker 및 나머지 11개 제한 범위 로그를 검토했습니다. 17개 모두 실제 공통 브라우저 엔진에서 제한 수집 이상을 완료했습니다. 최신 11개는 162.311초 합계, 44/44 조작 exact, 2970행/2789개 고유 대표 ID/181개 NEW-BEST 중복, 기존 ID 2265개, 최신 관측 비교 가능 2142개 중 구조 일치 1978개, 불일치 164개였습니다. 공유 ID 136개(43 연결 그룹, 86 대표), 기존 옵션 후보 61개를 관측했습니다. 자동 병합 또는 이력 갱신은 하지 않았습니다. Headphone ID 30257669에서 해외구매 옵션의 1개 단위 가격 추가가 관측됐습니다. 구조 차이의 실제 원인이나 가격 숫자의 동등성은 과거 이력 비교만으로 확정할 수 없습니다.

기존 설정과 실제 검증 범위를 고려하여 명시적 BEST 상한을 카테고리별 설정값과 10 중 작은 값으로 확장합니다. 기존 CPU/RAM/VGA/SSD 상한과 기본 2페이지는 유지합니다. 10→11 페이지 컨트롤은 아직 관측되지 않았으므로 11~30페이지는 허용하지 않습니다.

각 action에 phase_seconds(prepare, ui_click, response_wait, decode, dom_parity, total)를 기록합니다. 기존 phase 타임스탬프와 같은 구간의 벽시계 측정이며 decode는 응답 본문 획득을 포함하고 dom_parity는 렌더링/스케줄링 대기를 포함합니다. 추가 브라우저 호출 없이 기록하므로 CPU 시간이나 병목 원인을 직접 측정하는 것은 아닙니다.

선택적 --inspect-pagination-end는 성공한 수집 후 기존 pagination_snapshot과 카탈로그 끝으로 한 번의 일반 스크롤, 250/750/1500ms 간격의 세 관측을 기록합니다. 페이지 번호 클릭, 요청 재생, 재시도는 하지 않습니다. 접근 거부 중단은 유지합니다. Speaker의 10페이지에서 실제 다음 블록 컨트롤 관측 및 성능 기준 확보에 사용합니다. 현재 10페이지 초과 UI 이동은 미검증입니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Speaker --best-pages 10 --audit-history --inspect-pagination-end --confirm-permitted

허용된 환경에서만 명시적으로 실행합니다. 운영 스케줄 및 가격 이력은 변경하지 않습니다.


### DC-14B-7A-2 / 7B-1: 페이지 경계 및 decode 세부 진단

Speaker BEST 10페이지 진단은 32.858초에 성공했습니다. 12개 UI 조작 모두 exact, 990행/944개 고유 대표 ID/46개 NEW-BEST 중복, 기존 ID 925개, 비교 가능 922개 중 구조 일치 903개입니다. 이력 변경은 없습니다. 조작 시간 합계 26.251초 중 decode는 16.763초(약 63.9%), DOM parity는 0.242초였습니다. BEST 1→10페이지 decode 0.574→2.626초입니다. 기존 decode 구간은 본문 획득과 파싱을 모두 포함하므로 아직 정확한 병목을 확정할 수 없습니다.

decode_profile을 추가하여 응답 검증, response.body() 반환까지의 벽시계 시간, UTF-8 변환, RSC 파싱/필드 검사, 본문 바이트 수, 상품/옵션 수를 분리합니다. 기존 응답은 한 번만 읽으며 검증 조건과 페이지 상한은 유지합니다. 본문 읽기 시간은 서버 전송 완료 대기 및 브라우저/Playwright 전달·스케줄링을 포함할 수 있으므로 순수 네트워크 시간으로 해석하지 않습니다. 원문·헤더·ID 목록은 기록하지 않습니다.

10페이지 종료 시 기존 snapshot에서는 1~10 번호 버튼만 확인했습니다. 다음 그룹 버튼이 아이콘만 존재하거나 라벨이 누락되어 기존 진단에서 빠졌을 가능성이 있습니다. 번호 버튼들의 공통 조상과 제한된 인접 wrapper(최대 두 단계, 최대 40개 컨트롤)를 읽어 아이콘·라벨·표시 여부·상대 위치를 보고하는 pagination_end.neighborhood를 추가합니다. 실제 다음 버튼을 추측하거나 클릭하지 않으며 11페이지 이상은 계속 미허용입니다. 회귀 테스트는 단일 본문 읽기, 거부 시 읽지 않기, 익명 아이콘 탐지와 임의 텍스트 비노출을 검사합니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Speaker --best-pages 10 --audit-history --inspect-pagination-end --confirm-permitted

허용된 환경에서만 실행합니다. 새 로그의 decode_profile, pagination_end.neighborhood가 주요 관측 항목입니다. 실제 다음 그룹 컨트롤을 확인하지 못하면 일반 브라우저에서 페이지 이동 영역만 직접 확인해야 합니다. 운영 크롤러·이력·수집 상한은 변경하지 않습니다.


### DC-14B-7A-3 / 7B-2: Speaker 첫 페이지 그룹 경계

Speaker 10페이지 재검증은 26.854초에 완료되었습니다. 12개 UI 조작 exact, 990행/944개 고유 대표 ID/46개 중복, 기존 ID 925개, 최신 비교 가능 922개 중 구조 일치 903개로 이전 집계와 동일합니다. decode 11.426596초 중 body_read 11.318968초(99.06%), RSC 파싱 0.099965초, UTF-8 0.006742초였습니다. BEST 8→9페이지의 본문 크기는 736258→729571바이트인데 읽기 시간이 2.047487→0.413392초로 감소했습니다. 파서 자체의 누적 병목으로 볼 증거는 없으며 브라우저/전송 완료 대기와 전달 과정은 추가 구분이 필요합니다. 이번 시간 단축은 최적화 결과가 아닙니다.

10페이지 nav에서 aria-label="다음 페이지 그룹" 버튼이 표시/활성 상태이고 이전 그룹 버튼은 숨김/비활성 상태임을 관측했습니다. Speaker에만 기존 10페이지에서 11페이지까지 명시적 미리보기 범위를 추가합니다. 번호 10이 현재 페이지인 동일 nav 안의 유일한 활성 버튼을 확인한 후, 정확한 BEST 11/90 응답 리스너를 설치하고 단 한 번 클릭합니다. 응답 및 DOM 현재 페이지 11/상품 순서 검증은 그대로입니다. 그룹 번호만 바뀌거나 다른 페이지가 조회되어 일치 응답을 얻지 못하면 실패로 종료하며, 현재 컨트롤 및 요청 집계를 보고하고 추가 클릭이나 재시도를 하지 않습니다. 이 버튼의 실제 동작은 아직 미검증입니다. 다른 카테고리 상한과 12~30페이지 제한은 유지합니다.

decode_profile에 Playwright request.timing의 유효한 상대 구간만 추가합니다. request_to_headers_ms 및 headers_to_complete_ms는 브라우저가 보고한 구간이며 body_read와 시작/끝 시점이 다르므로 단순 차감하여 IPC 시간을 단정할 수 없습니다. 사용 불가능한 값은 생략합니다. 추가 요청, 두 번째 본문 읽기, 성능 최적화, 가격 이력 기록은 없습니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Speaker --best-pages 11 --audit-history --inspect-pagination-end --confirm-permitted

자동 수집이 허용된 환경에서만 실행합니다. 성공하면 기존 900개 BEST에 11페이지 90개가 추가되며 NEW 포함 원시 행은 1080개 예상(현재 상품 수 유지 시)입니다. 실패 시 그대로 중단합니다. 운영 크롤러 및 가격 이력은 변경하지 않습니다.


### DC-14B-7A-4: 첫 그룹 전환 준비 조건 보완

사용자의 Speaker 11페이지 실행에서는 10페이지까지 기존 응답/DOM 검증을 통과한 후 next_group prepare(23.415초)에서 중단됐습니다. 다음 그룹 버튼 클릭과 11페이지 조회는 실행되지 않았습니다. 기존 전역 nav.filter(has=current)가 중첩 nav를 복수로 선택하거나 접근성 검색이 실제 native button 속성과 차이가 날 가능성이 있으나 세부 실패 조건이 없어 원인은 확정할 수 없습니다.

관측한 native button의 정확한 aria-label, 현재 페이지 10의 aria-current, 표시 상태를 기준으로 다음 그룹 버튼을 포함하는 가장 가까운 nav를 선택합니다. 유일한 현재 페이지, 유일한 표시 버튼, 활성 상태 및 11페이지 번호의 미표시 조건을 유지합니다. 준비 단계에서 클릭하지 않으며 기존 응답 리스너 및 실제 11페이지 검증을 유지합니다. 실패 시 group_state에 제한된 개수·활성 상태와 기존 sanitized neighborhood를 출력하고 중단합니다. 중첩 nav, 범위 밖 동일 라벨 버튼, 복수/비활성 버튼을 오프라인 회귀 테스트로 확인하도록 보완했습니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Speaker --best-pages 11 --audit-history --inspect-pagination-end --confirm-permitted

허용된 환경에서만 실행합니다. 실패 시 새 group_state 로그로 판단하며 자동 재시도나 강제 클릭은 없습니다. 수집 상한과 운영 크롤러, 가격 이력은 변경하지 않습니다.


### DC-14B-7A-5: 첫 그룹 전환 실환경 성공 및 두 번째 경계

Speaker 11페이지 검증은 37.292초에 완료되었습니다. 13개 조작 exact, 1080행/1028 고유 대표 ID/52개 NEW-BEST 중복, 기존 ID 1009개, 최신 비교 가능 1006개 중 구조 일치 986개, 불일치 20개, 공유 구성원 0개였습니다. 이력 변경은 없습니다. 10→11 그룹 버튼 클릭 한 번으로 BEST 11/90 응답과 현재 페이지 11 및 90개 상품 순서가 검증되었습니다. 11~20 번호와 이전/다음 그룹 버튼 모두 확인했습니다. 이전 실패의 정확한 원인은 당시 세부 로그 부재로 확정할 수 없습니다.

정확한 그룹 전환 버튼과 응답/DOM 검증을 유지한 채 12~20 페이지 번호 이동 및 20→21 그룹 경계에 대응합니다. 기존 설정을 초과하지 않으며, 21페이지는 Monitor에서만 명시적으로 시험할 수 있습니다. 다른 카테고리는 기존 설정과 20 중 작은 값까지 허용합니다. 기본 2페이지, 마지막 페이지 자연 종료, 거부/실패 즉시 중단, 자동 재시도 금지, 가격 이력 읽기 전용은 유지합니다. 21페이지 초과는 아직 미허용입니다. 최대 23회 UI 조작입니다. 실제 두 번째 그룹 내 순차 이동 및 두 번째 경계는 아직 미검증입니다.

성능: 13개 응답 합계 9,372,888 바이트, body_read 19.217398초, RSC 파싱 0.117423초, decode 합계 19.343933초입니다. 11페이지 body_read 2.868352초, 브라우저 request_to_headers_ms 693.949, headers_to_complete_ms 19.024입니다. 브라우저/Playwright 본문 획득 경로를 우선 조사하되 서로 다른 타이밍 기준으로 순수 IPC 시간을 추정하지 않습니다. 성능 최적화는 아직 적용하지 않았습니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Monitor --best-pages 21 --audit-history --inspect-pagination-end --confirm-permitted

허용된 환경에서만 실행합니다. 기존 설정 25페이지인 Monitor의 20→21 경계가 주요 검증 대상입니다. 기존 Speaker 20페이지 범위도 명시적으로 검증할 수 있습니다. 운영 크롤러 및 가격 이력 변경 없음.


### DC-14B-7A-6 / 7B-3A: 기존 최대 30페이지 및 브라우저 성능 계측

Monitor BEST 21페이지 수집(288.208초)에서 10→11, 20→21 경계가 모두 성공했습니다. 23/23 UI 조작 exact, 1980행/1956 고유 대표 ID/24 중복, 기존 ID 1794, 최신 비교 가능 1707개 모두 구조 일치입니다. 공유 구성원 0, 자동 병합 0, 이력 변경 없음. 21~30 번호 버튼을 관측했습니다. 모든 기존 설정 상한(최대 30)을 명시적 미리보기에서 지원합니다. 최대 32회 조작, 자연 종료, 단일 세션, 접근 거부 중단 및 기존 응답/DOM 검증 유지. 22~30의 실제 연속 동작과 각 카테고리 전체 범위는 별도 검증 대상입니다.

23회 조작 시간 280.586초 중 본문 획득 221.903760초, 페이지 준비 43.283초, RSC 파싱 0.224613초, DOM 검증 0.676초. BEST 20페이지 body_read 18.914672초, 브라우저 headers_to_complete_ms 7.525. 병목은 파서가 아닌 본문 획득 경로에 있으며 정확한 원인은 미확정입니다.

번호 이동 준비에서 다수의 순차 Playwright 질의를 하나의 DOM 읽기로 통합합니다. 표시된 native button, 고유 현재 페이지, 대상의 활성 상태와 중복 여부를 검사하고 기존 strict role click 및 응답/DOM 검증을 유지합니다. 실제 성능 향상은 미검증입니다. 선택적 --profile-browser는 Chromium CDP Performance.getMetrics에서 허용 목록의 메모리/DOM/리스너/작업 시간 지표만 초기 및 각 검증 성공 후 기록합니다. 계측 자체의 시간은 sample_seconds에 따로 기록하며 action phase 합계에 포함하지 않습니다. 추가 네트워크 요청이나 리소스 차단, 본문 읽기 방식 변경은 없습니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Monitor --best-pages 21 --audit-history --profile-browser --confirm-permitted

허용된 환경에서 기존 headed 21페이지 기준과 비교합니다. 기존 --headless 옵션도 별도 비교에 사용할 수 있지만 동작이나 속도 개선을 보장하지 않습니다. 운영 크롤러 및 가격 이력은 변경하지 않습니다.


### DC-14B-7B-3B-1: Chromium 리소스 누적과 GC 실험

Monitor 21페이지 계측 결과: 270.719초, 23/23 exact, 1980행/1956 고유 ID/24 중복, 기존 ID 1794개, 비교 가능 1707개 모두 가격 구조 일치. 기존 288.208초 대비 준비 43.283→0.341초, UI click 8.334→36.383초, body_read 221.904→221.686초입니다. 종료 진단 유무 및 실행 변동이 달라 총 6.07% 단축을 모두 최적화 효과로 단정하지 않습니다. 준비+클릭 합계 51.617→36.724초입니다. 본문 병목은 지속됩니다.

CDP 초기→21페이지: Nodes 33714→1224186, JSEventListeners 3045→62012, Frames 11→77, Documents 14→56, JSHeapUsedSize 76414608→364331964 bytes. ScriptDuration 누적 247.425404초, TaskDuration 259.308604초입니다. 본문 지연과 리소스/스크립트 증가가 함께 관측됐으나 정확한 보존 주체나 인과관계는 미확정입니다. CDP Nodes는 연결된 현재 메인 DOM만을 의미하지 않습니다.

--profile-browser에 메인 문서 연결 element 수, iframe/frame element 수와 Playwright frame 수를 추가합니다. 새 선택적 --gc-interval N(기본 0, 프로파일 필수)은 매 N번째 검증된 BEST 페이지에서 CDP HeapProfiler.collectGarbage를 한 번 요청하고 GC 전/후 지표 및 추가 소요 시간, 동일한 상품/정렬/페이지 DOM 검증을 기록합니다. 접근 거부 시 중단, GC 실패나 검증 실패 시 중단합니다. GC는 재시도/접근 제한 우회/요청 재생이 아니며 DOM 삭제나 스크립트 비활성화, 요청 차단을 하지 않습니다. 회수 가능한 객체와 유지되는 객체를 구분하는 실험으로 성능 개선은 아직 보장되지 않습니다. GC 및 계측 비용은 전체 실행 시간에 포함하고 별도로 기록합니다.

    git pull --ff-only
    python danawa_browser_collection.py --category Monitor --best-pages 12 --audit-history --profile-browser --gc-interval 3 --confirm-permitted

허용된 환경에서만 실행합니다. 이전 21페이지 결과의 12페이지까지 구간(약 105.7초)과 비교하여 3/6/9/12페이지 GC 전후 및 다음 페이지 지연을 관측합니다. 데이터가 일치해야 하며 이번 실험이 효과 없으면 기본적으로 GC를 사용하지 않습니다. 기존 운영 수집기, 페이지 상한, 가격 이력은 변경하지 않습니다.


### DC-RECOVERY-01: 운영 장애 진단 우선순위 재설정

2026-12-16 UTC 운영 실행 49785726676(master 4630c3149f9e020761a5ea092e9deb0f49a81c0a)의 tests job은 성공했지만 crawl은 CPU NEW 1의 기존 PHP AJAX 요청에서 HTTP 403(text/html, 418 bytes)으로 중단되었습니다. 16개 나머지 카테고리는 미실행이고 crawl_data 변경은 없습니다. Issue #35가 계속 열려 있습니다. 로컬 HAR와 브라우저 테스트는 현재 UI의 Next.js RSC Server Action 계약이 기존 정적 PHP AJAX 계약과 다름을 입증하지만, 403의 서버 내부 원인(폐기된 경로, 접근 정책, 호스팅 환경 등)까지 확정하지는 못합니다. 사고 공지와의 인과관계도 미확정입니다.

Monitor 12페이지 GC 실험은 105.422초, 14/14 exact, 1170행/1155 고유 대표 ID였습니다. GC 이후 Nodes는 3/6/9/12페이지에서 각각 270342/431676/583262/739050으로 여전히 누적됩니다. GC를 운영 해결책으로 채택하지 않고 기본 비활성 상태를 유지합니다. 장시간 수집 성능 연구는 운영 장애 복구의 선행 조건에서 제외합니다.

기존 Auto Crawler workflow_dispatch에 명시적 browser_probe 옵션을 추가합니다. 허용된 GitHub-hosted 환경에서만 사용자가 직접 선택합니다. 기존 로컬에서 검증한 CPU NEW 단일 브라우저 조작을 headless로 실행하여 초기 문서, 현재 RSC 응답, 상품 DOM/CSV 미리보기 검증을 수행합니다. 단일 조회 진단이고 추가 카테고리 수집, 재시도, 접근 제한 우회, 가격 이력 기록, 저장소 push 또는 issue 변경은 없습니다. contents: read 및 persist-credentials: false입니다. browser_probe를 선택하면 기존 probe와 crawl은 실행하지 않습니다. PR 및 schedule에서 새 job은 실행하지 않습니다. master 운영 스케줄은 현재 변경하지 않습니다.

허용 여부를 확인한 후에만 PR 브랜치에서 수동 실행할 수 있습니다:

    gh workflow run auto-crawler.yml --ref diagnostics/offline-contract-audit-20261213 -f browser_probe=true

이 옵션은 PR 브랜치에만 있습니다. GitHub UI에서 Run workflow의 branch/input 선택이 지원되는 경우 같은 브랜치와 browser_probe를 선택합니다. 기본 브랜치 입력만 표시되는 경우 CLI/API를 사용하거나 수동 진단을 보류합니다. 실제 실행은 아직 하지 않았습니다. 진단이 HTTP 403 등으로 거부되면 중단하고 서비스 제공자의 허용된 API/접근 방식 또는 지원 문의를 우선합니다. 정상 응답이면 최소한 그 시점의 hosted runner에서 해당 현재 UI 계약이 동작함을 확인하며, 이를 근거로 기존 이력 갱신 경로와 연결할지 별도 검증합니다. 단일 성공만으로 전체 운영 복구 또는 자동 수집 허용을 확정하지 않습니다.


### Operational recovery: staged history update

#### GitHub Actions에서 화면 모드로 CPU 수집 검증

Auto Crawler의 **Run workflow**에서 이 변경이 포함된 브랜치를 선택하고 `history_preview`와 `headed`만 체크합니다. Ubuntu의 가상 화면(Xvfb)에서 Chromium을 띄워 CPU 신상품순 1페이지와 인기상품순 최대 4페이지를 수집합니다. 로그에서 `Chromium mode: headed`, `staged_history_verified: true`, `history_written: false`를 확인합니다. CSV 검증은 임시 폴더에서만 진행합니다.

    gh workflow run auto-crawler.yml --ref codex/headed-actions-preview -f history_preview=true -f headed=true

단일 신상품순 조회는 `browser_probe`, 전체 카테고리 검증은 `full_history_preview`를 `history_preview` 대신 선택합니다. `headed`는 브라우저 진단 하나와 함께 사용하며 기본값은 꺼짐입니다. 접근 거부 시 다른 모드로 재시도하지 않습니다. 정규 수집에는 영향을 주지 않습니다.

The browser collector can now return validated rows to an internal caller without printing them. The offline history append preserves existing IDs, names and historical cells, applies the legacy zero sentinel to unobserved IDs, and validates the new CSV before publication. An explicit manual history_preview workflow runs the configured CPU scope, stages and verifies the updated CSV in temporary storage, and reports aggregate counts only. It does not upload artifacts, write crawl_data, push, or change issues. No scheduled behavior is switched. Browser and history diagnostics are mutually exclusive. Only run hosted automation after confirming the applicable access and collection permissions.

The existing monthly archive transition and actual publication remain separate activation gates. Offline regression tests exercise existing/new IDs, missing observations, refusal, invalid input and unchanged source bytes. The hosted preview has not been run merely by opening or updating this PR.


Monthly rollover is now included in the offline staging plan: when the active history belongs to an earlier month, its original bytes are staged as the previous month's archive and the new active file begins with the current observation. Existing archive destinations or mixed-month inputs stop before any browser request. Same-month updates retain the established append semantics. The repository's configured active histories are also tested offline with synthetic observations, without logging product values or modifying tracked files. Actual publication and scheduled activation remain pending hosted validation.


The full-history preview runs every configured category serially, preflights all active histories and archive destinations before collection, and stops on the first failure. The verified batch is held only in temporary storage and discarded. No production data or scheduled behavior is changed. This mode is manual and requires confirmed permission for the full collection scope. The smaller CPU preview remains the first hosted acceptance gate.
