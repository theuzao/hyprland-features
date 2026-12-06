#!/usr/bin/env python3
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from math import tau

import cairo
import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from audio_enhancement import AudioNode, enhancement_enabled, set_enhancement
from audio_meter import LevelMeter, PeakMonitor
from desktop_integration import app_icons, app_key


NORMAL_VOLUME = 65536
MAX_PERCENT = 200
APPLICATION_ID = "io.github.theuzao.ControleDeVolume"
PACT_ENV = {**os.environ, "LC_ALL": "C"}
SPOTIFY_BUS_NAME = "org.mpris.MediaPlayer2.spotify"
MPRIS_PLAYER = "org.mpris.MediaPlayer2.Player"


def pactl(*args):
    return subprocess.run(
        ["pactl", *args], capture_output=True, text=True, encoding="utf-8",
        errors="replace", check=True, timeout=3, env=PACT_ENV,
    ).stdout


def spotify_volume_call(method, parameters, reply_type):
    return Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
        SPOTIFY_BUS_NAME, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", method,
        parameters, GLib.VariantType.new(reply_type), Gio.DBusCallFlags.NO_AUTO_START, 500, None,
    )


def read_spotify_volume():
    try:
        reply = spotify_volume_call("Get", GLib.Variant("(ss)", (MPRIS_PLAYER, "Volume")), "(v)")
    except GLib.Error:
        return None
    volume, = reply.unpack()
    return round(volume * 100) if isinstance(volume, float) and 0 <= volume <= 1 else None


def set_spotify_volume(percent):
    value = GLib.Variant("d", min(percent, 100) / 100)
    spotify_volume_call("Set", GLib.Variant("(ssv)", (MPRIS_PLAYER, "Volume", value)), "()")


def is_native_spotify(props):
    return (
        props.get("application.name") == "Spotify"
        and props.get("node.name") == "spotify"
        and props.get("client.api") != "pipewire-pulse"
    )


@dataclass(frozen=True)
class AudioControl:
    kind: str
    target: str
    identity: str
    title: str
    icons: tuple[str, ...]
    muted: bool
    channels: tuple[int, ...]
    is_default: bool = False
    node: AudioNode | None = None
    application: str = ""
    monitor_source: str = ""
    spotify_percent: int | None = None

    @property
    def key(self):
        return self.kind, self.identity

    @property
    def percent(self):
        return round(max(self.channels, default=0) * 100 / NORMAL_VOLUME)


@dataclass(frozen=True)
class PlaybackApp:
    streams: tuple[AudioControl, ...]

    @property
    def title(self):
        return self.streams[0].title

    @property
    def icons(self):
        return self.streams[0].icons

    @property
    def spotify_percent(self):
        if all(stream.spotify_percent is not None for stream in self.streams):
            return self.streams[0].spotify_percent
        return None


def playback_apps(streams):
    applications = {}
    for stream in streams:
        applications.setdefault(stream.application, []).append(stream)
    return {key: PlaybackApp(tuple(group)) for key, group in applications.items()}


def channel_volumes(item):
    volume = item.get("volume") or {}
    return tuple(
        volume[channel]["value"]
        for channel in item["channel_map"].split(",")
        if channel in volume
    )


