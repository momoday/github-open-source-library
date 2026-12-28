#!/usr/bin/env python3
"""刷新 data.json：抓 GitHub 公开数据，不需要任何账号。

用法：
  python3 scripts/update-data.py

可选：设置环境变量 GITHUB_TOKEN 可以提高 GitHub API 限额
（不设也能跑，只是每小时能抓的次数少一些）。
  GITHUB_TOKEN=你的token python3 scripts/update-data.py

抓什么：
  - 今日热榜：github.com/trending 当日榜前 20
  - 最新开源：最近 7 天新建、星星最多的前 20
  - 项目库：10 个行业各按关键词搜 1000 星以上的项目，每行业取前 60
  - 今日最值得分享 TOP5：从热榜+最新里按规则打分选 5 个（避坑的不选）

判断规则（能卖钱/纯分享/避坑）是写在下面的粗规则，只作选题参考，
不是保证。协议能不能商用以各仓库 LICENSE 为准。
大白话说明：如果 data/overrides.json 里有人工/AI 写好的说明就用它，
没有就先用项目自己的英文介绍顶着，欢迎自己补。
"""
import json, os, re, sys, time, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ.get("GITHUB_TOKEN", "")

INDUSTRY_QUERIES = {
    "本地生活/门店": "topic:point-of-sale",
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
               "破解", "破甲", "盗版", "刷量", "防封"]
SELL_WORDS = ["crm", "ecommerce", "e-commerce", "shop", "store", "pos",
              "point of sale", "restaurant", "hotel", "booking", "invoic",
              "accounting", "customer support", "helpdesk", "erp", "saas",
              "self-hosted", "self host", "商城", "客服", "收银", "记账"]


def fetch(url):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "github-open-source-library",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def search(query, per_page=60):
    q = urllib.parse.quote(query)
    data = json.loads(fetch(
        f"https://api.github.com/search/repositories?q={q}"
        f"&sort=stars&order=desc&per_page={per_page}"))
    return data.get("items", [])


def verdict(repo):
    text = ((repo.get("description") or "") + " " +
            " ".join(repo.get("topics") or [])).lower()
    lic = ((repo.get("license") or {}).get("spdx_id") or "")
    if any(w in text for w in AVOID_WORDS):
        return "避坑", "名字或介绍里带绕过限制/成人/破解这类词，碰了容易封号，别拿来带货。"
    if "NC" in lic.upper() and "CC" in lic.upper():
        return "纯分享", "非商用协议，不能拿来赚钱，适合纯分享。"
    if any(w in text for w in SELL_WORDS):
        return "变现文案", "有明确的商家/团队付费场景，能装给客户并收部署、培训、维护费；卖之前先看清协议。"
    return "纯分享", "更适合分享涨粉或自己用，单独拿去收费比较难。"


def normalize(repo, industry=None, rank=None, stars_today=None):
    v, reason = verdict(repo)
    return {
        "fullName": repo["full_name"],
        "url": repo["html_url"],
        "description": repo.get("description") or "",
        "plain": "",
        "industry": industry,
        "verdict": v,
        "verdictReason": reason,
        "stars": repo.get("stargazers_count"),
        "forks": repo.get("forks_count"),
        "language": repo.get("language"),
        "license": (repo.get("license") or {}).get("spdx_id"),
        "topics": repo.get("topics") or [],
        "createdAt": repo.get("created_at"),
        "pushedAt": repo.get("pushed_at"),
        "rank": rank,
        "starsToday": stars_today,
    }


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


def classify(repo):
    text = ((repo.get("description") or "") + " " +
            " ".join(repo.get("topics") or [])).lower()
    rules = [
        ("电商/跨境", ["ecommerce", "e-commerce", "crm", "shop", "storefront", "customer support"]),
        ("财务/记账", ["accounting", "invoic", "budget", "finance", "ledger"]),
        ("医疗健康", ["medical", "health", "hospital", "fitness", "patient"]),
        ("教育/学习", ["education", "learning", "flashcard", "course", "student"]),
        ("找工作/职场", ["resume", "job", "interview", "career"]),
        ("本地生活/门店", ["point of sale", "restaurant", "booking", "hotel"]),
        ("内容创作/自媒体", ["video", "blog", "social media", "content creat", "podcast"]),
        ("AI工具", ["ai ", "llm", "agent", "chatbot", "gpt", "machine learning"]),
        ("软件开发", ["developer", "framework", "devops", "api", "database", "compiler"]),
    ]
    for ind, words in rules:
        if any(w in text for w in words):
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

    print("抓项目库（10 个行业）…")
    library, seen = [], set()
    for ind, query in INDUSTRY_QUERIES.items():
        rows = search(f"{query} stars:>{100 if ind=='本地生活/门店' else 1000}" if query.startswith("topic:") else f"({query}) stars:>1000", 60)
        n = 0
        for repo in rows:
            if repo["full_name"] in seen:
                continue
            seen.add(repo["full_name"])
            library.append(normalize(repo, ind))
            n += 1
        print(f"  {ind}: {n} 个")
        time.sleep(1)

    # 今日最值得分享 TOP5：热榜+最新里打分，避坑不选
    def pick_score(r):
        s = (r["starsToday"] or 0) / 50 + min(20, (r["stars"] or 0) / 5000)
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
        "libraryNote": "每行业头部快照，跑 scripts/update-data.py 可刷新扩充",
        "trending": apply_overrides(trend_rows),
        "latest": apply_overrides(latest_rows),
        "picks": apply_overrides(picks),
        "library": apply_overrides(library),
    }
    with open(os.path.join(ROOT, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"完成：热榜 {len(trend_rows)}，最新 {len(latest_rows)}，"
          f"项目库 {len(library)}，TOP5 {len(picks)}")


if __name__ == "__main__":
    main()
