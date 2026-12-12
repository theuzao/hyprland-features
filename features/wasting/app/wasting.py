#!/usr/bin/env python3
"""Wasting: quanto tempo cada site, aba e aplicativo ficou em foco. Só a informação."""
import os
import sys
from datetime import date, datetime, timedelta

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import armazenamento
import favicons
import navegadores
from visuais import KIND_COLORS, Ring, SoftBars, StackedBar

APPLICATION_ID = "io.github.theuzao.Wasting"
REFRESH_INTERVAL = 15000
KINDS = (
    ("curto", "Vídeo curto", "media-playback-start-symbolic"),
    ("video", "Vídeo", "camera-video-symbolic"),
    ("site", "Sites", "web-browser-symbolic"),
    ("app", "Aplicativos", "view-grid-symbolic"),
)
APP_NAMES = {
    "brave-browser": "Brave", "google-chrome": "Google Chrome", "chromium": "Chromium",
    "firefox": "Firefox", "zen": "Zen", "org.kde.dolphin": "Dolphin", "code": "VS Code",
    "code-oss": "VS Code", "kitty": "Kitty", "Spotify": "Spotify", "discord": "Discord",
}
WEEKDAYS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


def format_span(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}min"
    if minutes:
        return f"{minutes}min {secs:02d}s"
    return f"{secs}s"


def clock(moment):
    return datetime.fromtimestamp(moment).strftime("%H:%M")


def day_prefix(moment):
    """Só nomeia o dia quando o acesso não foi hoje."""
    day = date.fromtimestamp(moment)
    today = date.today()
    if day == today:
        return ""
    if day == today - timedelta(days=1):
        return "ontem "
    return f"{WEEKDAYS[day.weekday()]} "


def format_window(first_seen, last_seen, visits=1):
    """Do primeiro ao último acesso, com o dia quando a janela passa da meia-noite."""
    if not first_seen or not last_seen:
        return ""
    count = f"{visits}× " if visits > 1 else ""
    if date.fromtimestamp(first_seen) == date.fromtimestamp(last_seen):
        return f"{count}{day_prefix(first_seen)}{clock(first_seen)}–{clock(last_seen)}"
    return f"{count}{day_prefix(first_seen)}{clock(first_seen)} → {day_prefix(last_seen)}{clock(last_seen)}"


