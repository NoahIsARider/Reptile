"""Output side: JSONL, CSV, or MySQL — chosen by the ``--out`` target."""

from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path
from typing import Iterable, Sequence

from .models import Row


def write_jsonl(rows: Iterable[Row], stream) -> int:
    count = 0
    for row in rows:
        stream.write(json.dumps(row.to_row(), ensure_ascii=False) + "\n")
        count += 1
    return count


def write_csv(rows: Sequence[Row], stream, fieldnames: list[str] | None = None) -> int:
    if not rows:
        return 0
    names = fieldnames or rows[0].fieldnames()
    writer = csv.DictWriter(stream, fieldnames=names)
    writer.writeheader()
    for row in rows:
        writer.writerow(row.to_row())
    return len(rows)


def emit(rows: list[Row], out: str = "-", table: str | None = None) -> int:
    """Write to stdout (``-``), a ``.csv``/``.jsonl`` file, or MySQL.

    The MySQL branch is only reached when ``--out mysql`` was asked for, so the
    default path has no database dependency at all.
    """
    if out == "mysql":
        return write_mysql(rows, table)
    if not rows:
        return 0
    if out == "-":
        return write_jsonl(rows, sys.stdout)
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".csv":
        with path.open("w", newline="", encoding="utf-8") as handle:
            return write_csv(rows, handle)
    with path.open("w", encoding="utf-8") as handle:
        return write_jsonl(rows, handle)


def write_mysql(rows: list[Row], table: str | None = None) -> int:
    """Insert rows, creating the table if needed.

    Connection settings come from the environment:
    ``MYSQL_HOST`` / ``MYSQL_PORT`` / ``MYSQL_USER`` / ``MYSQL_PASSWORD`` /
    ``MYSQL_DATABASE``.
    """
    try:
        import pymysql
    except ImportError as error:  # pragma: no cover - depends on the install
        raise RuntimeError("pymysql 未安装：pip install 'reptile[mysql]'") from error
    if not rows:
        return 0

    table = table or rows[0].__class__.__name__.lower()
    names = rows[0].fieldnames()
    types = {int: "BIGINT", float: "DOUBLE", str: "TEXT"}
    columns = ", ".join(
        f"`{name}` {types.get(type(getattr(rows[0], name)), 'TEXT')}" for name in names
    )
    placeholders = ", ".join(["%s"] * len(names))
    quoted = ", ".join(f"`{name}`" for name in names)

    connection = pymysql.connect(
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ.get("MYSQL_USER", "root"),
        password=os.environ.get("MYSQL_PASSWORD", ""),
        database=os.environ.get("MYSQL_DATABASE", "reptile"),
        charset="utf8mb4",
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE TABLE IF NOT EXISTS `{table}` ({columns})")
            cursor.executemany(
                f"INSERT INTO `{table}` ({quoted}) VALUES ({placeholders})",
                [tuple(row.to_row().values()) for row in rows],
            )
        connection.commit()
    finally:
        connection.close()
    return len(rows)
