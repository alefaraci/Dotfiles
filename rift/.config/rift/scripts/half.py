#!/usr/bin/python3
"""Metà schermo in stile Rectangle per il layout scrolling di rift.

Uso: half.py left|right|restore
Porta la finestra a fuoco al 50% della larghezza utile e la allinea al bordo
sinistro o destro (rispettando i gaps). Chiamato da config.toml (Ctrl+Alt+←/→).
"restore" riporta la finestra alla larghezza che aveva prima del primo left/right
(come il Restore di Rectangle, Ctrl+Alt+Backspace).

Un solo resize e un solo scroll, calcolati in anticipo (niente tentativi):
- resize-by somma una frazione di U = larghezza_display - outer_l - outer_r + inner,
  con larghezza_finestra = ratio * U - inner
- scroll-strip sposta la fila in unità di (larghezza_colonna + inner)
"""
import json
import subprocess
import sys
from pathlib import Path

CLI = "/opt/homebrew/bin/rift-cli"
STATE = Path.home() / ".cache/rift/restore.json"


def rift(*args):
    return subprocess.run([CLI, *args], capture_output=True, text=True).stdout


def focused():
    for ws in json.loads(rift("query", "workspaces")):
        if ws["is_active"]:
            for w in ws["windows"]:
                if w["is_focused"]:
                    return ws, w
    return None, None


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state))


def main():
    side = sys.argv[1] if len(sys.argv) > 1 else "left"
    ws, win = focused()
    if not win or win["is_floating"]:
        return

    gaps = json.loads(rift("execute", "config", "get"))["settings"]["layout"]["gaps"]
    outer_l, outer_r = gaps["outer"]["left"], gaps["outer"]["right"]
    inner = gaps["inner"]["horizontal"]
    disp = next(d for d in json.loads(rift("query", "displays"))
                if d["uuid"] == ws["display_uuid"])
    dx, dw = disp["frame"]["origin"]["x"], disp["frame"]["size"]["width"]

    unit = dw - outer_l - outer_r + inner
    key = str(win["window_server_id"])
    state = load_state()
    w = win["frame"]["size"]["width"]

    if side == "restore":
        prev = state.pop(key, None)
        if prev is not None:
            save_state(state)
            rift("execute", "window", "resize-by",
                 f"--amount={(prev - w) / unit}")
        return

    if key not in state:  # ricorda solo la larghezza originale
        state[key] = w
        save_state(state)

    target_w = unit / 2 - inner
    if abs(w - target_w) > 1:
        rift("execute", "window", "resize-by",
             f"--amount={0.5 - (w + inner) / unit}")
        _, win = focused()

    target_x = dx + outer_l if side == "left" else dx + dw - outer_r - target_w
    x = win["frame"]["origin"]["x"]
    if abs(x - target_x) > 1:
        rift("execute", "layout", "scroll-strip", "--",
             f"{(x - target_x) / (win['frame']['size']['width'] + inner)}")


if __name__ == "__main__":
    main()
