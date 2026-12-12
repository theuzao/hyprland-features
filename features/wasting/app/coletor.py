#!/usr/bin/env python3
"""Coletor do Wasting: acompanha a janela em foco pelo socket de eventos do Hyprland."""
import os
import select
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import armazenamento
import navegadores

MIN_SECONDS = 2.0
CHECKPOINT = 30.0
IDLE_CHECK = 15.0
LOCK_PROCESSES = ("hyprlock", "swaylock", "gtklock")


def socket_path():
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    if not signature:
        base = os.path.join(runtime, "hypr")
        entries = sorted(os.listdir(base)) if os.path.isdir(base) else []
        if not entries:
            raise SystemExit("Hyprland não está em execução.")
        signature = entries[-1]
    return os.path.join(runtime, "hypr", signature, ".socket2.sock")


def screen_off():
    """Hypridle apaga a tela; tempo com a tela apagada não é tempo de uso."""
    try:
        output = subprocess.run(
            ["hyprctl", "monitors", "-j"], capture_output=True, text=True, timeout=2, check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return '"dpmsStatus": false' in output.replace("'", '"')


def locked():
    for name in LOCK_PROCESSES:
        if subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0:
            return True
    return False


def display_title(app, title):
    """Guarda o título sem o sufixo do navegador: ele não diz nada sobre a aba."""
    return navegadores.clean_title(title) if navegadores.is_browser(app) else title


class Collector:
    def __init__(self):
        self.store = armazenamento.Store()
        self.resolver = navegadores.Resolver()
        self.current = None
        self.started = 0.0
        self.paused = False

    def close_current(self, now):
        if self.current is None:
            return
        app, title = self.current
        if now - self.started >= MIN_SECONDS:
            site, url, kind = self.resolver.resolve(app, title)
            self.store.record(self.started, now, app, display_title(app, title), site, url, kind, reuse=True)
        self.store.seal()
        self.current = None

    def open(self, app, title, now):
        self.current = (app, title)
        self.started = now
        self.store.seal()

    def checkpoint(self, now):
        """Grava o trecho em andamento para que um desligamento não leve o tempo junto."""
        if self.current is None or now - self.started < MIN_SECONDS:
            return
        app, title = self.current
        site, url, kind = self.resolver.resolve(app, title)
        self.store.record(self.started, now, app, display_title(app, title), site, url, kind, reuse=True)

    def handle(self, line, now):
        if not line.startswith("activewindow>>"):
            return
        payload = line.split(">>", 1)[1]
        app, _, title = payload.partition(",")
        if self.current == (app, title):
            return
        self.close_current(now)
        if app:
            self.open(app, title, now)

    def run(self):
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.connect(socket_path())
        buffer = b""
        last_checkpoint = last_idle = time.time()
        while True:
            ready, _, _ = select.select([connection], [], [], 5.0)
            now = time.time()
            if ready:
                data = connection.recv(65536)
                if not data:
                    break
                buffer += data
                while b"\n" in buffer:
                    raw, buffer = buffer.split(b"\n", 1)
                    if not self.paused:
                        self.handle(raw.decode("utf-8", "replace"), now)
            if now - last_idle >= IDLE_CHECK:
                last_idle = now
                away = locked() or screen_off()
                if away and not self.paused:
                    self.close_current(now)
                    self.paused = True
                elif not away and self.paused:
                    self.paused = False
            if not self.paused and now - last_checkpoint >= CHECKPOINT:
                last_checkpoint = now
                self.checkpoint(now)
        self.close_current(time.time())


def main():
    collector = Collector()
    try:
        collector.run()
    except KeyboardInterrupt:
        collector.close_current(time.time())
    finally:
        collector.store.close()


if __name__ == "__main__":
    main()
