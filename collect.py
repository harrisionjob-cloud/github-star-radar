#!/usr/bin/env python3
"""GitHub Star Radar collector — public Search API, no token, rate-limit aware.
Seed: overall top 100 + top 50 per major language (stars>=500).
All writes UPSERT by full_name; topics stored as JSON; category by categories.yaml.
Usage: python3 collect.py --mode seed|totals|expand [--bracket 500..1000] [--pages 10]
"""
import argparse, json, os, sqlite3, sys, time, urllib.request, urllib.error, yaml

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "data", "github_stars.db")
CFG = os.path.join(BASE, "categories.yaml")
LANGUAGES = ["Python","JavaScript","TypeScript","Go","Rust","Java","C","C++","C#","PHP","Ruby","Swift","Kotlin","Shell"]

def load_cats():
    with open(CFG, encoding="utf-8") as f:
        return yaml.safe_load(f)["categories"]

def classify(item, cats):
    topics = [t.lower() for t in (item.get("topics") or [])]
    desc = ((item.get("description") or "") + " " + (item.get("name") or "")).lower()
    for c in cats:
        if any(t in topics for t in c.get("topics", [])):
            return c["id"], c["name"]
    for c in cats:
        if any(k.lower() in desc for k in c.get("keywords", [])):
            return c["id"], c["name"]
    # language fallback
    lang = item.get("language") or ""
    fallback = {"Python":"ai_ml","JavaScript":"web_frontend","TypeScript":"web_frontend","Go":"backend_infra","Rust":"devtools","Java":"backend_infra","Swift":"mobile","Kotlin":"mobile"}
    cid = fallback.get(lang, "other")
    cname = next((c["name"] for c in cats if c["id"]==cid), "其他")
    return cid, cname

