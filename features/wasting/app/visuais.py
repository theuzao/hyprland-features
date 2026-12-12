"""Desenho da interface clara do Wasting: barras macias e anel de proporção."""
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

ACCENT = (0.18, 0.42, 1.00)
NEUTRAL = (0.20, 0.25, 0.33)
TRACK = (0.89, 0.91, 0.95)
LABEL = (0.45, 0.50, 0.59)
KIND_COLORS = {
    "curto": (0.18, 0.42, 1.00),
    "video": (0.58, 0.47, 0.96),
    "site": (0.13, 0.76, 0.56),
    "app": (0.80, 0.84, 0.89),
}


def rounded(context, x, y, width, height, radius):
    radius = max(min(radius, width / 2, height / 2), 0)
    context.new_sub_path()
    context.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    context.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    context.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    context.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    context.close_path()


class SoftBars(Gtk.DrawingArea):
    """Barras arredondadas com rótulo embaixo e destaque na barra mais alta."""

    def __init__(self, height=120, label_every=3):
        super().__init__()
        self.values = []
        self.labels = []
        self.label_every = label_every
        self.set_hexpand(True)
        self.set_content_height(height)
        self.set_draw_func(self.draw)

    def set_series(self, values, labels):
        self.values = list(values)
        self.labels = list(labels)
        self.queue_draw()

    def draw(self, _area, context, width, height):
        if not self.values:
            return
        peak = max(self.values) or 1.0
        count = len(self.values)
        slot = width / count
        bar = min(slot * 0.56, 18)
        base = height - 18
        top_index = self.values.index(peak)
        context.select_font_face("sans-serif")
        context.set_font_size(10)
        for index, value in enumerate(self.values):
            x = index * slot + (slot - bar) / 2
            full = max(base * value / peak, 4) if value else bar
            rounded(context, x, base - full, bar, full, bar / 2)
            if value and index == top_index:
                context.set_source_rgb(*NEUTRAL)
            elif value:
                context.set_source_rgba(*NEUTRAL, 0.30)
            else:
                context.set_source_rgba(*TRACK, 0.7)
            context.fill()
            if index % self.label_every == 0 and index < len(self.labels):
                text = self.labels[index]
                extents = context.text_extents(text)
                context.set_source_rgb(*LABEL)
                context.move_to(index * slot + slot / 2 - extents.width / 2, height - 3)
                context.show_text(text)


class StackedBar(Gtk.DrawingArea):
    """Uma barra única dividida pelas fatias de cada formato."""

    def __init__(self, height=14):
        super().__init__()
        self.parts = []
        self.set_hexpand(True)
        self.set_content_height(height)
        self.set_draw_func(self.draw)

    def set_parts(self, parts):
        self.parts = [(key, value) for key, value in parts if value > 0]
        self.queue_draw()

    def draw(self, _area, context, width, height):
        radius = height / 2
        rounded(context, 0, 0, width, height, radius)
        context.set_source_rgb(*TRACK)
        context.fill()
        total = sum(value for _, value in self.parts)
        if not total:
            return
        offset = 0.0
        gap = 2
        for key, value in self.parts:
            span = max(width * value / total - gap, 2)
            rounded(context, offset, 0, span, height, radius)
            context.set_source_rgb(*KIND_COLORS.get(key, KIND_COLORS["app"]))
            context.fill()
            offset += span + gap


class Dot(Gtk.DrawingArea):
    """Marcador colorido da legenda."""

    def __init__(self, key, size=10):
        super().__init__()
        self.key = key
        self.size = size
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_valign(Gtk.Align.CENTER)
        self.set_draw_func(self.draw)

    def draw(self, _area, context, width, height):
        context.set_source_rgb(*KIND_COLORS.get(self.key, KIND_COLORS["app"]))
        context.arc(width / 2, height / 2, self.size / 2, 0, 2 * math.pi)
        context.fill()


class Ring(Gtk.DrawingArea):
    """Anel com a fatia de vídeo curto sobre o total."""

    def __init__(self, size=96):
        super().__init__()
        self.fraction = 0.0
        self.size = size
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_draw_func(self.draw)

    def set_fraction(self, fraction):
        self.fraction = max(0.0, min(fraction, 1.0))
        self.queue_draw()

    def draw(self, _area, context, width, height):
        thickness = 10
        radius = min(width, height) / 2 - thickness / 2
        center = (width / 2, height / 2)
        context.set_line_width(thickness)
        context.set_line_cap(1)
        context.set_source_rgb(*TRACK)
        context.arc(center[0], center[1], radius, 0, 2 * math.pi)
        context.stroke()
        if self.fraction <= 0:
            return
        context.set_source_rgb(*ACCENT)
        start = -math.pi / 2
        context.arc(center[0], center[1], radius, start, start + 2 * math.pi * self.fraction)
        context.stroke()
