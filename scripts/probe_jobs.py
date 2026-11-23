"""探查爬虫 CSV：列名、行数、学历/薪资分布，为建岗位知识库做决策。

用法：
    python scripts/probe_jobs.py --src "D:\\...\\assets\\post_data\\custom"
"""
import argparse
import csv
import glob
import os
import re
from collections import Counter

_ap = argparse.ArgumentParser(description="探查 BOSS 直聘爬虫导出的岗位 CSV")
_ap.add_argument("--src", required=True, help="CSV 所在目录（爬虫导出目录）")
SRC = _ap.parse_args().src

files = sorted(glob.glob(os.path.join(SRC, "*.csv")))
print(f"文件 {len(files)} 个")
rows, seen = [], set()
for f in files:
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            with open(f, encoding=enc, newline="") as fh:
                data = list(csv.DictReader(fh))
            break
        except UnicodeDecodeError:
            continue
    print(f"  {os.path.basename(f):<28} {len(data):>4} 行  enc={enc}")
    for r in data:
        key = r.get("link") or ""
        if key and key in seen:
            continue
        seen.add(key)
        rows.append(r)

print(f"\n去重后 {len(rows)} 条")
print("列名：", list(rows[0].keys()))

print("\n学历分布：", Counter(r.get("学历", "") for r in rows).most_common())
print("经验分布：", Counter(r.get("经验", "") for r in rows).most_common())
print("城市分布：", Counter(r.get("城市", "") for r in rows).most_common())


def salary_ceiling(s):
    m = re.findall(r"(\d+(?:\.\d+)?)", s or "")
    return float(m[-1]) if m else 0.0


top = sorted(rows, key=lambda r: salary_ceiling(r.get("薪资", "")), reverse=True)[:5]
print("\n薪资上限最高的 5 条：")
for r in top:
    print(f"  {r.get('薪资','?'):>12} | {r.get('学历','?'):<6} | {r.get('公司','?')[:14]:<14} | {r.get('职位','?')[:24]}")

body_len = [len(r.get("岗位要求和职责", "") or "") for r in rows]
print(f"\n职责字数：最短 {min(body_len)} / 中位 {sorted(body_len)[len(body_len)//2]} / 最长 {max(body_len)}")
print("空职责条数：", sum(1 for r in rows if not (r.get("岗位要求和职责") or "").strip()))
