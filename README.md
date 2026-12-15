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
