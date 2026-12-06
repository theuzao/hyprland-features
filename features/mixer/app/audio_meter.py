import array
import math
import os
import subprocess

from gi.repository import GLib, Gtk


class StreamPeak:
    def __init__(self, monitor_source, stream):
        self.peak = 0.0
        self.last_peak = 0.0
        self.last_data = 0
        self.received = False
        self.process = subprocess.Popen([
            "pacat", "--record", "--raw", "--rate=48000", "--channels=1", "--format=float32le",
            "--latency-msec=30", f"--device={monitor_source}", f"--monitor-stream={stream}",
            "--client-name=Medidor do Controle de Volume",
        ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.fd = self.process.stdout.fileno()
        os.set_blocking(self.fd, False)
        self.watch = GLib.io_add_watch(
            self.fd, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.on_data,
        )

    def on_data(self, _source, condition):
        if condition & GLib.IO_IN:
            try:
                data = os.read(self.fd, 32768)
            except BlockingIOError:
                return GLib.SOURCE_CONTINUE
            samples = array.array("f")
            samples.frombytes(data)
            self.peak = max(self.peak, max(map(abs, samples), default=0.0))
            if data:
                self.last_data = GLib.get_monotonic_time()
                self.received = True
            if data and not condition & (GLib.IO_HUP | GLib.IO_ERR):
                return GLib.SOURCE_CONTINUE
        self.watch = 0
        self.close()
        return GLib.SOURCE_REMOVE

    def close(self):
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = 0
        self.process.stdout.close()
        if self.process.poll() is None:
            self.process.terminate()
            GLib.timeout_add(150, self.reap)

    def reap(self):
        return self.process.poll() is None

    def read_peak(self, now):
        if self.received:
            self.last_peak = self.peak
            self.peak = 0.0
            self.received = False
        return self.last_peak if now - self.last_data < 90000 else 0.0


class PeakMonitor:
    def __init__(self):
        self.readers = {}

    def set_streams(self, streams):
        wanted = {(stream.monitor_source, stream.target) for stream in streams if stream.monitor_source}
        for key in self.readers.keys() - wanted:
            reader = self.readers.pop(key)
            if reader:
                reader.close()
        for source, stream in wanted - self.readers.keys():
            try:
                self.readers[source, stream] = StreamPeak(source, stream)
            except OSError:
                self.readers[source, stream] = None

    def read_levels(self, now):
        return {stream: reader.read_peak(now) for (_source, stream), reader in self.readers.items() if reader}

    def close(self):
        for reader in self.readers.values():
            if reader:
                reader.close()
        self.readers.clear()


class LevelMeter(Gtk.DrawingArea):
    def __init__(self, scale):
        super().__init__(content_width=50, content_height=132, vexpand=True, can_target=False)
        self.scale = scale
        self.level = 0.0
        self.envelope = 0.0
        self.set_draw_func(self.draw)

    def update(self, peak, elapsed, animate):
        value = min(1.0, max(0.0, (20 * math.log10(peak) + 50) / 50)) if peak > 0 else 0.0
        if animate:
            self.envelope = max(value, self.envelope * math.exp(-elapsed / 0.14))
            response = 0.025 if self.envelope > self.level else 0.065
            level = self.envelope + (self.level - self.envelope) * math.exp(-elapsed / response)
            if level < 0.01:
                level = 0.0
        else:
            self.envelope = level = value
        if abs(level - self.level) >= 0.003 or (not level and self.level):
            self.level = level
            self.queue_draw()

    def draw(self, _widget, ctx, width, height):
        x = width * 0.43
        top, bottom = 7, height - 7
        half_width = min(14, x - 2)
        ctx.move_to(x - half_width + 2, top)
        ctx.line_to(x + half_width - 2, top)
        ctx.curve_to(x + half_width, top, x + half_width, top + 1, x + half_width - 0.3, top + 3)
        ctx.line_to(x + 1, bottom - 1)
        ctx.curve_to(x + 0.7, bottom + 0.5, x - 0.7, bottom + 0.5, x - 1, bottom - 1)
        ctx.line_to(x - half_width + 0.3, top + 3)
        ctx.curve_to(x - half_width, top + 1, x - half_width, top, x - half_width + 2, top)
        ctx.close_path()
        ctx.set_source_rgb(0.23, 0.23, 0.23)
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        if self.level > 0:
            filled = (bottom - top) * self.level
            ctx.set_source_rgb(0.96, 0.96, 0.96)
            ctx.rectangle(x - half_width, bottom - filled, 2 * half_width, filled)
            ctx.fill()
        ctx.restore()
        ctx.set_source_rgb(0.57, 0.57, 0.57)
        ctx.set_line_width(1)
        center = (top + bottom) / 2
        for direction in (-1, 1):
            ctx.move_to(x + direction * 10, center)
            ctx.line_to(x + direction * 14, center)
        ctx.stroke()

        slider_start, slider_end = self.scale.get_slider_range()
        position = min(bottom, max(top, (slider_start + slider_end) / 2))
        edge = x + half_width - (half_width - 1) * (position - top) / (bottom - top)
        tip = edge + 3
        ctx.set_source_rgb(0.7, 0.7, 0.7)
        ctx.move_to(edge, position)
        ctx.line_to(tip + 1, position)
        ctx.stroke()
        ctx.move_to(tip, position)
        ctx.line_to(tip + 5, position - 3)
        ctx.line_to(width - 3, position - 3)
        ctx.line_to(width - 3, position + 3)
        ctx.line_to(tip + 5, position + 3)
        ctx.close_path()
        ctx.set_source_rgb(0.96, 0.96, 0.96)
        ctx.fill()
