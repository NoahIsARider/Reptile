import json
from pathlib import Path

import pytest

from reptile import bilibili, douban
from reptile.http import HttpError, cookies_from_env
from reptile.models import Comment, Movie, Video
from reptile.storage import emit, write_csv, write_jsonl, write_mysql

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# --- bilibili ---------------------------------------------------------------

def test_parse_comments_maps_every_field():
    rows = bilibili.parse_comments(load("replies.json"))
    assert len(rows) == 2
    first, second = rows
    assert first.rpid == 1790000000000001
    assert first.user == "听歌的人"
    assert first.location == "广东"          # "IP属地：" prefix stripped
    assert first.message == "第一页评论"
    assert first.like == 128
    assert first.created_at.startswith("2024-05-31")
    assert second.sex == "男"
    assert second.location == ""            # reply_control missing
    assert second.sign == ""                # member.sign missing


def test_parse_comments_tolerates_empty_payload():
    assert bilibili.parse_comments({}) == []
    assert bilibili.parse_comments({"data": {"replies": None}}) == []


def test_parse_search_keeps_videos_and_strips_highlight_tags():
    videos = bilibili.parse_search(load("search.json"))
    assert len(videos) == 1
    video = videos[0]
    assert video.title == "Bon Iver 现场 & 幕后"
    assert video.bvid == "BV1M44y1m7q8"
    assert video.danmaku == 67
    assert video.url.endswith("BV1M44y1m7q8")


def test_parse_ranking_uses_stat_block():
    payload = {"data": {"list": [{"bvid": "BV1xx411c7mD", "title": " 标题 ",
                                  "owner": {"name": "up"}, "pubdate": 1717147142,
                                  "desc": "描述", "stat": {"view": 10, "danmaku": 2}}]}}
    rows = bilibili.parse_ranking(payload)
    assert rows[0].author == "up" and rows[0].play == 10
    assert rows[0].url == "https://www.bilibili.com/video/BV1xx411c7mD"


def test_parse_danmaku_xml_converts_fields():
    rows = bilibili.parse_danmaku_xml((FIXTURES / "danmaku.xml").read_bytes())
    assert len(rows) == 2                     # the malformed <d> is skipped
    assert rows[0].time == 1.5
    assert rows[0].color == "#ffffff"
    assert rows[0].text == "第一条弹幕"
    assert rows[1].color == "#ff0000"
    assert rows[1].dmid == "1790000000000002"


def test_extract_bvid_from_url():
    url = "https://www.bilibili.com/video/BV1M44y1m7q8/?spm_id_from=333.337"
    assert bilibili.extract_bvid(url) == "BV1M44y1m7q8"
    assert bilibili.extract_bvid("BV1M44y1m7q8") == "BV1M44y1m7q8"
    with pytest.raises(ValueError):
        bilibili.extract_bvid("https://www.bilibili.com/")


# --- douban -----------------------------------------------------------------

def test_parse_top250_reads_two_movies():
    movies = douban.parse_top250((FIXTURES / "top250.html").read_text(encoding="utf-8"))
    assert [movie.rank for movie in movies] == [1, 2]
    first = movies[0]
    assert first.title == "肖申克的救赎"
    assert first.year == "1994"
    assert first.country == "美国"
    assert first.genres == "犯罪 剧情"
    assert first.director.startswith("弗兰克·德拉邦特")
    assert first.score == 9.7
    assert first.votes == 3000123
    assert first.quote == "希望让人自由。"
    assert first.url == "https://movie.douban.com/subject/1292052/"


def test_parse_top250_missing_quote_is_empty_string():
    movies = douban.parse_top250((FIXTURES / "top250.html").read_text(encoding="utf-8"))
    assert movies[1].quote == ""
    assert movies[1].score == 9.6


def test_parse_top250_ignores_non_movie_blocks():
    assert douban.parse_top250("<ol class='grid_view'><li>广告</li></ol>") == []


# --- storage ----------------------------------------------------------------

def sample_rows() -> list[Comment]:
    return [
        Comment(rpid=1, oid=2, user="u", mid=3, sex="保密", sign="",
                location="广东", message="hi, there", like=0, created_at=""),
    ]


def test_write_jsonl_one_line_per_row(tmp_path):
    path = tmp_path / "out.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        assert write_jsonl(sample_rows(), handle) == 1
    row = json.loads(path.read_text(encoding="utf-8").strip())
    assert row["message"] == "hi, there"


def test_write_csv_quotes_commas(tmp_path):
    path = tmp_path / "out.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        write_csv(sample_rows(), handle)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split(",")[0] == "rpid"
    assert '"hi, there"' in lines[1]


def test_emit_picks_format_by_suffix(tmp_path):
    assert emit(sample_rows(), str(tmp_path / "a.jsonl")) == 1
    assert emit(sample_rows(), str(tmp_path / "a.csv")) == 1
    assert (tmp_path / "a.csv").read_text(encoding="utf-8").startswith("rpid,oid")


def test_emit_to_stdout(capsys):
    assert emit(sample_rows(), "-") == 1
    assert '"message": "hi, there"' in capsys.readouterr().out


def test_emit_empty_writes_nothing(tmp_path):
    assert emit([], str(tmp_path / "empty.jsonl")) == 0
    assert not (tmp_path / "empty.jsonl").exists()


def test_write_mysql_without_pymysql_is_a_clear_error(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "pymysql":
            raise ImportError
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(RuntimeError, match="pymysql"):
        write_mysql(sample_rows())


# --- http -------------------------------------------------------------------

def test_cookies_from_env_parses_pairs(monkeypatch):
    monkeypatch.setenv("BILI_COOKIE", "SESSDATA=abc; bili_jct=def; malformed")
    assert cookies_from_env() == {"SESSDATA": "abc", "bili_jct": "def"}
    monkeypatch.setenv("BILI_COOKIE", "")
    assert cookies_from_env() == {}


def test_http_error_is_runtime_error():
    assert issubclass(HttpError, RuntimeError)
