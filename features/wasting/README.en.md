# Wasting

[Feature collection](../../README.en.md) · [🇧🇷 Português (Brasil)](README.md) · **🇬🇧 English** · [🇨🇳 简体中文](README.zh-CN.md)

How long each site, tab, and app held focus on Hyprland. Just the information: no goals, no limits, no alerts. Open it with **Windows + T**.

<table>
  <tr><th>Today</th><th>Tabs of one site</th><th>7 days</th></tr>
  <tr>
    <td><img src="screenshots/hoje.png" width="280" alt="Screen time for the day, split by format, and the site list with favicons" /></td>
    <td><img src="screenshots/abas.png" width="280" alt="One site expanded, with the time and address of each tab" /></td>
    <td><img src="screenshots/sete-dias.png" width="280" alt="The same reading over the seven-day range, one bar per day" /></td>
  </tr>
</table>

## What it shows

| Block | What it brings |
| --- | --- |
| **Tempo em tela** (Screen time) | Total for the period and its spread across the hours of the day, or across days in the seven-day range. |
| **Formato** (Format) | The same time split into short video, video, sites, and apps. |
| **Sites e aplicativos** | Each source with the favicon from the browser, total time, how many times you came back, and its share of the period. Open a row to see the tabs, with the time of each title. |

**Short video** covers YouTube Shorts, Instagram Reels and Stories, TikTok, Facebook Reels, Kwai, and Snapchat Spotlight. **Video** covers YouTube, Twitch, Netflix, Prime Video, Disney+, Globoplay, and Vimeo. The label describes the format, nothing more.

## How it knows

The collector listens to the Hyprland event socket and marks every change of the focused window. When the window belongs to a browser, the tab title is matched against that browser's local history to find the address; the site, the favicon, and the format come from there.

Nothing leaves the machine. The database lives at `~/.local/share/wasting/wasting.db` and is the only place this data exists. Private browsing windows count only as browser time, with no site and no title. Time stops while the session is locked and while the screen is off.

## Installation

Reference environment tested with Hyprland 0.56, GTK 4.22, and libadwaita 1.9. The app uses Python 3, PyGObject, Pycairo, and `gtk-launch`. Recognized browsers: Brave, Google Chrome, Chromium, Vivaldi, Edge, Firefox, Zen, and LibreWolf.

Run the installer from the clone root. It also registers and starts the collector's user service.

```sh
./features/wasting/install.sh
```

Add the line below to your `hyprland.conf` for the shortcut, the window rule, and starting the collector with the session.

```ini
source = ~/.config/hypr/hyprland-features/wasting.conf
```

You can also open **Wasting** from the application menu or run `~/.local/bin/wasting`. The installer honors `XDG_CONFIG_HOME` and `XDG_DATA_HOME` when set.

To stop collecting: `systemctl --user disable --now wasting-coletor.service`. To erase everything collected: `rm -rf ~/.local/share/wasting ~/.cache/wasting`.

## Architecture

| Component | Implementation |
| --- | --- |
| [Collector](app/coletor.py) | Reads `activewindow` from Hyprland's `.socket2.sock`, closes the previous stretch on every focus change, and writes a checkpoint every 30 seconds. Pauses while `hyprlock` runs or the screen is in DPMS off. |
| [Browsers](app/navegadores.py) | Strips the title suffix, queries the browser history read-only, and classifies the address as short video, video, or site. |
| [Favicons](app/favicons.py) | Pulls the icon from the browser's favicon database and caches it in `~/.cache/wasting/icons`. |
| [Database](app/armazenamento.py) | SQLite with one row per focused stretch, plus the queries by site, format, hour, and day. |
| [GTK interface](app/wasting.py) | Builds the panels, refreshes every 15 seconds, and loads a site's tabs on demand. |
| [Hyprland integration](hyprland/wasting.conf) | Shortcut, window rule, and `exec-once` for the collector service. |
