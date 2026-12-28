#!/usr/bin/env python3
"""刷新 data.json：抓 GitHub 公开数据，不需要任何账号。

用法：
  python3 scripts/update-data.py

可选：设置环境变量 GITHUB_TOKEN 可以提高 GitHub API 限额
（不设也能跑，只是慢一些：未认证搜索接口每分钟 10 次，
抓一万多个项目大约要 20 分钟；带 token 约 7 分钟）。
  GITHUB_TOKEN=你的token python3 scripts/update-data.py

抓什么：
  - 今日热榜：github.com/trending 当日榜前 20
  - 最新开源：最近 7 天新建、星星最多的前 20
  - 项目库：5000 星以上全部项目（约一万三千个）。
    GitHub 搜索接口一次最多返回 1000 条，所以按星星区间
    分段抓：区间里超过 950 个就对半拆，直到每段能抓全。
  - 稀缺行业补充：本地生活/门店这类行业在 5000 星以上很少，
    抓完后哪个行业不足 200 个，就按行业关键词补抓
    100 星以上的头部项目（只补到 200 个为止）。
  - 今日最值得分享 TOP5：从热榜+最新里按规则打分选 5 个（避坑的不选）

判断规则（能卖钱/纯分享/避坑）是写在下面的粗规则，只作选题参考，
不是保证。协议能不能商用以各仓库 LICENSE 为准。
大白话说明：如果 data/overrides.json 里有人工/AI 写好的说明就用它，
没有就先用项目自己的英文介绍顶着，欢迎自己补。
"""
import json, os, re, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ.get("GITHUB_TOKEN", "")
MIN_STARS = 5000          # 项目库门槛：5000 星以上全量
SEGMENT_MAX = 950         # 搜索接口上限 1000，留一点余量
INDUSTRY_FLOOR = 200      # 行业不足这个数就低门槛补充

INDUSTRY_QUERIES = {
    "本地生活/门店": "topic:point-of-sale OR restaurant OR hotel booking OR salon",
    "财务/记账": "accounting OR invoicing OR budgeting OR personal finance",
    "医疗健康": "health OR medical OR fitness OR hospital",
    "找工作/职场": "resume OR job search OR interview OR career",
    "教育/学习": "education OR learning platform OR flashcards OR courses",
    "电商/跨境": "ecommerce OR crm OR shopify OR customer support OR storefront",
    "内容创作/自媒体": "video editor OR content creation OR social media OR blogging",
    "其他/新奇": "topic:game",
    "软件开发": "topic:devops",
    "AI工具": "ai agent OR llm OR chatbot OR ai assistant",
}

AVOID_WORDS = ["jailbreak", "nsfw", "porn", "crack", "keygen", "bypass paywall",
               "破解", "破甲", "盗版", "刷量", "防封", "cheat engine",
               "aimbot", "wallhack", "bypass login", "account generator",
               "kms activator", "windows activator", "office activator", "激活工具"]
# 清单/文档/教程类：适合纯分享，单独收费难
LIST_WORDS = ["awesome list", "awesome-", "curated list", "roadmap",
              "interview questions", "cheatsheet", "cheat sheet", "tutorial",
              "learn ", "course", "book", "guide to", "collection of",
              "prompt collection", "prompts for"]
SELL_WORDS = ["crm", "ecommerce", "e-commerce", "shop", "store", "pos",
              "point of sale", "restaurant", "hotel", "booking", "invoic",
              "accounting", "customer support", "helpdesk", "erp", "saas",
              "self-hosted", "self host", "商城", "客服", "收银", "记账",
              "inventory", "warehouse", "payroll", "hrms", "point-of-sale",
              "ticketing", "reservation", "clinic management",
              "school management", "learning management", "lms"]


