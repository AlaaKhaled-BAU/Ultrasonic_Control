"""
frequencies.py — Single source of truth for all ultrasonic channel constants.

Every frequency value, symbol mapping, timing parameter, and FFT setting
lives here. Never hardcode frequency values anywhere else in the codebase.
"""

from typing import Optional

# ──────────────────────────── FFT Parameters ────────────────────────────

SAMPLE_RATE: int = 44100
FFT_SIZE: int = 4096
FREQ_RESOLUTION: float = SAMPLE_RATE / FFT_SIZE  # ~10.77 Hz per bin
THRESHOLD_DB: float = -40.0          # Absolute dB floor — peaks below this are ignored
PEAK_PROMINENCE_DB: float = 10.0     # peak must be 10 dB above its own spectral neighbours
CONFIRM_FRAMES: int = 6              # (STFT scaling) peak must persist for 6 frames (~140ms)
ADAPTIVE_WINDOW_FRAMES: int = 120    # track baseline noise over the last 120 frames (~2.8 sec)
ADAPTIVE_THRESHOLD_DB: float = 4.0   # DEFAULT: peak must be 4 dB above its own historical baseline

# ──────────────────────────── Timing ────────────────────────────────────

TONE_DURATION_MS: int = 250
DEAD_TIME_MS: int = 150
DEBOUNCE_MS: int = 400

# ──────────────────────────── Band Boundaries ───────────────────────────

MIN_FREQ: int = 18750
MAX_FREQ: int = 20900  # must exceed highest tone (20812) by at least one FFT bin (~11 Hz)
COL_BOUNDARY: int = 20250  # frequencies >= this are COL tones

# ──────────────────────────── Control Tones (PAIRS) ──────────────────────
# Built from the 6 ROW_FREQS (C(6,2) = 15 pairs available).
# R0=19125, R1=19312, R2=19500, R3=19687, R4=19875, R5=20062
CONTROL_PAIRS: dict[str, tuple[int, int]] = {
    "START":     (19125, 19312),  # R0 + R1
    "END":       (19125, 19500),  # R0 + R2
    "SHIFT":     (19125, 19687),  # R0 + R3
    "BACKSPACE": (19125, 19875),  # R0 + R4
}

# ──────────────────────────── Instant Keystroke Pairs (ROW+ROW) ──────────
# Uses the remaining 11 unused ROW+ROW pairs from C(6,2) = 15 total.
# These fire immediately on detection — no START/END framing needed.
KEYSTROKE_PAIRS: dict[str, tuple[int, int]] = {
    "KBD_UP":      (19125, 20062),  # R0 + R5
    "KBD_DOWN":    (19312, 19500),  # R1 + R2
    "KBD_LEFT":    (19312, 19687),  # R1 + R3
    "KBD_RIGHT":   (19312, 19875),  # R1 + R4
    "KBD_ENTER":   (19312, 20062),  # R1 + R5
    "KBD_ESC":     (19500, 19687),  # R2 + R3
    "KBD_TAB":     (19500, 19875),  # R2 + R4
    "KBD_COPY":    (19500, 20062),  # R2 + R5
    "KBD_PASTE":   (19687, 19875),  # R3 + R4
    "KBD_UNDO":    (19687, 20062),  # R3 + R5
    "KBD_WIN":     (19875, 20062),  # R4 + R5
}

# xdotool key strings for each keystroke
KEYSTROKE_ACTIONS: dict[str, str] = {
    "KBD_UP":    "Up",
    "KBD_DOWN":  "Down",
    "KBD_LEFT":  "Left",
    "KBD_RIGHT": "Right",
    "KBD_ENTER": "Return",
    "KBD_ESC":   "Escape",
    "KBD_TAB":   "Tab",
    "KBD_COPY":  "ctrl+c",
    "KBD_PASTE": "ctrl+v",
    "KBD_UNDO":  "ctrl+z",
    "KBD_WIN":   "super",
}

# ──────────────────────────── CMD Tones (PAIRS) ──────────────────────────

