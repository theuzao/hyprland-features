#!/bin/sh
set -eu

repo=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
data_home=${XDG_DATA_HOME:-"$HOME/.local/share"}
config_home=${XDG_CONFIG_HOME:-"$HOME/.config"}
app_dir="$data_home/controle-de-volume"
desktop_dir="$data_home/applications"
hypr_dir="$config_home/hypr/hyprland-features"
bin_dir=${MIXER_INSTALL_BIN_DIR:-"$HOME/.local/bin"}
desktop=io.github.theuzao.ControleDeVolume.desktop

install -d -- "$app_dir" "$desktop_dir" "$hypr_dir" "$bin_dir"
install -m 644 -- "$repo"/app/*.py "$app_dir/"
install -m 755 -- "$repo/app/controle-de-volume" "$bin_dir/controle-de-volume"
install -m 644 -- "$repo/hyprland/mixer.conf" "$hypr_dir/mixer.conf"

python3 - "$repo/app/$desktop" "$desktop_dir/$desktop" "$bin_dir/controle-de-volume" <<'PY'
import sys
from pathlib import Path

template, entry, launcher = map(Path, sys.argv[1:])
reserved = {'\\', '"', '$', '`'}
command = ''.join(f'\\{char}' if char in reserved else char for char in str(launcher).replace('%', '%%'))
quoted = '"' + command.replace('\\', '\\\\') + '"'
entry.write_text(template.read_text(encoding='utf-8').replace('Exec=env controle-de-volume\n', f'Exec=env {quoted}\n'), encoding='utf-8')
PY

printf 'Mixer instalado. Inclua a linha abaixo em hyprland.conf para ativar o atalho.\nsource = %s/mixer.conf\n' "$hypr_dir"
