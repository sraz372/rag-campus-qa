"""FastAPI 接口：POST /ask 提问，GET /health 探活。

文档页：/docs 是自己的中文页面（app/docs_zh.py），/swagger 是 FastAPI 原版英文界面。
"""
from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app import config  # noqa: F401  必须在 huggingface 相关库之前导入
from app import store
from app.docs_zh import DOCS_HTML
from app.rag import answer, retrieve

app = FastAPI(
    title="校园知识库问答",
    version="0.1.0",
    description="本地文档检索增强问答：答案带出处，知识库里没有就拒答。",
    docs_url=None,          # 关掉自带英文 Swagger，/docs 换成中文页
    redoc_url="/redoc",
)


class AskIn(BaseModel):
    question: str = Field(..., min_length=1, description="要问的问题，不能为空")
    k: int = Field(4, ge=1, le=10, description="检索几段原文参与作答，1–10，默认 4")


class Hit(BaseModel):
    src: str = Field(..., description="chunk 来自哪个文档")
    score: float = Field(..., description="余弦相似度，越大越相关")
    text: str = Field(..., description="原文片段（截断到 200 字）")


class AskOut(BaseModel):
    answer: str = Field(..., description="模型答案，末尾带 [编号] 引用；拒答时是固定文案")
    sources: list[str] = Field(..., description="命中的来源文档名（去重）")
    hits: list[Hit] = Field(..., description="命中的原文片段及相似度")


@app.get("/health", summary="服务健康检查", description="返回知识库当前有多少文本块；ok=false 说明还没入库。")
def health():
    chunks = store.count()
    return {"ok": chunks > 0, "chunks": chunks}


@app.post("/ask", summary="提问", description="先检索本地知识库，再让模型只依据命中原文作答；资料里没有就拒答。",
          response_model=AskOut)
def ask(body: AskIn):
    return answer(body.question, k=body.k)
class RetrieveIn(BaseModel):
    query: str = Field(..., min_length=1, description="要检索的问题，不能为空")
    top_k: int = Field(4, ge=1, le=10, description="返回几段最相关原文，1–10，默认 4")


class RetrieveHit(BaseModel):
    text: str = Field(..., description="命中的原文片段")
    source: str = Field(..., description="片段来自哪个文档")
    score: float = Field(..., description="余弦相似度，越大越相关")


class RetrieveOut(BaseModel):
    status: str
    query: str
    top_k: int
    results: list[RetrieveHit] = Field(default_factory=list, description="命中的原文片段，按相似度降序")


@app.post("/retrieve", summary="纯检索",
          description="只做向量检索、不调用大模型，返回命中的原文片段。给 Agent 当知识库工具用。",
          response_model=RetrieveOut)
def retrieve_endpoint(body: RetrieveIn):
    hits = retrieve(body.query, k=body.top_k)
    return {
        "status": "ok",
        "query": body.query,
        "top_k": body.top_k,
        "results": [{"text": doc, "source": src, "score": round(score, 3)}
                    for doc, src, score in hits],
    }



@app.get("/docs", include_in_schema=False)
def docs_zh():
    return HTMLResponse(DOCS_HTML)


@app.get("/swagger", include_in_schema=False)
def swagger_en():
    return get_swagger_ui_html(openapi_url=app.openapi_url, title="Swagger UI（英文原版）")
