#!/usr/bin/env python3
"""Wasting: quanto tempo cada site, aba e aplicativo ficou em foco. Só a informação."""
import os
import sys
from datetime import date, timedelta

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gdk, GLib, Gtk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import armazenamento
import favicons
import navegadores
from graficos import DotBar, DotText, StatusDot

APPLICATION_ID = "io.github.theuzao.Wasting"
REFRESH_INTERVAL = 15000
KINDS = (
    ("curto", "VÍDEO CURTO"),
    ("video", "VÍDEO"),
    ("site", "SITES"),
    ("app", "APLICATIVOS"),
)
APP_NAMES = {
    "brave-browser": "Brave", "google-chrome": "Google Chrome", "chromium": "Chromium",
    "firefox": "Firefox", "zen": "Zen", "org.kde.dolphin": "Dolphin", "code": "VS Code",
    "code-oss": "VS Code", "kitty": "Kitty", "Spotify": "Spotify", "discord": "Discord",
}


def format_span(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def clock_text(seconds):
    """Número grande: horas e minutos acima de uma hora, minutos e segundos abaixo dela."""
    total = int(seconds)
    if total >= 3600:
        return f"{total // 3600}:{total % 3600 // 60:02d}"
    return f"{total // 60}:{total % 60:02d}"


def clean_label(title):
    """Registros antigos ainda trazem o sufixo do navegador no título."""
    return navegadores.clean_title(title or "") or "sem título"


def pretty_name(name):
    return APP_NAMES.get(name, name)


def card(title=""):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.add_css_class("card-panel")
    if title:
        label = Gtk.Label(label=title, xalign=0)
        label.add_css_class("card-title")
        box.append(label)
    return box


def card_header(name, subtitle="", live=False):
    header = Gtk.Box(spacing=10)
    titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, hexpand=True)
    title = Gtk.Label(label=name, xalign=0)
    title.add_css_class("card-title")
    titles.append(title)
    if subtitle:
        detail = Gtk.Label(label=subtitle, xalign=0, ellipsize=3)
        detail.add_css_class("card-subtitle")
        titles.append(detail)
    header.append(titles)
    if live:
        header.append(StatusDot())
    return header


class HourBars(Gtk.DrawingArea):
    """Uma coluna de pontos por hora do dia, com as marcas de hora embaixo."""

    def __init__(self, rows=9, dot_size=5):
        super().__init__()
        self.rows = rows
        self.dot_size = dot_size
        self.values = [0.0] * 24
        self.set_hexpand(True)
        self.set_content_height(rows * (dot_size + 4) + 18)
        self.set_draw_func(self.draw)

    def set_values(self, values):
        self.values = list(values)
        self.queue_draw()

    def draw(self, _area, context, width, height):
        from graficos import OFF, WHITE, dot

        peak = max(self.values) or 1.0
        pitch = self.dot_size + 4
        column = width / 24
        for index in range(24):
            lit = round(self.values[index] / peak * self.rows)
            center = index * column + column / 2 - self.dot_size / 2
            for row in range(self.rows):
                level = self.rows - row
                context.set_source_rgb(*WHITE) if level <= lit else context.set_source_rgba(*OFF)
                dot(context, center, row * pitch, self.dot_size)
            if index % 3 == 0:
                context.select_font_face("monospace")
                context.set_font_size(8)
                context.set_source_rgba(1, 1, 1, 0.30)
                label = f"{index:02d}"
                extents = context.text_extents(label)
                context.move_to(index * column + column / 2 - extents.width / 2, height - 4)
                context.show_text(label)


class DayBars(Gtk.DrawingArea):
    """Uma coluna por dia da janela de sete dias."""

    def __init__(self, rows=9, dot_size=6):
        super().__init__()
        self.rows = rows
        self.dot_size = dot_size
        self.values = []
        self.set_hexpand(True)
        self.set_content_height(rows * (dot_size + 4) + 18)
        self.set_draw_func(self.draw)

    def set_values(self, values):
        self.values = list(values)
        self.queue_draw()

    def draw(self, _area, context, width, height):
        from graficos import OFF, WHITE, dot

        if not self.values:
            return
        peak = max(seconds for _, seconds in self.values) or 1.0
        pitch = self.dot_size + 4
        column = width / len(self.values)
        weekdays = ("SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM")
        for index, (day, seconds) in enumerate(self.values):
            lit = round(seconds / peak * self.rows)
            center = index * column + column / 2 - self.dot_size / 2
            for row in range(self.rows):
                level = self.rows - row
                context.set_source_rgb(*WHITE) if level <= lit else context.set_source_rgba(*OFF)
                dot(context, center, row * pitch, self.dot_size)
            context.select_font_face("monospace")
            context.set_font_size(8)
            context.set_source_rgba(1, 1, 1, 0.30)
            label = weekdays[day.weekday()]
            extents = context.text_extents(label)
            context.move_to(index * column + column / 2 - extents.width / 2, height - 4)
            context.show_text(label)


