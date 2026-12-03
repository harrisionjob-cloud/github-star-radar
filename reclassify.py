#!/usr/bin/env python3
"""Re-classify repos already in DB with expanded v2 rules — no API calls."""
import json, sqlite3, os
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "data", "github_stars.db")
CATS = {
 "learning": ("学习资源", {"awesome-list","awesome","tutorial","tutorials","tutorial-code","tutorial-exercises","education","learn-to-code","curriculum","courses","course","computer-science","books","book","interview","roadmap","roadmaps","cheatsheet","documentation","guide","guides","study-plan","resources","list","lists","free-programming-books"}),
 "ai_ml": ("AI与机器学习", {"machine-learning","deep-learning","llm","large-language-models","ai","artificial-intelligence","neural-network","computer-vision","nlp","transformers","diffusion","agents","agent","rag","chatbot","gpt","openai","claude","anthropic","mcp","agent-skills","stable-diffusion","text-to-speech","speech-recognition"}),
 "security": ("安全", {"security","cryptography","hacking","penetration-testing","privacy","cybersecurity","vulnerability","malware","reverse-engineering","exploit","firewall","vpn","proxy","shadowsocks","v2ray","vless","trojan"}),
 "games_media": ("游戏与多媒体", {"game","game-engine","graphics","video","audio","multimedia","unity","unreal-engine","3d","obs","streaming","ffmpeg","music","image-processing","opengl","vulkan"}),
 "blockchain": ("区块链与Web3", {"blockchain","ethereum","bitcoin","web3","cryptocurrency","smart-contracts","defi","nft","solana","wallet"}),
 "mobile": ("移动开发", {"android","ios","flutter","react-native","mobile","swift","kotlin","dart","mobile-app"}),
 "data_db": ("数据与数据库", {"database","data-science","big-data","analytics","sql","nosql","data-visualization","etl","pandas","postgres","postgresql","mysql","redis","elasticsearch","spark","data-analysis","visualization"}),
 "web_frontend": ("Web前端", {"react","vue","angular","svelte","frontend","front-end","nextjs","nuxt","tailwind","css","javascript-framework","typescript","nuxtjs","astro","vite","webpack","ui","design-system","component"}),
 "backend_infra": ("后端与基础设施", {"backend","api","apis","public-api","server","microservices","kubernetes","docker","cloud","distributed-systems","web-framework","nodejs","django","flask","spring","laravel","rails","dotnet","framework","php-framework","fastapi","express","gin","grpc","graphql","rest-api"}),
 "devtools": ("开发工具", {"developer-tools","cli","command-line","devtools","code-editor","testing","build-tools","ci-cd","git","compiler","linter","terminal","bash","zsh","shell","powershell","homebrew","package-manager","ide","debugging","formatter"}),
 "system_ops": ("系统与运维", {"linux","operating-system","system","devops","monitoring","networking","embedded","iot","raspberry-pi","windows","windows-10","windows-11","kernel","os","desktop","macos","ubuntu","debian","arch-linux","self-hosted","server-management"}),
}
# priority order: learning first (lists/tutorials), then security/games/blockchain/mobile/data, then ai, web, backend, devtools, system
ORDER = ["learning","security","games_media","blockchain","mobile","data_db","ai_ml","web_frontend","backend_infra","devtools","system_ops"]
NAME_LEARNING = ["awesome","roadmap","interview","tutorial","book","curriculum","free-programming","build-your-own","coding-interview","system-design-primer","computer-science","python-100-days","you-dont-know"]
def classify(name, desc, lang, topics):
    t = set(x.lower() for x in topics)
    d = (desc or "").lower(); n = (name or "").lower()
    if any(k in n for k in NAME_LEARNING) or "learn how to design" in d or "study plan" in d or "self-taught education" in d:
        return "learning", "学习资源"
    for cid in ORDER:
        cname, keys = CATS[cid]
        if t & keys:
            return cid, cname
    # description keywords
    if "linux kernel" in d or "operating system" in d or "windows terminal" in d or "powertoys" in d.lower():
        return "system_ops", "系统与运维"
    if "learn" in d and ("programming" in d or "computer science" in d):
        return "learning", "学习资源"
    fb = {"Python":"ai_ml","JavaScript":"web_frontend","TypeScript":"web_frontend","Go":"backend_infra","Rust":"devtools","Java":"backend_infra","Swift":"mobile","Kotlin":"mobile","C":"system_ops","C++":"system_ops","Shell":"devtools","HTML":"learning","Markdown":"learning","Jupyter Notebook":"learning"}
    cid = fb.get(lang or "", "other")
    return (cid, CATS[cid][0]) if cid in CATS else ("other","其他")

con = sqlite3.connect(DB)
rows = con.execute("SELECT full_name, description, language, topics FROM repos").fetchall()
changed=0
for full_name, desc, lang, topics_json in rows:
    topics = json.loads(topics_json or "[]")
    cid, cname = classify(full_name, desc, lang, topics)
    cur = con.execute("UPDATE repos SET category_id=?, category=? WHERE full_name=?", (cid, cname, full_name))
    changed += cur.rowcount
con.commit()
print("reclassified", changed)
for r in con.execute("SELECT category, COUNT(*) c, MIN(stars), MAX(stars) FROM repos GROUP BY category ORDER BY c DESC"):
    print(r)
print("other sample:")
for r in con.execute("SELECT full_name, stars FROM repos WHERE category='其他' ORDER BY stars DESC LIMIT 10"):
    print(r)
con.close()