CMD_PAIRS: dict[str, tuple[int, int]] = {
    "CMD_1": (20250, 20437),   # lock screen
    "CMD_2": (20250, 20625),   # open browser
    "CMD_3": (20250, 20812),   # volume up
    "CMD_4": (20437, 20625),   # volume down
    "CMD_5": (20437, 20812),   # screenshot
    "CMD_6": (20625, 20812),   # run last string as terminal command
}

# ──────────────────────────── STR Band ──────────────────────────────────

ROW_FREQS: list[int] = [19125, 19312, 19500, 19687, 19875, 20062]
COL_FREQS: list[int] = [20250, 20437, 20625, 20812]

# ──────────────────────────── All Tone Frequencies ──────────────────────

ALL_TONE_FREQS: list[int] = sorted(set(ROW_FREQS + COL_FREQS))

# ──────────────────────────── Symbol Table ──────────────────────────────
# Flat dict: (row_freq, col_freq, shifted) → character
# shifted=False is the unshifted mapping, shifted=True is the shifted mapping.
# 
# Complete 6x4 Matrix Mapping (48 states):
# (19125, 20250, F): "0"   (19125, 20250, T): "M"
# (19125, 20437, F): "1"   (19125, 20437, T): "N"
# (19125, 20625, F): "2"   (19125, 20625, T): "O"
# (19125, 20812, F): "3"   (19125, 20812, T): "P"
# 
# (19312, 20250, F): "4"   (19312, 20250, T): "Q"
# (19312, 20437, F): "5"   (19312, 20437, T): "R"
# (19312, 20625, F): "6"   (19312, 20625, T): "S"
# (19312, 20812, F): "7"   (19312, 20812, T): "T"
# 
# (19500, 20250, F): "8"   (19500, 20250, T): "U"
# (19500, 20437, F): "9"   (19500, 20437, T): "V"
# (19500, 20625, F): "SPACE" (19500, 20625, T): "W"
# (19500, 20812, F): "ENTER" (19500, 20812, T): "X"
# 
# (19687, 20250, F): "A"   (19687, 20250, T): "Y"
# (19687, 20437, F): "B"   (19687, 20437, T): "Z"
# (19687, 20625, F): "C"   (19687, 20625, T): "."
# (19687, 20812, F): "D"   (19687, 20812, T): "-"
# 
# (19875, 20250, F): "E"   (19875, 20250, T): "!"
# (19875, 20437, F): "F"   (19875, 20437, T): "?"
# (19875, 20625, F): "G"   (19875, 20625, T): "@"
# (19875, 20812, F): "H"   (19875, 20812, T): "#"
# 
# (20062, 20250, F): "I"   (20062, 20250, T): "_"
# (20062, 20437, F): "J"   (20062, 20437, T): "/"
# (20062, 20625, F): "K"   (20062, 20625, T): "\\"
# (20062, 20812, F): "L"   (20062, 20812, T): ":"

SYMBOL_TABLE: dict[tuple[int, int, bool], str] = {
    # ── Unshifted ──
    (19125, 20250, False): "0",
    (19125, 20437, False): "1",
    (19125, 20625, False): "2",
    (19125, 20812, False): "3",
    (19312, 20250, False): "4",
    (19312, 20437, False): "5",
    (19312, 20625, False): "6",
    (19312, 20812, False): "7",
    (19500, 20250, False): "8",
    (19500, 20437, False): "9",
    (19500, 20625, False): "SPACE",
    (19500, 20812, False): "ENTER",
    (19687, 20250, False): "A",
    (19687, 20437, False): "B",
    (19687, 20625, False): "C",
    (19687, 20812, False): "D",
    (19875, 20250, False): "E",
    (19875, 20437, False): "F",
    (19875, 20625, False): "G",
    (19875, 20812, False): "H",
    (20062, 20250, False): "I",
    (20062, 20437, False): "J",
    (20062, 20625, False): "K",
    (20062, 20812, False): "L",

    # ── Shifted ──
    (19125, 20250, True): "M",
    (19125, 20437, True): "N",
    (19125, 20625, True): "O",
    (19125, 20812, True): "P",
    (19312, 20250, True): "Q",
    (19312, 20437, True): "R",
    (19312, 20625, True): "S",
    (19312, 20812, True): "T",
    (19500, 20250, True): "U",
    (19500, 20437, True): "V",
    (19500, 20625, True): "W",
    (19500, 20812, True): "X",
    (19687, 20250, True): "Y",
    (19687, 20437, True): "Z",
    (19687, 20625, True): ".",
    (19687, 20812, True): "-",
    (19875, 20250, True): "!",
    (19875, 20437, True): "?",
    (19875, 20625, True): "@",
    (19875, 20812, True): "#",
    (20062, 20250, True): "_",
    (20062, 20437, True): "/",
    (20062, 20625, True): "\\",
    (20062, 20812, True): ":",
}

