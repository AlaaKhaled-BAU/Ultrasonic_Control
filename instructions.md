# Ultrasonic Communication Channel — Copilot Context

## Project Overview
A two-device communication system using ultrasonic audio frequencies
(above human hearing) to transmit commands and text from a phone to
a laptop without any network connection.

- **Transmitter**: Web app running in phone browser (HTML/JS/Web Audio API)
- **Receiver**: Python desktop app running on laptop (PyQt6 + sounddevice)

## Hardware
- Phone: Infinix Hot 50 Pro+
- Laptop: Dell Vostro 3500 (Realtek mic)
- Confirmed usable range: 18,750 Hz – 20,812 Hz

## Frequency Map
All constants live in `receiver/frequencies.py` and `transmitter/frequencies.js`.
Never hardcode frequencies anywhere else.

### Control Tones (single frequency)
- START:     18750 Hz
- END:       18937 Hz
- SHIFT:     19312 Hz
- BACKSPACE: 19500 Hz

### CMD Band (single tone = instant command)
- CMD_1: 19125 Hz
- CMD_2: 19687 Hz
- CMD_3: 19875 Hz
- CMD_4: 20062 Hz
- CMD_5: 20250 Hz
- CMD_6: 20812 Hz

### STR Band (dual tone = buffered character)
- ROW tones: 19125, 19687, 19875, 20062 Hz
- COL tones: 20250, 20437, 20625, 20812 Hz
- 4x4 grid = 16 symbols per SHIFT state = full A-Z + 0-9

## Mode Detection Logic
- 1 peak detected → CMD mode → execute command immediately
- 2 peaks detected (ROW + COL) → STR mode → buffer character
- COL tone is always above 20,250 Hz — this is how modes are distinguished
- SHIFT toggles the character mapping for the next symbol only

## Receiver Architecture (Python)
- `frequencies.py` — all frequency constants, symbol table
- `audio.py` — sounddevice mic capture, numpy FFT, emits peak list
- `decoder.py` — stateful: takes peaks, manages SHIFT state and string buffer
- `dispatcher.py` — maps CMD_N to OS actions via pyautogui/subprocess
- `ui.py` — PyQt6 window, real-time spectrum visualizer, decoded output log
- `main.py` — wires all modules together, starts PyQt6 app

## Transmitter Architecture (JS)
- `frequencies.js` — mirrors frequencies.py exactly
- `index.html` — Web Audio API oscillators, CMD buttons, STR keyboard UI

## Key Libraries
### Python
- sounddevice — mic capture
- numpy — FFT and peak detection
- scipy — signal processing helpers
- PyQt6 — desktop UI
- pyautogui — types decoded strings into OS
- subprocess — runs OS-level commands

### JavaScript
- Web Audio API (native, no libraries)
  - OscillatorNode — generates sine waves at exact frequencies
  - GainNode — controls tone bursting (on/off timing)
  - AudioContext — master controller

## Timing Constants
- Tone duration:  120ms
- Dead time:       40ms
- One character:  160ms (unshifted), 320ms (shifted)

## FFT Parameters
- Sample rate:    44100 Hz
- FFT size:       4096 bins
- Frequency resolution: ~10.7 Hz per bin
- Detection threshold: -45 dB minimum to count as a peak

## Coding Conventions
- Python: type hints on all functions
- Python: each module is independently testable
- JS: no frameworks, vanilla only
- Frequencies never hardcoded — always imported from frequencies.py or frequencies.js
- decoder.py must be testable with fake peak input (no real mic required)