"""Command line entry point: one subcommand per spider.

    reptile bili-comments --bvid BV1xx... --pages 3 --out data/comments.jsonl
    reptile bili-search --keyword "post-rock" --pages 2
    reptile bili-ranking --out data/ranking.csv
    reptile bili-danmaku --bvid BV1xx...
    reptile douban-top250 --pages 10 --out mysql
"""

from __future__ import annotations

import argparse
import sys

from . import bilibili, douban
from .http import HttpError, new_session
from .storage import emit


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="reptile", description="一个小而可配置的爬虫工具箱")
    subparsers = parser.add_subparsers(dest="command", required=True)

    comments = subparsers.add_parser("bili-comments", help="视频评论")
    target = comments.add_mutually_exclusive_group(required=True)
    target.add_argument("--oid", type=int, help="视频 aid（数字）")
    target.add_argument("--bvid", help="视频 BV 号，或包含 BV 号的链接")
    comments.add_argument("--pages", type=int, default=1, help="翻页数，默认 1")
    comments.add_argument("--sort", choices=["time", "hot"], default="time")
    comments.add_argument("--out", default="-", help="-, *.jsonl, *.csv, mysql")

    search = subparsers.add_parser("bili-search", help="关键词搜索结果")
    search.add_argument("--keyword", required=True)
    search.add_argument("--pages", type=int, default=1)
    search.add_argument("--out", default="-")

    ranking = subparsers.add_parser("bili-ranking", help="排行榜（无需签名，替代首页推荐流）")
    ranking.add_argument("--rid", type=int, default=0, help="分区 id，0 为全站")
    ranking.add_argument("--out", default="-")

    danmaku = subparsers.add_parser("bili-danmaku", help="弹幕")
    danmaku.add_argument("--bvid", required=True)
    danmaku.add_argument("--out", default="-")

    top250 = subparsers.add_parser("douban-top250", help="豆瓣 Top 250")
    top250.add_argument("--pages", type=int, default=10, help="每页 25 条，默认 10 页")
    top250.add_argument("--out", default="-", help="-, *.jsonl, *.csv, mysql")
    top250.add_argument("--table", default="douban_top250", help="mysql 表名")
    return parser


def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    session = new_session()

    try:
        if args.command == "bili-comments":
            oid = args.oid or bilibili.aid_from_bvid(session, bilibili.extract_bvid(args.bvid))
            rows = bilibili.fetch_comments(session, oid, pages=args.pages, sort=args.sort)
            count = emit(rows, args.out)
        elif args.command == "bili-search":
            rows = bilibili.search(session, args.keyword, pages=args.pages)
            count = emit(rows, args.out)
        elif args.command == "bili-ranking":
            rows = bilibili.ranking(session, rid=args.rid)
            count = emit(rows, args.out)
        elif args.command == "bili-danmaku":
            rows = bilibili.fetch_danmaku(session, bilibili.extract_bvid(args.bvid))
            count = emit(rows, args.out)
        elif args.command == "douban-top250":
            rows = douban.fetch_top250(session, pages=args.pages)
            count = emit(rows, args.out, table=args.table)
        else:  # pragma: no cover - argparse rejects unknown commands
            raise SystemExit(2)
    except (HttpError, ValueError, RuntimeError) as error:
        print(f"失败：{error}", file=sys.stderr)
        return 1

    if args.out != "-":
        print(f"已写入 {count} 条 → {args.out}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
