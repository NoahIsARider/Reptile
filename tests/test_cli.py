import json

import pytest

from reptile import cli
from reptile.http import HttpError
from reptile.models import Comment, Movie

SAMPLE = [Comment(rpid=1, oid=2, user="u", mid=3, sex="保密", sign="",
                  location="", message="m", like=0, created_at="")]


def test_parser_defaults():
    args = cli.build_parser().parse_args(["bili-search", "--keyword", "post-rock"])
    assert args.pages == 1
    assert args.out == "-"


def test_oid_and_bvid_are_mutually_exclusive():
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["bili-comments", "--oid", "1", "--bvid", "BV1"])


def test_comments_written_to_file(tmp_path, monkeypatch):
    seen = {}

    def fake_fetch(session, oid, pages=1, sort="time", pause=1.0):
        seen["oid"], seen["pages"] = oid, pages
        return SAMPLE

    monkeypatch.setattr(cli.bilibili, "fetch_comments", fake_fetch)
    out = tmp_path / "comments.jsonl"
    code = cli.main(["bili-comments", "--oid", "974296910", "--pages", "2", "--out", str(out)])
    assert code == 0
    assert seen == {"oid": 974296910, "pages": 2}
    assert json.loads(out.read_text(encoding="utf-8").strip())["message"] == "m"


def test_bvid_is_converted_to_aid(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.bilibili, "aid_from_bvid", lambda session, bvid: 974296910)
    monkeypatch.setattr(cli.bilibili, "fetch_comments", lambda *a, **k: SAMPLE)
    out = tmp_path / "c.jsonl"
    assert cli.main(["bili-comments", "--bvid", "BV1M44y1m7q8", "--out", str(out)]) == 0
    assert out.exists()


def test_top250_can_target_mysql(monkeypatch):
    monkeypatch.setattr(cli.douban, "fetch_top250", lambda session, pages=10, pause=1.0: [Movie(
        rank=1, title="t", year="1994", country="美国", genres="剧情",
        director="d", score=9.7, votes=1, quote="", url="u")])
    calls = {}
    monkeypatch.setattr(cli, "emit", lambda rows, out="-", table=None: calls.setdefault("table", table) or 1)
    assert cli.main(["douban-top250", "--pages", "1", "--out", "mysql"]) == 0
    assert calls["table"] == "douban_top250"


def test_http_error_becomes_exit_code_1(monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise HttpError("api error -412: 请求被拦截")

    monkeypatch.setattr(cli.bilibili, "ranking", boom)
    assert cli.main(["bili-ranking"]) == 1
    assert "请求被拦截" in capsys.readouterr().err


def test_value_error_becomes_exit_code_1(monkeypatch):
    monkeypatch.setattr(cli.bilibili, "aid_from_bvid", lambda session, bvid: (_ for _ in ()).throw(ValueError("no aid")))
    assert cli.main(["bili-comments", "--bvid", "BV1M44y1m7q8"]) == 1
