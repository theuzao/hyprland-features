"""Ícone de cada site, lido dos bancos de favicon dos navegadores instalados."""
import os
import sqlite3

from navegadores import BROWSERS

CACHE_HOME = os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache"))
ICON_DIR = os.path.join(CACHE_HOME, "wasting", "icons")

CHROMIUM_SQL = """
SELECT fb.image_data, fb.width FROM icon_mapping im
JOIN favicon_bitmaps fb ON fb.icon_id = im.icon_id
WHERE im.page_url LIKE ? AND length(fb.image_data) > 0
ORDER BY fb.width DESC LIMIT 1
"""
FIREFOX_SQL = """
SELECT i.data, i.width FROM moz_icons i
JOIN moz_icons_to_pages ip ON ip.icon_id = i.id
JOIN moz_pages_w_icons p ON p.id = ip.page_id
WHERE p.page_url LIKE ? AND length(i.data) > 0
ORDER BY i.width DESC LIMIT 1
"""


def databases():
    seen = []
    for _, (_, root) in BROWSERS.items():
        if not os.path.isdir(root):
            continue
        if ".mozilla" in root or root.endswith((".zen", ".librewolf")):
            for name in os.listdir(root):
                path = os.path.join(root, name, "favicons.sqlite")
                if os.path.exists(path) and path not in seen:
                    seen.append(path)
        else:
            for name in os.listdir(root):
                if name != "Default" and not name.startswith("Profile"):
                    continue
                path = os.path.join(root, name, "Favicons")
                if os.path.exists(path) and path not in seen:
                    seen.append(path)
    return seen


def fetch(path, site):
    sql = FIREFOX_SQL if path.endswith("favicons.sqlite") else CHROMIUM_SQL
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro&nolock=1", uri=True, timeout=1.0)
    except sqlite3.Error:
        return None
    try:
        for pattern in (f"https://{site}/%", f"https://www.{site}/%", f"%//{site}/%", f"%//%.{site}/%"):
            row = connection.execute(sql, (pattern,)).fetchone()
            if row and row[0]:
                return bytes(row[0])
    except sqlite3.Error:
        return None
    finally:
        connection.close()
    return None


def icon_path(site):
    """Devolve o PNG do favicon em cache, ou None quando nenhum navegador tem o ícone."""
    # Sem ponto não é domínio: é classe de janela, e buscar favicon para ela traz o ícone errado.
    if not site or "/" in site or "." not in site or " " in site:
        return None
    os.makedirs(ICON_DIR, exist_ok=True)
    cached = os.path.join(ICON_DIR, f"{site}.png")
    missing = os.path.join(ICON_DIR, f"{site}.missing")
    if os.path.exists(cached):
        return cached
    if os.path.exists(missing):
        return None
    for path in databases():
        data = fetch(path, site)
        if data:
            with open(cached, "wb") as handle:
                handle.write(data)
            return cached
    open(missing, "wb").close()
    return None
