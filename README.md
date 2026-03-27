# Ultrasonic Communication Channel

A two-device, network-free, air-gap communication system that uses ultrasonic
audio frequencies (above human hearing) to transmit commands and text from a
smartphone to a laptop in real time.

- **Transmitter**: Phone browser (Web Audio API) → generates ultrasonic tones
- **Receiver**: Laptop Python app (PyQt6 + sounddevice) → decodes tones into OS actions

No WiFi, no Bluetooth, no cables. The only channel is sound through air.

## Features

### Core Protocol
- **Dual-tone encoding**: Every symbol is a simultaneous pair of ultrasonic frequencies (18.7–20.8 kHz)
- **3 transmission modes**:
  - **CMD**: 6 instant system commands (lock, browser, volume, screenshot, etc.)
  - **STR**: Full A-Z, 0-9, symbols keyboard with SHIFT support (48 characters)
  - **KBD**: 11 instant keystrokes (arrows, Enter, Esc, Tab, Ctrl+C/V/Z, Super)
- **Dictionary Macros**: 2-character shortcodes auto-expand into full commands/URLs

### Error Correction (Phase 4)
- **Reed-Solomon FEC**: Mathematical error correction that can recover up to 2 corrupted characters per message without retransmission
- **Toggleable**: Enable/disable from the transmitter UI (🛡️ FEC button)
- **Self-healing**: Uses the same GF(2^8) math as QR codes and NASA deep-space probes

### Quality of Life (Phase 3)
- **Dynamic Macro Manager**: Add/edit/delete macros from the receiver GUI (saved to `config.json`)
- **System Tray**: Receiver minimizes to tray on close, runs invisibly in the background
- **Haptic Feedback**: Phone vibrates on every key press for tactile confirmation
- **Persistent Settings**: Active tab and FEC state survive browser refreshes (`localStorage`)

### Signal Processing
- **Adaptive threshold**: Per-frequency noise floor tracking with configurable SNR margin
- **Temporal confirmation**: Peaks must persist across multiple FFT frames to count
- **IM3 rejection**: Intermodulation products are filtered by amplitude ranking
- **Kaiser windowed STFT**: Optimized for frequency resolution in the ultrasonic band

## Hardware

| Device | Role |
|--------|------|
| Infinix Hot 50 Pro+ | Transmitter (phone speaker) |
| Dell Vostro 3500 | Receiver (built-in Realtek mic) |

Usable frequency range: **18,750 Hz – 20,812 Hz**

## Requirements (Linux Mint)

Install system packages first:

```bash
sudo apt install libportaudio2 python3-tk python3-dev scrot
```

## Install

```bash
pip install -r requirements.txt
```

## Run Receiver

```bash
cd receiver
python main.py
```

## Run Debug (hardware validation, no UI)

```bash
cd receiver
python debug.py
```

## Serve Transmitter to Phone

```bash
cd transmitter
python -m http.server 8080
```

Then open `http://<your-laptop-LAN-IP>:8080` in **Chrome** on the phone.

To find your LAN IP on Linux Mint:

```bash
hostname -I
```

## Project Structure

```
├── receiver/
│   ├── main.py             # Entry point — wires all modules, starts PyQt6 app
│   ├── audio.py            # Mic capture, FFT, peak detection pipeline
│   ├── decoder.py          # Stateful peak → character/command decoder
│   ├── dispatcher.py       # Maps commands to OS actions (pyautogui/subprocess)
│   ├── ui.py               # PyQt6 window, spectrum visualizer, macros tab, tray
│   ├── frequencies.py      # All protocol constants (single source of truth)
│   ├── config_manager.py   # Dynamic macro JSON persistence
│   └── fec.py              # Reed-Solomon FEC decoder (reedsolo wrapper)
├── transmitter/
│   ├── index.html          # Web Audio transmitter UI (CMD/STR/KBD tabs)
│   ├── frequencies.js      # Protocol constants (mirrors frequencies.py)
│   └── reed_solomon.js     # GF(256) RS encoder (pure JS, no dependencies)
├── tests/
│   ├── test_decoder.py     # Protocol decode unit tests
│   └── test_fec.py         # RS FEC round-trip & error correction tests
├── requirements.txt
├── instructions.md         # Copilot context document
├── commands_and_macros.md  # Protocol reference tables
└── README.md
```

## Speed Estimates

With `TONE_DURATION_MS = 250` and `DEAD_TIME_MS = 150`:
- **Unshifted character:** 400ms (Tone + Dead Time)
- **Shifted character:** 800ms (SHIFT Tone + Dead + Char Tone + Dead)
- **Estimated typing speed:** ~2.5 characters per second (unshifted)
- **FEC overhead:** +8 extra characters per message (4 parity × 2 hex digits each)

## Notes

- The transmitter **must** be opened in Chrome on Android, not Firefox
- Keep phone within 30–50 cm of laptop mic during use
- Test with `debug.py` first before launching the full app
- If no peaks are detected, run `python -m sounddevice` to verify mic device
  index, then pass `device=<index>` to `AudioCapture`
- Frequency constants live in `receiver/frequencies.py` (Python) and are
  inlined in `transmitter/index.html` (JS) — keep them in sync
- FEC uses identical GF(256) primitive polynomial `0x11d` on both sides
- Macros are stored in `receiver/config.json` and editable from the GUI