def fetch(url, retries=5):
    """带限流退避的 GET：403/429 时按 GitHub 给的重置时间等，不硬刷。"""
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-open-source-library",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read().decode("utf-8", "replace")
                remaining = r.headers.get("X-RateLimit-Remaining")
                reset = r.headers.get("X-RateLimit-Reset")
                if remaining is not None and int(remaining) <= 1 and reset:
                    wait = max(0, int(reset) - int(time.time())) + 2
                    if wait > 0:
                        print(f"  限额快用完了，等 {wait} 秒…")
                        time.sleep(wait)
                return body
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < retries - 1:
                retry_after = e.headers.get("Retry-After")
                reset = e.headers.get("X-RateLimit-Reset")
                if retry_after:
                    wait = int(retry_after) + 2
                elif reset:
                    wait = max(5, int(reset) - int(time.time())) + 2
                else:
                    wait = 60
                print(f"  被限流（{e.code}），等 {wait} 秒再试…")
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise


def search_page(query, page=1, per_page=100):
    q = urllib.parse.quote(query)
    data = json.loads(fetch(
        f"https://api.github.com/search/repositories?q={q}"
        f"&sort=stars&order=desc&per_page={per_page}&page={page}"))
    return data


def search(query, per_page=60):
    return search_page(query, 1, per_page).get("items", [])


def fetch_star_segment(lo, hi, out, seen):
    """抓 stars 在 [lo, hi] 的全部项目；超过上限就对半拆区间。"""
    query = f"stars:{lo}..{hi}" if hi else f"stars:>={lo}"
    first = search_page(query, 1, 100)
    total = first.get("total_count", 0)
    if total > SEGMENT_MAX and hi and hi > lo:
        mid = (lo + hi) // 2
        print(f"  区间 {lo}..{hi} 有 {total} 个，拆成 {lo}..{mid} 和 {mid+1}..{hi}")
        fetch_star_segment(lo, mid, out, seen)
        fetch_star_segment(mid + 1, hi, out, seen)
        return
    pages = (min(total, 1000) + 99) // 100
    items = first.get("items", [])
    for page in range(2, pages + 1):
        items += search_page(query, page, 100).get("items", [])
    n = 0
    for repo in items:
        if repo["full_name"] in seen:
            continue
        seen.add(repo["full_name"])
        out.append(repo)
        n += 1
    print(f"  区间 {lo}..{hi or '∞'}：共 {total} 个，收 {n} 个（累计 {len(out)}）")


def _hit(words, text):
    for w in words:
        if len(w) <= 4 and w.isascii() and w.replace("-", "").isalnum():
            if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text):
                return True
        elif w in text:
            return True
    return False


def verdict(repo):
    text = ((repo.get("description") or "") + " " +
            " ".join(repo.get("topics") or []) + " " +
            repo.get("name", "")).lower()
    lic = ((repo.get("license") or {}).get("spdx_id") or "")
    if _hit(AVOID_WORDS, text):
        return "避坑", "名字或介绍里带绕过限制/成人/破解这类词，碰了容易封号，别拿来带货。"
    if "NC" in lic.upper() and "CC" in lic.upper():
        return "纯分享", "非商用协议，不能拿来赚钱，适合纯分享。"
    if _hit(LIST_WORDS, text):
        return "纯分享", "清单/教程/资料类，适合分享涨粉，单独拿去收费比较难。"
    if _hit(SELL_WORDS, text):
        return "变现文案", "有明确的商家/团队付费场景，能装给客户收部署、培训、维护费；卖之前先看清协议。"
    if not lic or lic == "NOASSERTION":
        return "纯分享", "协议没标注清楚，商用前必须先看仓库 LICENSE；更适合纯分享。"
    return "纯分享", "更适合分享涨粉或自己用，单独拿去收费比较难。"


def normalize(repo, industry=None, rank=None, stars_today=None):
    v, reason = verdict(repo)
    row = {
        "fullName": repo["full_name"],
        "url": repo["html_url"],
        "description": re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "", repo.get("description") or "")[:300],
        "plain": "",
        "industry": industry,
        "verdict": v,
        "verdictReason": reason,
        "stars": repo.get("stargazers_count"),
        "forks": repo.get("forks_count"),
        "language": repo.get("language"),
        "license": (repo.get("license") or {}).get("spdx_id"),
        "topics": (repo.get("topics") or [])[:8],
        "createdAt": repo.get("created_at"),
        "pushedAt": repo.get("pushed_at"),
    }
    if rank is not None:
        row["rank"] = rank
    if stars_today is not None:
        row["starsToday"] = stars_today
    return row


