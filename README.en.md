# hyprland-features

[🇧🇷 Português (Brasil)](README.md) · **🇬🇧 English** · [🇨🇳 简体中文](README.zh-CN.md)

A collection of tools and configuration for Hyprland. It ships Mixer, a PipeWire volume panel with per-app and per-output controls, and Monitor, a task manager for CPU, memory, processes, and cleanup.

[Install Mixer](features/mixer/README.en.md#installation) · [Install Monitor](features/cpu-meter/README.en.md#installation)

## Features

| Feature | What it does | Integration |
| --- | --- | --- |
| [Mixer](features/mixer/README.en.md) | Per-app and per-output volume, live meters, and audio enhancement. | GTK 4, PipeWire, **Windows + A** |
| [Monitor](features/cpu-meter/README.en.md) | Per-core CPU usage, memory, processes with task ending, and cache plus temp-file cleanup. | GTK 4, /proc, **Windows + C** |

<table>
  <tr><th>Mixer</th><th>Monitor</th></tr>
  <tr>
    <td><img src="features/mixer/screenshots/mixer.png" width="330" alt="Hyprland Mixer showing three apps with individual volume controls and vertical meters" /></td>
    <td><img src="features/cpu-meter/screenshots/desempenho.png" width="400" alt="Monitor on Hyprland with dot-matrix CPU usage, clock speed, temperature, and memory" /></td>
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
└── mixer/
    ├── app/           App, launcher, and desktop entry
    ├── hyprland/      Shortcut and window rule
    ├── screenshots/  Interface screenshots
    └── install.sh    Installer for the current user
```