# Reverse lookup: character → (row_freq, col_freq, shifted)
CHAR_TO_TONES: dict[str, tuple[int, int, bool]] = {
    char: (row, col, shifted)
    for (row, col, shifted), char in SYMBOL_TABLE.items()
}

# ──────────────────────────── Frequency Matching ────────────────────────

def freq_match(detected: float, target: float, tolerance: float = 50.0) -> bool:
    """Check if a detected FFT frequency matches a target within tolerance."""
    return abs(detected - target) <= tolerance


def match_control(f1: float, f2: float, tolerance: float = 50.0) -> Optional[str]:
    """Identify which control pair matches the two given frequencies."""
    for name, (t1, t2) in CONTROL_PAIRS.items():
        if (freq_match(f1, t1, tolerance) and freq_match(f2, t2, tolerance)) or \
           (freq_match(f1, t2, tolerance) and freq_match(f2, t1, tolerance)):
            return name
    return None


def match_cmd(f1: float, f2: float, tolerance: float = 50.0) -> Optional[str]:
    """Identify which command pair matches the two given frequencies."""
    for name, (t1, t2) in CMD_PAIRS.items():
        if (freq_match(f1, t1, tolerance) and freq_match(f2, t2, tolerance)) or \
           (freq_match(f1, t2, tolerance) and freq_match(f2, t1, tolerance)):
            return name
    return None


def match_keystroke(f1: float, f2: float, tolerance: float = 50.0) -> Optional[str]:
    """Identify which instant keystroke pair matches the two given frequencies."""
    for name, (t1, t2) in KEYSTROKE_PAIRS.items():
        if (freq_match(f1, t1, tolerance) and freq_match(f2, t2, tolerance)) or \
           (freq_match(f1, t2, tolerance) and freq_match(f2, t1, tolerance)):
            return name
    return None


def classify_freq(freq: float, tolerance: float = 50.0) -> Optional[str]:
    """Determine the broad category of a single frequency peak."""
    for target in COL_FREQS:
        if freq_match(freq, target, tolerance):
            return "COL"
    for target in ROW_FREQS:
        if freq_match(freq, target, tolerance):
            return "ROW"
    return None


def match_row(freq: float, tolerance: float = 50.0) -> Optional[int]:
    """Return the canonical ROW frequency that matches, or None."""
    for target in ROW_FREQS:
        if freq_match(freq, target, tolerance):
            return target
    return None


def match_col(freq: float, tolerance: float = 50.0) -> Optional[int]:
    """Return the canonical COL frequency that matches, or None."""
    for target in COL_FREQS:
        if freq_match(freq, target, tolerance):
            return target
    return None


def lookup_symbol(row_freq: int, col_freq: int, shifted: bool) -> Optional[str]:
    """Look up a character from the symbol table by row/col/shift state."""
    return SYMBOL_TABLE.get((row_freq, col_freq, shifted))

# ──────────────────────────── Macros (Phase 1) ──────────────────────────

MACRO_DICT: dict[str, str] = {
    "00": "https://www.youtube.com\n",
    "01": "sudo apt update\n",
    "02": "clear\n",
}
