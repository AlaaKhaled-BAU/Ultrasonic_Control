"""
debug.py — Standalone terminal debug script for hardware validation.

No UI, no dispatcher. Opens mic → prints detected peaks and decoded
characters to stdout in real time.

Reuses the Decoder class directly — no separate decoding logic.

Usage:
    cd receiver
    python debug.py
    python debug.py --device 3   # specify mic device index
"""

import argparse
import signal
import sys
import time

from audio import AudioCapture
from decoder import Decoder


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ultrasonic debug tool — prints detected peaks and decoded output"
    )
    parser.add_argument(
        "--device", type=int, default=None,
        help="Sounddevice device index (run 'python -m sounddevice' to list)"
    )
    args = parser.parse_args()

    print("=" * 60)
    print("  Ultrasonic Debug Tool")
    print("  Press Ctrl+C to stop")
    print("=" * 60)
    print()

    # ── Decoder with print callbacks ──
    decoder = Decoder(
        cmd_callback=lambda cmd: print(f"  ▶ CMD: {cmd}"),
        char_callback=lambda ch: print(f"  ▶ CHAR: {ch!r}"),
        string_callback=lambda s: print(f"  ▶ STRING: \"{s}\""),
    )

    # ── Audio callback: print peaks, then feed to decoder ──
    def on_peaks(peaks: list[tuple[float, float]]) -> None:
        if peaks:
            peak_str = "  ".join(
                f"{freq:.0f}Hz ({db:.1f}dB)" for freq, db in peaks
            )
            print(f"  Peaks: {peak_str}")

        decoder.process_peaks(peaks)

    audio = AudioCapture(callback=on_peaks, device=args.device)

    # ── Graceful shutdown ──
    def shutdown(sig, frame):
        print("\n\nStopping...")
        audio.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)

    # ── Start ──
    print(f"Opening microphone (device={args.device or 'default'})...")
    try:
        audio.start()
    except Exception as e:
        print(f"ERROR: Failed to open mic: {e}")
        print("Run 'python -m sounddevice' to list available devices")
        sys.exit(1)

    print("Listening... (only peaks above threshold are shown)\n")

    # Keep main thread alive
    while True:
        time.sleep(0.1)


if __name__ == "__main__":
    main()
