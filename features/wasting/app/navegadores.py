"""Resolve o título da janela do navegador para site, URL e tipo de conteúdo."""
import os
import re
import sqlite3
import time
from urllib.parse import urlsplit

CONFIG_HOME = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
HOME = os.path.expanduser("~")

BROWSERS = {
    "brave-browser": ("Brave", f"{CONFIG_HOME}/BraveSoftware/Brave-Browser"),
    "brave": ("Brave", f"{CONFIG_HOME}/BraveSoftware/Brave-Browser"),
    "google-chrome": ("Google Chrome", f"{CONFIG_HOME}/google-chrome"),
    "chromium": ("Chromium", f"{CONFIG_HOME}/chromium"),
    "vivaldi-stable": ("Vivaldi", f"{CONFIG_HOME}/vivaldi"),
    "microsoft-edge": ("Microsoft Edge", f"{CONFIG_HOME}/microsoft-edge"),
    "firefox": ("Firefox", f"{HOME}/.mozilla/firefox"),
    "zen": ("Zen", f"{HOME}/.zen"),
    "librewolf": ("LibreWolf", f"{HOME}/.librewolf"),
}
SUFFIXES = (
    " - Brave", " — Brave", " - Google Chrome", " - Chromium", " - Vivaldi",
    " - Microsoft​ Edge", " - Microsoft Edge", " — Mozilla Firefox", " - Mozilla Firefox",
    " — LibreWolf", " - LibreWolf", " — Zen Browser", " - Zen Browser",
)
PRIVATE_MARKS = ("Navegação privada", "Private browsing", "Incognito", "Anônima", "Anónima")

SHORT_PATTERNS = (
    re.compile(r"youtube\.com/shorts/"),
    re.compile(r"instagram\.com/(reels?|stories)/"),
    re.compile(r"tiktok\.com/"),
    re.compile(r"facebook\.com/reel/"),
    re.compile(r"kwai\.com/"),
    re.compile(r"snapchat\.com/spotlight"),
)
VIDEO_PATTERNS = (
    re.compile(r"youtube\.com/watch"),
    re.compile(r"youtube\.com/live/"),
    re.compile(r"twitch\.tv/"),
    re.compile(r"netflix\.com/watch"),
    re.compile(r"primevideo\.com/"),
    re.compile(r"disneyplus\.com/"),
    re.compile(r"globoplay\.globo\.com/"),
    re.compile(r"vimeo\.com/\d"),
)


def is_browser(app):
    return app.lower() in BROWSERS


def browser_name(app):
    entry = BROWSERS.get(app.lower())
    return entry[0] if entry else app


def clean_title(title):
    for suffix in SUFFIXES:
        if title.endswith(suffix):
            return title[: -len(suffix)].strip()
    return title.strip()


def is_private(title):
    return any(mark in title for mark in PRIVATE_MARKS)


def site_of(url):
    host = urlsplit(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def kind_of(url):
    if any(pattern.search(url) for pattern in SHORT_PATTERNS):
        return "curto"
    if any(pattern.search(url) for pattern in VIDEO_PATTERNS):
        return "video"
    return "site"


def chromium_profiles(root):
    if not os.path.isdir(root):
        return []
    names = [name for name in os.listdir(root) if name == "Default" or name.startswith("Profile")]
    return [os.path.join(root, name, "History") for name in names]


def firefox_profiles(root):
    if not os.path.isdir(root):
        return []
    found = []
    for name in os.listdir(root):
        candidate = os.path.join(root, name, "places.sqlite")
        if os.path.exists(candidate):
            found.append(candidate)
    return found


def history_files(app):
    entry = BROWSERS.get(app.lower())
    if entry is None:
        return []
    root = entry[1]
    return firefox_profiles(root) if ".mozilla" in root or root.endswith((".zen", ".librewolf")) else chromium_profiles(root)


def query(path, title):
    """Procura a URL mais recente cujo título corresponde à aba em foco."""
    firefox = path.endswith("places.sqlite")
    sql = (
        "SELECT url, last_visit_date FROM moz_places WHERE title = ? ORDER BY last_visit_date DESC LIMIT 1"
        if firefox else
        "SELECT url, last_visit_time FROM urls WHERE title = ? ORDER BY last_visit_time DESC LIMIT 1"
    )
    prefix = (
        "SELECT url, last_visit_date FROM moz_places WHERE title LIKE ? ORDER BY last_visit_date DESC LIMIT 1"
        if firefox else
        "SELECT url, last_visit_time FROM urls WHERE title LIKE ? ORDER BY last_visit_time DESC LIMIT 1"
    )
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro&nolock=1", uri=True, timeout=1.0)
    except sqlite3.Error:
        return None
    try:
        row = connection.execute(sql, (title,)).fetchone()
        if row is None and len(title) > 12:
            row = connection.execute(prefix, (title.replace("%", "") + "%",)).fetchone()
        return row[0] if row else None
    except sqlite3.Error:
        return None
    finally:
        connection.close()


class Resolver:
    """Guarda o resultado por título: a consulta ao histórico é cara e o título repete muito."""

    def __init__(self, ttl=180):
        self.cache = {}
        self.ttl = ttl

    def resolve(self, app, title):
        if not is_browser(app):
            return "", "", "app"
        clean = clean_title(title)
        if not clean or is_private(title):
            return "", "", "site"
        cached = self.cache.get((app, clean))
        now = time.monotonic()
        if cached and now - cached[0] < self.ttl:
            return cached[1]
        url = ""
        for path in history_files(app):
            url = query(path, clean) or ""
            if url:
                break
        if not url:
            # O navegador ainda não gravou o título no histórico: tenta de novo no próximo ciclo.
            return "", "", "site"
        result = (site_of(url), url, kind_of(url))
        self.cache[(app, clean)] = (now, result)
        return result
