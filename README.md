# Ultrasonic Communication Channel

A two-device, network-free, air-gap communication system that uses ultrasonic
audio frequencies (above human hearing) to transmit commands and text from a
smartphone to a laptop in real time.

### Speed Estimates

With `TONE_DURATION_MS = 250` and `DEAD_TIME_MS = 100`:
- **Unshifted character:** 350ms (Tone + Dead Time)
- **Shifted character:** 700ms (SHIFT Tone + Dead + Char Tone + Dead)
- **Estimated typing speed:** ~2.8 characters per second (unshifted)
- **"HELLO WORLD":** approximately 4 seconds to transmit fully.

- **Transmitter**: Phone browser (Web Audio API) → generates ultrasonic tones
- **Receiver**: Laptop Python app (PyQt6 + sounddevice) → decodes tones into OS actions

No WiFi, no Bluetooth, no cables. The only channel is sound through air.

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

## Notes

- The transmitter **must** be opened in Chrome on Android, not Firefox
- Keep phone within 30–50 cm of laptop mic during use
- Test with `debug.py` first before launching the full app
- If no peaks are detected, run `python -m sounddevice` to verify mic device
  index, then pass `device=<index>` to `AudioCapture`
- Frequency constants live in `receiver/frequencies.py` (Python) and are
  inlined in `transmitter/index.html` (JS) — keep them in sync
