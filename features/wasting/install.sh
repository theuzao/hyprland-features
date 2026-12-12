#!/bin/sh
set -eu

repo=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
data_home=${XDG_DATA_HOME:-"$HOME/.local/share"}
config_home=${XDG_CONFIG_HOME:-"$HOME/.config"}
app_dir="$data_home/wasting/app"
desktop_dir="$data_home/applications"
unit_dir="$config_home/systemd/user"
hypr_dir="$config_home/hypr/hyprland-features"
bin_dir=${WASTING_INSTALL_BIN_DIR:-"$HOME/.local/bin"}
desktop=io.github.theuzao.Wasting.desktop

install -d -- "$app_dir" "$desktop_dir" "$unit_dir" "$hypr_dir" "$bin_dir"
install -m 644 -- "$repo"/app/*.py "$app_dir/"
install -m 755 -- "$repo/app/wasting" "$bin_dir/wasting"
install -m 755 -- "$repo/app/wasting-coletor" "$bin_dir/wasting-coletor"
install -m 644 -- "$repo/app/wasting-coletor.service" "$unit_dir/wasting-coletor.service"
install -m 644 -- "$repo/hyprland/wasting.conf" "$hypr_dir/wasting.conf"

python3 - "$repo/app/$desktop" "$desktop_dir/$desktop" "$bin_dir/wasting" <<'PY'
import sys
from pathlib import Path

template, entry, launcher = map(Path, sys.argv[1:])
reserved = {'\\', '"', '$', '`'}
command = ''.join(f'\\{char}' if char in reserved else char for char in str(launcher).replace('%', '%%'))
quoted = '"' + command.replace('\\', '\\\\') + '"'
entry.write_text(template.read_text(encoding='utf-8').replace('Exec=env wasting\n', f'Exec=env {quoted}\n'), encoding='utf-8')
PY

systemctl --user daemon-reload 2>/dev/null || true
systemctl --user enable --now wasting-coletor.service 2>/dev/null || true

printf 'Wasting instalado e coletando. Inclua a linha abaixo em hyprland.conf para o atalho.\nsource = %s/wasting.conf\n' "$hypr_dir"
