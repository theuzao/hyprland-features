import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field

HOME = os.path.expanduser("~")
CACHE_HOME = os.environ.get("XDG_CACHE_HOME", f"{HOME}/.cache")
DATA_HOME = os.environ.get("XDG_DATA_HOME", f"{HOME}/.local/share")
UID = os.getuid()
SAFE_ROOTS = (os.path.realpath(HOME), "/tmp", "/var/tmp")
STALE_DAYS = 7


def inside_safe_root(path):
    real = os.path.realpath(path)
    return any(real == root or real.startswith(root + os.sep) for root in SAFE_ROOTS)


def directory_size(path, deadline=None):
    total = 0
    stack = [path]
    while stack:
        current = stack.pop()
        if deadline and time.monotonic() > deadline:
            break
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        else:
                            total += entry.stat(follow_symlinks=False).st_blocks * 512
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def stale_entries(root, days=STALE_DAYS, owned_only=True):
    cutoff = time.time() - days * 86400
    entries = []
    try:
        with os.scandir(root) as listing:
            for entry in listing:
                try:
                    info = entry.stat(follow_symlinks=False)
                    if owned_only and info.st_uid != UID:
                        continue
                    if max(info.st_mtime, info.st_atime) > cutoff:
                        continue
                except OSError:
                    continue
                entries.append(entry.path)
    except OSError:
        return []
    return entries


def command_available(program):
    return shutil.which(program) is not None


def journal_usage():
    if not command_available("journalctl"):
        return 0
    try:
        output = subprocess.run(
            ["journalctl", "--disk-usage"], capture_output=True, text=True, timeout=5,
            env={**os.environ, "LC_ALL": "C"}, check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    for token in output.replace(",", ".").split():
        try:
            value = float(token[:-1]) if token[-1:].isalpha() else float(token)
        except ValueError:
            continue
        unit = token[-1:].upper()
        scale = {"K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4}.get(unit)
        if scale:
            return int(value * scale)
    return 0


def reclaimable_memory():
    fields = {}
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                key, _, value = line.partition(":")
                parts = value.split()
                fields[key] = int(parts[0]) * 1024 if parts else 0
    except OSError:
        return 0
    return fields.get("SReclaimable", 0) + max(fields.get("Cached", 0) - fields.get("Shmem", 0), 0)


@dataclass
class Target:
    key: str
    title: str
    detail: str
    size: int = 0
    paths: tuple[str, ...] = ()
    command: tuple[str, ...] = ()
    root: bool = False
    selected: bool = True
    note: str = ""
    children: tuple[str, ...] = field(default=(), repr=False)


def scan(deadline_seconds=6.0):
    deadline = time.monotonic() + deadline_seconds
    targets = []

    trash = f"{DATA_HOME}/Trash"
    if os.path.isdir(trash):
        targets.append(Target(
            "trash", "Lixeira", "Arquivos descartados em ~/.local/share/Trash",
            directory_size(trash, deadline),
            tuple(os.path.join(trash, name) for name in ("files", "info", "expunged") if os.path.isdir(os.path.join(trash, name))),
        ))

    thumbnails = f"{CACHE_HOME}/thumbnails"
    if os.path.isdir(thumbnails):
        targets.append(Target(
            "thumbnails", "Miniaturas", "Pré-visualizações recriadas quando necessário",
            directory_size(thumbnails, deadline), (thumbnails,),
        ))

    stale_cache = [path for path in stale_entries(CACHE_HOME) if os.path.basename(path) != "thumbnails"]
    if stale_cache:
        targets.append(Target(
            "cache", "Cache sem uso", f"Itens de ~/.cache parados há mais de {STALE_DAYS} dias",
            sum(directory_size(path, deadline) if os.path.isdir(path) else entry_size(path) for path in stale_cache),
            tuple(stale_cache),
        ))

    temporary = []
    for root in ("/tmp", "/var/tmp"):
        temporary.extend(stale_entries(root, days=3))
    temporary = [path for path in temporary if not os.path.basename(path).startswith((".X11", ".ICE", "pulse", "wayland"))]
    if temporary:
        targets.append(Target(
            "temp", "Arquivos temporários", "Seus itens em /tmp e /var/tmp parados há mais de 3 dias",
            sum(directory_size(path, deadline) if os.path.isdir(path) else entry_size(path) for path in temporary),
            tuple(temporary),
        ))

    memory = reclaimable_memory()
    if memory:
        targets.append(Target(
            "ram", "Cache de memória RAM", "Libera páginas de cache do kernel (sync + drop_caches)",
            memory, command=("sh", "-c", "sync; echo 3 > /proc/sys/vm/drop_caches"), root=True,
            selected=False, note="Pede senha de administrador",
        ))

    if command_available("paccache") and os.path.isdir("/var/cache/pacman/pkg"):
        size = directory_size("/var/cache/pacman/pkg", deadline)
        targets.append(Target(
            "pacman", "Pacotes baixados", "Mantém as 2 versões mais recentes de cada pacote",
            size, command=("paccache", "-rk2"), root=True, selected=False,
            note="Pede senha de administrador",
        ))

    journal = journal_usage()
    if journal:
        targets.append(Target(
            "journal", "Registros do sistema", "Reduz o journal do systemd para os últimos 7 dias",
            journal, command=("journalctl", "--vacuum-time=7d"), root=True, selected=False,
            note="Pede senha de administrador",
        ))

    # Um alvo sem nada a liberar é ruído na lista.
    return [target for target in targets if target.size > 0]


def entry_size(path):
    try:
        return os.lstat(path).st_blocks * 512
    except OSError:
        return 0


def remove(path):
    if not inside_safe_root(path):
        raise PermissionError(f"Fora das pastas permitidas: {path}")
    try:
        if os.path.islink(path) or not os.path.isdir(path):
            os.remove(path)
        else:
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        return False
    return True


def run_as_root(commands):
    if not commands:
        return True, ""
    script = "; ".join(
        command[2] if command[:2] == ("sh", "-c") else " ".join(command) for command in commands
    )
    try:
        result = subprocess.run(
            ["pkexec", "sh", "-c", script], capture_output=True, text=True, timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return False, str(error)
    if result.returncode == 126:
        return False, "Autorização cancelada."
    if result.returncode:
        return False, (result.stderr or result.stdout).strip() or "Falha ao executar a limpeza."
    return True, ""


def clean(targets):
    freed = 0
    before = reclaimable_memory()
    root_targets = [target for target in targets if target.root]
    for target in targets:
        if target.root:
            continue
        for path in target.paths:
            size = directory_size(path) if os.path.isdir(path) and not os.path.islink(path) else entry_size(path)
            if remove(path):
                freed += size
    ok, message = run_as_root([target.command for target in root_targets])
    if ok:
        for target in root_targets:
            freed += max(before - reclaimable_memory(), 0) if target.key == "ram" else target.size
    return freed, ok, message
