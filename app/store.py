"""极简向量库：numpy 矩阵 + npz 落盘。

为什么不用 Chroma？这台机器开着 Smart App Control，chromadb 依赖的
grpc cygrpc DLL 是未签名的，直接被系统拦下来。与其去关系统安全策略，
不如自己写 60 行余弦检索——对几千个 chunk 的规模，暴力检索完全够用，
还顺手把「向量库到底在干什么」搞清楚了。
"""
import json
import os

import numpy as np

DB_DIR = "db"
VEC_FILE = os.path.join(DB_DIR, "vectors.npz")
META_FILE = os.path.join(DB_DIR, "meta.json")


def save(vectors: np.ndarray, docs: list[str], srcs: list[str]) -> None:
    os.makedirs(DB_DIR, exist_ok=True)
    np.savez(VEC_FILE, vectors=vectors.astype(np.float32))
    with open(META_FILE, "w", encoding="utf-8") as f:
        json.dump({"docs": docs, "srcs": srcs}, f, ensure_ascii=False)


def load() -> tuple[np.ndarray, list[str], list[str]]:
    if not (os.path.exists(VEC_FILE) and os.path.exists(META_FILE)):
        raise FileNotFoundError("还没入库，先跑：python -m app.ingest")
    vectors = np.load(VEC_FILE)["vectors"]
    meta = json.load(open(META_FILE, encoding="utf-8"))
    return vectors, meta["docs"], meta["srcs"]


def count() -> int:
    try:
        return len(load()[1])
    except FileNotFoundError:
        return 0


def search(qvec: np.ndarray, k: int = 4) -> list[tuple[str, str, float]]:
    """返回 [(chunk, 来源, 相似度)]，按相似度降序。向量都已归一化，点积即余弦。"""
    vectors, docs, srcs = load()
    scores = vectors @ qvec.astype(np.float32)          # (N,)
    idx = np.argsort(-scores)[:k]
    return [(docs[i], srcs[i], float(scores[i])) for i in idx]
