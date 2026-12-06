# Mixer

[Feature collection](../../README.en.md) · [🇧🇷 Português (Brasil)](README.md) · **🇬🇧 English** · [🇨🇳 简体中文](README.zh-CN.md)

A Hyprland audio mixer with a GTK 4 interface, **0–200%** volume controls, and real-time peak meters. Open the panel with **Windows + A**.

<table>
  <tr><th>Mixer panel</th><th>Output selection</th></tr>
  <tr>
    <td><img src="screenshots/mixer.png" width="330" alt="Output volume and controls for Brave, Discord, and Spotify" /></td>
    <td><img src="screenshots/outputs.png" width="300" alt="Output menu with speakers selected and USB headphones available" /></td>
  </tr>
</table>

Screenshots show the running app with sample data.

## Controls

| Control | Action |
| --- | --- |
| Horizontal slider | Adjusts the selected output. The reset button restores 100%. |
| Per-app vertical slider | Adjusts playback streams grouped under the same app. |
| App percentage | Click to restore 100%. |
| Speaker | Mutes or unmutes the corresponding output or app. |
| Monitor | Opens the output list. Use **Tornar padrão** to set the selected output as the system default. |
| Star | Toggles audio enhancement for the selected output. |

When Spotify uses PipeWire directly, Mixer adjusts the stream gain. This adjustment is independent of Spotify's own volume and the output volume, and carries across track changes.

## Installation

The reference setup was tested with Hyprland 0.56, GTK 4.22, libadwaita 1.9, and PipeWire 1.6. The app uses Python 3, PyGObject, Pycairo, GioUnix, `gtk-launch`, `pactl`, `pacat`, `pw-cli`, and `pw-dump`, with `pipewire-pulse` running.

Run the installer from the clone root.

```sh
./features/mixer/install.sh
```

Add the following line to your `hyprland.conf` to enable the shortcut and floating-window rule. If you already have a Mixer binding for **Windows + A**, keep a single definition.

```ini
source = ~/.config/hypr/hyprland-features/mixer.conf
```

You can also open **Mixer** from the desktop launcher or run `~/.local/bin/controle-de-volume`. The installer honors `XDG_CONFIG_HOME` and `XDG_DATA_HOME` when set.

## Architecture

| Component | Implementation |
| --- | --- |
| [GTK interface](app/controle_de_volume.py) | Reads outputs and playback streams from `pactl` as JSON. Groups streams by app identity and serializes volume and mute writes on a worker thread. |
| [Meters](app/audio_meter.py) | Uses `pacat --monitor-stream` on output monitor sources. Computes each stream's peak and displays the highest peak per app. |
| [Icons](app/desktop_integration.py) | Resolves icons from audio metadata and installed `.desktop` entries, with a generic fallback. |
| [Audio enhancement](app/audio_enhancement.py) | Loads a filter on the output node using `pw-cli`. The profile applies gentle EQ, gain headroom, and peak control. Availability depends on the output. |
| [Hyprland integration](hyprland/mixer.conf) | Launches the app by its desktop-entry ID and applies a rule to its window class. |

Volume changes preserve channel balance. The meters follow GTK's animation preferences, and the panel shows visible focus for keyboard navigation.
