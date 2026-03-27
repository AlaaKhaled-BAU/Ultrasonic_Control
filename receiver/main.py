"""
main.py — Entry point. Wires all modules together and starts the app.

Linux Mint requirements:
    sudo apt install libportaudio2 python3-tk python3-dev scrot

Install Python dependencies:
    pip install -r requirements.txt
"""

import sys
import logging
import queue

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

from frequencies import (
    CONTROL_PAIRS, CMD_PAIRS, KEYSTROKE_PAIRS, KEYSTROKE_ACTIONS,
    ROW_FREQS, COL_FREQS,
    ALL_TONE_FREQS, THRESHOLD_DB, ADAPTIVE_THRESHOLD_DB, freq_match,
)
from audio import AudioCapture
from decoder import Decoder
from dispatcher import Dispatcher
from ui import MainWindow
from config_manager import ConfigManager

# ── Logging ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── CMD names to human-readable action descriptions ──
CMD_ACTIONS: dict[str, str] = {
    "CMD_1": "Lock Screen",
    "CMD_2": "Open Browser",
    "CMD_3": "Volume Up",
    "CMD_4": "Volume Down",
    "CMD_5": "Screenshot",
    "CMD_6": "Run Last String",
}


class AudioBridge:
    """Thread-safe bridge between audio callback thread and Qt main thread.

    Sounddevice callbacks run on a dedicated audio thread. Qt widgets must
    only be updated from the main thread. This bridge uses a thread-safe
    queue + QTimer polling to forward events safely.
    """
    def __init__(self) -> None:
        self._event_queue: queue.Queue = queue.Queue()

    def enqueue(self, event_type: str, data: object) -> None:
        """Called from audio thread — adds event to queue (thread-safe)."""
        self._event_queue.put((event_type, data))

    def drain(self, handler: callable) -> None:
        """Called from main thread timer — drains queue and dispatches."""
        while not self._event_queue.empty():
            try:
                event_type, data = self._event_queue.get_nowait()
                handler(event_type, data)
            except queue.Empty:
                break


def main() -> None:
    """Wire all components and launch the PyQt6 application."""
    app = QApplication(sys.argv)
    app.setApplicationName("Ultrasonic Receiver")

    # ── Instantiate components ──
    config_manager = ConfigManager()
    window = MainWindow(config_manager=config_manager)
    dispatcher = Dispatcher()
    bridge = AudioBridge()
    audio = AudioCapture(callback=lambda peaks: None)  # placeholder, rewired below

    # ── Event handler runs on main thread ──
    def handle_event(event_type: str, data: object) -> None:
        if event_type == "peaks":
            peaks = data
            window.update_spectrum(peaks)
            if peaks:
                max_db = max(db for _, db in peaks)
                window.set_mic_level(max_db)
            else:
                window.set_mic_level(-100.0)

        elif event_type == "snr":
            window.update_snr(data)

        elif event_type == "cmd":
            if not window.cmd_enabled:
                return  # CMD mode disabled
            cmd_name = data
            action = CMD_ACTIONS.get(cmd_name, "Unknown")
            logger.info(f"CMD detected: {cmd_name} -> {action}")
            window.log_cmd(cmd_name, action)
            window.set_mode("CMD")
            dispatcher.handle_cmd(cmd_name)

        elif event_type == "char":
            if not window.str_enabled:
                return  # STR mode disabled
            char = data
            logger.info(f"CHAR decoded: {char!r}")
            window.log_char(char)
            window.set_mode("STR")

        elif event_type == "string":
            if not window.str_enabled:
                return  # STR mode disabled
            text = data
            logger.info(f"STRING complete: {text!r}")
            window.log_string(text)
            window.set_mode("IDLE")
            dispatcher.handle_string(text)

        elif event_type == "shift":
            window.set_shift(data)

        elif event_type == "keystroke":
            if not window.kbd_enabled:
                return  # KBD mode disabled
            kbd_name = data
            action = KEYSTROKE_ACTIONS.get(kbd_name, "Unknown")
            logger.info(f"KEYSTROKE: {kbd_name} -> {action}")
            window.log_cmd(kbd_name, action)
            window.set_mode("CMD")
            dispatcher.handle_keystroke(kbd_name)

        elif event_type == "fec":
            errors = data
            if errors > 0:
                window.log_fec(errors)
            elif errors == -1:
                window.log_fec_fail()

    # ── Decoder callbacks (called from audio thread → enqueue) ──
    def on_cmd(cmd_name: str) -> None:
        bridge.enqueue("cmd", cmd_name)

    def on_char(char: str) -> None:
        bridge.enqueue("char", char)

    def on_string(text: str) -> None:
        bridge.enqueue("string", text)

    def on_keystroke(kbd_name: str) -> None:
        bridge.enqueue("keystroke", kbd_name)

    def on_fec(errors: int) -> None:
        bridge.enqueue("fec", errors)

    decoder = Decoder(
        cmd_callback=on_cmd,
        char_callback=on_char,
        string_callback=on_string,
        config_manager=config_manager,
        keystroke_callback=on_keystroke,
        fec_callback=on_fec,
    )

    # ── Audio capture callback (runs on audio thread) ──
    def on_peaks(peaks: list[tuple[float, float]], snr_dict: dict[int, float] = None) -> None:
        bridge.enqueue("peaks", peaks)
        if snr_dict is not None:
            bridge.enqueue("snr", snr_dict)
        bridge.enqueue("shift", decoder.shift_active)
        decoder.process_peaks(peaks)

    # Rewire audio with real callback
    audio = AudioCapture(callback=on_peaks)

    # ── Listen toggle handler ──
    def on_listen_toggled(active: bool) -> None:
        if active:
            logger.info("Starting microphone capture...")
            try:
                audio.start()
            except Exception as e:
                logger.error(f"Failed to start audio: {e}")
        else:
            logger.info("Stopping microphone capture...")
            audio.stop()

    window.listen_toggled.connect(on_listen_toggled)
    window.adaptive_threshold_changed.connect(audio.set_adaptive_threshold)

    # ── Main-thread timer to drain event queue (30fps) ──
    event_timer = QTimer()
    event_timer.timeout.connect(lambda: bridge.drain(handle_event))
    event_timer.start(33)

    # ── Show window (mic starts only when user clicks "Start Listening") ──
    window.show()

    # ── Run app ──
    exit_code = app.exec()

    # ── Cleanup ──
    logger.info("Shutting down...")
    event_timer.stop()
    audio.stop()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
