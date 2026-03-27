# Ultrasonic Communication Channel — Copilot Context

## Project Overview
A two-device communication system using ultrasonic audio frequencies
(above human hearing) to transmit commands and text from a phone to
a laptop without any network connection.

- **Transmitter**: Web app running in phone browser (HTML/JS/Web Audio API)
- **Receiver**: Python desktop app running on laptop (PyQt6 + sounddevice)

## Hardware
- Transmitter: Modern smartphone or web-capable device speaker
- Receiver: Standard laptop or PC microphone
- Confirmed usable range: 18,750 Hz – 20,812 Hz

## Frequency Map
All constants live in `receiver/frequencies.py` and `transmitter/frequencies.js`.
Never hardcode frequencies anywhere else.

### Control Tones (ROW+ROW pairs)
- START:     (19125, 19312) Hz
- END:       (19125, 19500) Hz
- SHIFT:     (19125, 19687) Hz
- BACKSPACE: (19125, 19875) Hz

### Instant Keystrokes (ROW+ROW pairs)
- KBD_UP/DOWN/LEFT/RIGHT, KBD_ENTER, KBD_ESC, KBD_TAB
- KBD_COPY, KBD_PASTE, KBD_UNDO, KBD_WIN
- 11 pairs using the remaining C(6,2) slots

### CMD Band (COL+COL pairs → instant command)
- CMD_1 through CMD_6 using 6 combinations of 4 COL frequencies

### STR Band (ROW+COL → buffered character)
- ROW tones: 19125, 19312, 19500, 19687, 19875, 20062 Hz
- COL tones: 20250, 20437, 20625, 20812 Hz
- 6x4 grid × 2 SHIFT states = 48 symbols (A-Z, 0-9, SPACE, ENTER, punctuation)

## Mode Detection Logic
- 2 ROW peaks → Control tone or Instant Keystroke
- 1 ROW + 1 COL → STR character (buffered)
- 2 COL peaks → CMD (instant execution)
- COL boundary is 20,250 Hz — this is how ROW vs COL is distinguished

## Receiver Architecture (Python)
- `frequencies.py` — all frequency constants, symbol table
- `audio.py` — sounddevice mic capture, numpy FFT, emits peak list
- `decoder.py` — stateful: takes peaks, manages SHIFT state and string buffer
- `dispatcher.py` — maps CMD_N to OS actions via pyautogui/subprocess
- `ui.py` — PyQt6 window, spectrum visualizer, log, macros tab, system tray
- `main.py` — wires all modules together, starts PyQt6 app
- `config_manager.py` — dynamic macro persistence (JSON)
- `fec.py` — Reed-Solomon FEC decoder (reedsolo wrapper)

## Transmitter Architecture (JS)
- `frequencies.js` — mirrors frequencies.py exactly
- `index.html` — Web Audio API oscillators, CMD/STR/KBD tabs, FEC toggle
- `reed_solomon.js` — GF(256) RS encoder (pure JS)

## Key Libraries
### Python
- sounddevice — mic capture
- numpy — FFT and peak detection
- scipy — signal processing helpers
- PyQt6 — desktop UI with system tray
- pyautogui — types decoded strings into OS
- subprocess — runs OS-level commands
- reedsolo — Reed-Solomon error correction

### JavaScript
- Web Audio API (native, no libraries)
  - OscillatorNode — generates sine waves at exact frequencies
  - GainNode — controls tone bursting (on/off timing)
  - AudioContext — master controller
- navigator.vibrate — haptic feedback

## Timing Constants
- Tone duration:  120ms
- Dead time:      60ms (applied only between identical sequential tones)
- Transmission speed: Continuous phase-shift allows ~8.3 characters / sec

## FFT Parameters
- Sample rate:    44100 Hz
- FFT size:       4096 bins
- Frequency resolution: ~10.7 Hz per bin
- Detection threshold: -40 dB minimum to count as a peak
- Adaptive threshold: configurable dB above per-frequency noise floor

## Reed-Solomon FEC
- Primitive polynomial: 0x11d (GF(2^8))
- Parity symbols: 4 (corrects up to 2 errors per message)
- Parity encoding: each GF(256) parity byte → 2 hex chars (0-9, A-F)
- Shared alphabet: 48 chars (0-9, A-Z, SPACE, ENTER, .-!?@#_/:\ )
- Toggle: FEC on/off from transmitter UI, state saved in localStorage

## Coding Conventions
- Python: type hints on all functions
- Python: each module is independently testable
- JS: no frameworks, vanilla only
- Frequencies never hardcoded — always imported from frequencies.py or frequencies.js
- decoder.py must be testable with fake peak input (no real mic required)
- Macros stored in config.json, editable from the PyQt6 "Macros" tab