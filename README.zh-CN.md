# Reptile

一个小而可配置的爬虫工具箱。目标站点和以前一样（B 站评论、搜索、排行榜、弹幕；豆瓣 Top 250），但每个爬虫现在都是**纯解析函数 + 一层薄薄的请求**，目标改成命令行参数而不是写死的字符串，输出统一走 JSONL / CSV / MySQL。

```bash
git clone https://github.com/NoahIsARider/Reptile.git
cd Reptile
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # 可选：填入自己的 BILI_COOKIE
```

## 用法

```bash
python -m reptile bili-comments --bvid BV1M44y1m7q8 --pages 3 --out data/comments.jsonl
python -m reptile bili-comments --oid 974296910 --sort hot --out data/hot.csv
python -m reptile bili-search  --keyword "post-rock" --pages 2 --out data/search.jsonl
python -m reptile bili-ranking --rid 0 --out data/ranking.csv
python -m reptile bili-danmaku --bvid BV1M44y1m7q8 --out data/danmaku.jsonl
python -m reptile douban-top250 --pages 10 --out data/top250.csv
python -m reptile douban-top250 --out mysql --table douban_top250   # 需要 mysql 附加依赖
```

`--out -`（默认值）把 JSONL 打到标准输出，方便接 `jq`、`head` 或自己的脚本。

| 子命令 | 输出字段 |
|---|---|
| `bili-comments` | 每条一级评论一行：用户、mid、性别、签名、IP 属地、内容、点赞、时间 |
| `bili-search` | 每个视频一行：bvid、标题（已去掉高亮标签）、UP 主、播放、弹幕、发布时间、链接 |
| `bili-ranking` | 排行榜列表，`--rid` 选分区（0 为全站） |
| `bili-danmaku` | 每条弹幕一行：出现时间、模式、字号、颜色、内容 |
| `douban-top250` | 排名、片名、年份、国家、类型、导演、评分、评价人数、一句话短评、链接 |

## 配置

敏感信息一律走环境变量（`.env` 在 gitignore 里）：

| 变量 | 作用 |
|---|---|
| `BILI_COOKIE` | B 站相关命令使用，整串 `SESSDATA=...; bili_jct=...`，可留空但会更容易被限流 |
| `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE` | `--out mysql` 使用 |

这个仓库的第一版把一份完整的 B 站 cookie **直接写在了源码里**，现在已移除。如果你 clone 过那一版，请把那次的登录态当作已泄漏处理——它早就过期了，但习惯值得改。

## 目录结构

```
reptile/
  http.py      会话/UA、带退避的重试、cookie 解析、统一异常
  models.py    Comment / Video / Danmaku / Movie，各是一行扁平记录
  bilibili.py  parse_comments / parse_search / parse_ranking / parse_danmaku_xml + 取数函数
  douban.py    parse_top250（走 DOM 而不是一条长正则）+ 取数函数
  storage.py   JSONL / CSV / MySQL 三种写出
  cli.py        argparse 子命令
tests/         24 个离线测试，全部打在本地的响应样本上
```

解析函数的入参是已经拿到的数据（`dict`、HTML 字符串、XML 字节），返回 dataclass。这是刻意的：不稳定的是网络，所以网络被挡在测试之外，`tests/fixtures/` 里存的是真实响应形状。

```bash
pip install -r requirements-dev.txt   # 或：pip install pytest requests beautifulsoup4
pytest -q
```

## 说明

- 请求是串行的，翻页之间有间隔（`--pages` 默认很小）。这是抓几页的小工具，不是爬虫农场；把两个站点当压测目标只会被封，而且两家站点的条款都不欢迎批量采集。
- B 站能看到的评论页数和排序取决于 `BILI_COOKIE` 对应的账号，匿名请求能翻的页更少。
- 豆瓣的页面结构随时会变——解析器失控时的表现是「行数变少」而不是报错崩掉，并且每个字段都有对应测试。
- `A24/`、`学校工作/`、`新闻/` 保留原来的单次脚本，它们依赖具体站点/校内系统，没有并进包；`B站/` 下的四个脚本已被这个包取代，因此删除了。

## 变更记录

**2.0.0** —— 拆成包并加命令行；cookie 与数据库口令移到环境变量；视频、关键词、分区、页数都变成参数；豆瓣改 DOM 解析；输出 JSONL/CSV/MySQL 取代 print；24 个离线测试；加 MIT 协议。

MIT 协议。
