import os
import re
from functools import lru_cache

import gi

gi.require_version("GioUnix", "2.0")
from gi.repository import Gio, GioUnix


def app_key(value):
    return re.sub(r"[^\w]", "", value.casefold().removesuffix(".desktop"))


def desktop_names(app):
    return (
        app.get_id(), app.get_startup_wm_class(), app.get_name(),
        os.path.basename(app.get_executable() or ""),
    )


@lru_cache(maxsize=1)
def desktop_apps():
    index = {}
    for app in Gio.AppInfo.get_all():
        if isinstance(app, GioUnix.DesktopAppInfo):
            for name in desktop_names(app):
                if name:
                    index.setdefault(app_key(name), app)
    return index


def app_icons(properties, title):
    candidates = (
        properties.get("application.id"), properties.get("application.icon_name"),
        properties.get("application.process.binary"), title,
    )
    names = tuple(name for name in candidates if name)
    index = desktop_apps()
    app = next((index[app_key(name)] for name in names if app_key(name) in index), None)
    icon = app.get_string("Icon") if app else None
    return tuple(dict.fromkeys(name for name in (candidates[1], icon, *names) if name))
