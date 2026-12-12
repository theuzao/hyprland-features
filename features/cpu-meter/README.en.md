# Monitor

[Feature collection](../../README.en.md) · [🇧🇷 Português (Brasil)](README.md) · **🇬🇧 English** · [🇨🇳 简体中文](README.zh-CN.md)

A Hyprland task manager with a GTK 4 interface: per-core CPU usage, memory, a process list with task ending, and cleanup for RAM cache and temporary files. Open it with **Windows + C**.

Large numbers, graphs, and bars are drawn as dot matrices in black and white, with red reserved for what needs attention: the activity dot, a core above 85%, and force quit.

<table>
  <tr><th>Performance</th><th>Processes</th><th>Cleanup</th></tr>
  <tr>
    <td><img src="screenshots/desempenho.png" width="280" alt="Performance panel with dot-matrix CPU usage, clock speed, temperature, and memory" /></td>
    <td><img src="screenshots/processos.png" width="280" alt="Process list grouped by program, marking the top CPU and memory users" /></td>
    <td><img src="screenshots/limpeza.png" width="280" alt="Cleanup page with RAM cache and system logs, showing the selected total" /></td>
  </tr>
</table>

## Pages

| Page | What it shows |
| --- | --- |
| **Desempenho** (Performance) | Total CPU usage across 120 samples, average clock speed, temperature, process and thread counts, uptime, L1/L2/L3 caches, and one column per logical core under **Núcleos**. Below it, memory in use, cache, and swap. |
| **Processos** (Processes) | Processes sorted by CPU, memory, or name, filtered by name or PID. **Finalizar tarefa** sends `SIGTERM`; **Forçar** sends `SIGKILL`. Both ask for confirmation. |
| **Limpeza** (Cleanup) | Scans what can be freed and removes only the checked items, always with confirmation and with the total in bytes at the end. |

## Cleanup

| Item | What it does | Needs a password |
| --- | --- | --- |
| Lixeira | Empties `~/.local/share/Trash`. | No |
| Miniaturas | Removes the thumbnail cache in `~/.cache/thumbnails`. | No |
| Cache sem uso | Removes items in `~/.cache` untouched for more than 7 days. | No |
| Arquivos temporários | Removes your items in `/tmp` and `/var/tmp` untouched for more than 3 days. | No |
| Cache de memória RAM | Runs `sync` and `drop_caches`, releasing kernel cache pages. | Yes |
| Pacotes baixados | `paccache -rk2`, keeping the two most recent versions of each package. | Yes |
| Registros do sistema | `journalctl --vacuum-time=7d`. | Yes |

Password items start unchecked and go through `pkexec`. File removal is limited to `$HOME`, `/tmp`, and `/var/tmp`, and only to items owned by your user.

## Installation

Reference environment tested with Hyprland 0.56, GTK 4.22, and libadwaita 1.9. The app uses Python 3, PyGObject, Pycairo, and `gtk-launch`. `pkexec`, `paccache`, and `journalctl` are optional: each cleanup item appears only when the system provides it.

Run the installer from the clone root.

```sh
./features/cpu-meter/install.sh
```

Add the line below to your `hyprland.conf` to enable the shortcut and the floating window rule.

```ini
source = ~/.config/hypr/hyprland-features/cpu-meter.conf
```

You can also open **Monitor** from the application menu or run `~/.local/bin/monitor-de-cpu`. The installer honors `XDG_CONFIG_HOME` and `XDG_DATA_HOME` when set.

## Architecture

| Component | Implementation |
| --- | --- |
| [GTK interface](app/monitor_de_cpu.py) | Builds the three pages, refreshes performance every second and processes every two. Scans and cleanup run on worker threads. |
| [CPU readings](app/cpu_stats.py) | Computes usage from `/proc/stat` deltas, reads clock speed from `cpufreq`, temperature from `hwmon` (`k10temp`, `coretemp`, or `zenpower`), memory from `/proc/meminfo`, and topology from `/proc/cpuinfo`. |
| [Processes](app/processos.py) | Reads `/proc/<pid>` and converts CPU ticks into a percentage of all threads. Ends processes by signal, never the app itself nor PID 1. |
| [Cleanup](app/limpeza.py) | Measures every target before acting, removes only inside the allowed directories, and groups administrative commands into a single `pkexec` call. |
| [Graphics](app/graficos.py) | Cairo drawing: dot-matrix digits, a dot-grid history, and segmented bars for memory and swap. |
| [Hyprland integration](hyprland/cpu-meter.conf) | Launches the app by its `.desktop` ID and applies the rule to the window class. |

Keyboard navigation works on every page, and **Esc** closes the panel.