def init_db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS repos(
      github_id INTEGER PRIMARY KEY, full_name TEXT UNIQUE NOT NULL, name TEXT, owner TEXT,
      description TEXT, language TEXT, stars INTEGER, forks INTEGER, watchers INTEGER,
      open_issues INTEGER, created_at TEXT, updated_at TEXT, pushed_at TEXT,
      html_url TEXT, homepage TEXT, topics TEXT, license TEXT, is_fork INTEGER, is_archived INTEGER,
      category_id TEXT, category TEXT, source_query TEXT, collected_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS collection_runs(
      run_id TEXT PRIMARY KEY, mode TEXT, started_at TEXT, finished_at TEXT,
      queries INTEGER, fetched INTEGER, inserted INTEGER, updated INTEGER, total_count_500plus INTEGER, note TEXT
    );
    CREATE TABLE IF NOT EXISTS language_totals(
      language TEXT PRIMARY KEY, total_500plus INTEGER, collected INTEGER, checked_at TEXT DEFAULT (datetime('now'))
    );
    CREATE INDEX IF NOT EXISTS idx_repos_stars ON repos(stars DESC);
    CREATE INDEX IF NOT EXISTS idx_repos_cat_stars ON repos(category_id, stars DESC);
    """)
    con.commit(); return con

def gh_search(query, per_page=50, page=1):
    url = f"https://api.github.com/search/repositories?q={urllib.request.quote(query)}&sort=stars&order=desc&per_page={per_page}&page={page}"
    req = urllib.request.Request(url, headers={"Accept":"application/vnd.github+json","User-Agent":"github-star-radar/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            remaining = int(r.headers.get("X-RateLimit-Remaining","10"))
            reset = int(r.headers.get("X-RateLimit-Reset","0"))
            return json.loads(r.read()), remaining, reset
    except urllib.error.HTTPError as e:
        if e.code in (403,429):
            reset = int(e.headers.get("X-RateLimit-Reset","0")) if e.headers else 0
            wait = max(5, reset - int(time.time()) + 5) if reset else 65
            print(f"  rate-limited ({e.code}), waiting {wait}s ...", flush=True)
            time.sleep(wait)
            return gh_search(query, per_page, page)
        raise

def upsert(con, item, cats, source_query):
    cid, cname = classify(item, cats)
    lic = (item.get("license") or {}).get("spdx_id") if item.get("license") else None
    cur = con.execute("SELECT github_id FROM repos WHERE full_name=?", (item["full_name"],))
    exists = cur.fetchone()
    con.execute("""INSERT INTO repos(github_id,full_name,name,owner,description,language,stars,forks,watchers,open_issues,created_at,updated_at,pushed_at,html_url,homepage,topics,license,is_fork,is_archived,category_id,category,source_query)
    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(full_name) DO UPDATE SET stars=excluded.stars, forks=excluded.forks, watchers=excluded.watchers, open_issues=excluded.open_issues, updated_at=excluded.updated_at, pushed_at=excluded.pushed_at, topics=excluded.topics, category_id=excluded.category_id, category=excluded.category, collected_at=datetime('now')""",
    (item["id"], item["full_name"], item["name"], item["owner"]["login"], item.get("description"), item.get("language"), item["stargazers_count"], item["forks_count"], item.get("watchers_count",0), item.get("open_issues_count",0), item.get("created_at"), item.get("updated_at"), item.get("pushed_at"), item["html_url"], item.get("homepage"), json.dumps(item.get("topics") or [], ensure_ascii=False), lic, 1 if item.get("fork") else 0, 1 if item.get("archived") else 0, cid, cname, source_query))
    return 0 if exists else 1

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mode", default="seed", choices=["seed","totals","expand"])
    ap.add_argument("--bracket", default="500..1000", help="star bracket e.g. 500..1000")
    ap.add_argument("--pages", type=int, default=10, help="pages of 100 to fetch, max 10 per query")
    args = ap.parse_args()
    cats = load_cats(); con = init_db()
    run_id = f"RUN-{time.strftime('%Y%m%d-%H%M%S')}"
    queries = fetched = inserted = updated = 0; total500 = None
    con.execute("INSERT INTO collection_runs(run_id,mode,started_at,queries,fetched,inserted,updated) VALUES(?,?,datetime('now'),0,0,0,0)", (run_id, args.mode)); con.commit()
    try:
        if args.mode == "seed":
            jobs = [("stars:>=500", 100)] + [(f"stars:>=500 language:{lang}", 50) for lang in LANGUAGES]
            for q, n in jobs:
                data, rem, reset = gh_search(q, per_page=n); queries += 1
                if total500 is None: total500 = data.get("total_count")
                items = data.get("items", []); fetched += len(items)
                for it in items:
                    inserted += upsert(con, it, cats, q)
                con.commit()
                print(f"[{queries}] {q}: {len(items)} items, total_count={data.get('total_count')}, remaining={rem}", flush=True)
                time.sleep(7)  # stay under 10/min unauthenticated
        elif args.mode == "expand":
            q = f"stars:{args.bracket}"
            for page in range(1, min(args.pages,10)+1):
                data, rem, reset = gh_search(q, per_page=100, page=page); queries += 1
                if total500 is None: total500 = data.get("total_count")
                items = data.get("items", []); fetched += len(items)
                for it in items:
                    inserted += upsert(con, it, cats, q)
                con.commit()
                print(f"[{queries}] {q} page={page}: {len(items)} items, total_count={data.get('total_count')}, remaining={rem}", flush=True)
                if len(items) < 100: break
                time.sleep(7)
        else:  # totals
            for lang in [""] + LANGUAGES:
                q = "stars:>=500" if not lang else f"stars:>=500 language:{lang}"
                data, rem, reset = gh_search(q, per_page=1); queries += 1
                tc = data.get("total_count")
                if not lang: total500 = tc
                else: con.execute("INSERT INTO language_totals(language,total_500plus) VALUES(?,?) ON CONFLICT(language) DO UPDATE SET total_500plus=excluded.total_500plus, checked_at=datetime('now')", (lang, tc))
                con.commit()
                print(f"[{queries}] {q}: total={tc}, remaining={rem}", flush=True)
                time.sleep(7)
        # refresh collected counts per language
        for (lang,) in con.execute("SELECT DISTINCT language FROM repos WHERE language IS NOT NULL"):
            c = con.execute("SELECT COUNT(*) FROM repos WHERE language=?", (lang,)).fetchone()[0]
            con.execute("INSERT INTO language_totals(language,total_500plus,collected) VALUES(?,?,?) ON CONFLICT(language) DO UPDATE SET collected=excluded.collected, checked_at=datetime('now')", (lang, 0, c))
        con.execute("UPDATE collection_runs SET finished_at=datetime('now'), queries=?, fetched=?, inserted=?, updated=?, total_count_500plus=? WHERE run_id=?", (queries, fetched, inserted, 0, total500, run_id))
        con.commit()
        print(f"DONE {run_id}: queries={queries} fetched={fetched} inserted_new={inserted} total_500plus={total500}")
    finally:
        con.close()

if __name__ == "__main__":
    main()
