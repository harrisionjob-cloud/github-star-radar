# GitHub Star Radar｜500 星以上项目库

用 GitHub 公开 Search API 搜集 500 星以上的公开项目，按 12 个分类做排行，存入本地 SQLite 库，长期增量更新。**不需要 Token，不需要登录**，未登录限流下也能跑。

## 现实规模

2026-11-11 实测：`stars:>=500` 全站 `total_count` = **126,044** 个仓库，2026-12-03 再测已涨到 **127,040**；其中 `>=10000` 星仅 5,753 个，而 `500..1000` 星一段就有 59,666 个。Search API 单个查询最多返回前 1000 条，所以“一次跑完全站”不现实——本项目先做可验证的种子库，再按星数段每日增量扩量。

种子库（2026-11-29 快照）：**724 条，最低 10,005 星**，已按 v2 规则重分类。

## 快速开始

```bash
git clone https://github.com/harrisionjob-cloud/github-star-radar.git
cd github-star-radar
pip install -r requirements.txt

# 首轮采集：全站 Top 100 + 14 个主流语言各 Top 50（约 15 次请求，2 分钟）
python3 collect.py --mode seed

# 查库：按分类统计
sqlite3 data/github_stars.db "SELECT category, COUNT(*) c FROM repos GROUP BY category ORDER BY c DESC;"

# 看各语言 500 星以上总量
python3 collect.py --mode totals

# 扩量：按星数段抓取，如 500..1000 星段，每页 100 条、最多 10 页
python3 collect.py --mode expand --bracket 500..1000 --pages 10

# 不调 API，用 v2 规则重分类库内已有数据
python3 reclassify.py
```

## 三种模式

| 模式 | 作用 | 请求量 |
| --- | --- | --- |
| `seed` | 全站 Top 100 + 14 个语言各 Top 50，建种子库 | 约 15 次 |
| `totals` | 统计全站及各语言 500 星以上的仓库总量 | 约 15 次 |
| `expand` | 按星数段（如 `500..1000`）分页拉取，做增量扩量 | 每页 1 次，最多 10 页/次 |

写入一律按 `full_name` UPSERT 去重，重复跑不会产生重复记录。

## 分类规则（12 类）

`categories.yaml` 定义 12 个分类：AI与机器学习、Web前端、后端与基础设施、开发工具、移动开发、数据与数据库、安全、区块链与Web3、游戏与多媒体、学习资源、系统与运维、其他。

命中优先级：**topics 标签 > 描述关键词 > 语言兜底**。`reclassify.py` 是 v2 规则（学习资源类优先，topics 集合更大），不调 API，只重算库内分类。

种子库分类分布（724 条）：AI与机器学习 99、移动开发 97、后端与基础设施 93、开发工具 75、学习资源 70、系统与运维 69、Web前端 60、其他 59、游戏与多媒体 36、安全 35、数据与数据库 28、区块链与Web3 3。

## 限流说明

- 未登录 Search API 限流 **10 次/分钟**，脚本每次请求后 sleep 7 秒，遇到 403/429 会按 `X-RateLimit-Reset` 自动等待后重试。
- 登录后 Search 限流 30 次/分钟；如需全量覆盖 126,044 条，建议接 GitHub Token 后按星数段 + 语言 + 创建时间切分查询（脚本目前不接 Token，扩量时请自行控制节奏）。

## 数据

- `data/github_stars.db`：SQLite 库，主表 `repos`（`full_name` UNIQUE），另有 `collection_runs`、`language_totals` 两张记录表。数据库文件不进仓库，跑一次脚本自动生成。
- `sample-top100.csv`：种子库按星数 Top 100 的导出示例（2026-11-29 快照）。

库内 Top 10（示例快照）：

| 排名 | 仓库 | Stars | 语言 | 分类 |
| --- | --- | --- | --- | --- |
| 1 | codecrafters-io/build-your-own-x | 561733 | Markdown | 学习资源 |
| 2 | sindresorhus/awesome | 535161 | - | 学习资源 |
| 3 | public-apis/public-apis | 498143 | Python | 学习资源 |
| 4 | freeCodeCamp/freeCodeCamp | 458978 | TypeScript | 学习资源 |
| 5 | morluto/rea | 451573 | TypeScript | 安全 |
| 6 | EbookFoundation/free-programming-books | 401485 | Python | 学习资源 |
| 7 | openclaw/openclaw | 394331 | TypeScript | AI与机器学习 |
| 8 | donnemartin/system-design-primer | 377638 | Python | 学习资源 |
| 9 | nilbuild/developer-roadmap | 371803 | TypeScript | 学习资源 |
| 10 | jwasham/coding-interview-university | 364235 | - | 学习资源 |

## 文件

```
collect.py         采集脚本（标准库 + PyYAML，无 Token）
reclassify.py      v2 分类重算（不调 API）
categories.yaml    12 分类 + 分类规则
requirements.txt   PyYAML
sample-top100.csv  Top 100 导出示例
```

## License

MIT
