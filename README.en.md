# hyprland-features

[🇧🇷 Português (Brasil)](README.md) · **🇬🇧 English** · [🇨🇳 简体中文](README.zh-CN.md)

A collection of tools and configuration for Hyprland. The first tool is Mixer, a PipeWire volume panel with per-app and per-output controls.

[Install Mixer](features/mixer/README.en.md#installation)

## Features

| Feature | What it does | Integration |
| --- | --- | --- |
| [Mixer](features/mixer/README.en.md) | Per-app and per-output volume, live meters, and audio enhancement. | GTK 4, PipeWire, **Windows + A** |

<p align="center">
  <img src="features/mixer/screenshots/mixer.png" width="340" alt="Hyprland Mixer showing three apps with individual volume controls and vertical meters" />
</p>

⭐ If you find Mixer useful, consider [starring the project on GitHub](https://github.com/theuzao/hyprland-features).

## Repository layout

```text
features/
└── mixer/
    ├── app/           App, launcher, and desktop entry
    ├── hyprland/      Shortcut and window rule
    ├── screenshots/  Interface screenshots
    └── install.sh    Installer for the current user
```
