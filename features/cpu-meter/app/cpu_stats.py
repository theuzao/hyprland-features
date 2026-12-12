import os
import time
from dataclasses import dataclass

CLOCK_TICK = os.sysconf("SC_CLK_TCK")
PAGE_SIZE = os.sysconf("SC_PAGE_SIZE")
HWMON = "/sys/class/hwmon"
CPUFREQ = "/sys/devices/system/cpu/cpu%d/cpufreq/%s"


def read_text(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return default


def cpu_model():
    for line in read_text("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return "CPU"


def cpu_topology():
    sockets, cores, threads = set(), set(), 0
    physical, core_id = None, None
    for line in read_text("/proc/cpuinfo").splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key == "processor":
            threads += 1
        elif key == "physical id":
            physical = value
            sockets.add(value)
        elif key == "core id":
            core_id = value
        if physical is not None and core_id is not None:
            cores.add((physical, core_id))
            physical = core_id = None
    return len(sockets) or 1, len(cores) or threads, threads or os.cpu_count() or 1


def cache_sizes():
    sizes = {}
    base = "/sys/devices/system/cpu/cpu0/cache"
    try:
        entries = sorted(os.listdir(base))
    except OSError:
        return sizes
    for entry in entries:
        if not entry.startswith("index"):
            continue
        level = read_text(f"{base}/{entry}/level").strip()
        kind = read_text(f"{base}/{entry}/type").strip()
        size = read_text(f"{base}/{entry}/size").strip()
        if not level or not size:
            continue
        label = f"L{level}" + ("i" if kind == "Instruction" else "d" if kind == "Data" else "")
        sizes.setdefault(label, size)
    return sizes


def temperature_source():
    try:
        entries = sorted(os.listdir(HWMON))
    except OSError:
        return ""
    preferred = ("k10temp", "coretemp", "zenpower", "cpu_thermal")
    found = {}
    for entry in entries:
        name = read_text(f"{HWMON}/{entry}/name").strip()
        if name in preferred:
            found.setdefault(name, f"{HWMON}/{entry}")
    for name in preferred:
        chip = found.get(name)
        if not chip:
            continue
        for index in range(1, 10):
            label = read_text(f"{chip}/temp{index}_label").strip()
            if index == 1 or label in ("Tctl", "Tdie", "Package id 0"):
                if os.path.exists(f"{chip}/temp{index}_input"):
                    return f"{chip}/temp{index}_input"
    return ""


def read_temperature(path):
    value = read_text(path).strip()
    try:
        return int(value) / 1000
    except ValueError:
        return None


def read_frequencies(threads):
    values = []
    for cpu in range(threads):
        raw = read_text(CPUFREQ % (cpu, "scaling_cur_freq")).strip()
        if not raw:
            raw = read_text(CPUFREQ % (cpu, "cpuinfo_cur_freq")).strip()
        try:
            values.append(int(raw) / 1000)
        except ValueError:
            continue
    if values:
        return values
    for line in read_text("/proc/cpuinfo").splitlines():
        if line.startswith("cpu MHz"):
            try:
                values.append(float(line.split(":", 1)[1]))
            except ValueError:
                pass
    return values


def max_frequency():
    raw = read_text(CPUFREQ % (0, "cpuinfo_max_freq")).strip()
    try:
        return int(raw) / 1000
    except ValueError:
        return 0.0


def uptime():
    raw = read_text("/proc/uptime").split()
    try:
        return float(raw[0])
    except (IndexError, ValueError):
        return 0.0


@dataclass(frozen=True)
class CpuUsage:
    total: float
    cores: tuple[float, ...]
    frequency: float
    temperature: float | None
    processes: int
    threads: int


@dataclass(frozen=True)
class Memory:
    total: int
    available: int
    cached: int
    swap_total: int
    swap_used: int

    @property
    def used(self):
        return max(self.total - self.available, 0)

    @property
    def percent(self):
        return self.used * 100 / self.total if self.total else 0.0

    @property
    def swap_percent(self):
        return self.swap_used * 100 / self.swap_total if self.swap_total else 0.0


def read_memory():
    fields = {}
    for line in read_text("/proc/meminfo").splitlines():
        key, _, value = line.partition(":")
        fields[key] = int(value.split()[0]) * 1024 if value.split() else 0
    total = fields.get("MemTotal", 0)
    cached = fields.get("Cached", 0) + fields.get("Buffers", 0) + fields.get("SReclaimable", 0)
    swap_total = fields.get("SwapTotal", 0)
    return Memory(
        total, fields.get("MemAvailable", fields.get("MemFree", 0)), cached,
        swap_total, max(swap_total - fields.get("SwapFree", 0), 0),
    )


def count_tasks():
    processes = threads = 0
    try:
        entries = os.listdir("/proc")
    except OSError:
        return 0, 0
    for entry in entries:
        if not entry.isdigit():
            continue
        processes += 1
        for line in read_text(f"/proc/{entry}/status").splitlines():
            if line.startswith("Threads:"):
                try:
                    threads += int(line.split()[1])
                except (IndexError, ValueError):
                    pass
                break
    return processes, threads


class CpuSampler:
    def __init__(self):
        self.model = cpu_model()
        self.sockets, self.cores, self.threads = cpu_topology()
        self.caches = cache_sizes()
        self.max_frequency = max_frequency()
        self.temperature_path = temperature_source()
        self.previous = {}
        self.task_counts = (0, 0)
        self.task_clock = 0.0
        self.read()

    def read(self):
        values = {}
        for line in read_text("/proc/stat").splitlines():
            if not line.startswith("cpu"):
                break
            parts = line.split()
            try:
                numbers = [int(value) for value in parts[1:]]
            except ValueError:
                continue
            busy = sum(numbers) - sum(numbers[3:5])
            values[parts[0]] = (sum(numbers), busy)
        return values

    def sample(self):
        current = self.read()
        usage = {}
        for key, (total, busy) in current.items():
            before = self.previous.get(key)
            if before is None:
                usage[key] = 0.0
                continue
            span = total - before[0]
            usage[key] = min(max((busy - before[1]) * 100 / span, 0.0), 100.0) if span > 0 else 0.0
        self.previous = current
        cores = tuple(usage.get(f"cpu{index}", 0.0) for index in range(self.threads))
        frequencies = read_frequencies(self.threads)
        temperature = read_temperature(self.temperature_path) if self.temperature_path else None
        now = time.monotonic()
        if now - self.task_clock > 2.0:
            self.task_counts = count_tasks()
            self.task_clock = now
        return CpuUsage(
            usage.get("cpu", 0.0), cores,
            sum(frequencies) / len(frequencies) if frequencies else 0.0,
            temperature, self.task_counts[0], self.task_counts[1],
        )
