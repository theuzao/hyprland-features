#!/usr/bin/env python3
import os
import sys
import threading

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gdk, GLib, Gtk

import cpu_stats
import limpeza
import processos
from graficos import CoreBars, DotBar, DotGraph, DotText, StatusDot

APPLICATION_ID = "io.github.theuzao.MonitorDeCpu"
PERFORMANCE_INTERVAL = 1000
PROCESS_INTERVAL = 2000
PROCESS_LIMIT = 60


def format_bytes(value):
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            decimals = 0 if unit in ("B", "KB") or size >= 100 else 1
            return f"{size:.{decimals}f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def split_bytes(value):
    """Separa número e unidade: a matriz de pontos desenha apenas dígitos."""
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            decimals = 1 if size < 100 and unit not in ("B", "KB") else 0
            return f"{size:.{decimals}f}", unit
        size /= 1024
    return f"{size:.0f}", "TB"


def format_uptime(seconds):
    minutes, _ = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"{days}d {hours:02d}h {minutes:02d}m"
    return f"{hours:02d}h {minutes:02d}m"


def card(title=""):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.add_css_class("card-panel")
    if title:
        label = Gtk.Label(label=title, xalign=0)
        label.add_css_class("card-title")
        box.append(label)
    return box


def card_header(name, subtitle="", live=False):
    """Cabeçalho de seção. O ponto vermelho marca leitura ao vivo, não decoração."""
    header = Gtk.Box(spacing=10)
    titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, hexpand=True)
    title = Gtk.Label(label=name, xalign=0)
    title.add_css_class("card-title")
    titles.append(title)
    detail = None
    if subtitle:
        detail = Gtk.Label(label=subtitle, xalign=0, ellipsize=3)
        detail.add_css_class("card-subtitle")
        titles.append(detail)
    header.append(titles)
    if live:
        header.append(StatusDot())
    return header, detail


def stat(title, value):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.set_hexpand(True)
    caption = Gtk.Label(label=title, xalign=0)
    caption.add_css_class("stat-title")
    number = Gtk.Label(label=value, xalign=0)
    number.add_css_class("stat-value")
    box.append(caption)
    box.append(number)
    return box, number


