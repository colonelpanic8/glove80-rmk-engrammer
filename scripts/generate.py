#!/usr/bin/env python3
"""Generate keyboard.toml from sunaku's Glorious Engrammer keymap data.

Reads the Glove80 hardware definition from the glove80-rmk submodule's
keyboard.toml (so hardware facts stay in sync with the firmware) and the
keymap from vendor/sunaku-keymap.json (sunaku/glove80-keymaps, ISC license),
then writes keyboard.toml at the repository root.

ZMK features that need firmware support RMK doesn't have yet are substituted:
World/Emoji unicode layers (their access keys become plain shifts), the
Alt-Tab swapper, and the mouse-warp grid. Per-finger bilateral-enforcement
layers are replaced by RMK's native `unilateral_tap` morse profiles.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Populated during generation: the codepoint tables and the shift-morph forks
# the World and Emoji layers need.
UNI = None
SHIFT_FORKS = {}
SUBMODULE_TOML = ROOT / "dependencies/glove80-rmk/crates/glove80-rmk/keyboard.toml"
VENDOR_JSON = ROOT / "vendor/sunaku-keymap.json"
OUT = ROOT / "keyboard.toml"

# ---------------------------------------------------------------------------
# Layer plan: sunaku layer name -> RMK layer index.
LAYERS = [
    "Enthium", "Dvorak", "Colemak", "QWERTY", "Typing", "Gaming",
    "Cursor", "Number", "Function", "Symbol", "Mouse", "System", "Lower",
]
MAGIC = 13  # hand-written below
EMOJI, WORLD = 14, 15
NUM_LAYERS = 16
LAYER_INDEX = {name: i for i, name in enumerate(LAYERS)}
LAYER_INDEX["Emoji"] = EMOJI
LAYER_INDEX["World"] = WORLD

# Dropped sunaku layers and their substitutions when referenced.
DROPPED_MO = {  # &mo LAYER_x -> replacement action
    "Mouse_slow": "MouseAccel0",
    "Mouse_fast": "MouseAccel2",
    # RMK has three acceleration levels, sunaku has four speeds; warp and
    # fast both land on the fastest one.
    "Mouse_warp": "MouseAccel2",
    "Emoji": f"MO({EMOJI})",
    "World": f"MO({WORLD})",
    "Typing": "MO(4)",
    "macOS_left": "No",
    "macOS_right": "No",
    "macOS_lower": "No",
}

# Row structure of the ZMK matrix-transform order (also the order RMK layer
# strings are read in): 10/12/12/12/18/16 keys per visible row.
ROW_LENS = [10, 12, 12, 12, 18, 16]

# ZMK key position -> (row, col) in the 6x14 scan grid, in transform order.
POSITIONS = []
POSITIONS += [(0, c) for c in [*range(0, 5), *range(9, 14)]]
POSITIONS += [(1, c) for c in [*range(0, 6), *range(8, 14)]]
POSITIONS += [(2, c) for c in [*range(0, 6), *range(8, 14)]]
POSITIONS += [(3, c) for c in [*range(0, 6), *range(8, 14)]]
POSITIONS += (
    [(4, c) for c in range(0, 6)]
    + [(0, 6), (1, 6), (2, 6), (2, 7), (1, 7), (0, 7)]
    + [(4, c) for c in range(8, 14)]
)
POSITIONS += (
    [(5, c) for c in range(0, 5)]
    + [(3, 6), (4, 6), (5, 6), (5, 7), (4, 7), (3, 7)]
    + [(5, c) for c in range(9, 14)]
)
assert len(POSITIONS) == 80

# ---------------------------------------------------------------------------
# Keycode translation: ZMK name -> RMK name.
KC = {
    "N0": "Kc0", "N1": "Kc1", "N2": "Kc2", "N3": "Kc3", "N4": "Kc4",
    "N5": "Kc5", "N6": "Kc6", "N7": "Kc7", "N8": "Kc8", "N9": "Kc9",
    "EQUAL": "Equal", "MINUS": "Minus", "SQT": "Quote",
    "SINGLE_QUOTE": "Quote", "BSLH": "Backslash", "FSLH": "Slash",
    "SLASH": "Slash", "SEMI": "Semicolon", "LBKT": "LeftBracket",
    "RBKT": "RightBracket", "GRAVE": "Grave", "COMMA": "Comma",
    "DOT": "Dot", "ESC": "Escape", "RET": "Enter", "ENTER": "Enter",
    "BSPC": "Backspace", "BACKSPACE": "Backspace", "DEL": "Delete",
    "DELETE": "Delete", "INS": "Insert", "INSERT": "Insert",
    "SPACE": "Space", "TAB": "Tab", "CAPS": "CapsLock",
    "CAPSLOCK": "CapsLock", "UP": "Up", "DOWN": "Down", "LEFT": "Left",
    "RIGHT": "Right", "PG_UP": "PageUp", "PG_DN": "PageDown",
    "HOME": "Home", "END": "End", "PSCRN": "PrintScreen",
    "SLCK": "ScrollLock", "PAUSE_BREAK": "Pause",
    "LSHFT": "LShift", "LSFT": "LShift", "RSHFT": "RShift",
    "RSFT": "RShift", "LCTRL": "LCtrl", "LCTL": "LCtrl",
    "RCTRL": "RCtrl", "RCTL": "RCtrl", "LALT": "LAlt", "RALT": "RAlt",
    "LGUI": "LGui", "RGUI": "RGui",
    "KP_N0": "Kp0", "KP_N1": "Kp1", "KP_N2": "Kp2", "KP_N3": "Kp3",
    "KP_N4": "Kp4", "KP_N5": "Kp5", "KP_N6": "Kp6", "KP_N7": "Kp7",
    "KP_N8": "Kp8", "KP_N9": "Kp9", "KP_DOT": "KpDot",
    "KP_ENTER": "KpEnter", "KP_PLUS": "KpPlus", "KP_MINUS": "KpMinus",
    "KP_MULTIPLY": "KpAsterisk", "KP_SLASH": "KpSlash",
    "KP_COMMA": "KpComma", "KP_EQUAL": "KpEqual", "KP_NUM": "NumLock",
    "KP_CLEAR": "No",
    # Shifted-paren stand-ins for keypad parens.
    "KP_LPAR": "WM(Kc9, LShift)", "KP_RPAR": "WM(Kc0, LShift)",
    "C_PP": "MediaPlayPause", "C_PLAY": "MediaPlayPause",
    "C_STOP": "MediaStop", "C_NEXT": "MediaNextTrack",
    "C_PREV": "MediaPrevTrack", "C_MUTE": "AudioMute",
    "C_VOL_UP": "AudioVolUp", "C_VOL_DN": "AudioVolDown",
    "C_BRI_UP": "BrightnessUp", "C_BRI_DN": "BrightnessDown",
    "C_BRI_MAX": "BrightnessMaximum", "C_BRI_MIN": "BrightnessMinimum",
    "C_BRI_AUTO": "BrightnessAuto",
    "C_EJECT": "MediaEject",
    "K_APP": "Application", "K_CALC": "Calculator",
    "F1": "F1", "F2": "F2", "F3": "F3", "F4": "F4", "F5": "F5",
    "F6": "F6", "F7": "F7", "F8": "F8", "F9": "F9", "F10": "F10",
    "F11": "F11", "F12": "F12", "F13": "F13", "F14": "F14", "F15": "F15",
    # sunaku per-OS placeholder keys, resolved with their Linux definitions
    "_LOCK": "WM(L, LGui)", "_SLEEP": "SystemSleep", "_POWER": "SystemPower",
    "_UNDO": "WM(Z, LCtrl)", "_REDO": "WM(Y, LCtrl)", "_CUT": "WM(X, LCtrl)",
    "_COPY": "WM(C, LCtrl)", "_PASTE": "WM(V, LCtrl)",
    "_FIND": "WM(F, LCtrl)", "_FIND_NEXT": "WM(G, LCtrl)",
    "_FIND_PREV": "WM(G, LCtrl | LShift)", "_FILES": "MyComputer",
    "_HOME": "Home", "_END": "End",
    "C_MEDIA_HOME": "WwwHome", "K_WWW": "WwwHome", "KP_CLEAR": "Clear",
    "RIGHT_INDEX_MOD": "LShift", "RIGHT_MIDDY_MOD": "LCtrl",
    "RIGHT_RINGY_MOD": "LAlt", "RIGHT_PINKY_MOD": "LGui",
    "LEFT_INDEX_MOD": "LShift", "LEFT_MIDDY_MOD": "LCtrl",
    "LEFT_RINGY_MOD": "LAlt", "LEFT_PINKY_MOD": "LGui",
}
for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    KC[ch] = ch

MODS = {
    "LSFT": "LShift", "LSHFT": "LShift", "RSFT": "RShift",
    "RSHFT": "RShift", "LCTL": "LCtrl", "LCTRL": "LCtrl",
    "RCTL": "RCtrl", "RCTRL": "RCtrl", "LALT": "LAlt", "RALT": "RAlt",
    "LGUI": "LGui", "RGUI": "RGui",
    # sunaku's GACS finger-modifier defines
    "LEFT_PINKY_MOD": "LGui", "RIGHT_PINKY_MOD": "LGui",
    "LEFT_RINGY_MOD": "LAlt", "RIGHT_RINGY_MOD": "LAlt",
    "LEFT_MIDDY_MOD": "LCtrl", "RIGHT_MIDDY_MOD": "LCtrl",
    "LEFT_INDEX_MOD": "LShift", "RIGHT_INDEX_MOD": "LShift",
}

HRM = {  # finger behavior -> (modifier, profile)
    "&LeftPinky": ("LGui", "pinky"), "&RightPinky": ("LGui", "pinky"),
    "&LeftRingy": ("LAlt", "ringy"), "&RightRingy": ("LAlt", "ringy"),
    "&LeftMiddy": ("LCtrl", "middy"), "&RightMiddy": ("LCtrl", "middy"),
    "&LeftIndex": ("LShift", "index"), "&RightIndex": ("LShift", "index"),
}

MACROS = {  # behavior -> MACRO(n) index (definitions in [behavior.macros])
    "&select_word": 0, "&select_line": 1, "&select_none": 2,
    "&extend_word": 3, "&extend_line": 4, "&dot_dot": 5,
    "&triple_backtick": 6,
}

RGB = {
    "RGB_TOG": "RgbTog", "RGB_EFF": "RgbModeForward",
    "RGB_EFR": "RgbModeReverse", "RGB_BRI": "RgbVai", "RGB_BRD": "RgbVad",
    "RGB_HUI": "RgbHui", "RGB_HUD": "RgbHud", "RGB_SAI": "RgbSai",
    "RGB_SAD": "RgbSad", "RGB_SPI": "RgbSpi", "RGB_SPD": "RgbSpd",
}

MMV = {"MOVE_UP": "MouseUp", "MOVE_DOWN": "MouseDown",
       "MOVE_LEFT": "MouseLeft", "MOVE_RIGHT": "MouseRight"}
MSC = {"SCRL_UP": "MouseWheelUp", "SCRL_DOWN": "MouseWheelDown",
       "SCRL_LEFT": "MouseWheelLeft", "SCRL_RIGHT": "MouseWheelRight",
       "MOUSE_SCROLL_UP": "MouseWheelUp", "MOUSE_SCROLL_DOWN": "MouseWheelDown",
       "MOUSE_SCROLL_LEFT": "MouseWheelLeft",
       "MOUSE_SCROLL_RIGHT": "MouseWheelRight"}
MKP = {"LCLK": "MouseBtn1", "RCLK": "MouseBtn2", "MCLK": "MouseBtn3",
       "MB4": "MouseBtn4", "MB5": "MouseBtn5"}


def flat(node):
    """Flatten a binding tree into a token list: value then params, depth-first.

    Custom behaviors arrive as raw strings like "&LeftPinky (C, LAYER_Enthium)",
    so every collected token is re-split on whitespace, parens, and commas —
    except LS(...) shift wrappers, which `kc` parses whole.
    """
    raw = [str(node.get("value", ""))]
    for p in node.get("params", []):
        raw += flat(p)
    out = []
    for tok in raw:
        if re.fullmatch(r"LS\(\w+\)", tok):
            out.append(tok)
        else:
            out += [t for t in re.split(r"[\s(),]+", tok) if t]
    return out


def kc(name):
    if name in KC:
        return KC[name]
    m = re.fullmatch(r"LS\((\w+)\)", name)
    if m:
        inner = kc(m.group(1))
        if inner.startswith("WM("):
            raise ValueError(f"nested shift on {name}")
        return f"WM({inner}, LShift)"
    raise ValueError(f"unmapped keycode {name}")


def layer_ref(tok, layer_names):
    """Resolve a layer argument (LAYER_x symbol or numeric index)."""
    if tok.startswith("LAYER_"):
        name = tok[len("LAYER_"):]
    elif tok.isdigit():
        name = layer_names[int(tok)]
    else:
        raise ValueError(f"bad layer ref {tok}")
    return name


def tap_keycode(binding):
    """The plain keycode a binding produces when tapped (for the Typing layer)."""
    toks = flat(binding)
    if toks[0] == "Custom":
        toks = toks[1:]
    head = toks[0]
    if head == "&kp":
        return kc(toks[1])
    if head in HRM:
        return kc(toks[1])
    if head in ("&thumb", "&space", "&crumb"):
        return kc(toks[2])
    if head == "&stumb":
        return MODS[toks[2]]
    if head == "&sticky_key_modtap":
        return MODS[toks[1]]
    raise ValueError(f"no tap keycode for {' '.join(toks)}")


def translate(binding, layer_names, base_layer=None, index=None):
    toks = flat(binding)
    if toks[0] == "Custom":
        toks = toks[1:]
    head = toks[0]

    # The Typing layer names keys positionally (KEY_LH_T1, LEFT_PINKY_KEY…):
    # it is the base layout with the hold-tap behaviors stripped. Resolve to
    # the tap action of the default base layer at the same position.
    if head == "&kp" and re.fullmatch(r"(KEY_.*|\w+_KEY)", toks[1]):
        return tap_keycode(base_layer[index])

    if head == "&none":
        return "No"
    if head == "&trans":
        return "_"
    if head == "&kp":
        if toks[1] == "LS":  # structured LS(x) flattens to ["LS", "x"]
            return f"WM({kc(toks[2])}, LShift)"
        if toks[1] == "_C":  # sunaku's OS-primary-modifier chord: Ctrl on Linux
            return f"WM({kc(toks[2])}, LCtrl)"
        return kc(toks[1])
    if head in HRM:
        mod, profile = HRM[head]
        return f"MT({kc(toks[1])}, {mod}, {profile})"
    if head in ("&thumb", "&space", "&crumb"):
        profile = "space" if head == "&space" else "thumb"
        name = layer_ref(toks[1], layer_names)
        key = kc(toks[2])
        if name in LAYER_INDEX:
            return f"LT({LAYER_INDEX[name]}, {key}, {profile})"
        return key  # layer dropped: keep the tap key
    if head == "&stumb":
        name = layer_ref(toks[1], layer_names)
        mod = MODS[toks[2]]
        if name in LAYER_INDEX:
            return f"LT({LAYER_INDEX[name]}, OSM({mod}), thumb)"
        return f"TH(OSM({mod}), {mod}, sticky)"
    if head == "&sticky_key_modtap":
        mod = MODS[toks[1]]
        return f"TH(OSM({mod}), {mod}, sticky)"
    if head == "&sk":
        return f"OSM({MODS[toks[1]]})"
    if head in ("&mo", "&tog", "&to"):
        name = layer_ref(toks[1], layer_names)
        if name in LAYER_INDEX:
            op = {"&mo": "MO", "&tog": "TG", "&to": "TO"}[head]
            return f"{op}({LAYER_INDEX[name]})"
        if head == "&mo":
            return DROPPED_MO.get(name, "No")
        return "No"
    if head == "&magic":
        return f"MO({MAGIC})"
    if head == "&lower":
        return "TT(12)"
    if head == "&caps_word":
        return "CapsWordToggle"
    if head == "&key_repeat":
        return "Repeat"
    if head == "&mmv":
        return MMV[toks[1]]
    if head == "&msc":
        return MSC[toks[1]]
    if head == "&mkp":
        return MKP[toks[1]]
    if head == "&rgb_ug":
        return RGB.get(toks[1], "No")
    if head == "&bootloader":
        return None  # resolved per-position by half below
    if head == "&reset":
        return "Reboot"
    if head == "&select_all":
        return "WM(A, LCtrl)"
    if head in MACROS:
        return f"MACRO({MACROS[head]})"
    if head.startswith("&bt_"):
        return f"User{int(head[4:])}"
    if head == "&bt":
        return "No"  # bond management goes through glove80-control
    if head == "&out":
        return "OutputModeCycle"
    if head == "&parang_left":
        return "WM(Kc9, LShift)"  # `(`; shift morphs it to `<` via a fork
    if head == "&parang_right":
        return "WM(Kc0, LShift)"  # `)`; shift morphs it to `>` via a fork
    if head == "&linux_magic_sysrq":
        # Partial: this fires Alt+SysRq but cannot hold Alt across the
        # following REISUB keys, which needs ZMK's macro_pause_for_release.
        return "WM(PrintScreen, LAlt)"
    # "thums" is thumb-scroll, not a thumbs-up emoji: sunaku defines these as
    # `msc MOVE_Y(...)`, a mouse scroll under the thumb.
    if head == "&thums_up":
        return "MouseWheelUp"
    if head == "&thums_down":
        return "MouseWheelDown"
    # The skin-tone, hair-style and gender-sign "presets" are compile-time
    # aliases in ZMK, and sunaku ships all three set to neutral, which aliases
    # to `&none`. Unbound is the faithful port; pick a preset by pointing these
    # at the corresponding emoji, each of which already has a key of its own.
    if head.endswith("_preset"):
        return "No"
    if head.startswith(("&emoji_", "&world_")):
        action, alt = UNI.action(head[1:])
        if action is None:
            return "No"
        if alt is not None:
            SHIFT_FORKS[action] = alt
        return action
    raise ValueError(f"unmapped behavior {' '.join(toks)}")


def render_layer(name, bindings, layer_names, base_layer):
    cells = []
    for i, b in enumerate(bindings):
        action = translate(b, layer_names, base_layer, i)
        if action is None:  # &bootloader: left half enters directly,
            row, col = POSITIONS[i]  # right half via forwarded User12
            action = "Bootloader" if col <= 6 else "User12"
        cells.append(action)
    lines, at = [], 0
    for n in ROW_LENS:
        lines.append(" ".join(cells[at:at + n]))
        at += n
    body = "\n".join(lines)
    return f'[[keymap.layer]]\nname = "{name}"\nkeys = """\n{body}\n"""\n'


# Thumb-cluster key positions, in sunaku's T1-T6 naming. The two arcs are the
# upper (T1-T3) and lower (T4-T6) fans; the right hand mirrors the left.
THUMB = {
    "L": {1: 52, 2: 53, 3: 54, 4: 69, 5: 70, 6: 71},
    "R": {1: 57, 2: 56, 3: 55, 4: 74, 5: 73, 6: 72},
}

# sunaku's thumb combos, as (hand, first, second) -> output. `None` for hand
# means the combo exists on both hands, mirrored.
#
# His three "mod+tab switcher" combos hold a modifier while raising the Cursor
# layer, which is exactly RMK's LM(layer, modifier) — Tab already sits on
# Cursor, so the switcher menu stays open while the chord is held.
CURSOR = 6
COMBOS = [
    (None, 1, 2, "OSM(RAlt)"),
    ("L", 1, 4, f"LM({CURSOR}, LAlt)"),
    ("L", 2, 5, f"LM({CURSOR}, LCtrl)"),
    ("L", 3, 6, f"LM({CURSOR}, LGui)"),
    ("R", 1, 4, "MOD(LGui | LAlt | LCtrl | LShift)"),
    ("R", 2, 5, "MOD(LAlt | LCtrl | LShift)"),
    ("R", 3, 6, "MOD(LCtrl | LShift)"),
    ("L", 1, 5, "TH(OSM(LShift), LShift, sticky)"),
    ("R", 1, 5, "TH(OSM(RShift), RShift, sticky)"),
    (None, 4, 5, "CapsWordToggle"),
    (None, 2, 6, "CapsLock"),
    (None, 5, 6, "MO(4)"),
]
# sunaku's macOS-only globe key (T2+T3) has no RMK equivalent and is skipped.


def build_combos(data, layer_names, base_layer):
    """Express sunaku's positional thumb combos as RMK action combos.

    ZMK matches combos by key position; RMK matches by key action. The thumb
    bindings differ between Enthium and the other base layouts, so a combo is
    emitted per distinct action pair and deduplicated.
    """
    bases = ("Enthium", "Dvorak", "Colemak", "QWERTY")

    # A combo is global unless its two actions also sit together on a layer
    # that is not a base layout, where the chord would misfire. Most pairs are
    # layer-taps unique to the thumb cluster; the plain-keycode ones are not.
    elsewhere = set()
    for name in LAYERS:
        if name in bases:
            continue
        src = data["layers"][layer_names.index(name)]
        elsewhere |= {
            translate(b, layer_names, base_layer, i) for i, b in enumerate(src)
        }

    seen, out = set(), []
    for name in bases:
        src = data["layers"][layer_names.index(name)]
        for hand, a, b, output in COMBOS:
            for side in (["L", "R"] if hand is None else [hand]):
                pair = tuple(
                    translate(src[THUMB[side][n]], layer_names, base_layer,
                              THUMB[side][n])
                    for n in (a, b)
                )
                if any(p in ("No", "_") for p in pair):
                    continue
                scoped = all(p in elsewhere for p in pair)
                layer = f", layer = {LAYER_INDEX[name]}" if scoped else ""
                key = (pair, output, layer)
                if key in seen:
                    continue
                seen.add(key)
                actions = ", ".join(f'"{p}"' for p in pair)
                out.append(
                    f'  {{ actions = [{actions}], output = "{output}"{layer} }},'
                )
    body = "\n".join(out)
    return len(out), f"[behavior.combo]\ncombos = [\n{body}\n]\n"


# Shift-morphed parentheses: sunaku's &parang_left / &parang_right. The fork
# matches the key action rather than the position, so it applies wherever the
# paren is bound — which is the intent anyway.
FORKS = '''[behavior.fork]
forks = [
  { trigger = "WM(Kc9, LShift)", negative_output = "WM(Kc9, LShift)", positive_output = "WM(Comma, LShift)", match_any = "LShift | RShift" },
  { trigger = "WM(Kc0, LShift)", negative_output = "WM(Kc0, LShift)", positive_output = "WM(Dot, LShift)", match_any = "LShift | RShift" },
]
'''

MAGIC_LAYER = '''[[keymap.layer]]
name = "Magic"
# Board controls, kept from the glove80-rmk defaults: User0-3 select BLE
# profile slots, User12 sends the right half to its bootloader, and the
# number row persistently selects the default alpha layer.
keys = """
No No No No No No No No No No
No PDF(0) PDF(1) PDF(2) PDF(3) No No No No No No No
No No No No No No No No No No No No
Bootloader OutputModeCycle BacklightDown BacklightUp No No No No No No No User12
Reboot No RgbTog RgbModeForward RgbHui No OutputUsb No No No No No No No No No No Reboot
No No No No No User0 User1 User2 User3 No No No No No TG(4) TG(5)
"""
'''

BEHAVIOR = '''# Behaviors ported from sunaku's "Glorious Engrammer" (difficulty level 0,
# TAPPING_RESOLUTION = 150 ms). ZMK's per-finger bilateral-enforcement layers
# are replaced by RMK's native unilateral_tap; "tap-preferred" maps to
# normal_mode and "balanced" to permissive_hold.
[behavior.morse]
hold_timeout = "250ms"

[behavior.morse.profiles.index]
unilateral_tap = true
normal_mode = true
hold_timeout = "180ms"
quick_tap_timeout = "300ms"
enable_flow_tap = true
prior_idle_time = "150ms"

[behavior.morse.profiles.middy]
unilateral_tap = true
normal_mode = true
hold_timeout = "210ms"
quick_tap_timeout = "300ms"
enable_flow_tap = true
prior_idle_time = "150ms"

[behavior.morse.profiles.ringy]
unilateral_tap = true
normal_mode = true
hold_timeout = "240ms"
quick_tap_timeout = "300ms"
enable_flow_tap = true
prior_idle_time = "150ms"

[behavior.morse.profiles.pinky]
unilateral_tap = true
normal_mode = true
hold_timeout = "270ms"
quick_tap_timeout = "300ms"
enable_flow_tap = true
prior_idle_time = "150ms"

# Thumb layer-taps: ZMK "balanced" flavor, repeat via quick-tap.
[behavior.morse.profiles.thumb]
permissive_hold = true
hold_timeout = "200ms"
quick_tap_timeout = "300ms"

# The alpha-bearing thumb key (Space/R): tap-preferred with a short repeat
# window so streaks of taps stay taps.
[behavior.morse.profiles.space]
normal_mode = true
hold_timeout = "200ms"
quick_tap_timeout = "150ms"

# Sticky-shift keys: tap for one-shot shift, hold for plain shift.
[behavior.morse.profiles.sticky]
normal_mode = true
hold_timeout = "200ms"

[behavior.one_shot]
timeout = "1s"

# Editing macros from sunaku's Cursor layer (unshifted variants).
[behavior.macros]
macros = [
  # 0: select_word
  { operations = [
    { operation = "down", keycode = "LCtrl" },
    { operation = "tap", keycode = "Right" },
    { operation = "tap", keycode = "Left" },
    { operation = "down", keycode = "LShift" },
    { operation = "tap", keycode = "Right" },
    { operation = "up", keycode = "LShift" },
    { operation = "up", keycode = "LCtrl" },
  ] },
  # 1: select_line
  { operations = [
    { operation = "tap", keycode = "Home" },
    { operation = "down", keycode = "LShift" },
    { operation = "tap", keycode = "End" },
    { operation = "up", keycode = "LShift" },
  ] },
  # 2: select_none
  { operations = [
    { operation = "tap", keycode = "Down" },
    { operation = "tap", keycode = "Up" },
    { operation = "tap", keycode = "Right" },
    { operation = "tap", keycode = "Left" },
  ] },
  # 3: extend_word
  { operations = [
    { operation = "down", keycode = "LCtrl" },
    { operation = "down", keycode = "LShift" },
    { operation = "tap", keycode = "Right" },
    { operation = "up", keycode = "LShift" },
    { operation = "up", keycode = "LCtrl" },
  ] },
  # 4: extend_line
  { operations = [
    { operation = "down", keycode = "LShift" },
    { operation = "tap", keycode = "Down" },
    { operation = "tap", keycode = "End" },
    { operation = "up", keycode = "LShift" },
  ] },
  # 5: dot_dot
  { operations = [
    { operation = "tap", keycode = "Dot" },
    { operation = "tap", keycode = "Dot" },
  ] },
  # 6: triple_backtick
  { operations = [
    { operation = "tap", keycode = "Grave" },
    { operation = "tap", keycode = "Grave" },
    { operation = "tap", keycode = "Grave" },
  ] },
]
'''


class Unicode:
    """Sunaku's World and Emoji characters, read out of his ZMK behaviors.

    Every character reaches ZMK through a `UNICODE(<name>_macro, /* c */ ...)`
    definition, and the layers reference those through `zmk,behavior-mod-morph`
    trees that pick a variant from the held modifiers. Only the unshifted and
    shifted ends of each tree are taken here; see README.md for what that drops.
    """

    def __init__(self, dtsi):
        self.chars = dict(
            re.findall(r"UNICODE\((\w+)_macro,\s*/\*\s*(\S+?)\s*\*/", dtsi)
        )
        # Match each `name: label { ... };` block on its own so a greedy body
        # cannot swallow the next definition's bindings.
        self.morphs = {}
        for block in re.finditer(r"(\w+):\s*\w+\s*\{([^{}]*)\};", dtsi, re.S):
            name, body = block.group(1), block.group(2)
            if "mod-morph" not in body:
                continue
            pair = re.search(r"bindings\s*=\s*<&(\w+)>\s*,\s*<&(\w+)>\s*;", body)
            mods = re.search(r"mods\s*=\s*<([^;]*)>\s*;", body)
            if pair and mods:
                self.morphs[name] = (pair.group(1), pair.group(2), mods.group(1))
        self.table = []

    def resolve(self, name, shifted, depth=0):
        """The character `name` produces, with or without shift held."""
        if depth > 12:
            return None
        if name in self.chars:
            # Drop variation selectors: the feature stores one codepoint per
            # entry, and the selector only picks emoji over text presentation.
            body = [c for c in self.chars[name] if ord(c) != 0xFE0F]
            return body[0] if len(body) == 1 else None
        if name in self.morphs:
            a, b, mods = self.morphs[name]
            takes_shift = "SFT" in mods or "SHIFT" in mods
            return self.resolve(b if (shifted and takes_shift) else a, shifted, depth + 1)
        return None

    def intern(self, char):
        """Index of `char` in the generated table, adding it if new."""
        cp = f"{ord(char):04X}"
        if cp not in self.table:
            self.table.append(cp)
        return self.table.index(cp)

    def action(self, name):
        """`UNICODE(n)` for `name`, plus a shifted variant to fork to."""
        plain = self.resolve(name, False)
        if plain is None:
            return None, None
        shifted = self.resolve(name, True)
        alt = None
        if shifted is not None and shifted != plain:
            alt = f"UNICODE({self.intern(shifted)})"
        return f"UNICODE({self.intern(plain)})", alt


def ensure_rmk_setting(prelude, key, minimum, comment):
    """Guarantee `[rmk] key` is present and at least `minimum`.

    The firmware's own keyboard.toml sizes some of these for layouts imported
    from the MoErgo editor, which is a larger budget than this keymap needs.
    Respect a value already there when it is big enough rather than fighting
    it — and never emit a second copy, which is a TOML parse error.
    """
    found = re.search(rf"^{key}\s*=\s*(\d+)$", prelude, re.M)
    if found:
        if int(found.group(1)) >= minimum:
            return prelude
        return prelude[:found.start()] + f"{key} = {minimum}" + prelude[found.end():]
    anchor = "[rmk]\n"
    at = prelude.index(anchor) + len(anchor)
    return prelude[:at] + f"{comment}\n{key} = {minimum}\n" + prelude[at:]


def annotate_hands(map_text):
    """Add L/R hand annotations to every key token in the layout map."""
    def sub(m):
        row, col = int(m.group(1)), int(m.group(2))
        hand = "L" if col <= 6 else "R"
        rest = m.group(3) or ""
        return f"({row},{col},{hand}{rest})"
    return re.sub(r"\((\d+),(\d+)(,@\w+)?\)", sub, map_text)


def main():
    base = SUBMODULE_TOML.read_text()
    data = json.loads(VENDOR_JSON.read_text())
    layer_names = data["layer_names"]
    global UNI
    UNI = Unicode(data["custom_defined_behaviors"])

    # Split the base config around its keymap section: everything before
    # `[keymap]` is hardware prelude, everything from the first `[event.` on
    # is runtime/hardware tail.
    keymap_at = base.index("[keymap]")
    tail_at = base.index("# Each half's Reactive-lighting")
    prelude, tail = base[:keymap_at], base[tail_at:]

    prelude = annotate_hands(prelude)
    prelude = ensure_rmk_setting(
        prelude, "morse_profile_max_num", 8,
        "# Named morse profiles below plus slack for runtime additions.",
    )
    # The Magic layer moved from index 2 to 13; retarget the lighting rules
    # that key off it.
    tail = tail.replace("layer = { layer = 2, active = true }",
                        f"layer = {{ layer = {MAGIC}, active = true }}")

    keymap = [
        "[keymap]",
        f"layers = {NUM_LAYERS}",
        "# Layers 0-13 ported from sunaku/glove80-keymaps (v52); 14-15 are",
        "# unassigned editable capacity. See README.md for the differences.",
        "",
    ]
    base_layer = data["layers"][layer_names.index("Enthium")]
    for name in LAYERS:
        bindings = data["layers"][layer_names.index(name)]
        keymap.append(render_layer(name, bindings, layer_names, base_layer))
    keymap.append(MAGIC_LAYER)
    for name in ("Emoji", "World"):
        bindings = data["layers"][layer_names.index(name)]
        keymap.append(render_layer(name, bindings, layer_names, base_layer))

    n_combos, combos = build_combos(data, layer_names, base_layer)
    prelude = ensure_rmk_setting(
        prelude, "combo_max_num", n_combos,
        "# Every combo below is a two-key thumb chord.",
    )

    forks = FORKS.rstrip()[:-2] + "".join(
        f'\n  {{ trigger = "{t}", negative_output = "{t}", '
        f'positive_output = "{p}", match_any = "LShift | RShift" }},'
        for t, p in sorted(SHIFT_FORKS.items())
    ) + "\n]\n"
    prelude = ensure_rmk_setting(
        prelude, "fork_max_num", 2 + len(SHIFT_FORKS),
        "# Two smart-paren forks plus one per shift-morphed World/Emoji key.",
    )

    codepoints = ", ".join(f'"{c}"' for c in UNI.table)
    unicode_cfg = (
        "# Codepoints for the World and Emoji layers, read out of sunaku's ZMK\n"
        "# behaviors. The table lives in flash; only the index is in the keymap.\n"
        "[behavior.unicode]\n"
        'default_mode = "linux"\n'
        f"codepoints = [{codepoints}]\n"
    )

    out = (prelude + "\n".join(keymap) + "\n" + BEHAVIOR + "\n"
           + combos + "\n" + forks + "\n" + unicode_cfg + "\n" + tail)
    OUT.write_text(out)
    print(f"wrote {OUT} ({len(out.splitlines())} lines, {n_combos} combos, "
          f"{len(UNI.table)} codepoints, {len(SHIFT_FORKS)} shift forks)")


if __name__ == "__main__":
    sys.exit(main())
