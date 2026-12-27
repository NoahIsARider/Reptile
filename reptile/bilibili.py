"""bilibili spiders: comments, search results, ranking, danmaku.

Nothing here is hard-coded to one video, one keyword or one account: the
caller passes the target, and the cookies come from ``BILI_COOKIE``.
"""

from __future__ import annotations

import html
import re
import time
import xml.etree.ElementTree as ET
import zlib

import requests

from .http import BILIBILI_REFERER, get_bytes, get_json, get_text, new_session
from .models import Comment, Danmaku, Video, from_timestamp

API = "https://api.bilibili.com"
REPLY_URL = f"{API}/x/v2/reply"
SEARCH_URL = f"{API}/x/web-interface/search/all/v2"
RANKING_URL = f"{API}/x/web-interface/ranking/v2"
PAGELIST_URL = f"{API}/x/player/pagelist"
VIEW_URL = f"{API}/x/web-interface/view"
DANMAKU_URL = f"{API}/x/v1/dm/list.so"

_TAG = re.compile(r"<[^>]+>")
_BVID = re.compile(r"BV[0-9A-Za-z]{10}")


def strip_tags(text: str) -> str:
    return html.unescape(_TAG.sub("", text or "")).strip()


# --- comments ---------------------------------------------------------------

def parse_comments(payload: dict) -> list[Comment]:
    """``/x/v2/reply`` payload → records (top-level replies only)."""
    data = payload.get("data") or {}
    rows: list[Comment] = []
    for reply in data.get("replies") or []:
        member = reply.get("member") or {}
        content = reply.get("content") or {}
        location = (reply.get("reply_control") or {}).get("location") or ""
        rows.append(
            Comment(
                rpid=int(reply.get("rpid") or 0),
                oid=int(reply.get("oid") or 0),
                user=str(member.get("uname") or ""),
                mid=int(member.get("mid") or 0),
                sex=str(member.get("sex") or ""),
                sign=str(member.get("sign") or ""),
                location=location.replace("IP属地：", "").strip(),
                message=str(content.get("message") or "").strip(),
                like=int(reply.get("like") or 0),
                created_at=from_timestamp(reply.get("ctime")),
            )
        )
    return rows


def fetch_comments(session: requests.Session, oid: int, pages: int = 1,
                   sort: str = "time", pause: float = 1.0) -> list[Comment]:
    """Walk reply pages. ``oid`` is the aid of the video (not the bvid)."""
    rows: list[Comment] = []
    for page in range(1, pages + 1):
        payload = get_json(
            session,
            REPLY_URL,
            params={"oid": oid, "type": 1, "pn": page, "ps": 20, "sort": 0 if sort == "time" else 2},
        )
        page_rows = parse_comments(payload)
        rows.extend(page_rows)
        if len(page_rows) < 20:  # last page reached
            break
        time.sleep(pause)
    return rows


# --- search -----------------------------------------------------------------

def parse_search(payload: dict) -> list[Video]:
    """``search/all/v2`` payload → the video group only."""
    result = (payload.get("data") or {}).get("result") or []
    videos: list[Video] = []
    for group in result:
        if group.get("result_type") != "video":
            continue
        for item in group.get("data") or []:
            bvid = str(item.get("bvid") or "")
            videos.append(
                Video(
                    bvid=bvid,
                    title=strip_tags(item.get("title") or ""),
                    author=str(item.get("author") or ""),
                    play=int(item.get("play") or 0),
                    danmaku=int(item.get("video_review") or 0),
                    pubdate=from_timestamp(item.get("pubdate")),
                    description=strip_tags(item.get("description") or ""),
                    url=str(item.get("arcurl") or (f"https://www.bilibili.com/video/{bvid}" if bvid else "")),
                )
            )
    return videos


def search(session: requests.Session, keyword: str, pages: int = 1,
           pause: float = 1.5) -> list[Video]:
    videos: list[Video] = []
    for page in range(1, pages + 1):
        payload = get_json(
            session,
            SEARCH_URL,
            params={"keyword": keyword, "page": page},
        )
        page_videos = parse_search(payload)
        videos.extend(page_videos)
        if not page_videos:
            break
        time.sleep(pause)
    return videos


