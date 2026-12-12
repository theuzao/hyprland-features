import os
import signal
import time
from dataclasses import dataclass

CLOCK_TICK = os.sysconf("SC_CLK_TCK")
PAGE_SIZE = os.sysconf("SC_PAGE_SIZE")
SELF = os.getpid()


def read_text(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return default


@dataclass(frozen=True)
class Process:
    pid: int
    name: str
    command: str
    cpu: float
    memory: int
    threads: int
    state: str
    owned: bool

    @property
    def title(self):
        return self.command or self.name


def process_times(pid):
    raw = read_text(f"/proc/{pid}/stat")
    start = raw.rfind(")")
    if start < 0:
        return None
    fields = raw[start + 2:].split()
    if len(fields) < 20:
        return None
    try:
        return fields[0], int(fields[11]) + int(fields[12]), int(fields[17])
    except ValueError:
        return None


INTERPRETERS = ("python3", "python", "sh", "bash", "zsh", "node", "perl", "ruby", "electron")


def command_line(pid, name):
    parts = [part for part in read_text(f"/proc/{pid}/cmdline").split("\0") if part]
    if not parts:
        return name
    if name in INTERPRETERS and len(parts) > 1:
        script = next((part for part in parts[1:] if not part.startswith("-")), "")
        if script:
            return f"{name} {os.path.basename(script)}"[:64]
    program = os.path.basename(parts[0])
    # Chromium rewrites argv, so only trust the first token when it still looks like a path.
    if " " not in program and program.startswith(name[:8]) and len(program) <= 32:
        return program
    return name


class ProcessSampler:
    def __init__(self, threads):
        self.threads = max(threads, 1)
        self.previous = {}
        self.clock = time.monotonic()
        self.uid = os.getuid()
        self.sample()

    def sample(self):
        now = time.monotonic()
        span = max(now - self.clock, 1e-3)
        self.clock = now
        current = {}
        results = []
        try:
            entries = os.listdir("/proc")
        except OSError:
            return results
        for entry in entries:
            if not entry.isdigit():
                continue
            pid = int(entry)
            times = process_times(pid)
            if times is None:
                continue
            state, ticks, thread_count = times
            current[pid] = ticks
            before = self.previous.get(pid)
            used = (ticks - before) / CLOCK_TICK * 100 / span / self.threads if before is not None else 0.0
            try:
                statm = read_text(f"/proc/{pid}/statm").split()
                memory = int(statm[1]) * PAGE_SIZE if len(statm) > 1 else 0
                owned = os.stat(f"/proc/{pid}").st_uid == self.uid
            except (OSError, ValueError, IndexError):
                continue
            name = read_text(f"/proc/{pid}/comm").strip() or f"pid {pid}"
            results.append(Process(
                pid, name, command_line(pid, name) or name,
                min(max(used, 0.0), 100.0), memory, thread_count, state, owned,
            ))
        self.previous = current
        return results


@dataclass(frozen=True)
class Group:
    """Vários processos do mesmo programa somados em uma linha."""

    title: str
    cpu: float
    memory: int
    threads: int
    pids: tuple[int, ...]

    @property
    def pid(self):
        return self.pids[0]

    @property
    def count(self):
        return len(self.pids)


def grouped(processes):
    bundles = {}
    for item in processes:
        bundles.setdefault(item.title, []).append(item)
    groups = []
    for title, items in bundles.items():
        groups.append(Group(
            title,
            sum(item.cpu for item in items),
            sum(item.memory for item in items),
            sum(item.threads for item in items),
            tuple(sorted(item.pid for item in items)),
        ))
    return groups


def terminate(pid, force=False):
    if pid in (SELF, 1):
        raise PermissionError("Este processo não pode ser finalizado.")
    os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)


def alive(pid):
    return os.path.exists(f"/proc/{pid}")