def trending():
    """抓 github.com/trending 当日榜，返回 [(full_name, stars_today)]。"""
    html = fetch("https://github.com/trending?since=daily")
    out = []
    for block in re.findall(r'<article class="Box-row">(.*?)</article>', html, re.S):
        m = re.search(r'href="/([\w.-]+/[\w.-]+)"', block)
        if not m:
            continue
        s = re.search(r'([\d,]+)\s+stars today', block)
        out.append((m.group(1), int(s.group(1).replace(",", "")) if s else None))
        if len(out) >= 20:
            break
    return out


def repo_detail(full_name):
    return json.loads(fetch(f"https://api.github.com/repos/{full_name}"))


# 行业分类：按「谁会为它付钱」分，只归一个。顺序有讲究：
# 先认商家场景（电商/财务/医疗/门店），再认人群（职场/教育），
# 再认内容和 AI，最后剩下的大多是开发工具。
CLASSIFY_RULES = [
    ("电商/跨境", ["ecommerce", "e-commerce", "crm", "shopify", "storefront",
                   "customer support", "helpdesk", "online store", "shopping",
                   "marketplace", "woocommerce", "magento", "checkout"]),
    ("财务/记账", ["accounting", "invoic", "budget", "personal finance",
                   "ledger", "bookkeeping", "payroll", "expense track",
                   "stock market", "trading bot", "cryptocurrency wallet"]),
    ("医疗健康", ["medical", "healthcare", "hospital", "patient", "clinic",
                   "fitness", "workout", "disease", "covid", "mental health",
                   "electronic health", "dicom", "bioinformatics"]),
    ("本地生活/门店", ["point of sale", "point-of-sale", "restaurant",
                       "hotel management", "booking system", "reservation",
                       "salon", "barber", "property management", "real estate"]),
    ("找工作/职场", ["resume", "job search", "job board", "interview prep",
                      "career", "hiring", "recruitment", "cv builder",
                      "面试", "求职", "简历"]),
    ("教育/学习", ["education", "learning platform", "flashcard",
                    "online course", "student", "school", "mooc", "quiz",
                    "language learning", "spaced repetition", "tutorial",
                    "algorithms", "algorithm", "curriculum", "roadmap",
                    "study plan", "入门", "教程", "学习", "算法", "教材",
                    "programming books", "learn to code", "lessons"]),
    ("内容创作/自媒体", ["video editor", "video editing", "blogging", "blog",
                          "social media", "content creat", "podcast",
                          "photo editor", "image editor", "streaming",
                          "youtube", "music production", "drawing", "painting",
                          "screen recording", "subtitle"]),
    ("AI工具", ["llm", "chatbot", "gpt", "machine learning", "deep learning",
                "ai agent", "artificial intelligence", "neural network",
                "computer vision", "natural language", "diffusion",
                "large language model", "rag", "ai assistant", "openai",
                "agent-skills", "ai-agents", "coding agent", "claude",
                "stable diffusion", "transformers", "ai ", " ai", "agent"]),
    ("软件开发", ["developer", "framework", "devops", "database", "compiler",
                  "programming", "api", "sdk", "library", "toolkit",
                  "operating system", "terminal", "editor", "ide", "kernel",
                  "javascript", "typescript", "python", "react", "vue",
                  "docker", "kubernetes", "cli", "linux", "android", "ios",
                  "css", "git", "rust", "golang", "java", "nodejs", "php",
                  "swift", "flutter", "electron", "security", "utilities",
                  "templates", "proxy", "client", "server", "web app",
                  "desktop app", "cross-platform", "组件", "框架"]),
]


def classify(repo):
    text = ((repo.get("description") or "") + " " +
            " ".join(repo.get("topics") or [])).lower()
    # 清单/游戏类先归其他/新奇，避免被语言名带进软件开发
    if _hit(["awesome", "awesome-list", "game", "games", "游戏"], text):
        # 但明确的商家/AI 场景优先
        for ind, words in CLASSIFY_RULES[:8]:
            if _hit(words, text):
                return ind
        return "其他/新奇"
    for ind, words in CLASSIFY_RULES:
        if _hit(words, text):
            return ind
    return "其他/新奇"


