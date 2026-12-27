"""Douban Top 250 spider.

The original script parsed the page with one long regex; this parses the DOM,
which is what the page actually is. A missing field yields "" instead of
aborting the whole page.
"""

from __future__ import annotations

import re
import time

import requests
from bs4 import BeautifulSoup

from .http import get_text
from .models import Movie

TOP250_URL = "https://movie.douban.com/top250"

_YEAR = re.compile(r"\b(18|19|20)\d{2}\b")


def parse_top250(html: str) -> list[Movie]:
    soup = BeautifulSoup(html, "html.parser")
    rows: list[Movie] = []
    for item in soup.select("ol.grid_view li"):
        rank_node = item.select_one(".pic em")
        title_node = item.select_one(".title")
        if rank_node is None or title_node is None:
            continue  # an ad or a layout change, not a movie

        info = item.select_one(".bd p")
        lines = [line.strip() for line in (info.get_text("\n") if info else "").split("\n") if line.strip()]
        director = lines[0].split(":", 1)[-1].strip() if lines else ""
        meta = [part.strip() for part in lines[1].split("/")] if len(lines) > 1 else []
        year = meta[0] if meta else ""
        country = meta[1] if len(meta) > 1 else ""
        genres = meta[2] if len(meta) > 2 else ""
        if not year:
            found = _YEAR.search(info.get_text(" ") if info else "")
            year = found.group(0) if found else ""

        score_node = item.select_one(".rating_num")
        votes_node = item.select_one(".star span:last-of-type")
        votes_text = votes_node.get_text() if votes_node else ""
        quote_node = item.select_one(".inq")
        link = item.select_one(".hd a")

        rows.append(
            Movie(
                rank=int(rank_node.get_text(strip=True) or 0),
                title=title_node.get_text(strip=True),
                year=year,
                country=country,
                genres=genres,
                director=director,
                score=float(score_node.get_text(strip=True)) if score_node else 0.0,
                votes=int(re.sub(r"\D", "", votes_text) or 0),
                quote=quote_node.get_text(strip=True) if quote_node else "",
                url=link.get("href", "") if link else "",
            )
        )
    return rows


def fetch_top250(session: requests.Session, pages: int = 10, pause: float = 1.0) -> list[Movie]:
    rows: list[Movie] = []
    for page in range(pages):
        html = get_text(session, TOP250_URL, params={"start": page * 25, "filter": ""})
        page_rows = parse_top250(html)
        rows.extend(page_rows)
        if not page_rows:
            break
        time.sleep(pause)
    return rows
