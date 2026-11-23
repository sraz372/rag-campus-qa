"""检索 + 生成：把问题向量化 -> 本地余弦检索 top-k -> 阈值过滤 -> 拼 prompt 调 DeepSeek。"""
import os
from functools import lru_cache

from app import config  # noqa: F401  必须在 huggingface 相关库之前导入

import numpy as np
from openai import OpenAI
from sentence_transformers import SentenceTransformer

from app import store

EMBED = "BAAI/bge-small-zh-v1.5"
MIN_SCORE = 0.35          # 低于这个相似度就判定「知识库里没有」


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    return SentenceTransformer(EMBED)


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError("没有设置 DEEPSEEK_API_KEY（写在 .env 里）")
    return OpenAI(api_key=key, base_url="https://api.deepseek.com/v1")


def embed(text: str) -> np.ndarray:
    return _model().encode([text], normalize_embeddings=True)[0]


def retrieve(q: str, k: int = 4) -> list[tuple[str, str, float]]:
    """返回 [(chunk, 来源文件名, 相似度)]，按相似度降序。"""
    return store.search(embed(q), k=k)


def answer(q: str, k: int = 4, min_score: float = MIN_SCORE) -> dict:
    hits = [h for h in retrieve(q, k) if h[2] >= min_score]
    if not hits:
        return {"answer": "知识库里没有找到相关内容。", "sources": [], "hits": []}

    ctx = "\n\n".join(f"[{i}]（来源：{src}）\n{doc}"
                      for i, (doc, src, _) in enumerate(hits, 1))
    prompt = (
        "只根据下面的资料回答问题；资料里没有的，就回答「资料中没有提到」。\n"
        "回答要简洁，末尾用 [编号] 标出引用了哪几段。\n\n"
        f"{ctx}\n\n问题：{q}"
    )
    resp = _client().chat.completions.create(
        model="deepseek-chat",
        temperature=0.2,
        messages=[{"role": "user", "content": prompt}],
    )
    return {
        "answer": resp.choices[0].message.content,
        "sources": sorted({s for _, s, _ in hits}),
        "hits": [{"src": s, "score": round(sc, 3), "text": d[:200]} for d, s, sc in hits],
    }


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "请假需要提前几天申请？"
    out = answer(q)
    print("问题：", q)
    print("回答：", out["answer"])
    for h in out["hits"]:
        print(f"  [{h['score']}] {h['src']}: {h['text'][:60]}...")