def main():
    overrides = {}
    ov_path = os.path.join(ROOT, "data", "overrides.json")
    if os.path.exists(ov_path):
        overrides = json.load(open(ov_path, encoding="utf-8"))

    def apply_overrides(rows):
        for r in rows:
            o = overrides.get(r["fullName"])
            if o:
                r.update({k: v for k, v in o.items() if v})
        return rows

    print("抓今日热榜…")
    trend_rows = []
    for i, (name, today) in enumerate(trending(), 1):
        try:
            repo = repo_detail(name)
        except Exception as e:
            print(f"  跳过 {name}: {e}")
            continue
        trend_rows.append(normalize(repo, classify(repo), rank=i, stars_today=today))
        time.sleep(0.3)

    print("抓最新开源…")
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    latest_rows = [normalize(r, classify(r), rank=i)
                   for i, r in enumerate(search(f"created:>{since}", 20), 1)]

    print(f"抓项目库（{MIN_STARS} 星以上全量，按星星区间分段）…")
    raw, seen = [], set()
    # 先粗分几段，段内超限会自动再拆
    for lo, hi in [(5000, 6000), (6001, 8000), (8001, 10000),
                   (10001, 15000), (15001, 25000), (25001, 50000),
                   (50001, 1000000)]:
        fetch_star_segment(lo, hi, raw, seen)
    library = [normalize(r, classify(r)) for r in raw]

    # 稀缺行业补充：不足 INDUSTRY_FLOOR 的行业，低门槛补头部项目
    from collections import Counter
    counts = Counter(r["industry"] for r in library)
    for ind, query in INDUSTRY_QUERIES.items():
        if counts.get(ind, 0) >= INDUSTRY_FLOOR:
            continue
        need = INDUSTRY_FLOOR - counts.get(ind, 0)
        print(f"补充 {ind}（现有 {counts.get(ind, 0)}，补 {need} 个）…")
        try:
            rows = search(f"({query}) stars:100..{MIN_STARS - 1}", 100)
        except Exception as e:
            print(f"  补充失败，跳过：{e}")
            continue
        n = 0
        for repo in rows:
            if n >= need:
                break
            if repo["full_name"] in seen:
                continue
            seen.add(repo["full_name"])
            library.append(normalize(repo, ind))
            n += 1
        print(f"  {ind} 补了 {n} 个")

    library.sort(key=lambda r: -(r["stars"] or 0))

    # 今日最值得分享 TOP5：热榜+最新里打分，避坑不选
    def pick_score(r):
        s = (r.get("starsToday") or 0) / 50 + min(20, (r["stars"] or 0) / 5000)
        if r["verdict"] == "变现文案":
            s += 10
        return s
    cand = [r for r in trend_rows + latest_rows if r["verdict"] != "避坑"]
    cand.sort(key=pick_score, reverse=True)
    picks, used = [], set()
    for r in cand:
        if r["fullName"] in used:
            continue
        used.add(r["fullName"])
        p = dict(r)
        bits = []
        if r.get("rank"):
            bits.append(f"榜单第 {r['rank']} 名")
        if r.get("starsToday"):
            bits.append(f"今天涨了 {r['starsToday']:,} 星")
        bits.append("判断能卖钱" if r["verdict"] == "变现文案" else "适合纯分享")
        p["reason"] = " · ".join(bits)
        picks.append(p)
        if len(picks) >= 5:
            break

    data = {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "libraryNote": f"{MIN_STARS} 星以上全量 + 稀缺行业低门槛补充，"
                       f"共 {len(library):,} 个，跑 scripts/update-data.py 可刷新",
        "trending": apply_overrides(trend_rows),
        "latest": apply_overrides(latest_rows),
        "picks": apply_overrides(picks),
        "library": apply_overrides(library),
    }
    with open(os.path.join(ROOT, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    counts = Counter(r["industry"] for r in library)
    print(f"完成：热榜 {len(trend_rows)}，最新 {len(latest_rows)}，"
          f"项目库 {len(library)}，TOP5 {len(picks)}")
    for ind, n in counts.most_common():
        print(f"  {ind}: {n}")


if __name__ == "__main__":
    main()
