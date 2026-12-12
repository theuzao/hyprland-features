# hyprland-features

[🇧🇷 Português (Brasil)](README.md) · **🇬🇧 English** · [🇨🇳 简体中文](README.zh-CN.md)

A collection of tools and configuration for Hyprland. It ships Mixer, a PipeWire volume panel with per-app and per-output controls, Monitor, a task manager for CPU, memory, processes, and cleanup, and Wasting, focus time per site and app.

[Install Mixer](features/mixer/README.en.md#installation) · [Install Monitor](features/cpu-meter/README.en.md#installation) · [Install Wasting](features/wasting/README.en.md#installation)

## Features

| Feature | What it does | Integration |
| --- | --- | --- |
| [Mixer](features/mixer/README.en.md) | Per-app and per-output volume, live meters, and audio enhancement. | GTK 4, PipeWire, **Windows + A** |
| [Monitor](features/cpu-meter/README.en.md) | Per-core CPU usage, memory, processes with task ending, and cache plus temp-file cleanup. | GTK 4, /proc, **Windows + C** |
| [Wasting](features/wasting/README.en.md) | Focus time per site, tab, and app, with favicons and a short-video cut. | GTK 4, Hyprland IPC, **Windows + T** |

<table>
  <tr><th>Mixer</th><th>Monitor</th><th>Wasting</th></tr>
  <tr>
    <td><img src="features/mixer/screenshots/mixer.png" width="260" alt="Hyprland Mixer showing three apps with individual volume controls and vertical meters" /></td>
    <td><img src="features/cpu-meter/screenshots/desempenho.png" width="280" alt="Monitor on Hyprland with dot-matrix CPU usage, clock speed, temperature, and memory" /></td>
    <td><img src="features/wasting/screenshots/hoje.png" width="280" alt="Wasting on Hyprland with the day's screen time and the site list" /></td>
  </tr>
</table>

## Repository layout

```text
features/
├── cpu-meter/
│   ├── app/           App, launcher, and desktop entry
│   ├── hyprland/      Shortcut and window rule
│   ├── screenshots/   Interface screenshots
│   └── install.sh     Installer for the current user
├── mixer/
│   ├── app/           App, launcher, and desktop entry
│   ├── hyprland/      Shortcut and window rule
│   ├── screenshots/   Interface screenshots
│   └── install.sh     Installer for the current user
└── wasting/
    ├── app/           Collector, app, service, and desktop entry
    ├── hyprland/      Shortcut, window rule, and collector startup
    ├── screenshots/   Interface screenshots
    └── install.sh     Installer for the current user
```
