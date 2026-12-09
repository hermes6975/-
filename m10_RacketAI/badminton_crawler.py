
import requests
import json
import time
import re

from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_URL = "https://badmintonlabs.com"

PAGES = {
    "beginner": BASE_URL + "/racquets?q=&brand=&show=all&skill=beginner",
    "intermediate": BASE_URL + "/racquets?q=&brand=&show=all&skill=intermediate",
    "advanced": BASE_URL + "/racquets?q=&brand=&show=all&skill=advanced"
}

MAX_COUNT = 20

OUTPUT_FILE = "data/badminton_rackets.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}

session = requests.Session()
session.headers.update(HEADERS)


# ==========================================
# 2. 페이지 요청
# ==========================================

def get_soup(url):

    try:

        response = session.get(
            url,
            timeout=30
        )

        response.raise_for_status()

        print(
            f"HTTP STATUS: {response.status_code}"
        )

        return BeautifulSoup(
            response.text,
            "html.parser"
        )

    except requests.RequestException as e:

        print("[ERROR]", e)

        return None


# ==========================================
# 3. 라켓 목록 추출
# ==========================================

def get_racket_list(page_url):

    print("\n목록 페이지:", page_url)

    soup = get_soup(page_url)

    if soup is None:
        return []

    racket_list = []

    seen = set()

    # 실제 라켓 이름이 포함된 h3 내부 링크 검색
    racket_links = soup.select("h3 a[href]")

    print(
        "라켓 제목 링크 발견:",
        len(racket_links)
    )

    for link in racket_links:

        name = link.get_text(
            " ",
            strip=True
        )

        href = link.get("href", "")

        url = urljoin(BASE_URL, href)

        parsed = urlparse(url)

        path = parsed.path.rstrip("/")

        # 라켓 상세 페이지 형식 확인
        if not re.fullmatch(
            r"/racquets/[^/]+",
            path
        ):
            continue

        if path in seen:
            continue

        seen.add(path)

        racket_list.append({
            "name": name,
            "url": url
        })

        print(f"  발견: {name}")

        if len(racket_list) >= MAX_COUNT:
            break

    print(
        f"\n최종 라켓 수: {len(racket_list)}"
    )

    if not racket_list:

        print(
            "[WARNING] 라켓 카드를 찾지 못했습니다."
        )

        with open(
            "debug_list.html",
            "w",
            encoding="utf-8"
        ) as f:

            f.write(str(soup))

        print("debug_list.html 저장 완료")

    return racket_list


# ==========================================
# 4. 상세 페이지 Specifications 추출
# ==========================================

def extract_specs(soup):

    lines = soup.get_text(
        separator="\n",
        strip=True
    ).splitlines()

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in lines
        if line.strip()
    ]

    # Specifications 시작 위치 찾기
    start_index = None

    for i, line in enumerate(lines):

        if line.casefold() == "specifications":

            start_index = i + 1
            break

    if start_index is None:

        print(
            "[WARNING] Specifications 영역 없음"
        )

        with open(
            "debug_detail.html",
            "w",
            encoding="utf-8"
        ) as f:

            f.write(str(soup))

        return {}

    # Specifications 이후의 텍스트
    spec_lines = lines[start_index:]

    fields = [
        "Variant",
        "Item code",
        "Flex",
        "Balance",
        "Weight",
        "Durability",
        "Grip sizes",
        "Price band",
        "String tension",
        "Color",
        "Skill level",
        "Play style",
        "Source"
    ]

    field_set = {
        field.casefold()
        for field in fields
    }

    result = {}

    for field in fields:

        value = ""

        for i, line in enumerate(spec_lines):

            if line.casefold() == field.casefold():

                collected = []

                # 다음 항목이 나올 때까지 값 수집
                for next_line in spec_lines[i + 1:]:

                    if next_line.casefold() in field_set:
                        break

                    collected.append(next_line)

                value = " ".join(collected).strip()

                # ==================================
                # PRICE BAND 전용 처리
                # ==================================

                if field == "Price band":

                    # 1. under $50 형태
                    match = re.search(
                        r"\bunder\s+\$?\s*\d+(?:,\d{3})*(?:\.\d+)?",
                        value,
                        re.IGNORECASE
                    )

                    if match:

                        value = match.group(0)

                    else:

                        # 2. $50-100, $100–150 형태
                        match = re.search(
                            r"\$\s*\d+(?:,\d{3})*"
                            r"(?:\s*[–—-]\s*\$?\s*\d+(?:,\d{3})*"
                            r"|\s*\+)",
                            value
                        )

                        if match:

                            value = match.group(0)

                        else:

                            # 3. 가격 범위를 찾지 못한 경우
                            # 앞쪽의 가격 등급 기호 제거
                            value = re.sub(
                                r"^\s*(?:\$\s*)+",
                                "",
                                value
                            ).strip()

                break

        result[field] = value

    return result


# ==========================================
# 5. 라켓 상세 정보 추출
# ==========================================

def get_racket_detail(racket):

    url = racket["url"]

    print("\n상세 페이지:", url)

    soup = get_soup(url)

    if soup is None:
        return None

    # 라켓 이름
    h1 = soup.find("h1")

    racket_name = (
        h1.get_text(" ", strip=True)
        if h1 else racket["name"]
    )

    # Specifications 추출
    specs = extract_specs(soup)

    data = {

        "RACKET NAME": racket_name,

        "WEIGHT": specs.get("Weight", ""),

        "BALANCE": specs.get("Balance", ""),

        "FLEX": specs.get("Flex", ""),

        "GRIP SIZES": specs.get("Grip sizes", ""),

        "PRICE BAND": specs.get("Price band", ""),

        "PLAY STYLE": specs.get("Play style", ""),

        "SKILL LEVEL": specs.get("Skill level", "")
    }

    # 추출 항목 개수 확인
    count = sum(
        bool(value)
        for value in data.values()
    )

    print(
        f"[SUCCESS] {racket_name}: {count}/8"
    )

    print(
        f"PRICE BAND: {data['PRICE BAND']}"
    )

    return data


# ==========================================
# 6. JSON 저장
# ==========================================

def save_json(data):

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4
        )


# ==========================================
# 7. 전체 크롤링
# ==========================================

def main():

    all_data = []

    for skill, page_url in PAGES.items():

        print("\n")
        print("=" * 60)
        print("CATEGORY:", skill.upper())
        print("=" * 60)

        # 난이도별 라켓 목록 수집
        racket_list = get_racket_list(
            page_url
        )

        # 각 라켓 상세 페이지 접속
        for index, racket in enumerate(
            racket_list,
            start=1
        ):

            print(
                f"\n[{index}/{len(racket_list)}]"
            )

            try:

                data = get_racket_detail(
                    racket
                )

                if data is not None:

                    all_data.append(data)

                    # 수집할 때마다 JSON 저장
                    save_json(all_data)

            except Exception as e:

                print(
                    "[ERROR] 상세 페이지 처리 실패:",
                    e
                )

            # 서버 요청 간격
            time.sleep(2)

    # 최종 JSON 저장
    save_json(all_data)

    print("\n")
    print("=" * 60)
    print("CRAWLING COMPLETE")
    print("=" * 60)

    print(
        "TOTAL:",
        len(all_data)
    )

    print(
        "OUTPUT:",
        OUTPUT_FILE
    )


# ==========================================
# 8. 프로그램 실행
# ==========================================

if __name__ == "__main__":

    main()
