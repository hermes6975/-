from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"

# 데이터 및 임베딩 인덱스 경로 변경
DOC_PATH = DATA_DIR / "badminton_rackets.json"
EMD_PATH = DATA_DIR / "badminton_embedding_index.json"
ENV_PATH = BASE_DIR / ".env"

# 챗봇 기본 정보
CHATBOT_NAME = "배드민턴 라켓 맞춤 추천 챗봇"
CHATBOT_DESC = "구력, 플레이 스타일, 예산, 손목 부담 여부 등을 분석해 최적의 배드민턴 라켓과 스트링 세팅을 추천합니다."

# 임베딩 설정
EMBEDDING_MODEL_NAME = "gemini-embedding-2"
EMBEDDING_DIMENSION = 768
TOP_K = 5

# 유사도 경계치 (사용자 질문이 길고 구체적일 경우를 고려해 0.55~0.6 사이에서 튜닝 권장)
MIN_SIMILARITY = 0.58

# 생성 모델 설정
GEMINI_MODEL_NAME = "gemini-3.1-flash-lite"
REJECTION_MESSAGE = "죄송합니다. 현재 보유한 라켓 데이터베이스에서는 조건에 정확히 부합하는 라켓 정보를 찾을 수 없습니다. 예산이나 선호 브랜드, 플레이 스타일을 조금 더 구체적으로 말씀해 주시겠어요?"