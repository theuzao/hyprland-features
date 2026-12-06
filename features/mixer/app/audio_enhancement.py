import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile


HEADROOM = "controle_de_volume_headroom"
FILTER_SLOT = "audioconvert.filter-graph.5019"
STAGES = (
    ("subgraves", "bq_highpass", {"Freq": 32, "Q": 0.707}),
    ("graves", "bq_peaking", {"Freq": 280, "Q": 0.85, "Gain": -1.4}),
    ("presenca", "bq_peaking", {"Freq": 2500, "Q": 0.9, "Gain": 2.0}),
    (HEADROOM, "linear", {"Mult": 0.82}),
    ("picos", "clamp", {"Min": -0.98, "Max": 0.98}),
)
GRAPH = json.dumps({
    "nodes": [
        {"type": "builtin", "name": name, "label": label, "control": controls}
        for name, label, controls in STAGES
    ],
    "links": [
        {"output": f"{previous[0]}:Out", "input": f"{current[0]}:In"}
        for previous, current in zip(STAGES, STAGES[1:])
    ],
})
STATE_PATH = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "controle-de-volume-efeitos.json"


@dataclass(frozen=True)
class AudioNode:
    id: str
    serial: str
    name: str
    media_class: str = "Audio/Sink"


def run_pipewire(*command):
    return subprocess.run(command, capture_output=True, check=True, text=True, timeout=2).stdout


def node_state(node):
    objects = json.loads(run_pipewire("pw-dump", node.id))
    for item in objects:
        info = item.get("info") or {}
        props = info.get("props") or {}
        if (
            str(item.get("id")) == node.id and str(props.get("object.serial")) == node.serial
            and props.get("node.name") == node.name and props.get("media.class") == node.media_class
        ):
            return info
    return None


def filter_parameters(info):
    return {
        key: value
        for props in info.get("params", {}).get("Props", ())
        for key, value in zip(props.get("params", ())[::2], props.get("params", ())[1::2])
    }


def effect_supported(info, parameters):
    return (
        parameters.get("audioconvert.filter-graph.disable") is False
        and any(prop.get("name") == "audioconvert.filter-graph.N" for prop in info.get("params", {}).get("PropInfo", ()))
    )


def saved_effects():
    try:
        state = json.loads(STATE_PATH.read_text())
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def save_effect(node, enabled):
    state = saved_effects()
    if enabled:
        state[node.name] = node.serial
    elif node.name in state:
        del state[node.name]
    else:
        return
    with NamedTemporaryFile(mode="w", dir=STATE_PATH.parent, delete=False) as temporary:
        path = Path(temporary.name)
        try:
            json.dump(state, temporary)
            temporary.close()
            path.replace(STATE_PATH)
        finally:
            path.unlink(missing_ok=True)


def enhancement_enabled(node):
    try:
        info = node_state(node) if node else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if info is None:
        return None

    parameters = filter_parameters(info)
    if not effect_supported(info, parameters):
        return None
    if f"{HEADROOM}:Mult" in parameters:
        return True
    # An idle adapter may defer setting up its filters until playback starts.
    return info.get("state") != "running" and saved_effects().get(node.name) == node.serial


def set_enhancement(node, enabled):
    before = node_state(node)
    if before is None or not effect_supported(before, filter_parameters(before)):
        raise RuntimeError("Esta saída não aceita o filtro de áudio.")

    arguments = json.dumps({"params": [FILTER_SLOT, GRAPH if enabled else ""]})
    run_pipewire("pw-cli", "set-param", node.id, "Props", arguments)
    for attempt in range(4):
        info = node_state(node)
        if info is None:
            break
        processing = f"{HEADROOM}:Mult" in filter_parameters(info)
        if processing == enabled or (enabled and info.get("state") != "running"):
            save_effect(node, enabled)
            return
        if attempt < 3:
            time.sleep(0.06)
    raise RuntimeError("O PipeWire não confirmou a alteração do filtro.")