def site_icon(name, size=22):
    """Favicon do site, ou o ícone do aplicativo quando o foco não foi no navegador."""
    path = favicons.icon_path(name)
    if path:
        image = Gtk.Image.new_from_file(path)
    else:
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        candidates = (name, name.lower(), name.split(".")[-1].lower(), "application-x-executable")
        chosen = next((item for item in candidates if theme.has_icon(item)), "application-x-executable")
        image = Gtk.Image.new_from_icon_name(chosen)
    image.set_pixel_size(size)
    image.add_css_class("site-icon")
    image.set_valign(Gtk.Align.CENTER)
    return image


class SiteRow(Adw.ExpanderRow):
    def __init__(self, page, name, seconds, kind, visits, share):
        super().__init__(title=pretty_name(name), subtitle=f"{visits} aberturas · {share:.0f}% do tempo")
        self.page = page
        self.name = name
        self.loaded = False
        self.add_prefix(site_icon(name))
        value = Gtk.Label(label=format_span(seconds), valign=Gtk.Align.CENTER)
        value.add_css_class("row-value")
        if kind in ("curto", "video"):
            tag = Gtk.Label(label="CURTO" if kind == "curto" else "VÍDEO", valign=Gtk.Align.CENTER)
            tag.add_css_class("row-mark")
            self.add_suffix(tag)
        self.add_suffix(value)
        self.connect("notify::expanded", self.on_expanded)

    def on_expanded(self, *_args):
        if not self.get_expanded() or self.loaded:
            return
        self.loaded = True
        for row in self.page.titles_of(self.name):
            line = Adw.ActionRow(title=clean_label(row["title"]), subtitle=row["url"] or "")
            line.add_css_class("title-row")
            value = Gtk.Label(label=format_span(row["seconds"]), valign=Gtk.Align.CENTER)
            value.add_css_class("row-value")
            line.add_suffix(value)
            self.add_row(line)


class WastingWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Wasting")
        self.add_css_class("wasting-window")
        self.set_default_size(900, 820)
        self.store = armazenamento.Store(read_only=True)
        self.range_days = 1

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        content.append(self.build_switcher())

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.add_css_class("page-content")

        total_card = card()
        total_card.append(card_header("TEMPO EM TELA", "Enquanto a tela esteve ligada", live=True))
        clock = Gtk.Box(spacing=10, halign=Gtk.Align.START)
        self.clock = DotText("0:00", dot_size=6)
        self.clock_unit = Gtk.Label(label="H", valign=Gtk.Align.END)
        self.clock_unit.add_css_class("unit-label")
        clock.append(self.clock)
        clock.append(self.clock_unit)
        total_card.append(clock)
        self.hours = HourBars()
        self.days = DayBars()
        self.days.set_visible(False)
        total_card.append(self.hours)
        total_card.append(self.days)
        page.append(total_card)

        kind_card = card()
        kind_card.append(card_header("FORMATO", "Como esse tempo se divide"))
        self.kind_bar = DotBar(height=14, segments=64)
        kind_card.append(self.kind_bar)
        self.kind_row = Gtk.Box(spacing=10, homogeneous=True)
        self.kind_values = {}
        for key, label in KINDS:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            caption = Gtk.Label(label=label, xalign=0)
            caption.add_css_class("stat-title")
            value = Gtk.Label(label="--", xalign=0)
            value.add_css_class("stat-value")
            box.append(caption)
            box.append(value)
            self.kind_row.append(box)
            self.kind_values[key] = value
        kind_card.append(self.kind_row)
        page.append(kind_card)

        list_header = card_header("SITES E APLICATIVOS", "Toque para ver as abas")
        page.append(list_header)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class("site-list")
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=self.list)
        page.append(scroller)

        self.status = Gtk.Label(label="", xalign=0)
        self.status.add_css_class("card-footer")
        page.append(self.status)

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=page)
        content.append(scroll)
        self.set_content(self.build_shell(content))

        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", self.on_key)
        self.add_controller(controller)

        self.refresh()
        self.timer = GLib.timeout_add(REFRESH_INTERVAL, self.on_tick)
        self.connect("close-request", self.on_close)

    def build_shell(self, content):
        header = Adw.HeaderBar(show_title=False)
        header.add_css_class("flat")
        view = Adw.ToolbarView(content=content)
        view.add_css_class("main-surface")
        view.add_top_bar(header)
        return view

    def build_switcher(self):
        box = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        box.add_css_class("switcher")
        self.tabs = {}
        for days, title in ((1, "Hoje"), (7, "7 dias")):
            button = Gtk.Button(label=title)
            button.add_css_class("pill-button")
            button.connect("clicked", self.on_range, days)
            box.append(button)
            self.tabs[days] = button
        self.mark_range(1)
        return box

    def mark_range(self, days):
        for key, button in self.tabs.items():
            if key == days:
                button.add_css_class("accent-button")
            else:
                button.remove_css_class("accent-button")

    def on_range(self, _button, days):
        self.range_days = days
        self.mark_range(days)
        self.hours.set_visible(days == 1)
        self.days.set_visible(days != 1)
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
        self.clock.set_text(clock_text(total))
        self.clock_unit.set_label("H" if total >= 3600 else "MIN")

        if self.range_days == 1:
            self.hours.set_values(self.store.by_hour(start, end))
        else:
            per_day = self.store.by_day(start, end)
            today = date.today()
            self.days.set_values([
                (today - timedelta(days=offset), per_day.get(today - timedelta(days=offset), 0.0))
                for offset in range(self.range_days - 1, -1, -1)
            ])

        kinds = self.store.by_kind(start, end)
        for key, _ in KINDS:
            seconds = kinds.get(key, 0.0)
            self.kind_values[key].set_label(format_span(seconds) if seconds else "--")
        short = kinds.get("curto", 0.0)
        video = kinds.get("video", 0.0)
        self.kind_bar.set_values(short / total if total else 0.0, video / total if total else 0.0)

        while (row := self.list.get_first_child()) is not None:
            self.list.remove(row)
        rows = self.store.by_site(start, end)
        for row in rows:
            share = row["seconds"] * 100 / total if total else 0
            self.list.append(SiteRow(self, row["name"], row["seconds"], row["kind"], row["visits"], share))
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
.wasting-window { background: #1c1c1c; color: #f4f4f4; }
.wasting-window headerbar { background: transparent; box-shadow: none; padding: 6px 10px 0;
                            border: none; min-height: 34px; }
.main-surface { background: #1c1c1c; }
.switcher { padding: 2px 0 10px; }
.switcher button { min-height: 32px; padding: 4px 16px; }

.page-content { padding: 12px 16px 16px; }
.card-panel { background: #000000; border-radius: 24px; padding: 16px 20px 18px; }
.card-title { font-family: "Adwaita Mono", monospace; font-size: 0.78em; letter-spacing: 0.22em; color: #ffffff; }
.card-subtitle { font-size: 0.86em; color: #a6a6a6; }
.card-footer { font-family: "Adwaita Mono", monospace; font-size: 0.72em; letter-spacing: 0.10em; color: #999999; }
.unit-label { font-family: "Adwaita Mono", monospace; font-size: 1.05em; letter-spacing: 0.14em;
              color: #c4c4c4; padding-bottom: 3px; }
.stat-title { font-family: "Adwaita Mono", monospace; font-size: 0.68em; letter-spacing: 0.18em; color: #9a9a9a; }
.stat-value { font-family: "Adwaita Mono", monospace; font-size: 1.04em; color: #f4f4f4; }

.pill-button { background: #161616; background-image: none; color: #d8d8d8;
               border: 1px solid rgba(255,255,255,0.10); border-radius: 999px; box-shadow: none;
               padding: 6px 18px; min-height: 32px;
               font-family: "Adwaita Mono", monospace; font-size: 0.72em; letter-spacing: 0.16em; }
.pill-button:hover { background: #242424; color: #ffffff; }
.pill-button.accent-button { background: #ffffff; background-image: none; color: #000000; border-color: #ffffff; }
.pill-button.accent-button:hover { background: #e8e8e8; }

.site-list { background: transparent; }
.site-list > row { background: #000000; border-radius: 18px; margin-bottom: 6px; }
.site-list row { min-height: 54px; }
.site-list title { font-size: 0.96em; color: #ededed; }
.site-list subtitle { font-family: "Adwaita Mono", monospace; font-size: 0.70em;
                      letter-spacing: 0.08em; color: #9a9a9a; }
.title-row { background: #0b0b0b; }
.row-value { font-family: "Adwaita Mono", monospace; font-size: 0.86em; color: #d2d2d2;
             padding: 0 4px; }
.site-icon { border-radius: 6px; }
.row-mark { font-family: "Adwaita Mono", monospace; font-size: 0.62em; letter-spacing: 0.16em;
            color: #000000; background: #ffffff; border-radius: 999px; padding: 2px 8px; }

.wasting-window windowcontrols button { background: transparent; color: #9a9a9a;
                                        min-width: 32px; min-height: 32px; }
.wasting-window windowcontrols button:hover { color: #ffffff; }
.wasting-window scrollbar { background: transparent; }
.wasting-window scrollbar slider { background: rgba(255,255,255,0.14); border: none;
                                   min-width: 8px; min-height: 8px; margin: 3px; }
.wasting-window button:focus-visible, .wasting-window row:focus-visible {
    outline: 2px solid #ffffff; outline-offset: -2px; }
"""


class WastingApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APPLICATION_ID)
        self.connect("activate", self.on_activate)

    def on_activate(self, _app):
        window = self.get_active_window()
        if window is None:
            self.get_style_manager().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            css = Gtk.CssProvider()
            css.load_from_string(STYLE)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
            window = WastingWindow(self)
        window.present()


if __name__ == "__main__":
    sys.exit(WastingApp().run(sys.argv))