# --- ranking ----------------------------------------------------------------

def parse_ranking(payload: dict) -> list[Video]:
    """``ranking/v2`` payload → records."""
    videos = []
    for item in (payload.get("data") or {}).get("list") or []:
        bvid = str(item.get("bvid") or "")
        stat = item.get("stat") or {}
        videos.append(
            Video(
                bvid=bvid,
                title=str(item.get("title") or "").strip(),
                author=(item.get("owner") or {}).get("name") or "",
                play=int(stat.get("view") or 0),
                danmaku=int(stat.get("danmaku") or 0),
                pubdate=from_timestamp(item.get("pubdate")),
                description=str(item.get("desc") or "").strip(),
                url=f"https://www.bilibili.com/video/{bvid}" if bvid else "",
            )
        )
    return videos


def ranking(session: requests.Session, rid: int = 0, kind: str = "all") -> list[Video]:
    """Site-wide ranking — no WBI signature needed, unlike the feed endpoint."""
    payload = get_json(session, RANKING_URL, params={"rid": rid, "type": kind})
    return parse_ranking(payload)


# --- danmaku ----------------------------------------------------------------

def parse_danmaku_xml(data: bytes | str) -> list[Danmaku]:
    """The ``<d p="...">text</d>`` document → records."""
    if isinstance(data, bytes):
        text = _decode(data)
    else:
        text = data
    root = ET.fromstring(text.strip())
    rows: list[Danmaku] = []
    for node in root.iter("d"):
        parts = (node.get("p") or "").split(",")
        if len(parts) < 8:
            continue
        rows.append(
            Danmaku(
                dmid=parts[7],
                time=float(parts[0] or 0),
                mode=int(float(parts[1] or 0)),
                size=int(float(parts[2] or 0)),
                color=f"#{int(float(parts[3] or 0)):06x}",
                created_at=from_timestamp(int(float(parts[4] or 0))),
                text=(node.text or "").strip(),
            )
        )
    return rows


def _decode(raw: bytes) -> str:
    """The endpoint sometimes answers with a raw deflate stream.

    Plain text is tried first — decompressing valid UTF-8 would only ever
    raise, and a failed ``zlib.decompress`` must not mask a good response.
    """
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return _inflate(raw).decode("utf-8")
    except (zlib.error, UnicodeDecodeError):
        return raw.decode("utf-8", errors="replace")


def _inflate(raw: bytes) -> bytes:
    try:
        return zlib.decompress(raw, -zlib.MAX_WBITS)
    except zlib.error:
        return zlib.decompress(raw)


def cid_from_bvid(session: requests.Session, bvid: str) -> int:
    payload = get_json(session, PAGELIST_URL, params={"bvid": bvid})
    pages = payload.get("data") or []
    if not pages:
        raise ValueError(f"no pages for {bvid}")
    return int(pages[0]["cid"])


def fetch_danmaku(session: requests.Session, bvid: str) -> list[Danmaku]:
    cid = cid_from_bvid(session, bvid)
    return parse_danmaku_xml(get_bytes(session, DANMAKU_URL, params={"oid": cid}))


def aid_from_bvid(session: requests.Session, bvid: str) -> int:
    """The reply API wants the numeric aid, users paste bv ids."""
    payload = get_json(session, VIEW_URL, params={"bvid": bvid})
    aid = (payload.get("data") or {}).get("aid")
    if not aid:
        raise ValueError(f"no aid for {bvid}")
    return int(aid)


def extract_bvid(text: str) -> str:
    """Pull a BV id out of a URL, or return the input if it already is one."""
    match = _BVID.search(text or "")
    if not match:
        raise ValueError(f"no BV id in {text!r}")
    return match.group(0)


def session() -> requests.Session:
    return new_session(referer=BILIBILI_REFERER)


__all__ = [
    "parse_comments", "fetch_comments",
    "parse_search", "search",
    "parse_ranking", "ranking",
    "parse_danmaku_xml", "fetch_danmaku", "cid_from_bvid",
    "aid_from_bvid", "extract_bvid", "strip_tags", "session", "get_text",
]
