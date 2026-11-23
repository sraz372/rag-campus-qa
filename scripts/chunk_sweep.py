"""切块参数对比：不同 chunk_size / overlap 下检索指标怎么变。

只测检索层（不调大模型、不花 token），指标与本项目 eval.py 同口径：
hit@4 / hit@1 / MRR。两套题库分别跑：校园题库 + 岗位题库。

用法：
    python scripts/chunk_sweep.py
    python scripts/chunk_sweep.py --configs 300/60,400/60,600/100

注意：脚本会反复重建 db/，跑完会按 400/60 重新入库恢复原状。
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import config  # noqa: F401  必须在 HF 相关库之前导入

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

from app import store
from app.ingest import EMBED, read_file

EVAL_FILES = [("校园题库", os.path.join("data", "eval.jsonl")),
              ("岗位题库", os.path.join("data", "eval_jobs.jsonl"))]
SEPARATORS = ["\n\n", "\n", "。", "！", "？", "；", " ", ""]
MIN_CHUNK = 30


def build(model, size, overlap, docs_dir="data/docs"):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size, chunk_overlap=overlap, separators=SEPARATORS)
    texts, srcs = [], []
    for p in sorted(glob.glob(os.path.join(docs_dir, "**", "*.*"), recursive=True)):
        if not p.lower().endswith((".pdf", ".docx", ".md", ".txt")):
            continue
        body = read_file(p)
        if not body.strip():
            continue
        for chunk in splitter.split_text(body):
            chunk = chunk.strip()
            if len(chunk) < MIN_CHUNK:
                continue
            texts.append(chunk)
            srcs.append(os.path.basename(p))
    vecs = model.encode(texts, normalize_embeddings=True, batch_size=32,
                        show_progress_bar=False)
    store.save(vecs, texts, srcs)
    return len(texts)


def metrics(model, texts, srcs, vectors, eval_file, k=4):
    rows = [json.loads(x) for x in open(eval_file, encoding="utf-8") if x.strip()]
    pos = [r for r in rows if r.get("expect_src") != "__none__"]
    hit4 = hit1 = 0
    rr = 0.0
    for r in pos:
        qv = model.encode([r["question"]], normalize_embeddings=True)[0]
        scores = vectors @ qv
        order = np.argsort(-scores)[:k]
        got = [srcs[i] for i in order]
        exp = r["expect_src"]
        if exp in got:
            hit4 += 1
            rank = got.index(exp) + 1
            rr += 1.0 / rank
            if rank == 1:
                hit1 += 1
    n = max(1, len(pos))
    return hit4 / n, hit1 / n, rr / n, len(pos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="200/40,300/60,400/60,600/100,800/150")
    a = ap.parse_args()

    model = SentenceTransformer(EMBED)
    print("模型：%s\n" % EMBED)

    rows = []
    for spec in a.configs.split(","):
        size, overlap = [int(x) for x in spec.strip().split("/")]
        nchunk = build(model, size, overlap)
        vectors, texts, srcs = store.load()
        line = {"size": size, "overlap": overlap, "chunks": nchunk}
        for name, f in EVAL_FILES:
            h4, h1, mrr, n = metrics(model, texts, srcs, vectors, f)
            line[name] = (h4, h1, mrr, n)
        rows.append(line)
        print("%4d/%-3d  %3d 块 | 校园 hit@4 %.1f%% hit@1 %.1f%% MRR %.3f | "
              "岗位 hit@4 %.1f%% hit@1 %.1f%% MRR %.3f"
              % (size, overlap, nchunk,
                 line["校园题库"][0] * 100, line["校园题库"][1] * 100, line["校园题库"][2],
                 line["岗位题库"][0] * 100, line["岗位题库"][1] * 100, line["岗位题库"][2]))

    print("\n恢复默认 400/60 …")
    build(model, 400, 60)
    print("完成，db/ 已恢复为 400/60")


if __name__ == "__main__":
    main()
