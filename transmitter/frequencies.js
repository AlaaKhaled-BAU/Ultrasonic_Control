/**
 * frequencies.js — JS mirror of receiver/frequencies.py
 *
 * This file exists as a REFERENCE to keep constants in sync.
 * index.html inlines all constants directly (no ES module import)
 * because Android Chrome blocks ES modules on file:// URLs.
 *
 * If you change any frequency here, also update:
 *   1. receiver/frequencies.py
 *   2. transmitter/index.html (inlined constants)
 */

// ── FFT Parameters ──
export const SAMPLE_RATE = 44100;
export const FFT_SIZE = 4096;
export const FREQ_RESOLUTION = SAMPLE_RATE / FFT_SIZE; // ~10.77
export const THRESHOLD_DB = -40.0;

const TONE_DURATION_MS = 250;
const DEAD_TIME_MS = 150;
const DEBOUNCE_MS = 400;

// ── Timing ──
export const MIN_FREQ = 18750;
export const MAX_FREQ = 20900;

// ── Band Definitions ──
export const ROW_FREQS = [19125, 19312, 19500, 19687, 19875, 20062];
export const COL_FREQS = [20250, 20437, 20625, 20812];

// Per-Frequency Gain Compensation (compensates for hardware roll-off)
export const COL_GAINS = {
    20250: 1.0,
    20437: 1.4,
    20625: 1.6,
    20812: 1.6
};

// ── Dual Control Tones ──
export const CONTROL_PAIRS = {
    START:     [19125, 19312],
    END:       [19125, 19500],
    SHIFT:     [19125, 19687],
    BACKSPACE: [19125, 19875]
};

// ── Dual CMD Tones ──
export const CMD_PAIRS = {
    CMD_1: [20250, 20437],
    CMD_2: [20250, 20625],
    CMD_3: [20250, 20812],
    CMD_4: [20437, 20625],
    CMD_5: [20437, 20812],
    CMD_6: [20625, 20812]
};

// ── Symbol Table ──
// Key format: "ROW,COL,SHIFTED" → character
export const SYMBOL_TABLE = {
    // Unshifted
    "19125,20250,false": "0", "19125,20437,false": "1",
    "19125,20625,false": "2", "19125,20812,false": "3",
    "19312,20250,false": "4", "19312,20437,false": "5",
    "19312,20625,false": "6", "19312,20812,false": "7",
    "19500,20250,false": "8", "19500,20437,false": "9",
    "19500,20625,false": "SPACE", "19500,20812,false": "ENTER",
    "19687,20250,false": "A", "19687,20437,false": "B",
    "19687,20625,false": "C", "19687,20812,false": "D",
    "19875,20250,false": "E", "19875,20437,false": "F",
    "19875,20625,false": "G", "19875,20812,false": "H",
    "20062,20250,false": "I", "20062,20437,false": "J",
    "20062,20625,false": "K", "20062,20812,false": "L",
    // Shifted
    "19125,20250,true": "M", "19125,20437,true": "N",
    "19125,20625,true": "O", "19125,20812,true": "P",
    "19312,20250,true": "Q", "19312,20437,true": "R",
    "19312,20625,true": "S", "19312,20812,true": "T",
    "19500,20250,true": "U", "19500,20437,true": "V",
    "19500,20625,true": "W", "19500,20812,true": "X",
    "19687,20250,true": "Y", "19687,20437,true": "Z",
    "19687,20625,true": ".", "19687,20812,true": "-",
    "19875,20250,true": "!", "19875,20437,true": "?",
    "19875,20625,true": "@", "19875,20812,true": "#",
    "20062,20250,true": "_", "20062,20437,true": "/",
    "20062,20625,true": "\\", "20062,20812,true": ":",
};

// Reverse lookup: character → {row, col, shifted}
export const CHAR_TO_TONES = {};
for (const [key, char] of Object.entries(SYMBOL_TABLE)) {
    const [row, col, shifted] = key.split(",");
    CHAR_TO_TONES[char] = {
        row: parseInt(row),
        col: parseInt(col),
        shifted: shifted === "true",
    };
}
