import json
from google.genai import types
from config import EMBEDDING_DIMENSION, EMBEDDING_MODEL_NAME, EMD_PATH

# 영문 스펙 -> 한국어 의미 보강 매핑 (임베딩 검색 정확도 향상용)
BALANCE_KR = {
    "Head Light": "헤드라이트 (가벼운 헤드, 빠른 스윙 및 수비 전환, 손목 부담 최소화)",
    "Even Balance": "이븐밸런스 (공수 밸런스, 올라운드 컨트롤)",
    "Head Heavy": "헤드헤비 (강력한 스매시, 공격형 파워 플레이)"
}

FLEX_KR = {
    "Hi-Flex": "유연함 (부드러운 샤프트, 적은 힘으로 클리어 비거리 확보, 초보자 및 손목 보호 적합)",
    "Medium": "중간 강도 (미디엄, 안정적인 컨트롤과 반발력)",
    "Stiff": "딱딱함 (스티프, 빠른 스윙 스피드와 정교한 타구감, 중상급자용)",
    "Extra Stiff": "매우 딱딱함 (엑스트라 스티프, 상급자 및 선수용 파워 전달)"
}

SKILL_KR = {
    "Beginner": "입문자, 초보자, 레슨 초기",
    "Beginner-Intermediate": "초중급자, 동호인",
    "Intermediate": "중급자",
    "Intermediate-Advanced": "중상급자",
    "Advanced": "상급자, 고수"
}

PRICE_KR = {
    "under $50": "50달러 미만 (약 7만 원 이하 입문용 가성비 예산)",
    "$50–100": "50~100달러 (약 7만~14만 원대, 스트링 포함 10~12만 원 내외 예산)",
    "$100–150": "100~150달러 (약 14만~21만 원대 중급 예산)",
    "$150–200": "150~200달러 (약 21만~28만 원대 상급 투어 모델)",
    "over $200": "200달러 이상 (약 28만 원 이상 최상급 플래그십)"
}


def format_racket_description(racket: dict) -> str:
    name = racket.get("RACKET NAME", "Unknown Racket")
    weight = racket.get("WEIGHT", "정보 없음")
    balance = racket.get("BALANCE", "정보 없음")
    flex = racket.get("FLEX") or "표기 없음"
    grip = racket.get("GRIP SIZES", "정보 없음")
    price = racket.get("PRICE BAND", "정보 없음")
    style = racket.get("PLAY STYLE", "정보 없음")
    skill = racket.get("SKILL LEVEL", "정보 없음")

    balance_desc = BALANCE_KR.get(balance, balance)
    flex_desc = FLEX_KR.get(flex, flex)
    skill_desc = SKILL_KR.get(skill, skill)
    price_desc = PRICE_KR.get(price, price)

    return (
        f"라켓명: {name} | "
        f"무게(Weight): {weight} | "
        f"밸런스(Balance): {balance} - {balance_desc} | "
        f"샤프트 강도(Flex): {flex} - {flex_desc} | "
        f"그립 사이즈(Grip): {grip} | "
        f"가격대(Price Band): {price} ({price_desc}) | "
        f"플레이 스타일(Play Style): {style} | "
        f"추천 숙련도(Skill Level): {skill} ({skill_desc})"
    )


def deduplicate_rackets(docs: list) -> list:
    """RACKET NAME 기준으로 중복된 라켓 데이터 제거"""
    seen = set()
    unique_docs = []
    for doc in docs:
        name = doc.get("RACKET NAME", "").strip()
        if name and name not in seen:
            seen.add(name)
            unique_docs.append(doc)
    return unique_docs


def prepare_question_for_embedding(question):
    return f"task: question answering | query: {question}"


def prepare_document_for_embedding(document):
    name = document.get("RACKET NAME", "none")
    desc = format_racket_description(document)
    return f"title: {name} | text: {desc}"


def create_embedding(client, text):
    result = client.models.embed_content(
        model=EMBEDDING_MODEL_NAME,
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIMENSION)
    )
    return result.embeddings[0].values


def create_document_index(client, docs):
    unique_docs = deduplicate_rackets(docs)
    doc_index = []
    print(f"\n=== 배드민턴 라켓 임베딩 생성 (원본 {len(docs)}건 -> 중복 제거 후 {len(unique_docs)}건) ===")
    for index, doc in enumerate(unique_docs, start=1):
        name = doc.get("RACKET NAME", f"racket_{index}")
        doc_text = prepare_document_for_embedding(doc)
        print(f"{index}/{len(unique_docs)} {name}")
        doc_embedding = create_embedding(client, doc_text)
        doc_index.append(
            {"document": doc, "embedding": doc_embedding}
        )
    print("\n=== 배드민턴 라켓 임베딩 생성 완료 ===")
    return doc_index


def save_document_index(doc_index):
    index_data = {
        "embedding_model": EMBEDDING_MODEL_NAME,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "item": doc_index
    }
    with open(EMD_PATH, "w", encoding="utf-8") as f:
        json.dump(index_data, f, ensure_ascii=False, indent=2)
    print("임베딩 인덱스를 저장했습니다. ", EMD_PATH)


def load_saved_index():
    with open(EMD_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_or_create_doc_index(client, docs):
    unique_docs = deduplicate_rackets(docs)
    if EMD_PATH.exists():
        print("저장된 임베딩 인덱스를 발견했습니다.")
        index_data = load_saved_index()
        if (
            index_data.get("embedding_model") == EMBEDDING_MODEL_NAME
            and index_data.get("embedding_dimension") == EMBEDDING_DIMENSION
            and len(index_data.get("item", [])) == len(unique_docs)
        ):
            return index_data["item"]
        print("문서 수 또는 임베딩 설정이 변경되어 인덱스를 새로 생성합니다.")

    doc_index = create_document_index(client, unique_docs)
    save_document_index(doc_index)
    return doc_index