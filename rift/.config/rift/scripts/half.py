#!/usr/bin/python3
"""Metà schermo in stile Rectangle per il layout scrolling di rift.

Uso: half.py left|right|split|max|float|top|bottom|restore
Porta la finestra a fuoco al 50% della larghezza utile e la allinea al bordo
sinistro o destro (rispettando i gaps). Senza scorciatoia propria: usato da "split" (Ctrl+Alt+D).
"restore" riporta la finestra alla larghezza che aveva prima del primo left/right
(come il Restore di Rectangle, Ctrl+Alt+Backspace).
"max" porta la colonna al 90% e la centra restando nella fila; se è già al 90%
torna alla larghezza precedente (Ctrl+Alt+M).
"split": finestra attiva a sinistra e la successiva a destra, focus resta sulla
prima (Ctrl+Alt+D). Ripremendo sulla stessa coppia: entrambe tornano alla
larghezza originale (toggle).
"float": rende la finestra fluttuante (1120x800 centrata); ripremendo torna nella
fila nella stessa colonna di prima (Ctrl+Alt+N).
"top"/"bottom": metà alta/bassa (come Rectangle, Ctrl+Alt+↑/↓). Impila la finestra
con la successiva (o la precedente se è l'ultima); se è già impilata la sposta
su/giù; se è già in quella metà la separa e la rimette dov'era (toggle).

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
FLOAT_SIZE = (1120, 800)  # come la regola "Finder" di Rectangle Pro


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


def ax_set_frame(pid, x, y, w, h):
    """Posiziona/ridimensiona la finestra a fuoco dell'app via Accessibility (ctypes:
    niente osascript, ~10x più veloce). Prima la posizione, poi la dimensione, così
    macOS non accorcia la finestra se partiva vicino al bordo dello schermo."""
    import ctypes
    vp = ctypes.c_void_p
    ax = ctypes.cdll.LoadLibrary(
        "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
    cf = ctypes.cdll.LoadLibrary(
        "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    cf.CFStringCreateWithCString.restype = vp
    cf.CFStringCreateWithCString.argtypes = [vp, ctypes.c_char_p, ctypes.c_uint32]
    ax.AXUIElementCreateApplication.restype = vp
    ax.AXUIElementCreateApplication.argtypes = [ctypes.c_int]
    ax.AXUIElementCopyAttributeValue.argtypes = [vp, vp, ctypes.POINTER(vp)]
    ax.AXUIElementSetAttributeValue.argtypes = [vp, vp, vp]
    ax.AXValueCreate.restype = vp
    ax.AXValueCreate.argtypes = [ctypes.c_int, vp]

    def cfstr(text):
        return cf.CFStringCreateWithCString(None, text.encode(), 0x08000100)  # UTF-8

    class Pair(ctypes.Structure):
        _fields_ = [("a", ctypes.c_double), ("b", ctypes.c_double)]

    app = ax.AXUIElementCreateApplication(pid)
    window = vp()
    if ax.AXUIElementCopyAttributeValue(app, cfstr("AXFocusedWindow"), ctypes.byref(window)):
        return
    pos, size = Pair(x, y), Pair(w, h)
    ax.AXUIElementSetAttributeValue(window, cfstr("AXPosition"),
                                    ax.AXValueCreate(1, ctypes.byref(pos)))   # CGPoint
    ax.AXUIElementSetAttributeValue(window, cfstr("AXSize"),
                                    ax.AXValueCreate(2, ctypes.byref(size)))  # CGSize


def toggle_float(ws, win):
    """Fluttuante <-> fila, ricordando la colonna per tornare nello stesso punto."""
    state = load_state()
    floats = state.setdefault("_float", {})
    key = str(win["window_server_id"])

    if not win["is_floating"]:
        floats[key] = win["layout_position"]["column"]
        save_state(state)
        rift("execute", "window", "toggle-float")
        _, win = focused()
        disp = next(d for d in json.loads(rift("query", "displays"))
                    if d["uuid"] == ws["display_uuid"])
        df = disp["frame"]
        w, h = FLOAT_SIZE
        x = df["origin"]["x"] + (df["size"]["width"] - w) / 2
        y = df["origin"]["y"] + (df["size"]["height"] - h) / 2
        f = win["frame"] if win else None
        # rift riusa l'ultimo frame fluttuante della finestra: imposto solo se diverso
        if f and (abs(f["size"]["width"] - w) > 2 or abs(f["size"]["height"] - h) > 2
                  or abs(f["origin"]["x"] - x) > 2 or abs(f["origin"]["y"] - y) > 2):
            ax_set_frame(win["id"]["pid"], round(x), round(y), w, h)
        return

    target = floats.pop(key, None)
    save_state(state)
    rift("execute", "window", "toggle-float")
    if target is None:
        return
    for _ in range(3):  # attende che rift la reinserisca nella fila
        _, win = focused()
        if win and not win["is_floating"] and win.get("layout_position"):
            break
        time.sleep(0.01)
    else:
        return
    col = win["layout_position"]["column"]
    step = "left" if col > target else "right"
    for _ in range(abs(col - target)):
        rift("execute", "layout", "move-node", step)


def top_bottom(ws, win, side):
    """Metà alta/bassa nel layout scrolling: due finestre impilate nella stessa colonna.
    Solo comandi rift in sequenza (nessuna attesa): rift li applica in ordine."""
    lp = win.get("layout_position")
    if not lp:
        return
    col, row = lp["column"], lp["row"]
    tiled = [w for w in ws["windows"] if w.get("layout_position") and not w["is_floating"]]
    rows = sorted(w["layout_position"]["row"] for w in tiled if w["layout_position"]["column"] == col)
    cols = {w["layout_position"]["column"] for w in tiled}
    state = load_state()
    stacked = state.setdefault("_stack", {})
    key = str(win["window_server_id"])

    if len(rows) > 1:
        at_target = row == rows[0] if side == "top" else row == rows[-1]
        if at_target:  # toggle: separa e rimetti dov'era
            rift("execute", "layout", "consume-or-expel-window", stacked.pop(key, "left"))
            save_state(state)
        else:
            rift("execute", "layout", "move-node", "up" if side == "top" else "down")
        return

    if len(cols) < 2:
        return
    into = "right" if col < max(cols) else "left"
    rift("execute", "layout", "consume-or-expel-window", into)
    stacked[key] = "left" if into == "right" else "right"  # direzione per separarla
    save_state(state)
    if side == "top":  # entrando finisce in basso nella colonna
        rift("execute", "layout", "move-node", "up")


def main():
    side = sys.argv[1] if len(sys.argv) > 1 else "left"
    ws, win = focused()
    if not win:
        return
    if side == "float":
        toggle_float(ws, win)
        return
    if side in ("top", "bottom"):
        if not win["is_floating"]:
            top_bottom(ws, win, side)
        return
    if win["is_floating"]:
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