def read_audio(selected_output=None):
    sinks = json.loads(pactl("--format=json", "list", "sinks"))
    default_sink = pactl("get-default-sink").strip() if sinks else ""
    inputs = json.loads(pactl("--format=json", "list", "sink-inputs"))
    spotify_percent = None
    if any(is_native_spotify(item.get("properties", {})) for item in inputs):
        spotify_percent = read_spotify_volume()
    monitor_sources = {item["index"]: item.get("monitor_source", "") for item in sinks}
    outputs = [
        AudioControl(
            "sink", item["name"], str(item["index"]), item["description"],
            ("audio-speakers-symbolic",), item["mute"], channel_volumes(item),
            item["name"] == default_sink,
            node=AudioNode(str(item.get("properties", {}).get("object.id", "")), str(item["index"]), item["name"]),
        )
        for item in sinks
    ]
    streams = []
    for item in inputs:
        props = item.get("properties", {})
        app_name = props.get("application.name")
        binary = props.get("application.process.binary")
        if props.get("node.virtual") == "true" and not (app_name or binary):
            continue
        if app_name == "WEBRTC VoiceEngine" and binary:
            app_name = binary
        media = props.get("media.name") or ""
        title = app_name or binary or media or props.get("node.name") or "Fluxo de áudio"
        index = str(item["index"])
        streams.append(AudioControl(
            "sink-input", index, index, title, app_icons(props, title), item["mute"], channel_volumes(item),
            application=app_key(props.get("application.id") or app_name or binary or "") or index,
            monitor_source=monitor_sources.get(item.get("sink"), ""),
            spotify_percent=spotify_percent if is_native_spotify(props) else None,
        ))
    outputs.sort(key=lambda item: (not item.is_default, item.title.casefold()))
    streams.sort(key=lambda item: (item.title.casefold(), item.identity))
    chosen = next((output for output in outputs if output.key == selected_output), outputs[0] if outputs else None)
    effects = (chosen.key, enhancement_enabled(chosen.node)) if chosen else (None, None)
    return outputs, streams, effects


def scaled_volumes(channels, percent):
    target = round(percent * NORMAL_VOLUME / 100)
    peak = max(channels, default=0)
    if peak == 0:
        return tuple(str(target) for _ in channels)
    return tuple(str(round(channel * target / peak)) for channel in channels)


def set_app_icon(image, candidates):
    theme = Gtk.IconTheme.get_for_display(image.get_display())
    for icon in candidates:
        if os.path.isabs(icon) and os.path.isfile(icon):
            image.set_from_file(icon)
            return
        if theme.has_icon(icon):
            image.set_from_icon_name(icon)
            return
    image.set_from_icon_name("audio-x-generic-symbolic")


def write_audio(commands):
    error = None
    for command in commands:
        try:
            pactl(*command)
        except (OSError, subprocess.SubprocessError) as failed:
            error = failed
    if error:
        raise error


def volume_scale(orientation):
    scale = Gtk.Scale.new_with_range(orientation, 0, MAX_PERCENT, 1)
    scale.set_draw_value(False)
    scale.set_round_digits(0)
    scale.set_increments(1, 10)
    for controller in scale.observe_controllers():
        if isinstance(controller, Gtk.EventControllerScroll):
            controller.set_propagation_phase(Gtk.PropagationPhase.NONE)
    secondary = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY, propagation_phase=Gtk.PropagationPhase.CAPTURE)
    secondary.connect("pressed", lambda gesture, *_: gesture.set_state(Gtk.EventSequenceState.CLAIMED))
    scale.add_controller(secondary)
    return scale


