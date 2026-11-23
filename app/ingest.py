"""把 data/docs 下的文档切块、向量化、写进本地向量库（app/store.py）。

用法：
    python -m app.ingest              # 入库（会清空重建）
    python -m app.ingest --append     # 追加（保留已入库的内容）
"""
import argparse
import glob
import os
import sys

from app import config  # noqa: F401  必须在 huggingface 相关库之前导入

from docx import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

from app import store

EMBED = "BAAI/bge-small-zh-v1.5"


def read_file(p: str) -> str:
    low = p.lower()
    if low.endswith(".pdf"):
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(p).pages)
    if low.endswith(".docx"):
        return "\n".join(par.text for par in Document(p).paragraphs)
    return open(p, encoding="utf-8", errors="ignore").read()


def main(docs_dir: str = "data/docs", append: bool = False):
    model = SentenceTransformer(EMBED)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=400,
        chunk_overlap=60,
        separators=["\n\n", "\n", "。", "！", "？", "；", " ", ""],
    )

    files = [
        p for p in glob.glob(os.path.join(docs_dir, "**", "*.*"), recursive=True)
        if p.lower().endswith((".pdf", ".docx", ".md", ".txt"))
    ]
    if not files:
        sys.exit("data/docs 里没有可入库的文件")

    texts, srcs = [], []
    if append:
        try:
            _, texts, srcs = store.load()
            print(f"追加模式：已有 {len(texts)} 块")
        except FileNotFoundError:
            pass

    for p in sorted(files):
        src = os.path.basename(p)
        body = read_file(p)
        if not body.strip():
            print(f"跳过空文件：{src}")
            continue
        kept = 0
        for chunk in splitter.split_text(body):
            chunk = chunk.strip()
            if len(chunk) < 30:          # 太碎的块没有检索价值
                continue
            texts.append(chunk)
            srcs.append(src)
            kept += 1
        print(f"{src}: {len(body)} 字 -> {kept} 块")

    if not texts:
        sys.exit("切块后没有任何内容，检查文档是否为空")

    vecs = model.encode(texts, normalize_embeddings=True, batch_size=32,
                        show_progress_bar=False)
    store.save(vecs, texts, srcs)
    print(f"入库完成：{len(texts)} 块，来自 {len(set(srcs))} 个文件 -> {store.DB_DIR}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", default="data/docs")
    ap.add_argument("--append", action="store_true", help="不清空，追加")
    a = ap.parse_args()
    main(a.docs, a.append)
