# Reptile

A small crawler toolkit. Same targets as before (bilibili comments, search, ranking, danmaku; Douban Top 250), but every spider is now a **pure parser + a thin fetcher**, targets are arguments instead of hard-coded strings, and output goes to JSONL / CSV / MySQL.

```bash
git clone https://github.com/NoahIsARider/Reptile.git
cd Reptile
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # optional: paste your BILI_COOKIE
```

## Usage

```bash
python -m reptile bili-comments --bvid BV1M44y1m7q8 --pages 3 --out data/comments.jsonl
python -m reptile bili-comments --oid 974296910 --sort hot --out data/hot.csv
python -m reptile bili-search  --keyword "post-rock" --pages 2 --out data/search.jsonl
python -m reptile bili-ranking --rid 0 --out data/ranking.csv
python -m reptile bili-danmaku --bvid BV1M44y1m7q8 --out data/danmaku.jsonl
python -m reptile douban-top250 --pages 10 --out data/top250.csv
python -m reptile douban-top250 --out mysql --table douban_top250   # needs the mysql extra
```

`--out -` (the default) streams JSONL to stdout, so it composes with `jq`, `head`, or your own scripts.

| Spider | Returns |
|---|---|
| `bili-comments` | one row per top-level reply: user, mid, sex, sign, location, message, like, created_at |
| `bili-search` | one row per video: bvid, title (highlight tags stripped), author, play, danmaku, pubdate, url |
| `bili-ranking` | the popular ranking list, `--rid` picks a section (0 = whole site) |
| `bili-danmaku` | one row per danmaku: time, mode, size, colour, text |
| `douban-top250` | rank, title, year, country, genres, director, score, votes, quote, url |

## Configuration

Everything sensitive lives in the environment (`.env` is gitignored):

| Variable | Used by |
|---|---|
| `BILI_COOKIE` | bilibili spiders — whole `SESSDATA=...; bili_jct=...` string, optional but reduces rate limiting |
| `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE` | `--out mysql` |

The first version of this repo had a full bilibili cookie **written into the source**. It has been removed; if you cloned that version, treat that session as compromised — it expired long ago, but the habit is worth breaking.

## Layout

```
reptile/
  http.py      session/UA, retries with backoff, cookie parsing, typed errors
  models.py    Comment / Video / Danmaku / Movie — one flat row each
  bilibili.py  parse_comments, parse_search, parse_ranking, parse_danmaku_xml + fetchers
  douban.py    parse_top250 (DOM, not one long regex) + fetcher
  storage.py   JSONL / CSV / MySQL writers
  cli.py       argparse subcommands
tests/         24 offline tests against saved responses
```

Parsers take a payload (`dict`, HTML string, XML bytes) and return dataclasses. That is deliberate: the network is the flaky part, so it is kept out of the tests — fixtures in `tests/fixtures/` are real response shapes.

```bash
pip install -r requirements-dev.txt   # or: pip install pytest requests beautifulsoup4
pytest -q
```

## Notes

- Requests are sequential with a pause between pages (`--pages` is small by design). This is a scraper for a handful of pages, not a crawler farm; hammering either site will get you blocked, and neither site's terms invite bulk collection.
- bilibili's reply count and ordering depend on the account in `BILI_COOKIE`; anonymous requests see fewer pages.
- Douban's markup changes without notice — the parsers fail by returning fewer rows, never by crashing, and there is a test per field.
- `A24/`, `学校工作/` and `新闻/` keep their original one-off scripts; they are personal/site-specific and not part of the package. The four `B站/` scripts were replaced by this package, so they are gone.

## Changelog

**2.0.0** — package + CLI; cookies and DB credentials moved to env; targets (video, keyword, section, page count) are arguments; DOM parsing for Douban; JSONL/CSV/MySQL output instead of print statements; 24 offline tests; MIT license.

MIT licensed.