class PerformancePage(Gtk.ScrolledWindow):
    def __init__(self, sampler):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.sampler = sampler
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        content.add_css_class("page-content")

        cpu_card = card()
        header, _ = card_header("CPU", sampler.model, live=True)
        cpu_card.append(header)

        self.usage = DotText("0%", dot_size=6)
        self.usage.set_halign(Gtk.Align.START)
        cpu_card.append(self.usage)

        self.graph = DotGraph(rows=12)
        cpu_card.append(self.graph)

        grid = Gtk.Box(spacing=10, homogeneous=True)
        self.speed, self.speed_value = stat("VELOCIDADE", "--")
        self.temperature, self.temperature_value = stat("TEMPERATURA", "--")
        self.tasks, self.tasks_value = stat("PROCESSOS", "--")
        self.threads, self.threads_value = stat("THREADS", "--")
        self.uptime, self.uptime_value = stat("TEMPO LIGADO", "--")
        for item in (self.speed, self.temperature, self.tasks, self.threads, self.uptime):
            grid.append(item)
        cpu_card.append(grid)

        footer = Gtk.Box(spacing=10)
        caches = "  ·  ".join(f"{name} {size}" for name, size in sorted(sampler.caches.items()))
        details = Gtk.Label(
            label=f"{sampler.cores} núcleos · {sampler.threads} threads · {caches}",
            xalign=0, hexpand=True, ellipsize=3, valign=Gtk.Align.CENTER,
        )
        details.add_css_class("card-footer")
        self.cores_toggle = Gtk.ToggleButton(label="NÚCLEOS")
        self.cores_toggle.add_css_class("pill-button")
        self.cores_toggle.connect("toggled", self.on_cores_toggled)
        footer.append(details)
        footer.append(self.cores_toggle)
        cpu_card.append(footer)

        self.cores = CoreBars(sampler.threads)
        self.cores_revealer = Gtk.Revealer(child=self.cores, transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        cpu_card.append(self.cores_revealer)
        content.append(cpu_card)

        memory_card = card()
        memory_header, _ = card_header("MEMÓRIA")
        self.memory_detail = Gtk.Label(label="--", xalign=1, valign=Gtk.Align.CENTER)
        self.memory_detail.add_css_class("card-footer")
        memory_header.insert_child_after(self.memory_detail, memory_header.get_first_child())
        memory_card.append(memory_header)

        self.memory_usage = DotText("0%", dot_size=5)
        self.memory_usage.set_halign(Gtk.Align.START)
        memory_card.append(self.memory_usage)
        self.memory_bar = DotBar()
        memory_card.append(self.memory_bar)
        self.memory_footer = Gtk.Label(label="--", xalign=0)
        self.memory_footer.add_css_class("card-footer")
        memory_card.append(self.memory_footer)
        self.swap_bar = DotBar(height=6, segments=56, radius=1)
        memory_card.append(self.swap_bar)
        content.append(memory_card)

        self.set_child(content)

    def on_cores_toggled(self, button):
        self.cores_revealer.set_reveal_child(button.get_active())

    def update(self, usage, memory):
        self.usage.set_text(f"{usage.total:.0f}%")
        self.graph.push(usage.total)
        if self.cores_toggle.get_active():
            self.cores.push(usage.cores)
        self.speed_value.set_label(f"{usage.frequency / 1000:.2f} GHz")
        self.temperature_value.set_label(
            f"{usage.temperature:.0f} °C" if usage.temperature is not None else "--"
        )
        self.tasks_value.set_label(str(usage.processes))
        self.threads_value.set_label(str(usage.threads))
        self.uptime_value.set_label(format_uptime(cpu_stats.uptime()))
        self.memory_usage.set_text(f"{memory.percent:.0f}%")
        self.memory_detail.set_label(f"{format_bytes(memory.used)} de {format_bytes(memory.total)}")
        self.memory_bar.set_values(memory.percent / 100, memory.cached / memory.total if memory.total else 0)
        swap = (
            f"swap {format_bytes(memory.swap_used)} de {format_bytes(memory.swap_total)}"
            if memory.swap_total else "sem swap"
        )
        self.memory_footer.set_label(f"cache {format_bytes(memory.cached)} · {swap}")
        self.swap_bar.set_values(memory.swap_percent / 100)


class ProcessRow(Gtk.Box):
    def __init__(self, item, mark=None):
        super().__init__(spacing=8)
        self.pid = item.pid
        self.add_css_class("process-row")
        names = Gtk.Box(spacing=8, hexpand=True)
        self.title = Gtk.Label(label=item.title, xalign=0, ellipsize=3)
        self.title.add_css_class("process-name")
        self.mark = Gtk.Label(label="", xalign=0, valign=Gtk.Align.CENTER, visible=False)
        self.mark.add_css_class("row-mark")
        names.append(self.title)
        names.append(self.mark)
        self.identifier = Gtk.Label(label="", xalign=1, width_chars=9)
        self.identifier.add_css_class("process-meta")
        self.cpu = Gtk.Label(label="", xalign=1, width_chars=7)
        self.cpu.add_css_class("process-value")
        self.memory = Gtk.Label(label="", xalign=1, width_chars=9)
        self.memory.add_css_class("process-value")
        for widget in (names, self.identifier, self.cpu, self.memory):
            self.append(widget)
        self.update(item, mark)

    def update(self, item, mark=None):
        count = getattr(item, "count", 1)
        self.mark.set_label(mark or "")
        self.mark.set_visible(bool(mark))
        self.title.set_label(item.title)
        self.identifier.set_label(f"{count} PROC" if count > 1 else str(item.pid))
        self.cpu.set_label(f"{item.cpu:.1f}%")
        self.memory.set_label(format_bytes(item.memory))
        if item.cpu >= 20:
            self.cpu.add_css_class("hot")
        else:
            self.cpu.remove_css_class("hot")


class ProcessPage(Gtk.Box):
    ORDERS = (("CPU", "cpu"), ("MEMÓRIA", "memory"), ("NOME", "name"))

    def __init__(self, sampler, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add_css_class("page-content")
        self.sampler = sampler
        self.window = window
        self.order = "cpu"
        self.rows = {}
        self.processes = []
        self.items = []

        header, _ = card_header("PROCESSOS", "Quem está consumindo agora")
        self.append(header)

        toolbar = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry(placeholder_text="Filtrar por nome ou PID", hexpand=True)
        self.search.connect("search-changed", lambda _entry: self.refresh())
        toolbar.append(self.search)
        self.order_buttons = {}
        group = None
        for label, key in self.ORDERS:
            button = Gtk.ToggleButton(label=label, group=group)
            button.add_css_class("pill-button")
            button.connect("toggled", self.on_order_toggled, key)
            toolbar.append(button)
            self.order_buttons[key] = button
            group = group or button
        self.group_toggle = Gtk.ToggleButton(label="AGRUPAR", active=True)
        self.group_toggle.add_css_class("pill-button")
        self.group_toggle.add_css_class("group-toggle")
        self.group_toggle.set_tooltip_text("Soma os processos do mesmo programa em uma linha")
        self.group_toggle.connect("toggled", lambda _button: self.refresh())
        toolbar.append(self.group_toggle)
        self.append(toolbar)

        columns = Gtk.Box(spacing=8)
        columns.add_css_class("process-header")
        for text, width, align in (("PROCESSO", 0, 0), ("PID", 9, 1), ("CPU", 7, 1), ("MEMÓRIA", 9, 1)):
            label = Gtk.Label(label=text, xalign=align, hexpand=not width)
            if width:
                label.set_width_chars(width)
            label.add_css_class("stat-title")
            columns.append(label)
        self.append(columns)

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.list.add_css_class("process-list")
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=self.list)
        self.append(scroller)

        actions = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        self.force_button = Gtk.Button(label="FORÇAR")
        self.force_button.add_css_class("pill-button")
        self.force_button.add_css_class("danger-button")
        self.force_button.connect("clicked", lambda _button: self.finish(True))
        self.end_button = Gtk.Button(label="FINALIZAR TAREFA")
        self.end_button.add_css_class("pill-button")
        self.end_button.add_css_class("accent-button")
        self.end_button.connect("clicked", lambda _button: self.finish(False))
        actions.append(self.force_button)
        actions.append(self.end_button)
        self.append(actions)

        self.list.connect("row-selected", self.on_selected)
        self.on_selected(self.list, None)
        self.order_buttons[self.order].set_active(True)

    def on_order_toggled(self, button, key):
        if button.get_active():
            self.order = key
            self.refresh()

    def on_selected(self, _list, row):
        for button in (self.end_button, self.force_button):
            button.set_sensitive(row is not None)

    def selected_pid(self):
        row = self.list.get_selected_row()
        return row.get_child().pid if row else None

    def selected_item(self):
        pid = self.selected_pid()
        return next((item for item in self.items if item.pid == pid), None)

    def sample(self):
        self.processes = self.sampler.sample()
        self.refresh()

    def refresh(self):
        items = processos.grouped(self.processes) if self.group_toggle.get_active() else list(self.processes)
        marks = self.leaders(items)
        needle = self.search.get_text().strip().lower()
        if needle:
            items = [
                item for item in items
                if needle in item.title.lower() or any(needle == str(pid) for pid in getattr(item, "pids", (item.pid,)))
            ]
        if self.order == "cpu":
            items.sort(key=lambda item: (-item.cpu, -item.memory))
        elif self.order == "memory":
            items.sort(key=lambda item: -item.memory)
        else:
            items.sort(key=lambda item: item.title.lower())
        self.items = items[:PROCESS_LIMIT]

        selected = self.selected_pid()
        keep = {item.pid for item in self.items}
        for pid in list(self.rows):
            if pid not in keep:
                self.list.remove(self.rows.pop(pid).get_parent())
        for position, item in enumerate(self.items):
            row = self.rows.get(item.pid)
            if row is None:
                row = ProcessRow(item, marks.get(item.pid))
                self.rows[item.pid] = row
                container = Gtk.ListBoxRow(child=row)
                self.list.insert(container, position)
            else:
                row.update(item, marks.get(item.pid))
                container = row.get_parent()
                if container.get_index() != position:
                    self.list.remove(container)
                    self.list.insert(container, position)
            if item.pid == selected:
                self.list.select_row(container)

    def leaders(self, items):
        """Marca na própria lista quem lidera em CPU e em memória."""
        if not items:
            return {}
        busiest = max(items, key=lambda item: item.cpu)
        heaviest = max(items, key=lambda item: item.memory)
        marks = {}
        if busiest.cpu > 0:
            marks[busiest.pid] = "CPU"
        if heaviest.memory > 0:
            marks[heaviest.pid] = "MEM" if heaviest.pid not in marks else "CPU · MEM"
        return marks

    def finish(self, force):
        item = self.selected_item()
        if item is None:
            return
        pids = tuple(getattr(item, "pids", (item.pid,)))
        count = len(pids)
        target = f"{item.title} ({count} processos)" if count > 1 else f"{item.title} (PID {item.pid})"
        dialog = Adw.AlertDialog(
            heading="Forçar encerramento?" if force else "Finalizar tarefa?",
            body=(
                f"{target} será encerrado imediatamente e o trabalho não salvo será perdido."
                if force else
                f"{target} será solicitado a encerrar."
            ),
        )
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("confirm", "Forçar" if force else "Finalizar")
        dialog.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", self.on_finish_response, pids, force, item.title)
        dialog.present(self.window)

    def on_finish_response(self, _dialog, response, pids, force, title):
        if response != "confirm":
            return
        failures = []
        for pid in pids:
            try:
                processos.terminate(pid, force)
            except ProcessLookupError:
                continue
            except (OSError, PermissionError) as error:
                failures.append(f"{pid}: {error}")
        if failures:
            self.window.notify(f"{title}: {failures[0]}")
            return
        self.window.notify(
            f"Encerramento enviado para {title}" + (f" ({len(pids)} processos)." if len(pids) > 1 else ".")
        )


class CleanupPage(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add_css_class("page-content")
        self.window = window
        self.targets = []
        self.checks = {}
        self.busy = False

        header, _ = card_header("LIMPEZA", "Cache de memória e arquivos temporários")
        self.append(header)

        total_label = Gtk.Label(label="TOTAL SELECIONADO", xalign=0)
        total_label.add_css_class("stat-title")
        self.append(total_label)
        total_row = Gtk.Box(spacing=10, halign=Gtk.Align.START)
        self.total = DotText("0", dot_size=6)
        self.total_unit = Gtk.Label(label="B", valign=Gtk.Align.END)
        self.total_unit.add_css_class("unit-label")
        total_row.append(self.total)
        total_row.append(self.total_unit)
        self.append(total_row)

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class("cleanup-list")
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=self.list)
        self.append(scroller)

        self.status = Gtk.Label(label="Analise para ver o que pode ser liberado.", xalign=0)
        self.status.add_css_class("card-footer")
        self.append(self.status)

        actions = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        self.scan_button = Gtk.Button(label="ANALISAR")
        self.scan_button.add_css_class("pill-button")
        self.scan_button.connect("clicked", lambda _button: self.scan())
        self.clean_button = Gtk.Button(label="LIMPAR", sensitive=False)
        self.clean_button.add_css_class("pill-button")
        self.clean_button.add_css_class("accent-button")
        self.clean_button.connect("clicked", lambda _button: self.confirm())
        actions.append(self.scan_button)
        actions.append(self.clean_button)
        self.append(actions)

    def scan(self):
        if self.busy:
            return
        self.busy = True
        self.scan_button.set_sensitive(False)
        self.status.set_label("Analisando…")
        threading.Thread(target=self.scan_worker, daemon=True).start()

    def scan_worker(self):
        targets = limpeza.scan()
        GLib.idle_add(self.on_scanned, targets)

    def on_scanned(self, targets):
        self.busy = False
        self.scan_button.set_sensitive(True)
        self.targets = targets
        self.checks.clear()
        while (row := self.list.get_first_child()) is not None:
            self.list.remove(row)
        for target in targets:
            row = Adw.ActionRow(title=target.title, subtitle=target.detail + (f"  ·  {target.note}" if target.note else ""))
            check = Gtk.CheckButton(active=target.selected, valign=Gtk.Align.CENTER)
            check.connect("toggled", lambda _button: self.update_total())
            size = Gtk.Label(label=format_bytes(target.size), valign=Gtk.Align.CENTER)
            size.add_css_class("process-value")
            row.add_prefix(check)
            row.add_suffix(size)
            self.checks[target.key] = check
            self.list.append(row)
        if not targets:
            self.status.set_label("Nada para limpar por aqui.")
        else:
            self.status.set_label(f"{len(targets)} itens encontrados.")
        self.update_total()
        return GLib.SOURCE_REMOVE

    def selected_targets(self):
        return [target for target in self.targets if self.checks.get(target.key) and self.checks[target.key].get_active()]

    def update_total(self):
        selected = self.selected_targets()
        total = sum(target.size for target in selected)
        number, unit = split_bytes(total)
        self.total.set_text(number)
        self.total_unit.set_label(unit)
        self.clean_button.set_sensitive(bool(selected) and not self.busy)

    def confirm(self):
        selected = self.selected_targets()
        if not selected:
            return
        names = "\n".join(f"· {target.title} — {format_bytes(target.size)}" for target in selected)
        dialog = Adw.AlertDialog(
            heading="Limpar agora?",
            body=f"Os itens abaixo serão removidos de forma permanente.\n\n{names}",
        )
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("confirm", "Limpar")
        dialog.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        dialog.connect("response", self.on_confirm_response, selected)
        dialog.present(self.window)

    def on_confirm_response(self, _dialog, response, selected):
        if response != "confirm":
            return
        self.busy = True
        self.clean_button.set_sensitive(False)
        self.scan_button.set_sensitive(False)
        self.status.set_label("Limpando…")
        threading.Thread(target=self.clean_worker, args=(selected,), daemon=True).start()

    def clean_worker(self, selected):
        freed, ok, message = limpeza.clean(selected)
        GLib.idle_add(self.on_cleaned, freed, ok, message)

    def on_cleaned(self, freed, ok, message):
        self.busy = False
        self.scan_button.set_sensitive(True)
        if ok:
            self.status.set_label(f"{format_bytes(freed)} liberados.")
            self.window.notify(f"{format_bytes(freed)} liberados.")
        else:
            self.status.set_label(message or "A limpeza não foi concluída.")
            self.window.notify(message or "A limpeza não foi concluída.")
        self.scan()
        return GLib.SOURCE_REMOVE


class MonitorWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Monitor")
        self.add_css_class("monitor-window")
        self.set_default_size(900, 820)

        self.cpu = cpu_stats.CpuSampler()
        self.processes = processos.ProcessSampler(self.cpu.threads)

        self.performance = PerformancePage(self.cpu)
        self.process_page = ProcessPage(self.processes, self)
        self.cleanup = CleanupPage(self)

        self.stack = Adw.ViewStack()
        self.stack.add_titled(self.performance, "performance", "Desempenho")
        self.stack.add_titled(self.process_page, "processes", "Processos")
        self.stack.add_titled(self.cleanup, "cleanup", "Limpeza")
        self.stack.connect("notify::visible-child", self.on_page_changed)

        header = Adw.HeaderBar(show_title=False)
        header.add_css_class("flat")

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        body.append(self.build_switcher())
        body.append(self.stack)
        self.toasts = Adw.ToastOverlay(child=body)
        view = Adw.ToolbarView(content=self.toasts)
        view.add_css_class("main-surface")
        view.add_top_bar(header)
        self.set_content(view)

        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", self.on_key)
        self.add_controller(controller)

        self.tick_performance()
        self.tick_processes()
        self.performance_timer = GLib.timeout_add(PERFORMANCE_INTERVAL, self.tick_performance)
        self.process_timer = GLib.timeout_add(PROCESS_INTERVAL, self.tick_processes)
        self.connect("close-request", self.on_close)

    def build_switcher(self):
        box = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        box.add_css_class("switcher")
        self.tabs = {}
        for name, title in (("performance", "Desempenho"), ("processes", "Processos"), ("cleanup", "Limpeza")):
            button = Gtk.Button(label=title)
            button.add_css_class("pill-button")
            button.connect("clicked", self.on_tab_clicked, name)
            box.append(button)
            self.tabs[name] = button
        self.mark_tab("performance")
        return box

    def on_tab_clicked(self, _button, name):
        self.stack.set_visible_child_name(name)

    def mark_tab(self, name):
        for key, tab in self.tabs.items():
            if key == name:
                tab.add_css_class("accent-button")
            else:
                tab.remove_css_class("accent-button")

    def notify(self, message):
        self.toasts.add_toast(Adw.Toast(title=message, timeout=4))

    def on_page_changed(self, *_args):
        self.mark_tab(self.stack.get_visible_child_name())
        if self.stack.get_visible_child() is self.cleanup and not self.cleanup.targets:
            self.cleanup.scan()

    def tick_performance(self):
        self.performance.update(self.cpu.sample(), cpu_stats.read_memory())
        return GLib.SOURCE_CONTINUE

    def tick_processes(self):
        if self.stack.get_visible_child() is self.process_page:
            self.process_page.sample()
        else:
            self.processes.sample()
        return GLib.SOURCE_CONTINUE

    def on_close(self, *_args):
        for timer in (self.performance_timer, self.process_timer):
            if timer:
                GLib.source_remove(timer)
        self.performance_timer = self.process_timer = 0
        return False

    def on_key(self, _controller, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False


STYLE = """
.monitor-window { background: #1c1c1c; color: #f4f4f4; }
.monitor-window headerbar { background: transparent; box-shadow: none; padding: 6px 10px 0;
                            border: none; min-height: 34px; }
.main-surface { background: #1c1c1c; }
.switcher button { min-height: 32px; padding: 4px 16px; }
.switcher { padding: 2px 0 10px; }

.page-content { padding: 12px 16px 16px; }
.card-panel { background: #000000; border-radius: 24px; padding: 16px 20px 18px; }

.card-title { font-family: "Adwaita Mono", monospace; font-size: 0.78em; letter-spacing: 0.22em; color: #ffffff; }
.card-subtitle { font-size: 0.86em; color: #a6a6a6; }
.card-footer { font-family: "Adwaita Mono", monospace; font-size: 0.72em; letter-spacing: 0.10em; color: #999999; }
.unit-label { font-family: "Adwaita Mono", monospace; font-size: 1.05em; letter-spacing: 0.14em;
              color: #c4c4c4; padding-bottom: 3px; }

.stat-title { font-family: "Adwaita Mono", monospace; font-size: 0.68em; letter-spacing: 0.18em; color: #9a9a9a; }
.stat-value { font-family: "Adwaita Mono", monospace; font-size: 1.04em; letter-spacing: 0.04em;
              font-feature-settings: "tnum"; color: #f4f4f4; }

.pill-button { background: #161616; background-image: none; color: #d8d8d8; border: 1px solid rgba(255,255,255,0.10);
               border-radius: 999px; box-shadow: none; padding: 6px 18px; min-height: 32px;
               font-family: "Adwaita Mono", monospace; font-size: 0.72em; letter-spacing: 0.16em; }
.pill-button:hover { background: #242424; color: #ffffff; }
.pill-button:checked, .pill-button.accent-button { background: #ffffff; background-image: none;
                                                   color: #000000; border-color: #ffffff; }
.pill-button:checked:hover, .pill-button:checked:active { background: #e8e8e8; color: #000000; }
.pill-button.accent-button:hover { background: #e4e4e4; }
.pill-button:disabled { color: #5a5a5a; background: #121212; }
.danger-button { color: #ff5c5c; border-color: rgba(255,92,92,0.35); }
.danger-button:hover { background: #2a0f0f; color: #ff8080; }

.monitor-window entry, .monitor-window entry.search { background: #000000; border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.10); box-shadow: none; color: #efefef;
    min-height: 34px; padding: 0 12px; font-family: "Adwaita Mono", monospace; font-size: 0.80em; letter-spacing: 0.08em; }
.monitor-window entry image { color: #9a9a9a; }
.monitor-window dropdown > button { background: #000000; border: 1px solid rgba(255,255,255,0.10);
    border-radius: 999px; color: #d8d8d8; min-height: 34px;
    font-family: "Adwaita Mono", monospace; font-size: 0.72em; letter-spacing: 0.14em; }
.monitor-window popover > contents { background: #101010; border-radius: 16px; padding: 6px; }

.process-header { padding: 2px 16px; }
.process-list { background: transparent; }
.process-list > row { background: #000000; border-radius: 16px; margin-bottom: 5px; }
.process-list > row:selected { background: #ffffff; }
.process-list > row:selected .process-name,
.process-list > row:selected .process-meta,
.process-list > row:selected .process-value { color: #000000; }
.process-row { padding: 9px 14px; }
.process-name { font-size: 0.94em; color: #ededed; }
.process-meta { font-family: "Adwaita Mono", monospace; font-size: 0.76em; letter-spacing: 0.06em; color: #9a9a9a; }
.process-value { font-family: "Adwaita Mono", monospace; font-size: 0.82em; letter-spacing: 0.04em;
                 font-feature-settings: "tnum"; color: #d2d2d2; }
.row-mark { font-family: "Adwaita Mono", monospace; font-size: 0.62em; letter-spacing: 0.16em; color: #000000;
            background: #ffffff; border-radius: 999px; padding: 2px 8px; }
.process-list > row:selected .row-mark { background: #000000; color: #ffffff; }
.process-value.hot { color: #ff3b30; }
.process-list > row:selected .process-value.hot { color: #d81b1b; }

.cleanup-list { background: transparent; }
.cleanup-list > row { background: #000000; border-radius: 18px; margin-bottom: 6px;
                      min-height: 58px; padding: 4px 6px; }
.cleanup-list > row > box { padding: 2px 10px; }
.cleanup-list title { font-size: 0.94em; color: #ededed; }
.cleanup-list subtitle { font-size: 0.82em; color: #9a9a9a; }
.monitor-window checkbutton check { background: #000000; border: 1px solid rgba(255,255,255,0.25);
                                    border-radius: 999px; box-shadow: none; min-width: 18px; min-height: 18px; }
.monitor-window checkbutton check:checked { background: #ffffff; color: #000000; border-color: #ffffff; }

.monitor-window windowcontrols button { background: transparent; color: #9a9a9a;
                                        min-width: 32px; min-height: 32px; }
.monitor-window windowcontrols button:hover { color: #ffffff; }
.monitor-window scrollbar { background: transparent; }
.monitor-window scrollbar slider { background: rgba(255,255,255,0.14); border: none;
                                   min-width: 8px; min-height: 8px; margin: 3px; }
.monitor-window toast { background: #000000; border-radius: 999px; color: #f4f4f4; }

.group-toggle { border-style: dashed; }
.monitor-window button:focus-visible, .monitor-window entry:focus-visible,
.monitor-window dropdown > button:focus-visible, .monitor-window row:focus-visible,
.monitor-window checkbutton:focus-visible, .switcher button:focus-visible {
    outline: 2px solid #ffffff; outline-offset: -2px; }
.monitor-window entry:focus-within { border-color: rgba(255,255,255,0.45);
                                     box-shadow: none; outline: none; }
.monitor-window entry:focus-visible { outline: 2px solid #ffffff; outline-offset: -2px; }
"""


class MonitorApp(Adw.Application):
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
            window = MonitorWindow(self)
        window.present()


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(MonitorApp().run(sys.argv))