def value_stack(seconds, when):
    """Tempo somado e, abaixo, o horário em que esse tempo aconteceu."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, valign=Gtk.Align.CENTER)
    value = Gtk.Label(label=format_span(seconds), xalign=1)
    value.add_css_class("row-value")
    box.append(value)
    if when:
        clock_label = Gtk.Label(label=when, xalign=1)
        clock_label.add_css_class("row-clock")
        box.append(clock_label)
    return box


def clean_label(title):
    """Registros antigos ainda trazem o sufixo do navegador no título."""
    return navegadores.clean_title(title or "") or "sem título"


def pretty_name(name):
    if name in APP_NAMES:
        return APP_NAMES[name]
    if "." in name and " " not in name and not name.endswith((".com", ".org", ".net", ".br", ".io", ".dev", ".tv", ".me", ".app")):
        # Classes no padrão io.github.autor.App ficam legíveis pelo último segmento.
        return name.rsplit(".", 1)[-1]
    return name


DESKTOP_ICONS = {}


def desktop_icon(klass):
    """Ícone declarado pela entrada .desktop do aplicativo, casada pela classe da janela."""
    if not DESKTOP_ICONS:
        for info in Gio.AppInfo.get_all():
            if not isinstance(info, Gio.DesktopAppInfo):
                continue
            icon = info.get_icon()
            if icon is None:
                continue
            name = icon.to_string()
            identifier = (info.get_id() or "").removesuffix(".desktop").lower()
            wm_class = (info.get_startup_wm_class() or "").lower()
            for key in (identifier, wm_class):
                if key:
                    DESKTOP_ICONS.setdefault(key, name)
    return DESKTOP_ICONS.get(klass.lower())


def site_icon(name, size=22):
    """Favicon do site, ou o ícone do aplicativo quando o foco não foi no navegador."""
    path = favicons.icon_path(name)
    if path:
        image = Gtk.Image.new_from_file(path)
    else:
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        candidates = (desktop_icon(name), name, name.lower(), name.split(".")[-1].lower())
        chosen = next(
            (item for item in candidates if item and (theme.has_icon(item) or os.path.exists(item))),
            "application-x-executable",
        )
        image = Gtk.Image.new_from_file(chosen) if os.path.exists(chosen) else Gtk.Image.new_from_icon_name(chosen)
    image.set_pixel_size(size)
    frame = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    frame.add_css_class("icon-frame")
    frame.append(image)
    return frame


def kind_icon(key, name, size=14):
    """Ícone da categoria num badge com a cor da própria fatia."""
    image = Gtk.Image.new_from_icon_name(name)
    image.set_pixel_size(size)
    badge = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    badge.add_css_class("kind-badge")
    badge.add_css_class(f"kind-{key}")
    badge.append(image)
    return badge


def section(classes=()):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.add_css_class("section")
    for name in classes:
        box.add_css_class(name)
    return box


def heading(title, subtitle=""):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
    label = Gtk.Label(label=title, xalign=0)
    label.add_css_class("card-title")
    box.append(label)
    if subtitle:
        detail = Gtk.Label(label=subtitle, xalign=0, ellipsize=3)
        detail.add_css_class("card-subtitle")
        box.append(detail)
    return box


class SiteRow(Adw.ExpanderRow):
    def __init__(self, page, name, seconds, kind, visits, share, first_seen=None, last_seen=None):
        window = format_window(first_seen, last_seen)
        subtitle = f"{visits} aberturas · {share:.0f}% do tempo"
        if window:
            subtitle += f" · {window}"
        super().__init__(title=pretty_name(name), subtitle=subtitle)
        self.page = page
        self.name = name
        self.loaded = False
        self.add_prefix(site_icon(name))
        if kind in ("curto", "video"):
            tag = Gtk.Label(label="Vídeo curto" if kind == "curto" else "Vídeo", valign=Gtk.Align.CENTER)
            tag.add_css_class("tag")
            tag.add_css_class("tag-short" if kind == "curto" else "tag-video")
            self.add_suffix(tag)
        self.add_suffix(value_stack(seconds, clock(last_seen) if last_seen else ""))
        self.connect("notify::expanded", self.on_expanded)

    def on_expanded(self, *_args):
        if not self.get_expanded() or self.loaded:
            return
        self.loaded = True
        for row in self.page.titles_of(self.name):
            # Títulos e URLs trazem & e <, que a linha leria como marcação.
            line = Adw.ActionRow(use_markup=False)
            line.set_title(clean_label(row["title"]))
            line.set_subtitle(row["url"] or "")
            line.add_css_class("title-row")
            line.add_suffix(value_stack(
                row["seconds"], format_window(row["first_seen"], row["last_seen"], row["visits"]),
            ))
            self.add_row(line)


class WastingWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Wasting")
        self.add_css_class("wasting-window")
        self.set_default_size(900, 820)
        self.store = armazenamento.Store(read_only=True)
        self.range_days = 1

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        page.add_css_class("page-content")
        page.append(self.build_top())
        page.append(self.build_screen_card())
        page.append(self.build_format_card())
        page.append(self.build_list())

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=page)
        header = Adw.HeaderBar(show_title=False)
        header.add_css_class("flat")
        view = Adw.ToolbarView(content=scroll)
        view.add_css_class("main-surface")
        view.add_top_bar(header)
        self.set_content(view)

        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", self.on_key)
        self.add_controller(controller)

        self.refresh()
        self.timer = GLib.timeout_add(REFRESH_INTERVAL, self.on_tick)
        self.connect("close-request", self.on_close)

    # --- construção ---

    def build_top(self):
        row = Gtk.Box(spacing=12)
        row.add_css_class("top-row")
        title = Gtk.Label(label="Wasting", xalign=0, hexpand=True)
        title.add_css_class("app-title")
        row.append(title)
        segmented = Gtk.Box(spacing=4)
        segmented.add_css_class("segmented")
        self.tabs = {}
        for days, label in ((1, "Hoje"), (7, "7 dias")):
            button = Gtk.Button(label=label)
            button.add_css_class("segment")
            button.connect("clicked", self.on_range, days)
            segmented.append(button)
            self.tabs[days] = button
        self.mark_range(1)
        row.append(segmented)
        return row

    def build_screen_card(self):
        box = section(("section-hero",))
        top = Gtk.Box(spacing=12)
        top.append(heading("Tempo em tela", "Enquanto a tela esteve ligada"))
        box.append(top)

        self.total = Gtk.Label(label="0min", xalign=0)
        self.total.add_css_class("hero-number")
        box.append(self.total)

        self.bars = SoftBars()
        box.append(self.bars)
        return box

    def build_format_card(self):
        box = section()
        box.append(heading("Formato", "Como esse tempo se divide"))

        body = Gtk.Box(spacing=20)
        ring_stack = Gtk.Overlay()
        self.ring = Ring()
        self.ring_label = Gtk.Label(label="0%", halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.ring_label.add_css_class("ring-value")
        ring_stack.set_child(self.ring)
        ring_stack.add_overlay(self.ring_label)
        ring_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER)
        ring_box.append(ring_stack)
        ring_caption = Gtk.Label(label="vídeo curto")
        ring_caption.add_css_class("card-subtitle")
        ring_box.append(ring_caption)
        body.append(ring_box)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, hexpand=True, valign=Gtk.Align.CENTER)
        self.stacked = StackedBar()
        right.append(self.stacked)
        legend = Gtk.Box(spacing=10, homogeneous=True)
        self.kind_values = {}
        for key, label, icon in KINDS:
            item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            caption = Gtk.Box(spacing=8)
            caption.append(kind_icon(key, icon))
            name = Gtk.Label(label=label, xalign=0, valign=Gtk.Align.CENTER)
            name.add_css_class("legend-name")
            caption.append(name)
            value = Gtk.Label(label="0s", xalign=0)
            value.add_css_class("legend-value")
            item.append(caption)
            item.append(value)
            legend.append(item)
            self.kind_values[key] = value
        right.append(legend)
        body.append(right)
        box.append(body)
        return box

    def build_list(self):
        box = section()
        box.append(heading("Sites e aplicativos", "Abra uma linha para ver as abas"))
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class("site-list")
        box.append(self.list)
        self.status = Gtk.Label(label="", xalign=0)
        self.status.add_css_class("card-subtitle")
        box.append(self.status)
        return box

    # --- estado ---

    def mark_range(self, days):
        for key, button in self.tabs.items():
            if key == days:
                button.add_css_class("segment-active")
            else:
                button.remove_css_class("segment-active")

    def on_range(self, _button, days):
        self.range_days = days
        self.mark_range(days)
        self.refresh()

    def bounds(self):
        return armazenamento.day_bounds(days=self.range_days)

    def titles_of(self, name):
        start, end = self.bounds()
        return self.store.titles_of(name, start, end)

    def on_tick(self):
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def refresh(self):
        start, end = self.bounds()
        total = self.store.total(start, end)
        self.total.set_label(format_span(total))

        if self.range_days == 1:
            hours = self.store.by_hour(start, end)
            self.bars.set_series(hours, [f"{hour:02d}h" for hour in range(24)])
            self.bars.label_every = 3
        else:
            per_day = self.store.by_day(start, end)
            today = date.today()
            days = [today - timedelta(days=offset) for offset in range(self.range_days - 1, -1, -1)]
            self.bars.set_series([per_day.get(day, 0.0) for day in days], [WEEKDAYS[day.weekday()] for day in days])
            self.bars.label_every = 1

        kinds = self.store.by_kind(start, end)
        for key, _, _icon in KINDS:
            self.kind_values[key].set_label(format_span(kinds.get(key, 0.0)))
        self.stacked.set_parts([(key, kinds.get(key, 0.0)) for key, _, _icon in KINDS])
        short = kinds.get("curto", 0.0)
        self.ring.set_fraction(short / total if total else 0.0)
        self.ring_label.set_label(f"{short * 100 / total:.0f}%" if total else "0%")

        while (row := self.list.get_first_child()) is not None:
            self.list.remove(row)
        rows = self.store.by_site(start, end)
        for row in rows:
            share = row["seconds"] * 100 / total if total else 0
            self.list.append(SiteRow(
                self, row["name"], row["seconds"], row["kind"], row["visits"], share,
                row["first_seen"], row["last_seen"],
            ))
        first = self.store.first_day()
        self.status.set_label(
            f"{len(rows)} itens · dados locais desde {first.strftime('%d/%m/%Y')}"
            if rows else
            "Sem registros ainda. O coletor grava enquanto você usa o computador."
        )

    def on_close(self, *_args):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        self.store.close()
        return False

    def on_key(self, _controller, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False


STYLE = """
.wasting-window { background: #f1f4f9; color: #0f172a; }
.wasting-window headerbar { background: transparent; box-shadow: none; border: none;
                            min-height: 30px; padding: 6px 10px 0; }
.main-surface { background: #f1f4f9; }
.page-content { padding: 0 0 24px; }
.section { padding: 0 18px; }
.section-hero { padding: 0 18px; }
.top-row { padding: 14px 18px 2px; }

.app-title { font-size: 1.45em; font-weight: 700; color: #0f172a; }
.card-title { font-size: 1.05em; font-weight: 650; color: #0f172a; }
.card-subtitle { font-size: 0.86em; color: #64748b; }
.hero-number { font-size: 2.9em; font-weight: 700; color: #0f172a; }

.kind-badge { border-radius: 9px; padding: 5px; }
.kind-curto { background: rgba(47, 107, 255, 0.12); color: #2f6bff; }
.kind-video { background: rgba(148, 120, 245, 0.14); color: #7a5cf0; }
.kind-site { background: rgba(34, 194, 143, 0.14); color: #12a070; }
.kind-app { background: rgba(100, 116, 139, 0.14); color: #5c6b80; }

.segmented { background: #e6eaf2; border-radius: 999px; padding: 4px; }
.segment { background: transparent; background-image: none; box-shadow: none; border: none;
           border-radius: 999px; padding: 6px 18px; min-height: 32px;
           color: #64748b; font-size: 0.88em; font-weight: 600; }
.segment:hover { color: #0f172a; }
.segment-active { background: #ffffff; color: #0f172a;
                  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.10); }

.ring-value { font-size: 1.15em; font-weight: 700; color: #0f172a; }
.legend-name { font-size: 0.82em; color: #64748b; }
.legend-value { font-size: 1.0em; font-weight: 650; color: #0f172a; }

.site-list { background: transparent; }
.site-list > row { background: #ffffff; border-radius: 18px; margin-top: 8px;
                   box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05); }
.site-list row { min-height: 58px; }
.site-list title { font-size: 0.98em; font-weight: 600; color: #0f172a; }
.site-list subtitle { font-size: 0.80em; color: #5c6b80; }
.title-row { background: #f6f8fc; }
.icon-frame { background: #ffffff; border-radius: 12px; padding: 7px;
              box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08); }
.row-value { font-size: 0.92em; font-weight: 650; color: #0f172a; padding: 0 6px; }
.row-clock { font-size: 0.74em; color: #64748b; padding: 0 6px; }
.tag { border-radius: 999px; padding: 3px 10px; font-size: 0.72em; font-weight: 600; }
.tag-short { background: rgba(47, 107, 255, 0.12); color: #2f6bff; }
.tag-video { background: rgba(148, 120, 245, 0.14); color: #7a5cf0; }

.wasting-window windowcontrols button { background: transparent; color: #94a3b8;
                                        min-width: 30px; min-height: 30px; }
.wasting-window windowcontrols button:hover { color: #0f172a; }
.wasting-window scrollbar { background: transparent; }
.wasting-window scrollbar slider { background: rgba(15, 23, 42, 0.18); border: none;
                                   min-width: 8px; min-height: 8px; margin: 3px; }
.wasting-window button:focus-visible, .wasting-window row:focus-visible {
    outline: 2px solid #2f6bff; outline-offset: -2px; }
"""


class WastingApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APPLICATION_ID)
        self.connect("activate", self.on_activate)

    def on_activate(self, _app):
        window = self.get_active_window()
        if window is None:
            self.get_style_manager().set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
            css = Gtk.CssProvider()
            css.load_from_string(STYLE)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
            window = WastingWindow(self)
        window.present()


if __name__ == "__main__":
    sys.exit(WastingApp().run(sys.argv))
