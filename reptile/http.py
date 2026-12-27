"""HTTP plumbing: one place for headers, retries, timeouts and cookies."""

from __future__ import annotations

import os
import time
from typing import Any

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
)

BILIBILI_REFERER = "https://www.bilibili.com/"


class HttpError(RuntimeError):
    """Non-2xx response, or a payload that is not the JSON we expected."""


def cookies_from_env(name: str = "BILI_COOKIE") -> dict[str, str]:
    """Parse ``SESSDATA=...; bili_jct=...`` from an environment variable.

    Returning an empty dict is fine: bilibili serves the read-only endpoints
    anonymously, it just rate-limits harder and hides some reply pages.
    """
    raw = os.environ.get(name, "").strip()
    cookies: dict[str, str] = {}
    for chunk in raw.split(";"):
        if "=" not in chunk:
            continue
        key, _, value = chunk.partition("=")
        key, value = key.strip(), value.strip()
        if key and value:
            cookies[key] = value
    return cookies


def new_session(cookie_env: str = "BILI_COOKIE", referer: str | None = None) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
    )
    if referer:
        session.headers["Referer"] = referer
    session.cookies.update(cookies_from_env(cookie_env))
    return session


def get(session: requests.Session, url: str, *, params: dict | None = None,
        retries: int = 3, backoff: float = 1.5, timeout: float = 15.0) -> requests.Response:
    """GET with retries on 429/5xx and on connection errors."""
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = session.get(url, params=params, timeout=timeout)
        except requests.RequestException as error:  # network, DNS, timeout
            last_error = error
        else:
            if response.status_code < 400:
                return response
            if response.status_code not in (429, 500, 502, 503, 504):
                raise HttpError(f"HTTP {response.status_code} for {response.url}")
            last_error = HttpError(f"HTTP {response.status_code} for {response.url}")
        if attempt + 1 < retries:
            time.sleep(backoff * (attempt + 1))
    raise HttpError(f"request failed after {retries} attempts: {url}") from last_error


def get_json(session: requests.Session, url: str, *, params: dict | None = None,
             retries: int = 3, timeout: float = 15.0) -> dict[str, Any]:
    response = get(session, url, params=params, retries=retries, timeout=timeout)
    try:
        payload = response.json()
    except ValueError as error:
        raise HttpError(f"response is not JSON: {url}") from error
    if isinstance(payload, dict) and payload.get("code") not in (None, 0):
        raise HttpError(f"api error {payload.get('code')}: {payload.get('message')}")
    return payload


def get_text(session: requests.Session, url: str, *, params: dict | None = None,
             retries: int = 3, timeout: float = 15.0) -> str:
    response = get(session, url, params=params, retries=retries, timeout=timeout)
    response.encoding = response.encoding or "utf-8"
    return response.text


def get_bytes(session: requests.Session, url: str, *, params: dict | None = None,
              retries: int = 3, timeout: float = 15.0) -> bytes:
    return get(session, url, params=params, retries=retries, timeout=timeout).content
