from collections import deque

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

WHITE = (1.0, 1.0, 1.0)
ALERT = (0.85, 0.12, 0.14)
OFF = (1.0, 1.0, 1.0, 0.11)
DIM = (1.0, 1.0, 1.0, 0.30)
HISTORY = 160
ALERT_LEVEL = 85

GLYPHS = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "°": ("01100", "10010", "10010", "01100", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    " ": ("00000",) * 7,
}
GLYPH_WIDTH = 5
GLYPH_HEIGHT = 7


def rounded(context, x, y, width, height, radius):
    radius = min(radius, width / 2, height / 2)
    context.new_sub_path()
    context.arc(x + width - radius, y + radius, radius, -1.5708, 0)
    context.arc(x + width - radius, y + height - radius, radius, 0, 1.5708)
    context.arc(x + radius, y + height - radius, radius, 1.5708, 3.1416)
    context.arc(x + radius, y + radius, radius, 3.1416, 4.7124)
    context.close_path()


def dot(context, x, y, size):
    context.arc(x + size / 2, y + size / 2, size / 2, 0, 6.2832)
    context.fill()


class DotText(Gtk.DrawingArea):
    """Números e rótulos desenhados em matriz de pontos."""

    def __init__(self, text="", dot_size=7, spacing=1, gap=2, color=WHITE, align=0.0):
        super().__init__()
        self.text = text
        self.dot_size = dot_size
        self.spacing = spacing
        self.gap = gap
        self.color = color
        self.align = align
        self.set_content_height(GLYPH_HEIGHT * (dot_size + spacing))
        self.set_draw_func(self.draw)
        self.set_text(text)

    def pitch(self):
        return self.dot_size + self.spacing

    def set_text(self, text):
        self.text = text
        pitch = self.pitch()
        width = len(text) * (GLYPH_WIDTH * pitch + self.gap * pitch)
        self.set_content_width(max(int(width), 1))
        self.queue_draw()

    def set_color(self, color):
        self.color = color
        self.queue_draw()

    def draw(self, _area, context, width, height):
        pitch = self.pitch()
        advance = GLYPH_WIDTH * pitch + self.gap * pitch
        total = len(self.text) * advance
        origin = (width - total) * self.align
        top = (height - GLYPH_HEIGHT * pitch) / 2
        context.set_source_rgb(*self.color)
        for index, character in enumerate(self.text):
            glyph = GLYPHS.get(character, GLYPHS[" "])
            for row, line in enumerate(glyph):
                for column, cell in enumerate(line):
                    if cell == "1":
                        dot(context, origin + index * advance + column * pitch, top + row * pitch, self.dot_size)


class DotGraph(Gtk.DrawingArea):
    """Histórico de uso em malha de pontos, no estilo de um painel de LEDs."""

    def __init__(self, compact=False, label="", rows=12, dot_size=4):
        super().__init__()
        self.values = deque(maxlen=HISTORY)
        self.primed = False
        self.compact = compact
        self.label = label
        self.rows = rows
        self.dot_size = dot_size
        self.set_hexpand(True)
        self.set_content_height(rows * (dot_size + 3) + (0 if compact else 16))
        self.set_draw_func(self.draw)

    def push(self, value):
        value = max(0.0, min(float(value), 100.0))
        if not self.primed and value > 0:
            self.values.extend([value] * HISTORY)
            self.primed = True
        self.values.append(value)
        self.queue_draw()

    def draw(self, _area, context, width, height):
        pitch = self.dot_size + 3
        columns = max(int(width // pitch), 1)
        rows = self.rows
        points = list(self.values)[-columns:]
        points = [0.0] * (columns - len(points)) + points
        top = height - rows * pitch
        for column, value in enumerate(points):
            lit = round(value / 100 * rows)
            for row in range(rows):
                level = rows - row
                x = column * pitch
                y = top + row * pitch
                if level <= lit:
                    context.set_source_rgb(*(ALERT if value >= ALERT_LEVEL and level == lit else WHITE))
                else:
                    context.set_source_rgba(*OFF)
                dot(context, x, y, self.dot_size)
        if self.label:
            context.select_font_face("monospace")
            context.set_font_size(9)
            context.set_source_rgba(*DIM)
            context.move_to(0, 10)
            context.show_text(self.label)


class DotBar(Gtk.DrawingArea):
    """Barra segmentada: parte cheia, parte reservada e trilho apagado."""

    def __init__(self, height=14, segments=56, radius=2):
        super().__init__()
        self.fraction = 0.0
        self.secondary = 0.0
        self.segments = segments
        self.radius = radius
        self.set_hexpand(True)
        self.set_content_height(height)
        self.set_draw_func(self.draw)

    def set_values(self, fraction, secondary=0.0):
        self.fraction = max(0.0, min(fraction, 1.0))
        self.secondary = max(0.0, min(secondary, 1.0))
        self.queue_draw()

    def draw(self, _area, context, width, height):
        slot = width / self.segments
        filled = self.fraction * self.segments
        extra = (self.fraction + self.secondary) * self.segments
        for index in range(self.segments):
            rounded(context, index * slot, 0, max(slot - 3, 1), height, self.radius)
            if index < filled:
                context.set_source_rgb(*WHITE)
            elif index < extra:
                context.set_source_rgba(1, 1, 1, 0.26)
            else:
                context.set_source_rgba(*OFF)
            context.fill()


class CoreBars(Gtk.DrawingArea):
    """Uma coluna de pontos por núcleo lógico, com o rótulo abaixo."""

    def __init__(self, threads, rows=8, dot_size=5):
        super().__init__()
        self.threads = threads
        self.rows = rows
        self.dot_size = dot_size
        self.values = [0.0] * threads
        self.set_hexpand(True)
        self.set_content_height(rows * (dot_size + 4) + 18)
        self.set_draw_func(self.draw)

    def push(self, values):
        self.values = list(values)[:self.threads] or self.values
        self.queue_draw()

    def draw(self, _area, context, width, height):
        pitch = self.dot_size + 4
        column_width = width / self.threads
        top = 0
        for index in range(self.threads):
            value = self.values[index] if index < len(self.values) else 0.0
            lit = round(value / 100 * self.rows)
            center = index * column_width + column_width / 2 - self.dot_size / 2
            for row in range(self.rows):
                level = self.rows - row
                if level <= lit:
                    context.set_source_rgb(*(ALERT if value >= ALERT_LEVEL and level == lit else WHITE))
                else:
                    context.set_source_rgba(*OFF)
                dot(context, center, top + row * pitch, self.dot_size)
            context.select_font_face("monospace")
            context.set_font_size(8)
            context.set_source_rgba(*DIM)
            label = f"{index:02d}"
            extents = context.text_extents(label)
            context.move_to(index * column_width + column_width / 2 - extents.width / 2, height - 4)
            context.show_text(label)


class StatusDot(Gtk.DrawingArea):
    """O ponto vermelho de atividade."""

    def __init__(self, size=8):
        super().__init__()
        self.size = size
        self.active = True
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_valign(Gtk.Align.CENTER)
        self.set_draw_func(self.draw)

    def set_active(self, active):
        self.active = active
        self.queue_draw()

    def draw(self, _area, context, width, height):
        context.set_source_rgb(*(ALERT if self.active else (0.3, 0.3, 0.3)))
        dot(context, (width - self.size) / 2, (height - self.size) / 2, self.size)
