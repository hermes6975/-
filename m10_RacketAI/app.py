import os
import json
from contextlib import asynccontextmanager

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from google import genai

from config import (
    ENV_PATH, DOC_PATH, MIN_SIMILARITY, REJECTION_MESSAGE,
    STATIC_DIR, TOP_K, CHATBOT_NAME
)
from embedding_service import format_racket_description, load_or_create_doc_index
from llm_service import generate_answer
from retrieval_service import filter_results_by_similarity, retrieve_docs_by_embedding


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)


def create_gemini_client():
    load_dotenv(ENV_PATH)
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key is None:
        raise RuntimeError(".env 파일에서 GEMINI_API_KEY가 없습니다.")
    return genai.Client(api_key=api_key)


def build_reference_context(retrieval_results):
    reference_parts = []
    for rank, result in enumerate(retrieval_results, start=1):
        doc = result["document"]
        similarity = result["similarity"]
        racket_name = doc.get("RACKET NAME", f"Racket_{rank}")
        formatted_spec = format_racket_description(doc)

        reference_part = (
            f"[후보 라켓 {rank} (유사도: {similarity:.3f})]\n"
            f"라켓명: {racket_name}\n"
            f"원본 스펙 JSON: {json.dumps(doc, ensure_ascii=False)}\n"
            f"상세 해석: {formatted_spec}"
        )
        reference_parts.append(reference_part)
    return "\n\n".join(reference_parts)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"=== {CHATBOT_NAME} 초기화 ===")
    gemini_client = create_gemini_client()
    with open(DOC_PATH, "r", encoding="utf-8") as f:
        documents = json.load(f)
    print("불러온 원본 라켓 데이터 수: ", len(documents))
    doc_index = load_or_create_doc_index(gemini_client, documents)

    app.state.gemini_client = gemini_client
    app.state.doc_index = doc_index
    print("사용할 라켓 인덱스 수: ", len(doc_index))

    print(f"=== {CHATBOT_NAME} 초기화 완료 ===")
    yield
    print(f"=== {CHATBOT_NAME} 서버 종료 ===")


app = FastAPI(title=CHATBOT_NAME, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/ask")
def ask(request: QuestionRequest):
    print("\n[서버] POST /ask 요청을 받았습니다.")
    question = request.question.strip()
    if question == "":
        raise HTTPException(status_code=400, detail="질문을 입력하세요")

    gemini_client = app.state.gemini_client
    doc_index = app.state.doc_index
    print("\n==========================")
    print("사용자 질문 : ", question)

    # 1. 임베딩 기반 문서 검색 (후보군을 넉넉히 보기 위해 top_k를 5로 활용 가능)
    retrieval_results = retrieve_docs_by_embedding(gemini_client, doc_index, question, top_k=5)

    # 2. 최소 유사도 적용
    filtered_results = filter_results_by_similarity(retrieval_results, MIN_SIMILARITY)

    if len(filtered_results) == 0:
        print("조건에 맞는 라켓 문서를 찾지 못해 생성 모델을 호출하지 않습니다.")
        return {"answer": REJECTION_MESSAGE}

    # 3. 참고 문맥 구성
    reference_context = build_reference_context(filtered_results)
    print("\n=== 생성 모델에 전달할 참고 문서 === ")
    print(reference_context)

    # 4. Gemini를 활용한 답변 생성
    try:
        answer = generate_answer(gemini_client, question, reference_context)
    except RuntimeError as error:
        print("\n답변 생성 오류: ", error)
        raise HTTPException(status_code=503, detail=str(error)) from error

    print("\n=== 생성된 답변 ===")
    print(answer)

    return {"answer": answer}


def main():
    uvicorn.run(app, host="127.0.0.1", port=8010)


if __name__ == "__main__":
    main()