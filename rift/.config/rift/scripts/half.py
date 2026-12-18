#!/usr/bin/python3
"""Metà schermo in stile Rectangle per il layout scrolling di rift.

Uso: half.py left|right|split|max|restore
Porta la finestra a fuoco al 50% della larghezza utile e la allinea al bordo
sinistro o destro (rispettando i gaps). Chiamato da config.toml (Ctrl+Alt+←/→).
"restore" riporta la finestra alla larghezza che aveva prima del primo left/right
(come il Restore di Rectangle, Ctrl+Alt+Backspace).
"max" porta la colonna al 90% e la centra restando nella fila; se è già al 90%
torna alla larghezza precedente (Ctrl+Alt+M).
"split": finestra attiva a sinistra e la successiva a destra, focus resta sulla
prima (Ctrl+Alt+D). Ripremendo sulla stessa coppia: entrambe tornano alla
larghezza originale (toggle).

Un solo resize e un solo scroll, calcolati in anticipo (niente tentativi):
- resize-by somma una frazione di U = larghezza_display - outer_l - outer_r + inner,
  con larghezza_finestra = ratio * U - inner
- scroll-strip sposta la fila in unità di (larghezza_colonna + inner)
"""
import json
import subprocess
import sys
import time
from pathlib import Path

CLI = "/opt/homebrew/bin/rift-cli"
STATE = Path.home() / ".cache/rift/restore.json"
MAX_RATIO = 0.9  # larghezza di "max" (stessa scala di column_width_ratio)


def rift(*args):
    return subprocess.run([CLI, *args], capture_output=True, text=True).stdout


def focused():
    for ws in json.loads(rift("query", "workspaces")):
        if ws["is_active"]:
            for w in ws["windows"]:
                if w["is_focused"]:
                    return ws, w
    return None, None


def focus_moved(direction, from_id):
    """Sposta il focus e attende (max ~150 ms) che rift lo abbia applicato.
    Ritorna (ws, win) della nuova finestra, o (None, None) se non c'è."""
    rift("execute", "window", "focus", direction)
    for _ in range(30):
        ws, win = focused()
        if win and win["window_server_id"] != from_id:
            return ws, win
        time.sleep(0.005)
    return None, None


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state))


def realign_edge(ws, win, dx, dw, outer_l, outer_r):
    """Prima/ultima colonna: dopo un toggle di "max" rimettila a filo del bordo
    (la centratura di center-selection altrimenti resta)."""
    cols = [w["layout_position"]["column"] for w in ws["windows"]
            if w.get("layout_position") and not w["is_floating"]]
    col = (win.get("layout_position") or {}).get("column")
    if col is None or not cols:
        return
    # scroll-strip si ferma ai bordi della fila: un delta grande = "a filo".
    if col == min(cols):
        rift("execute", "layout", "scroll-strip", "--", "-100")
    elif col == max(cols):
        rift("execute", "layout", "scroll-strip", "--", "100")


def main():
    side = sys.argv[1] if len(sys.argv) > 1 else "left"
    ws, win = focused()
    if not win or win["is_floating"]:
        return

    gaps = json.loads(rift("execute", "config", "get"))["settings"]["layout"]["gaps"]
    disp = next(d for d in json.loads(rift("query", "displays"))
                if d["uuid"] == ws["display_uuid"])
    geo = (gaps["outer"]["left"], gaps["outer"]["right"], gaps["inner"]["horizontal"],
           disp["frame"]["origin"]["x"], disp["frame"]["size"]["width"])

    if side == "split":
        first = win["window_server_id"]
        cols = [w["layout_position"]["column"] for w in ws["windows"]
                if w.get("layout_position") and not w["is_floating"]]
        last = win["layout_position"]["column"] >= max(cols)

        pair = load_state().get("_split")
        if pair and pair[0] == first and not last:
            # toggle: la coppia è già affiancata -> ripristina entrambe
            apply("restore", ws, win, geo)
            ws, nxt = focus_moved("right", first)
            if nxt and nxt["window_server_id"] == pair[1]:
                apply("restore", ws, nxt, geo)
                ws, win = focus_moved("left", nxt["window_server_id"])
                if win:
                    realign_edge(ws, win, *geo_edges(geo))
            state = load_state()
            state.pop("_split", None)
            save_state(state)
            return

        apply("left", ws, win, geo)
        if last:
            return  # nessuna finestra successiva nella fila
        ws, nxt = focus_moved("right", first)
        if nxt and not nxt["is_floating"]:
            apply("right", ws, nxt, geo)
            state = load_state()
            state["_split"] = [first, nxt["window_server_id"]]
            save_state(state)
            rift("execute", "window", "focus", "left")  # nessuna attesa: ultimo comando
        return

    apply(side, ws, win, geo)


def geo_edges(geo):
    outer_l, outer_r, inner, dx, dw = geo
    return dx, dw, outer_l, outer_r


def apply(side, ws, win, geo):
    outer_l, outer_r, inner, dx, dw = geo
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
            ws, win = focused()
            realign_edge(ws, win, dx, dw, outer_l, outer_r)
        return

    ratio = MAX_RATIO if side == "max" else 0.5
    target_w = ratio * unit - inner

    if side == "max" and key in state and abs(w - target_w) <= 2:
        # già ingrandita: torna indietro (toggle)
        prev = state.pop(key)
        save_state(state)
        rift("execute", "window", "resize-by", f"--amount={(prev - w) / unit}")
        ws, win = focused()
        realign_edge(ws, win, dx, dw, outer_l, outer_r)
        return

    if key not in state:  # ricorda solo la larghezza originale
        state[key] = w
        save_state(state)

    if abs(w - target_w) > 1:
        rift("execute", "window", "resize-by",
             f"--amount={ratio - (w + inner) / unit}")
        _, win = focused()

    if side == "max":
        # center-selection centra anche prima/ultima colonna (scroll-strip si ferma ai bordi
        # della fila). È un toggle: se il primo colpo la "decentra", ripeto.
        target_x = dx + (dw - target_w) / 2
        for _ in range(2):
            if abs(win["frame"]["origin"]["x"] - target_x) <= 1:
                break
            rift("execute", "layout", "center-selection")
            _, win = focused()
        return
    elif side == "left":
        target_x = dx + outer_l
    else:
        target_x = dx + dw - outer_r - target_w
    x = win["frame"]["origin"]["x"]
    if abs(x - target_x) > 1:
        rift("execute", "layout", "scroll-strip", "--",
             f"{(x - target_x) / (win['frame']['size']['width'] + inner)}")


if __name__ == "__main__":
    main()
