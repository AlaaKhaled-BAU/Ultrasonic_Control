"""
decoder.py — Stateful peak-to-character/command decoder.

Receives peak lists from AudioCapture on each frame, classifies them
into control/CMD/STR events, manages SHIFT state and string buffer,
and fires appropriate callbacks.

Fully testable with injected fake peak data — no mic dependency.
"""

import time
from typing import Callable, Optional

from frequencies import (
    DEBOUNCE_MS,
    classify_freq, match_control, match_cmd, match_keystroke,
    match_row, match_col, lookup_symbol,
)
from config_manager import ConfigManager
from fec import FECCodec


class Decoder:
    """Stateful decoder: peaks → commands/characters/strings."""

    def __init__(
        self,
        cmd_callback: Callable[[str], None],
        char_callback: Callable[[str], None],
        string_callback: Callable[[str], None],
        config_manager: ConfigManager,
        keystroke_callback: Callable[[str], None] = lambda k: None,
        fec_callback: Callable[[int], None] = lambda n: None,
    ) -> None:
        """
        Args:
            cmd_callback:       Called with cmd_name (e.g. "CMD_1") on CMD detection.
            char_callback:      Called with decoded char on each buffered character.
            string_callback:    Called with complete string on END tone.
            keystroke_callback: Called with keystroke name (e.g. "KBD_UP") on instant key.
        """
        self._cmd_callback = cmd_callback
        self._char_callback = char_callback
        self._string_callback = string_callback
        self._keystroke_callback = keystroke_callback
        self._fec_callback = fec_callback
        self._config_manager = config_manager
        self._fec_codec = FECCodec()

        # State
        self.shift_active: bool = False
        self.string_buffer: list[str] = []
        self.in_string_frame: bool = False

        # Per-frequency debounce tracking: event_key → last_time_ms
        self._last_event_time: dict[str, float] = {}

    def process_peaks(self, peaks: list[tuple[float, float]]) -> None:
        """Main entry point — called by AudioCapture on each frame.

        Args:
            peaks: List of (frequency_hz, amplitude_db) tuples detected
                   in the current audio chunk.
        """
        if not peaks:
            return

        if len(peaks) != 2:
            return

        row_peaks: list[tuple[float, int]] = []
        col_peaks: list[tuple[float, int]] = []

        for freq, _db in peaks:
            classification = classify_freq(freq)
            if classification == "ROW":
                row_idx = match_row(freq)
                if row_idx is not None:
                    row_peaks.append((freq, row_idx))
            elif classification == "COL":
                col_idx = match_col(freq)
                if col_idx is not None:
                    col_peaks.append((freq, col_idx))

        r_len = len(row_peaks)
        c_len = len(col_peaks)

        # ── Decision logic based on exactly 2 peak composition ──

        if r_len == 2 and c_len == 0:
            # Control (ROW + ROW) — check protocol control first
            name = match_control(row_peaks[0][0], row_peaks[1][0])
            if name:
                self._handle_control(row_peaks[0][0], name)
            else:
                # Check instant keystroke pairs
                kbd_name = match_keystroke(row_peaks[0][0], row_peaks[1][0])
                if kbd_name:
                    self._handle_keystroke(kbd_name)

        elif r_len == 1 and c_len == 1:
            # STR (ROW + COL)
            self._handle_str(row_peaks[0][1], col_peaks[0][1])

        elif r_len == 0 and c_len == 2:
            # CMD (COL + COL)
            name = match_cmd(col_peaks[0][0], col_peaks[1][0])
            if name:
                self._handle_cmd(col_peaks[0][0], name) # Using first freq for debounce key

        # Anything else (e.g., 2 random unclassified peaks) → noise, ignore

    def _debounce_check(self, event_key: str) -> bool:
        """Return True if the event should be processed (not debounced).

        Tracks per-frequency/per-event timing to avoid blocking legitimate
        rapid sequences of DIFFERENT tones.
        """
        now = time.monotonic() * 1000  # ms
        last = self._last_event_time.get(event_key, 0.0)
        if now - last < DEBOUNCE_MS:
            return False
        self._last_event_time[event_key] = now
        return True

    def _handle_control(self, freq: float, name: str) -> None:
        """Process a control tone (START / END / SHIFT / BACKSPACE)."""
        if not self._debounce_check(f"CTRL_{name}"):
            return

        if name == "START":
            self.in_string_frame = True
            self.string_buffer.clear()
            self.shift_active = False

        elif name == "END":
            if self.in_string_frame:
                raw_chars = list(self.string_buffer)  # save before clear
                text = "".join(self.string_buffer)
                self.in_string_frame = False
                self.string_buffer.clear()
                self.shift_active = False
                if text:
                    # Phase 4.3: Reed-Solomon FEC — attempt error correction
                    if self._fec_codec.is_fec_message(raw_chars):
                        text, errors = self._fec_codec.decode(raw_chars)
                        if errors > 0:
                            self._fec_callback(errors)
                        elif errors == -1:
                            self._fec_callback(-1)  # uncorrectable
                        # else errors == 0, no correction needed
                    else:
                        # No FEC parity — use raw text as-is
                        text = self._fec_codec._chars_to_text(raw_chars)

                    # Phase 4: Text Decompression (Dictionary)
                    text = text.replace(" /1 ", " THE ")
                    text = text.replace(" /2 ", " AND ")
                    text = text.replace(" /3 ", " TO ")
                    text = text.replace(" /4 ", " OF ")

                    # Phase 3: Dynamic Macro Expansion
                    text = self._config_manager.get_macro(text)
                    self._string_callback(text)

        elif name == "SHIFT":
            self.shift_active = True

        elif name == "BACKSPACE":
            if self.string_buffer:
                self.string_buffer.pop()

    def _handle_cmd(self, freq: float, cmd_name: str) -> None:
        """Process a CMD tone — fire immediately."""
        if not self._debounce_check(f"CMD_{cmd_name}"):
            return
        self._cmd_callback(cmd_name)

    def _handle_keystroke(self, kbd_name: str) -> None:
        """Process an instant keystroke — fire immediately, no framing."""
        if not self._debounce_check(f"KBD_{kbd_name}"):
            return
        self._keystroke_callback(kbd_name)

    def _handle_str(self, row_freq: int, col_freq: int) -> None:
        """Process a dual-tone STR event — decode character."""
        event_key = f"STR_{row_freq}_{col_freq}"
        if not self._debounce_check(event_key):
            return

        char = lookup_symbol(row_freq, col_freq, self.shift_active)
        if char is None:
            return

        # SHIFT resets AFTER the character is fully decoded and appended
        used_shift = self.shift_active

        # Store the RAW symbol in the buffer for FEC math
        self.string_buffer.append(char)

        # But send the friendly version to the UI callback
        if char == "SPACE":
            self._char_callback(" ")
        elif char == "ENTER":
            self._char_callback("\\n")
        else:
            self._char_callback(char)

        # Reset shift only after character is resolved and appended
        if used_shift:
            self.shift_active = False