class VolumeRow(Gtk.ListBoxRow):
    def __init__(self, mixer, audio):
        super().__init__(activatable=False, selectable=False, focusable=False)
        self.mixer = mixer
        self.audio = audio
        self.balance = audio.channels
        self.muted = audio.muted
        self.volume_timer = 0
        self.syncing = False

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        content.add_css_class("volume-row")
        self.set_child(content)

        controls = Gtk.Box(spacing=7)
        content.append(controls)
        self.mute = Gtk.Button()
        self.mute.add_css_class("flat")
        self.mute.add_css_class("mixer-button")
        self.mute.connect("clicked", self.toggle_mute)
        controls.append(self.mute)

        slider = Gtk.Overlay(hexpand=True, valign=Gtk.Align.CENTER)
        self.rail = Gtk.DrawingArea(content_height=44, can_target=False)
        self.rail.set_draw_func(self.draw_rail)
        slider.set_child(self.rail)
        self.scale = volume_scale(Gtk.Orientation.HORIZONTAL)
        self.scale.connect("value-changed", self.volume_changed)
        slider.add_overlay(self.scale)
        controls.append(slider)

        self.level = Gtk.Label(width_chars=5, xalign=1)
        self.level.add_css_class("volume-level")
        controls.append(self.level)

        reset = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text="Voltar a 100%")
        reset.add_css_class("flat")
        reset.add_css_class("mixer-button")
        reset.update_property([Gtk.AccessibleProperty.LABEL], ["Voltar a 100%"])
        reset.connect("clicked", self.reset_volume)
        controls.append(reset)
        self.reset = reset

        self.make_default = Gtk.Button(label="Tornar padrão", halign=Gtk.Align.END)
        self.make_default.add_css_class("flat")
        self.make_default.add_css_class("caption")
        self.make_default.connect("clicked", self.set_default)
        content.append(self.make_default)
        self.update(audio)

    def update(self, audio):
        self.audio = audio
        self.make_default.set_visible(not audio.is_default)
        self.update_mute(audio.muted)
        self.scale.update_property([Gtk.AccessibleProperty.LABEL], [f"Volume de {audio.title}"])
        self.scale.set_tooltip_text(audio.title)
        self.scale.set_sensitive(bool(audio.channels))
        self.reset.set_sensitive(bool(audio.channels))
        if not self.volume_timer:
            if any(audio.channels):
                self.balance = audio.channels
            self.syncing = True
            self.scale.set_value(audio.percent)
            self.syncing = False
            self.show_level(audio.percent)

    def show_level(self, percent):
        self.level.set_label(f"{percent}%" if self.audio.channels else "—")
        self.rail.queue_draw()
        if percent > 100:
            self.level.add_css_class("boosted")
        else:
            self.level.remove_css_class("boosted")

    def draw_rail(self, _widget, ctx, width, height):
        left, right = 9, width - 9
        if right <= left:
            return
        y = height / 2
        thumb_left, thumb_right = self.scale.get_slider_range()
        thumb = min(right, max(left, (thumb_left + thumb_right) / 2))
        ctx.set_line_width(5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgb(0.26, 0.26, 0.26)
        ctx.move_to(left, y)
        ctx.line_to(right, y)
        ctx.stroke()
        if self.scale.get_value() > 0:
            shade = 0.53 if self.muted else 0.87
            ctx.set_source_rgb(shade, shade, shade)
            ctx.move_to(left, y)
            ctx.line_to(thumb, y)
            ctx.stroke()
        ctx.set_source_rgb(0.52, 0.52, 0.52)
        ctx.arc((left + right) / 2, y + 8, 1.2, 0, tau)
        ctx.fill()

    def update_mute(self, muted):
        self.muted = muted
        self.rail.queue_draw()
        self.mute.set_icon_name("audio-volume-muted-symbolic" if muted else "audio-volume-high-symbolic")
        action = "Reativar som" if muted else "Silenciar"
        self.mute.set_tooltip_text(action)
        self.mute.update_property([Gtk.AccessibleProperty.LABEL], [f"{action} de {self.audio.title}"])

    def toggle_mute(self, _button):
        self.update_mute(not self.muted)
        self.mixer.write(f"set-{self.audio.kind}-mute", self.audio.target, str(int(self.muted)))

    def set_default(self, _button):
        self.mixer.write("set-default-sink", self.audio.target)

    def reset_volume(self, _button):
        self.scale.set_value(100)
        self.flush_volume()

    def volume_changed(self, scale):
        if self.syncing:
            return
        self.show_level(round(scale.get_value()))
        if not self.volume_timer:
            self.volume_timer = GLib.timeout_add(70, self.commit_volume)

    def commit_volume(self):
        self.volume_timer = 0
        volumes = scaled_volumes(self.balance, round(self.scale.get_value()))
        if volumes:
            self.mixer.write(f"set-{self.audio.kind}-volume", self.audio.target, *volumes)
        return GLib.SOURCE_REMOVE

    def cancel_timer(self):
        if self.volume_timer:
            GLib.source_remove(self.volume_timer)
            self.volume_timer = 0

    def flush_volume(self):
        if self.volume_timer:
            self.cancel_timer()
            self.commit_volume()


class AppStrip(Gtk.FlowBoxChild):
    def __init__(self, mixer, app):
        super().__init__(focusable=False)
        self.mixer = mixer
        self.syncing = False
        self.volume_timer = 0
        self.balance = {}
        self.icon_candidates = None

        tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        tile.add_css_class("app-strip")
        self.set_child(tile)
        self.icon = Gtk.Image(pixel_size=31, halign=Gtk.Align.CENTER)
        self.icon.add_css_class("app-icon")
        tile.append(self.icon)

        level = Gtk.Overlay(halign=Gtk.Align.CENTER, vexpand=True)
        level.add_css_class("app-volume")
        self.scale = volume_scale(Gtk.Orientation.VERTICAL)
        self.scale.set_inverted(True)
        self.meter = LevelMeter(self.scale)
        level.set_child(self.meter)
        self.scale.connect("value-changed", self.volume_changed)
        level.add_overlay(self.scale)
        tile.append(level)

        actions = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER)
        self.gain = Gtk.Button(tooltip_text="Voltar a 100%")
        self.gain.add_css_class("flat")
        self.gain.add_css_class("strip-level")
        self.gain.connect("clicked", self.reset_volume)
        actions.append(self.gain)
        self.mute = Gtk.Button()
        self.mute.add_css_class("flat")
        self.mute.add_css_class("mixer-button")
        self.mute.connect("clicked", self.toggle_mute)
        actions.append(self.mute)
        tile.append(actions)
        self.update(app)

    def update(self, app):
        self.app = app
        if self.icon_candidates != app.icons:
            set_app_icon(self.icon, app.icons)
            self.icon_candidates = app.icons
        self.icon.set_tooltip_text(app.title)
        volume_label = f"Volume de {app.title}"
        self.scale.set_tooltip_text(volume_label)
        self.scale.update_property([Gtk.AccessibleProperty.LABEL], [volume_label])
        self.gain.update_property([Gtk.AccessibleProperty.LABEL], [f"Voltar a 100% no {app.title}"])
        self.update_mute(all(stream.muted for stream in app.streams))
        spotify_percent = app.spotify_percent
        adjustable = spotify_percent is not None or any(stream.channels for stream in app.streams)
        self.scale.set_sensitive(adjustable)
        self.gain.set_sensitive(adjustable)
        if not self.volume_timer:
            for stream in app.streams:
                if any(stream.channels):
                    self.balance[stream.target] = stream.channels
            self.balance = {stream.target: self.balance.get(stream.target, stream.channels) for stream in app.streams}
            percent = spotify_percent if spotify_percent is not None else max(stream.percent for stream in app.streams)
            self.syncing = True
            self.scale.set_range(0, 100 if spotify_percent is not None else MAX_PERCENT)
            self.scale.set_value(percent)
            self.syncing = False
            self.show_level(percent)

    def update_mute(self, muted):
        self.muted = muted
        action = "Reativar som" if muted else "Silenciar"
        self.mute.set_icon_name("audio-volume-muted-symbolic" if muted else "audio-volume-high-symbolic")
        self.mute.set_tooltip_text(action)
        self.mute.update_property([Gtk.AccessibleProperty.LABEL], [f"{action} de {self.app.title}"])

    def toggle_mute(self, _button):
        self.update_mute(not self.muted)
        self.mixer.write_many([
            ("set-sink-input-mute", stream.target, str(int(self.muted))) for stream in self.app.streams
        ])

    def show_level(self, percent):
        self.gain.set_label(f"{percent}%")

    def volume_changed(self, scale):
        self.meter.queue_draw()
        if not self.syncing:
            self.show_level(round(scale.get_value()))
            if not self.volume_timer:
                self.volume_timer = GLib.timeout_add(70, self.commit_volume)

    def reset_volume(self, _button):
        self.scale.set_value(100)
        if self.volume_timer:
            GLib.source_remove(self.volume_timer)
        self.commit_volume()

    def commit_volume(self):
        self.volume_timer = 0
        percent = round(self.scale.get_value())
        if self.app.spotify_percent is not None:
            # Spotify reapplies its own volume when it starts the next track.
            self.mixer.queue_audio_write(set_spotify_volume, percent)
            return GLib.SOURCE_REMOVE
        self.mixer.write_many([
            ("set-sink-input-volume", stream.target, *scaled_volumes(self.balance.get(stream.target, stream.channels), percent))
            for stream in self.app.streams if stream.channels
        ])
        return GLib.SOURCE_REMOVE

    def close(self, flush=False):
        if self.volume_timer:
            GLib.source_remove(self.volume_timer)
            self.volume_timer = 0
            if flush:
                self.commit_volume()


class MixerWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Mixer", default_width=372, default_height=402)
        self.set_icon_name("multimedia-volume-control")
        self.set_size_request(340, 320)
        self.add_css_class("mixer-window")
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.revision = 0
        self.reading = False
        self.closed = False
        self.rows = {}
        self.app_strips = {}
        self.peak_monitor = PeakMonitor()
        self.output_choices = []
        self.device_checks = []
        self.follow_default = True
        self.syncing_filters = False
        self.pending_enhancement_writes = 0

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Gtk.Box())
        panel_title = Gtk.Label(label="Mixer", xalign=0)
        panel_title.add_css_class("panel-title")
        header.pack_start(panel_title)
        device_menu = Gtk.MenuButton(icon_name="video-display-symbolic", tooltip_text="Saída de áudio")
        self.device_menu = device_menu
        device_menu.add_css_class("device-menu")
        device_menu.update_property([Gtk.AccessibleProperty.LABEL], ["Saída de áudio"])
        header.pack_end(device_menu)
        self.enhancement = Gtk.ToggleButton(
            icon_name="non-starred-symbolic", tooltip_text="Melhorar áudio",
            sensitive=False, valign=Gtk.Align.CENTER,
        )
        self.enhancement.add_css_class("enhancement-toggle")
        self.enhancement.update_property([Gtk.AccessibleProperty.LABEL], ["Melhorar áudio"])
        self.enhancement.connect("notify::active", self.toggle_enhancement)
        header.pack_end(self.enhancement)
        toolbar.add_top_bar(header)
        self.banner = Adw.Banner(title="Sem conexão com o servidor de áudio", button_label="Tentar novamente")
        self.banner.connect("button-clicked", self.refresh)
        toolbar.add_top_bar(self.banner)

        self.toasts = Adw.ToastOverlay()
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.toasts.set_child(scroll)
        toolbar.set_content(self.toasts)
        self.set_content(toolbar)

        clamp = Adw.Clamp(maximum_size=540, tightening_threshold=460)
        viewport = Gtk.Viewport(scroll_to_focus=True, child=clamp)
        scroll.set_child(viewport)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        content.add_css_class("mixer-content")
        clamp.set_child(content)

        self.outputs = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.outputs.add_css_class("output-volume")
        no_output = Gtk.Label(label="Nenhuma saída de áudio disponível.", xalign=0, wrap=True)
        no_output.add_css_class("empty-state")
        no_output.add_css_class("dim-label")
        self.outputs.set_placeholder(no_output)
        content.append(self.outputs)

        self.device_popover = Gtk.Popover()
        self.device_popover.add_css_class("device-popover")
        self.device_popover.set_size_request(290, -1)
        device_menu.set_popover(self.device_popover)
        self.devices = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, activate_on_single_click=True)
        self.devices.add_css_class("device-list")
        self.devices.update_property([Gtk.AccessibleProperty.LABEL], ["Saídas de áudio"])
        self.devices.connect("row-activated", self.select_output)
        self.device_popover.set_child(self.devices)

        stream_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.apps = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
            min_children_per_line=1, max_children_per_line=4, column_spacing=7, row_spacing=10,
            focusable=False, activate_on_single_click=False,
        )
        self.apps.add_css_class("app-grid")
        stream_group.append(self.apps)
        self.apps_empty = Gtk.Label(label="Os aplicativos aparecem quando reproduzem áudio.", xalign=0, wrap=True)
        self.apps_empty.add_css_class("empty-state")
        self.apps_empty.add_css_class("dim-label")
        stream_group.append(self.apps_empty)
        content.append(stream_group)
        self.groups = (self.outputs, stream_group, device_menu)
        for group in self.groups:
            group.set_sensitive(False)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.close_with_escape)
        self.add_controller(keys)
        self.connect("close-request", self.on_close)
        self.motion_settings = self.get_settings()
        self.reduced_motion_supported = self.motion_settings.find_property("gtk-interface-reduced-motion") is not None
        self.motion_handlers = [self.motion_settings.connect("notify::gtk-enable-animations", self.update_motion)]
        if self.reduced_motion_supported:
            self.motion_handlers.append(self.motion_settings.connect("notify::gtk-interface-reduced-motion", self.update_motion))
        self.update_motion()
        self.poll_timer = GLib.timeout_add(800, self.refresh)
        self.last_meter_update = GLib.get_monotonic_time()
        self.meter_timer = GLib.timeout_add(24, self.update_meters)
        self.refresh()

    def update_motion(self, *_args):
        enabled = self.motion_settings.get_property("gtk-enable-animations")
        reduced = self.reduced_motion_supported and (
            self.motion_settings.get_property("gtk-interface-reduced-motion") == Gtk.ReducedMotion.REDUCE
        )
        self.animate_meters = enabled and not reduced
        if self.animate_meters:
            self.add_css_class("motion-enabled")
        else:
            self.remove_css_class("motion-enabled")

    def refresh(self, *_args):
        if not self.closed and not self.reading:
            self.reading = True
            revision = self.revision
            row = self.outputs.get_row_at_index(0)
            choice = row.audio.key if row and not self.follow_default else None
            future = self.worker.submit(read_audio, choice)
            future.add_done_callback(lambda result: GLib.idle_add(self.on_snapshot, revision, result))
        return GLib.SOURCE_CONTINUE

    def on_snapshot(self, revision, future):
        self.reading = False
        if self.closed:
            return
        if revision != self.revision:
            self.refresh()
            return
        try:
            outputs, streams, (effect_key, effects) = future.result()
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            if not self.banner.get_revealed():
                print(f"Falha ao consultar o servidor de áudio: {error}", file=sys.stderr)
            self.banner.set_revealed(True)
            for group in self.groups:
                group.set_sensitive(False)
            self.update_enhancement(None)
            return

        self.banner.set_revealed(False)
        for group in self.groups:
            group.set_sensitive(True)
        self.update_outputs(outputs)
        self.update_apps(streams)
        row = self.outputs.get_row_at_index(0)
        self.update_enhancement(effects if row and row.audio.key == effect_key else None)

    def update_device_menu(self, names, selected):
        old_names = [audio.title + ("  ·  Padrão" if audio.is_default else "") for audio in self.output_choices]
        if names != old_names:
            self.devices.remove_all()
            self.device_checks.clear()
            for name in names:
                row = Gtk.ListBoxRow(selectable=False, focusable=True)
                item = Gtk.Box(spacing=10)
                label = Gtk.Label(label=name, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END, max_width_chars=36)
                item.append(label)
                check = Gtk.Image(icon_name="object-select-symbolic")
                item.append(check)
                row.set_child(item)
                row.set_tooltip_text(name)
                self.devices.append(row)
                self.device_checks.append(check)
        for index, check in enumerate(self.device_checks):
            check.set_opacity(1 if index == selected else 0)
        self.device_menu.set_sensitive(bool(names))

    def update_outputs(self, outputs):
        row = self.outputs.get_row_at_index(0)
        choice = row.audio.key if row else None
        default = next((index for index, audio in enumerate(outputs) if audio.is_default), 0)
        selected = default if self.follow_default else next(
            (index for index, audio in enumerate(outputs) if audio.key == choice), default,
        )
        names = [audio.title + ("  ·  Padrão" if audio.is_default else "") for audio in outputs]
        self.update_device_menu(names, selected)
        self.output_choices = outputs

        selected_output = outputs[selected] if outputs else None
        if row and selected_output and row.audio.key != selected_output.key and any(audio.key == row.audio.key for audio in outputs):
            row.flush_volume()
        self.update_list(self.outputs, [selected_output] if selected_output else [])
        if selected_output is None or selected_output.is_default:
            self.follow_default = True

    def select_output(self, _list_box, clicked_row):
        self.device_popover.popdown()
        selected = clicked_row.get_index()
        if 0 <= selected < len(self.output_choices):
            audio = self.output_choices[selected]
            self.follow_default = audio.is_default
            row = self.outputs.get_row_at_index(0)
            if row and row.audio.key == audio.key:
                return
            if row:
                row.flush_volume()
            self.update_list(self.outputs, [audio])
            self.revision += 1
            self.update_enhancement(None)
            self.refresh()

    def update_enhancement(self, enabled):
        if self.pending_enhancement_writes and enabled is not None:
            return
        self.syncing_filters = True
        self.enhancement.set_active(bool(enabled))
        self.enhancement.set_sensitive(enabled is not None)
        self.syncing_filters = False

    def toggle_enhancement(self, switch, _property):
        switch.set_icon_name("starred-symbolic" if switch.get_active() else "non-starred-symbolic")
        if self.syncing_filters:
            return
        row = self.outputs.get_row_at_index(0)
        if row is None or row.audio.node is None:
            return
        self.pending_enhancement_writes += 1
        self.revision += 1
        future = self.worker.submit(set_enhancement, row.audio.node, switch.get_active())
        future.add_done_callback(lambda result: GLib.idle_add(self.on_filter_write, result))

    def on_filter_write(self, future):
        self.pending_enhancement_writes -= 1
        if self.closed:
            return
        try:
            future.result()
        except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as error:
            print(getattr(error, "stderr", None) or error, file=sys.stderr)
            self.toasts.add_toast(Adw.Toast(title="Não foi possível aplicar a melhoria de áudio."))
        self.refresh()

    def update_apps(self, streams):
        self.peak_monitor.set_streams(streams)
        applications = playback_apps(streams)
        self.apps.set_max_children_per_line(max(1, min(4, len(applications))))
        for key in self.app_strips.keys() - applications.keys():
            strip = self.app_strips.pop(key)
            strip.close(flush=strip.app.spotify_percent is not None)
            self.apps.remove(strip)
        for key, app in applications.items():
            strip = self.app_strips.get(key)
            if strip is None:
                strip = AppStrip(self, app)
                self.app_strips[key] = strip
                self.apps.append(strip)
            else:
                strip.update(app)
        self.apps.set_visible(bool(applications))
        self.apps_empty.set_visible(not applications)

    def update_meters(self):
        now = GLib.get_monotonic_time()
        elapsed = (now - self.last_meter_update) / 1000000
        self.last_meter_update = now
        peaks = self.peak_monitor.read_levels(now)
        for strip in self.app_strips.values():
            level = max(peaks.get(stream.target, 0.0) for stream in strip.app.streams)
            strip.meter.update(level, elapsed, self.animate_meters)
        return GLib.SOURCE_CONTINUE

    def update_list(self, list_box, controls):
        keys = {audio.key for audio in controls}
        row = list_box.get_row_at_index(0)
        while row is not None:
            next_row = list_box.get_row_at_index(row.get_index() + 1)
            if row.audio.key not in keys:
                row.cancel_timer()
                del self.rows[row.audio.key]
                list_box.remove(row)
            row = next_row

        for position, audio in enumerate(controls):
            row = self.rows.get(audio.key)
            if row is None:
                row = VolumeRow(self, audio)
                self.rows[audio.key] = row
                list_box.insert(row, position)
                continue
            row.update(audio)
            if row.get_index() != position:
                list_box.remove(row)
                list_box.insert(row, position)

    def write(self, *args):
        self.write_many((args,))

    def write_many(self, commands):
        if commands:
            self.queue_audio_write(write_audio, commands)

    def queue_audio_write(self, operation, *args):
        self.revision += 1
        future = self.worker.submit(operation, *args)
        future.add_done_callback(lambda result: GLib.idle_add(self.on_write, result))

    def on_write(self, future):
        if self.closed:
            return
        try:
            future.result()
        except (OSError, subprocess.SubprocessError, GLib.Error) as error:
            print(getattr(error, "stderr", None) or error, file=sys.stderr)
            self.toasts.add_toast(Adw.Toast(title="Não foi possível alterar o áudio."))
        self.refresh()

    def on_close(self, _window):
        for row in self.rows.values():
            row.flush_volume()
        for strip in self.app_strips.values():
            strip.close(flush=True)
        self.closed = True
        GLib.source_remove(self.poll_timer)
        GLib.source_remove(self.meter_timer)
        self.peak_monitor.close()
        for handler in self.motion_handlers:
            self.motion_settings.disconnect(handler)
        self.worker.shutdown(wait=False)
        return False

    def close_with_escape(self, _controller, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Escape:
            if self.device_popover.get_visible():
                self.device_popover.popdown()
            else:
                self.close()
            return True
        return False


class MixerApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APPLICATION_ID)
        self.connect("activate", self.on_activate)

    def on_activate(self, _app):
        window = self.get_active_window()
        if window is None:
            self.get_style_manager().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            css = Gtk.CssProvider()
            css.load_from_string("""
                .mixer-window { background: #191919; color: #f5f5f5; }
                .mixer-window headerbar { background: #191919; padding: 8px 13px 0; box-shadow: none; }
                .panel-title { color: #f5f5f5; font-size: 1.34em; font-weight: 720; margin-left: 5px; }
                .mixer-content { padding: 8px 17px 14px; }
                .output-volume { background: transparent; }
                .output-volume row { background: transparent; }
                .volume-row { padding: 4px 0; }
                .device-popover > contents { background: #202020; padding: 6px; border-radius: 12px; }
                .device-list { background: transparent; }
                .device-list row { min-height: 44px; padding: 0 10px; border-radius: 7px; }
                .device-list row:hover { background: #343434; }
                .mixer-window button.mixer-button, .mixer-window .device-menu button,
                .mixer-window windowcontrols button, .mixer-window .enhancement-toggle,
                .mixer-window button.strip-level {
                    background: transparent; color: #d1d1d1; border-radius: 8px; box-shadow: none;
                }
                .mixer-window windowcontrols button image { background: transparent; }
                .mixer-window button.mixer-button:hover, .mixer-window .device-menu button:hover,
                .mixer-window windowcontrols button:hover, .mixer-window .enhancement-toggle:hover,
                .mixer-window button.strip-level:hover { color: #ffffff; }
                .mixer-window button.mixer-button:active, .mixer-window .device-menu button:active,
                .mixer-window windowcontrols button:active, .mixer-window .enhancement-toggle:active,
                .mixer-window button.strip-level:active { color: #a5a5a5; }
                .enhancement-toggle, .device-menu button, .mixer-window windowcontrols button,
                .mixer-button, .strip-level { min-width: 44px; min-height: 44px; padding: 0; }
                .mixer-window .enhancement-toggle:checked { color: #ffffff; }
                .mixer-window .enhancement-toggle:checked:active { color: #b9b9b9; }
                .mixer-window .enhancement-toggle:disabled { opacity: 0.4; }
                .mixer-window .mixer-button:focus-visible, .mixer-window .device-menu button:focus-visible,
                .mixer-window windowcontrols button:focus-visible, .mixer-window .enhancement-toggle:focus-visible,
                .mixer-window .strip-level:focus-visible, .mixer-window scale:focus-visible,
                .mixer-window .device-list row:focus-visible {
                    outline: 2px solid #f5f5f5; outline-offset: -2px;
                }
                .motion-enabled .mixer-button, .motion-enabled .device-menu button,
                .motion-enabled windowcontrols button, .motion-enabled .enhancement-toggle,
                .motion-enabled .strip-level, .motion-enabled .device-list row {
                    transition: background-color 110ms ease-out, color 110ms ease-out;
                }
                .app-grid flowboxchild { padding: 0; border-radius: 14px; }
                .app-strip { padding: 5px 3px; min-width: 92px; }
                .app-icon { padding: 7px; }
                .volume-level, .strip-level { font-weight: 650; font-feature-settings: "tnum"; color: #e7e7e7; }
                .volume-level.boosted { color: #ffffff; }
                .strip-level { font-size: 0.90em; border-radius: 8px; }
                .mixer-window scale slider { background: #f5f5f5; }
                .mixer-window scale trough, .mixer-window scale highlight { background: transparent; box-shadow: none; border: none; }
                .volume-row scale { padding: 0 8px; }
                .volume-row scale slider { min-width: 12px; min-height: 12px; margin: -3px;
                                           border: 2px solid #191919; border-radius: 9px; box-shadow: none; }
                .app-volume scale { padding: 6px 0; }
                .app-volume scale trough { min-width: 27px; }
                .app-volume scale slider { min-width: 32px; min-height: 12px; margin: 0; opacity: 0; }
                .empty-state { padding: 13px; }
            """)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
            window = MixerWindow(self)
        window.present()


if __name__ == "__main__":
    sys.exit(MixerApp().run(sys.argv))
