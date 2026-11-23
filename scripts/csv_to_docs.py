"""把 BOSS 直聘爬下来的岗位 CSV 变成 RAG 知识库文档。

产出两类文档（都写进 data/docs/ 下，ingest 会自动收录）：
  jobs/         —— 按「岗位方向 × 城市」聚合的岗位清单，适合问分布类问题
                   （「重庆的 AI 应用开发岗多少钱」「数据标注要求什么技能」）
  jobs_detail/  —— 单个岗位的完整 JD，只挑学历门槛够（大专/学历不限/中专）
                   且职责写得够详细的岗位，适合问细节类问题

数据清洗原则（都会在 README 里写清楚）：
1. 按 link 去重（同一岗位会在多个关键词/城市搜索里重复出现）；
2. 去掉 HR 姓名、公司内网地址、经纬度、活跃度这类与岗位内容无关且涉及个人信息
   的字段——只保留公司名、岗位名、薪资、学历、技能这类公开信息；
3. 滤掉直播/日结/宝妈这类与「AI·数据·开发」无关的引流岗；
4. 只保留职责 ≥ 120 字的岗位，太短的 JD 没有检索价值。

用法：
    python scripts/csv_to_docs.py --src "D:\\...\\assets\\post_data\\custom" --out data/docs
"""
import argparse
import csv
import glob
import os
import re
import statistics
from collections import Counter

# 学历门槛：面向大专在读，这三类才算「能投」
DEGREE_OK = ("大专", "学历不限", "中专/中技")
# 引流/无关岗位过滤
SPAM_WORDS = ("直播", "主播", "日结", "宝妈", "零费用", "包吃住", "普工", "操作工", "保安")
# 输出里要剔除的字段（个人信息 / 无检索价值）
DROP_FIELDS = {"link", "HR姓名", "HR在线", "HR活跃度", "HR职位", "HR公司",
               "位置", "地址", "已失效", "代招", "source_file"}
MIN_BODY = 120
MAX_DETAIL_DOCS = 40

# 相关性校验：BOSS 搜索页底部会混进「猜你喜欢」的无关岗位（司机、测量员、销售…），
# 而且正文里偶然出现「数据分析」「图像」「SQL」这种词太常见（厨师长讲成本分析、
# 彩超讲图像采集、渗透讲 SQL 注入），所以关键词只认**职位名**，再看**行业**兜底。
DIRECTION_KEYS = {
    "AI应用开发": ("ai", "大模型", "llm", "算法", "智能体", "应用开发", "agent", "rag"),
    "AI短剧": ("短剧", "漫剧"),
    "AI训练师": ("训练师", "标注"),
    "Python": ("python", "后端", "后端开发"),
    "内容审核": ("审核",),
    "数据分析": ("数据分析", "分析师", "数据专员", "bi", "报表"),
    "数据标注": ("标注",),
    "目标检测": ("目标检测", "视觉", "图像算法", "算法", "模型"),
    "算法工程师": ("算法",),
    "软件测试": ("测试", "qa"),
}
# 行业白名单：岗位所在行业必须是这几类，餐饮/医疗/建筑/汽车这类直接踢掉
FIELD_OK = ("互联网", "计算机", "人工智能", "大数据", "企业服务", "通信", "网络设备",
            "游戏", "电子商务", "电子", "在线教育", "IT", "软件")
# 职位名里的非技术岗（销售、顾问、客服、技师…）一律不收
TITLE_BAD = ("销售", "顾问", "客服", "厨师", "司机", "维修", "机修", "技师", "彩超",
             "口腔", "餐饮", "房产", "中介", "渗透", "红队", "测量", "主播", "招商",
             "店长", "快递", "外卖", "保安", "普工", "学徒", "运营")


def read_csvs(src: str) -> list[dict]:
    rows, seen = [], set()
    for f in sorted(glob.glob(os.path.join(src, "*.csv"))):
        for enc in ("utf-8-sig", "gbk", "utf-8"):
            try:
                with open(f, encoding=enc, newline="") as fh:
                    data = list(csv.DictReader(fh))
                break
            except UnicodeDecodeError:
                data = []
                continue
        direction = os.path.basename(f).split("_")[0]
        for r in data:
            link = (r.get("link") or "").strip()
            if not link or link in seen:
                continue
            seen.add(link)
            body = (r.get("岗位要求和职责") or "").strip()
            if len(body) < MIN_BODY:
                continue
            title = (r.get("职位") or "").strip()
            if any(w in title or w in body for w in SPAM_WORDS):
                continue
            if any(w in title for w in TITLE_BAD):
                continue                 # 销售/顾问/客服/技师这类非技术岗
            if FIELD_OK and not any(f in (r.get("领域") or "") for f in FIELD_OK):
                continue                 # 行业不对（餐饮、医疗、建筑…）
            keys = DIRECTION_KEYS.get(direction, ())
            if keys and not any(k in title.lower() for k in keys):
                continue                 # 职位名跟本方向对不上，丢掉
            r["_direction"] = direction
            r["_body"] = body
            rows.append(r)
    return rows


def salary_k(s: str) -> tuple[float, float]:
    """把「6-10K·13薪」「150元/天」解析成 (下限, 上限)，单位 K。"""
    s = s or ""
    if "元/天" in s:
        return (0.0, 0.0)
    nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", s)]
    if len(nums) >= 2:
        return nums[0], nums[1]
    if len(nums) == 1:
        return nums[0], nums[0]
    return 0.0, 0.0


