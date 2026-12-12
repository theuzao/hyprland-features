"""Banco local do tempo em foco. Nada sai da máquina."""
import os
import sqlite3
import time
from datetime import date, datetime, timedelta

DATA_HOME = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
DB_DIR = os.path.join(DATA_HOME, "wasting")
DB_PATH = os.path.join(DB_DIR, "wasting.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS focus (
    id      INTEGER PRIMARY KEY,
    started REAL NOT NULL,
    ended   REAL NOT NULL,
    app     TEXT NOT NULL,
    title   TEXT NOT NULL,
    site    TEXT NOT NULL DEFAULT '',
    url     TEXT NOT NULL DEFAULT '',
    kind    TEXT NOT NULL DEFAULT 'app'
);
CREATE INDEX IF NOT EXISTS focus_started ON focus(started);
CREATE INDEX IF NOT EXISTS focus_site ON focus(site);
"""


def connect(read_only=False):
    os.makedirs(DB_DIR, exist_ok=True)
    if read_only and os.path.exists(DB_PATH):
        connection = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=2.0)
    else:
        connection = sqlite3.connect(DB_PATH, timeout=5.0)
        connection.executescript(SCHEMA)
        connection.execute("PRAGMA journal_mode=WAL")
    connection.row_factory = sqlite3.Row
    return connection


def day_bounds(day=None, days=1):
    day = day or date.today()
    start = datetime(day.year, day.month, day.day) - timedelta(days=days - 1)
    end = datetime(day.year, day.month, day.day) + timedelta(days=1)
    return start.timestamp(), end.timestamp()


class Store:
    def __init__(self, read_only=False):
        self.connection = connect(read_only)
        self.open_id = None

    def close(self):
        self.connection.close()

    def record(self, started, ended, app, title, site, url, kind, reuse=False):
        """Grava o trecho em foco. `reuse` atualiza o trecho ainda aberto."""
        if ended - started < 1.0:
            return self.open_id
        if reuse and self.open_id is not None:
            # O site pode ser descoberto depois do início do trecho, quando o histórico grava o título.
            self.connection.execute(
                "UPDATE focus SET ended = ?, site = ?, url = ?, kind = ? WHERE id = ?",
                (ended, site, url, kind, self.open_id),
            )
        else:
            cursor = self.connection.execute(
                "INSERT INTO focus (started, ended, app, title, site, url, kind) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (started, ended, app, title, site, url, kind),
            )
            self.open_id = cursor.lastrowid
        self.connection.commit()
        return self.open_id

    def seal(self):
        self.open_id = None

    # --- consultas ---

    def total(self, start, end):
        row = self.connection.execute(
            "SELECT COALESCE(SUM(ended - started), 0) AS seconds FROM focus WHERE started >= ? AND started < ?",
            (start, end),
        ).fetchone()
        return row["seconds"]

    def by_site(self, start, end, limit=40):
        return self.connection.execute(
            """SELECT CASE WHEN site = '' THEN app ELSE site END AS name,
                      SUM(ended - started) AS seconds,
                      MAX(kind) AS kind,
                      COUNT(*) AS visits,
                      MIN(started) AS first_seen,
                      MAX(ended) AS last_seen
               FROM focus WHERE started >= ? AND started < ?
               GROUP BY name ORDER BY seconds DESC LIMIT ?""",
            (start, end, limit),
        ).fetchall()

    def by_kind(self, start, end):
        rows = self.connection.execute(
            """SELECT kind, SUM(ended - started) AS seconds FROM focus
               WHERE started >= ? AND started < ? GROUP BY kind""",
            (start, end),
        ).fetchall()
        return {row["kind"]: row["seconds"] for row in rows}

    def by_hour(self, start, end):
        hours = [0.0] * 24
        for row in self.connection.execute(
            "SELECT started, ended FROM focus WHERE started >= ? AND started < ?", (start, end)
        ):
            hour = datetime.fromtimestamp(row["started"]).hour
            hours[hour] += row["ended"] - row["started"]
        return hours

    def by_day(self, start, end):
        days = {}
        for row in self.connection.execute(
            "SELECT started, ended FROM focus WHERE started >= ? AND started < ?", (start, end)
        ):
            key = date.fromtimestamp(row["started"])
            days[key] = days.get(key, 0.0) + (row["ended"] - row["started"])
        return days

    def titles_of(self, name, start, end, limit=12):
        return self.connection.execute(
            """SELECT title, SUM(ended - started) AS seconds, MAX(url) AS url, COUNT(*) AS visits,
                      MIN(started) AS first_seen, MAX(ended) AS last_seen
               FROM focus WHERE started >= ? AND started < ?
                 AND (site = ? OR (site = '' AND app = ?))
               GROUP BY title ORDER BY seconds DESC LIMIT ?""",
            (start, end, name, name, limit),
        ).fetchall()

    def first_day(self):
        row = self.connection.execute("SELECT MIN(started) AS first FROM focus").fetchone()
        return date.fromtimestamp(row["first"]) if row and row["first"] else date.today()
