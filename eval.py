"""评测脚本。

两级指标：
  1. hit@4（默认）：期望文档是否被检索进前 4 —— 不看模型，只测检索层，秒出结果、不花 token。
  2. 拒答准确率（--full）：对负样本真的调一次模型，看它有没有老老实实说「没有提到」。
     这个必须跑 --full 才有，因为拒答是模型行为，不是检索行为。

用法：
    python eval.py                              # 只算 hit@4（校园知识库那 20 题）
    python eval.py --full                       # 顺便测 3 条负样本的拒答表现（会调 API）
    python eval.py --eval-file data/eval_jobs.jsonl   # 换一套题（岗位知识库）
"""
import argparse
import json
import os

from app.rag import answer, retrieve

EVAL_FILE = os.path.join("data", "eval.jsonl")
REFUSAL_MARKS = ("知识库里没有找到", "资料中没有提到", "没有提到")


def is_refusal(text: str) -> bool:
    return any(m in text for m in REFUSAL_MARKS)


def main(full: bool = False, eval_file: str = EVAL_FILE):
    rows = [json.loads(line) for line in open(eval_file, encoding="utf-8") if line.strip()]
    hit, hit1, scored, neg_total, neg_ok = 0, 0, 0, 0, 0
    rr_sum = 0.0

    for r in rows:
        srcs = [s for _, s, _ in retrieve(r["question"], k=4)]
        expect = r["expect_src"]

        if expect == "__none__":                 # 负样本
            neg_total += 1
            if not full:
                print(f"· 负样本（未测模型）：{r['question']}")
                continue
            out = answer(r["question"])
            ok = is_refusal(out["answer"])
            neg_ok += 1 if ok else 0
            print(("✅" if ok else "❌"), "负样本:", r["question"], "->", out["answer"][:40])
            continue

        scored += 1
        rank = srcs.index(expect) + 1 if expect in srcs else None
        ok = rank is not None
        hit += 1 if ok else 0
        hit1 += 1 if rank == 1 else 0
        rr_sum += 1.0 / rank if rank else 0.0
        tail = f"（第 {rank} 位）" if rank else ""
        print(("✅" if ok else "❌"), r["question"], "-> 期望:", expect, tail, "| 命中:", srcs)

    if scored:
        print(f"\nhit@4 = {hit}/{scored} = {hit / scored:.1%}")
        print(f"hit@1 = {hit1}/{scored} = {hit1 / scored:.1%}")
        print(f"MRR   = {rr_sum / scored:.3f}")
    else:
        print("无正样本")
    if full:
        print(f"拒答准确率 = {neg_ok}/{neg_total} = {neg_ok / neg_total:.1%}")
    else:
        print(f"（另有 {neg_total} 条负样本，加 --full 可测模型拒答表现）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="顺便测负样本的拒答表现（调 API）")
    ap.add_argument("--eval-file", default=EVAL_FILE, help="题库文件，默认 data/eval.jsonl")
    a = ap.parse_args()
    main(a.full, a.eval_file)