def safe_name(s: str, limit: int = 60) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', "-", s).strip(" -.")
    return s[:limit] or "未命名"


def build_group_docs(rows: list[dict], out_dir: str) -> int:
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        groups.setdefault((r["_direction"], r.get("城市", "")), []).append(r)

    written = 0
    for (direction, city), items in sorted(groups.items()):
        if len(items) < 5:
            continue                     # 样本太少的组不出汇总文档
        ceilings = [salary_k(i.get("薪资", ""))[1] for i in items]
        ceilings = [c for c in ceilings if c > 0]
        degrees = Counter(i.get("学历", "") for i in items)
        skills = Counter()
        for i in items:
            for t in re.split(r"[\s,，、/]+", i.get("技能标签", "") or ""):
                if len(t) >= 2:
                    skills[t] += 1

        lines = [
            f"# {city} · {direction} 岗位汇总",
            "",
            f"共 {len(items)} 个在招岗位（采集于 2026-11-22，来源 BOSS 直聘公开搜索页）。",
            "",
            "## 概况",
            "",
            f"- 薪资上限中位数：{statistics.median(ceilings):.1f}K" if ceilings else "- 薪资：以面议为主",
            f"- 薪资上限区间：{min(ceilings):.0f}K – {max(ceilings):.0f}K" if ceilings else "",
            "- 学历要求分布：" + "、".join(f"{k} {v} 个" for k, v in degrees.most_common()),
            "- 经验要求：全部为「经验不限」",
            "",
            "## 岗位清单",
            "",
            "| 公司 | 岗位 | 薪资 | 学历 | 规模 | 区域 |",
            "|---|---|---|---|---|---|",
        ]
        for i in sorted(items, key=lambda x: -salary_k(x.get("薪资", ""))[1]):
            lines.append(
                f"| {i.get('公司','')} | {i.get('职位','')} | {i.get('薪资','')} | "
                f"{i.get('学历','')} | {i.get('规模','')} | {i.get('区域','')} |"
            )
        if skills:
            lines += ["", "## 技能关键词出现次数", "",
                      "、".join(f"{k}（{v}）" for k, v in skills.most_common(12))]
        lines += ["", "## 备注", "",
                  "薪资为招聘页展示的区间，单位 K/月；「学历不限」表示不限学历，"
                  "「大专」表示最低大专。以上均为公开岗位信息，不含任何求职者个人信息。"]

        path = os.path.join(out_dir, "jobs", f"{safe_name(direction)}_{safe_name(city)}.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(x for x in lines if x is not None) + "\n")
        written += 1
    return written


def build_detail_docs(rows: list[dict], out_dir: str) -> int:
    cands = [r for r in rows
             if r.get("学历", "") in DEGREE_OK
             and len(r["_body"]) >= 200
             and salary_k(r.get("薪资", ""))[1] >= 5]
    cands.sort(key=lambda r: -salary_k(r.get("薪资", ""))[1])

    # 按薪资降序取前 N，但保证每个方向都有代表，避免全是同一个关键词
    picked, per_dir = [], Counter()
    for r in cands:
        d = r["_direction"]
        if per_dir[d] >= 6:
            continue
        picked.append(r)
        per_dir[d] += 1
        if len(picked) >= MAX_DETAIL_DOCS:
            break

    for r in picked:
        company = r.get("公司", "")
        lines = [
            f"# {company} · {r.get('职位','')}",
            "",
            f"- 城市：{r.get('城市','')} {r.get('区域','')} {r.get('商圈','')}",
            f"- 薪资：{r.get('薪资','')}",
            f"- 学历：{r.get('学历','')}　经验：{r.get('经验','')}",
            f"- 公司规模：{r.get('规模','')}　行业：{r.get('领域','')}　性质：{r.get('性质','')}",
        ]
        if r.get("技能标签"):
            lines.append(f"- 技能标签：{r.get('技能标签')}")
        if r.get("福利标签"):
            lines.append(f"- 福利：{r.get('福利标签')}")
        lines += ["", "## 岗位要求与职责", "", r["_body"]]
        info = (r.get("公司信息") or "").strip()
        if info:
            lines += ["", "## 公司简介", "", info[:600]]

        path = os.path.join(out_dir, "jobs_detail",
                            f"{safe_name(r.get('城市',''))}-{safe_name(company, 20)}-{safe_name(r.get('职位',''), 24)}.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return len(picked)


def main(src: str, out: str):
    rows = read_csvs(src)
    print(f"清洗后可用岗位：{len(rows)} 条")
    if not rows:
        raise SystemExit("没有可用数据，检查 --src 路径")

    # 先清掉上次生成的 md，避免规则收紧后旧文件残留
    for sub in ("jobs", "jobs_detail"):
        for old in glob.glob(os.path.join(out, sub, "*.md")):
            os.remove(old)

    g = build_group_docs(rows, out)
    d = build_detail_docs(rows, out)
    total = sum(len(open(os.path.join(dp, f), encoding="utf-8").read())
                for dp, _, fs in os.walk(os.path.join(out, "jobs")) for f in fs)
    print(f"生成汇总文档 {g} 篇（jobs/，约 {total} 字）")
    print(f"生成岗位详情 {d} 篇（jobs_detail/）")
    print(f"输出目录：{os.path.abspath(out)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="爬虫 CSV 所在目录")
    ap.add_argument("--out", default="data/docs", help="输出到 data/docs 下")
    a = ap.parse_args()
    main(a.src, a.out)
