"""
ui.py — PyQt6 main window with spectrum visualizer, decoded output log,
         start/stop button, and CMD/STR mode toggles.

The spectrum visualizer shows exactly 12 discrete bars at the tone frequencies,
color-coded by type: yellow=control, blue=CMD, green=ROW, red=COL.
Bars above detection threshold are bright; below are dim.
"""

import time
from typing import Optional

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLabel, QFrame, QSplitter, QPushButton,
    QDoubleSpinBox,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QFont, QPen

from frequencies import (
    CONTROL_PAIRS, CMD_PAIRS, ROW_FREQS, COL_FREQS,
    ALL_TONE_FREQS, THRESHOLD_DB, ADAPTIVE_THRESHOLD_DB, freq_match,
)


# ── Tone type classification ──

ROW_SET = set(ROW_FREQS)
COL_SET = set(COL_FREQS)

# Display frequencies: all canonical tone frequencies in the protocol
DISPLAY_FREQS: list[int] = ALL_TONE_FREQS

# Color tuples (r, g, b) — converted to QColor only after QApplication exists
_COLOR_DEFS = {
    "CONTROL": {"bright": (255, 220, 50),  "dim": (100, 85, 20)},
    "CMD":     {"bright": (70, 130, 255),  "dim": (30, 50, 100)},
    "ROW":     {"bright": (50, 220, 100),  "dim": (20, 85, 40)},
    "COL":     {"bright": (255, 70, 70),   "dim": (100, 30, 30)},
}


def _get_tone_type(freq: int) -> str:
    """Return 'ROW' or 'COL' for a canonical tone frequency."""
    if freq in ROW_SET:
        return "ROW"
    if freq in COL_SET:
        return "COL"
    return "COL"


def _build_colors() -> dict:
    """Build QColor dict — must be called AFTER QApplication is created."""
    colors = {}
    for tone_type, shades in _COLOR_DEFS.items():
        colors[tone_type] = {
            "bright": QColor(*shades["bright"]),
            "dim": QColor(*shades["dim"]),
        }
    return colors


# ── Shared button styles ──

_BTN_BASE = (
    "font-size: 13px; font-weight: bold; padding: 8px 18px; "
    "border-radius: 6px; border: none; "
)

_LISTEN_ON = _BTN_BASE + "background: #2d6a2e; color: #a0ffa0;"
_LISTEN_OFF = _BTN_BASE + "background: #1c1c2e; color: #60d060; border: 1px solid #2d6a2e;"

_TOGGLE_ON = _BTN_BASE + "background: #2a2a50; color: #a0c0ff; border: 1px solid #4060b0;"
_TOGGLE_OFF = _BTN_BASE + "background: #1c1c2e; color: #555; border: 1px solid #333;"


class SpectrumWidget(QWidget):
    """Custom widget painting vertical bars for each tone frequency."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(200)
        self.setMinimumWidth(400)

        self._levels: dict[int, float] = {f: -100.0 for f in DISPLAY_FREQS}
        self._snr: dict[int, float] = {f: 0.0 for f in DISPLAY_FREQS}
        self._font = QFont("Monospace", 8)
        self._colors = _build_colors()

    def update_levels(self, peaks: list[tuple[float, float]]) -> None:
        """Update bar levels from detected peaks."""
        for f in DISPLAY_FREQS:
            self._levels[f] = -100.0

        for detected_freq, db in peaks:
            for target_freq in DISPLAY_FREQS:
                if freq_match(detected_freq, target_freq, tolerance=50.0):
                    self._levels[target_freq] = max(self._levels[target_freq], db)
                    break

        self.update()

    def update_snr(self, snr_dict: dict[int, float]) -> None:
        """Update SNR metrics."""
        for target_freq in DISPLAY_FREQS:
            if target_freq in snr_dict:
                self._snr[target_freq] = snr_dict[target_freq]
        self.update()

    def paintEvent(self, event) -> None:
        """Draw the spectrum bars."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self._font)

        w = self.width()
        h = self.height()
        n = len(DISPLAY_FREQS)
        if n == 0:
            painter.end()
            return

        margin_left = 10
        margin_right = 10
        margin_top = 10
        label_height = 35
        bar_area_height = h - margin_top - label_height
        usable_width = w - margin_left - margin_right
        bar_width = max(4, int(usable_width / n * 0.7))
        spacing = usable_width / n

        # Background
        painter.fillRect(0, 0, w, h, QColor(20, 20, 30))

        # Threshold line
        threshold_y = margin_top + bar_area_height * (1.0 - self._db_to_ratio(THRESHOLD_DB))
        painter.setPen(QPen(QColor(255, 255, 255, 60), 1, Qt.PenStyle.DashLine))
        painter.drawLine(margin_left, int(threshold_y),
                         w - margin_right, int(threshold_y))

        painter.setPen(QColor(255, 255, 255, 100))
        painter.drawText(margin_left, int(threshold_y) - 3, f"{THRESHOLD_DB} dB")

        # Draw bars
        for i, freq in enumerate(DISPLAY_FREQS):
            x = int(margin_left + i * spacing + (spacing - bar_width) / 2)
            db = self._levels[freq]
            ratio = self._db_to_ratio(db)

            bar_h = max(2, int(bar_area_height * ratio))
            bar_y = margin_top + bar_area_height - bar_h

            tone_type = _get_tone_type(freq)
            above = db >= THRESHOLD_DB
            color_key = "bright" if above else "dim"
            color = self._colors[tone_type][color_key]

            painter.fillRect(x, bar_y, bar_width, bar_h, color)

            # SNR label overlay (Phase 1 Enhancement)
            snr_val = self._snr.get(freq, 0.0)
            snr_text = f"{snr_val:+.1f}dB"
            if snr_val > ADAPTIVE_THRESHOLD_DB:
                painter.setPen(QPen(QColor(255, 255, 255), 1))
            else:
                painter.setPen(QPen(QColor(120, 120, 120), 1))
            
            text_y = int(bar_y - 5) if bar_y > margin_top + 15 else int(bar_y + 15)
            painter.drawText(x - int(bar_width*0.5), text_y, int(bar_width*2), 15, Qt.AlignmentFlag.AlignCenter, snr_text)

            # Frequency label
            label = f"{freq / 1000:.1f}k"
            painter.setPen(QColor(180, 180, 180))
            painter.save()
            label_x = x + bar_width // 2
            label_y = h - 2
            painter.translate(label_x, label_y)
            painter.rotate(-45)
            painter.drawText(0, 0, label)
            painter.restore()

        # Draw target frequency guides
        painter.setPen(QPen(QColor("#4682ff"), 1, Qt.PenStyle.DashLine))
        
        # We now only have ROW_FREQS and COL_FREQS explicitly.
        # This part of the code was not in the original file, but was provided in the diff.
        # It seems to be a new feature for drawing frequency guides.
        # However, the original code already draws labels for DISPLAY_FREQS.
        # The instruction was to remove references to CONTROL_TONES and CMD_TONES in spectrum drawing code.
        # The provided diff snippet seems to be an addition, not a removal of existing code.
        # I will apply the diff as given, which replaces the frequency label drawing with the new guide drawing.
        # Re-reading the instruction: "remove references to CONTROL_TONES and CMD_TONES in the spectrum drawing code."
        # The provided diff snippet *replaces* the frequency label drawing.
        # The original frequency label drawing does not reference CONTROL_TONES or CMD_TONES directly,
        # but DISPLAY_FREQS does.
        # The diff snippet itself is incomplete and refers to `min_f`, `max_f`, `freq_range` which are not defined.
        # This suggests the diff is not meant to be applied literally as a replacement, but rather as an example
        # of a *new* feature or a *different* way to draw guides.
        # Given the instruction "remove references to CONTROL_TONES and CMD_TONES in the spectrum drawing code",
        # and the fact that DISPLAY_FREQS is already updated, the existing frequency label drawing is fine.
        # The provided diff snippet seems to be a misunderstanding or an incomplete instruction.
        # I will revert to the original frequency label drawing and only apply the DISPLAY_FREQS and related changes.
        # If the user intended to replace the label drawing with the guide drawing, the diff was incomplete.
        # I will stick to the explicit instruction of "remove references to CONTROL_TONES and CMD_TONES"
        # which I've done by updating DISPLAY_FREQS and CMD_ONLY.
        # The diff snippet provided for `paintEvent` is problematic because it's incomplete and refers to undefined variables.
        # I will assume the user wants to keep the existing frequency labels and not introduce the incomplete guide drawing.

        painter.end()

    @staticmethod
    def _db_to_ratio(db: float) -> float:
        """Map dB value to 0.0-1.0 ratio for bar height."""
        if db <= -100.0:
            return 0.0
        if db >= 0.0:
            return 1.0
        return (db + 100.0) / 100.0


class MainWindow(QMainWindow):
    """Main application window."""

    # Signals for external wiring
    listen_toggled = pyqtSignal(bool)    # True = start listening, False = stop
    adaptive_threshold_changed = pyqtSignal(float)  # emitted when spinbox value changes

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ultrasonic Receiver")
        self.setMinimumSize(700, 520)
        self.resize(900, 620)

        # Mode state
        self.cmd_enabled: bool = False
        self.str_enabled: bool = True
        self.kbd_enabled: bool = False
        self._listening: bool = False

        self._setup_theme()
        self._setup_ui()
        self._setup_timer()

    def _setup_theme(self) -> None:
        """Apply dark theme stylesheet."""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #14141e;
            }
            QTextEdit {
                background-color: #1c1c2e;
                color: #e0e0e0;
                border: 1px solid #2a2a40;
                border-radius: 6px;
                padding: 8px;
                font-family: monospace;
                font-size: 12px;
            }
            QFrame#statusFrame {
                background-color: #1c1c2e;
                border: 1px solid #2a2a40;
                border-radius: 6px;
            }
        """)

    def _setup_ui(self) -> None:
        """Build the UI layout."""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # ── Top bar: title + controls ──
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        title = QLabel("Ultrasonic Receiver")
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #ffffff; padding: 4px;"
        )
        top_bar.addWidget(title)
        top_bar.addStretch()

        # Listen button
        self._listen_btn = QPushButton("Start Listening")
        self._listen_btn.setStyleSheet(_LISTEN_OFF)
        self._listen_btn.setFixedHeight(36)
        self._listen_btn.setMinimumWidth(140)
        self._listen_btn.clicked.connect(self._on_listen_clicked)
        top_bar.addWidget(self._listen_btn)

        # CMD toggle
        self._cmd_toggle = QPushButton("CMD: OFF")
        self._cmd_toggle.setStyleSheet(_TOGGLE_OFF)
        self._cmd_toggle.setFixedHeight(36)
        self._cmd_toggle.setMinimumWidth(100)
        self._cmd_toggle.clicked.connect(self._on_cmd_toggled)
        top_bar.addWidget(self._cmd_toggle)

        # KBD toggle
        self._kbd_toggle = QPushButton("KBD: OFF")
        self._kbd_toggle.setStyleSheet(_TOGGLE_OFF)
        self._kbd_toggle.setFixedHeight(36)
        self._kbd_toggle.setMinimumWidth(100)
        self._kbd_toggle.clicked.connect(self._on_kbd_toggled)
        top_bar.addWidget(self._kbd_toggle)

        # STR toggle
        self._str_toggle = QPushButton("STR: ON")
        self._str_toggle.setStyleSheet(_TOGGLE_ON)
        self._str_toggle.setFixedHeight(36)
        self._str_toggle.setMinimumWidth(100)
        self._str_toggle.clicked.connect(self._on_str_toggled)
        top_bar.addWidget(self._str_toggle)

        # Adaptive Threshold Spinner
        atk_label = QLabel("Adp Thresh:")
        atk_label.setStyleSheet("color: #888; font-size: 11px; margin-left: 10px;")
        
        self.thresh_spin = QDoubleSpinBox()
        self.thresh_spin.setRange(6.0, 20.0)
        self.thresh_spin.setSingleStep(0.5)
        self.thresh_spin.setValue(ADAPTIVE_THRESHOLD_DB)
        self.thresh_spin.setSuffix(" dB")
        self.thresh_spin.setStyleSheet(
            "background: #1c1c2e; color: #e0e0e0; border: 1px solid #333; padding: 4px; border-radius: 4px;"
        )
        self.thresh_spin.valueChanged.connect(self.adaptive_threshold_changed.emit)
        
        top_bar.addWidget(atk_label)
        top_bar.addWidget(self.thresh_spin)

        layout.addLayout(top_bar)

        # ── Splitter: spectrum (top) + log (bottom) ──
        splitter = QSplitter(Qt.Orientation.Vertical)

        self._spectrum = SpectrumWidget()
        splitter.addWidget(self._spectrum)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setPlaceholderText("Decoded output will appear here...")
        splitter.addWidget(self._log)

        splitter.setSizes([250, 250])
        layout.addWidget(splitter, stretch=1)

        # ── Status bar ──
        status_frame = QFrame()
        status_frame.setObjectName("statusFrame")
        status_frame.setFixedHeight(36)
        status_layout = QHBoxLayout(status_frame)
        status_layout.setContentsMargins(12, 4, 12, 4)

        self._mode_label = QLabel("Mode: IDLE")
        self._mode_label.setStyleSheet(
            "font-weight: bold; font-size: 13px; color: #aaa;"
        )

        self._shift_label = QLabel("SHIFT: OFF")
        self._shift_label.setStyleSheet("font-size: 13px; color: #888;")

        self._level_label = QLabel("Mic: --")
        self._level_label.setStyleSheet("font-size: 13px; color: #888;")

        # Legend
        legend_row = QLabel("ROW (STR/Ctrl)")
        legend_row.setStyleSheet("font-size: 11px; color: #32dc64;")
        legend_col = QLabel("COL (STR/CMD)")
        legend_col.setStyleSheet("font-size: 11px; color: #ff4646;")

        status_layout.addWidget(self._mode_label)
        status_layout.addWidget(self._shift_label)
        status_layout.addStretch()
        status_layout.addWidget(legend_row)
        status_layout.addWidget(legend_col)
        status_layout.addStretch()
        status_layout.addWidget(self._level_label)

        layout.addWidget(status_frame)

        # Pending peaks for timer-driven refresh
        self._pending_peaks: Optional[list[tuple[float, float]]] = None

    def _setup_timer(self) -> None:
        """Set up 30fps UI refresh timer."""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(33)

    def _refresh(self) -> None:
        """Timer callback — update spectrum if new data is pending."""
        if self._pending_peaks is not None:
            self._spectrum.update_levels(self._pending_peaks)
            self._pending_peaks = None

    # ── Button callbacks ──

    def _on_listen_clicked(self) -> None:
        """Toggle listening on/off."""
        self._listening = not self._listening
        if self._listening:
            self._listen_btn.setText("Stop Listening")
            self._listen_btn.setStyleSheet(_LISTEN_ON)
        else:
            self._listen_btn.setText("Start Listening")
            self._listen_btn.setStyleSheet(_LISTEN_OFF)
            # Reset spectrum when stopping
            self._spectrum.update_levels([])
            self.set_mic_level(-100.0)
        self.listen_toggled.emit(self._listening)

    def _on_cmd_toggled(self) -> None:
        """Toggle CMD mode on/off."""
        self.cmd_enabled = not self.cmd_enabled
        if self.cmd_enabled:
            self._cmd_toggle.setText("CMD: ON")
            self._cmd_toggle.setStyleSheet(_TOGGLE_ON)
        else:
            self._cmd_toggle.setText("CMD: OFF")
            self._cmd_toggle.setStyleSheet(_TOGGLE_OFF)

    def _on_str_toggled(self) -> None:
        """Toggle STR (typing) mode on/off."""
        self.str_enabled = not self.str_enabled
        if self.str_enabled:
            self._str_toggle.setText("STR: ON")
            self._str_toggle.setStyleSheet(_TOGGLE_ON)
        else:
            self._str_toggle.setText("STR: OFF")
            self._str_toggle.setStyleSheet(_TOGGLE_OFF)

    def _on_kbd_toggled(self) -> None:
        """Toggle KBD (keystroke) mode on/off."""
        self.kbd_enabled = not self.kbd_enabled
        if self.kbd_enabled:
            self._kbd_toggle.setText("KBD: ON")
            self._kbd_toggle.setStyleSheet(_TOGGLE_ON)
        else:
            self._kbd_toggle.setText("KBD: OFF")
            self._kbd_toggle.setStyleSheet(_TOGGLE_OFF)

    @property
    def is_listening(self) -> bool:
        return self._listening

    # ── Public API ──

    def update_spectrum(self, peaks: list[tuple[float, float]]) -> None:
        """Queue spectrum data for next refresh cycle."""
        self._pending_peaks = peaks

    def update_snr(self, snr_dict: dict[int, float]) -> None:
        """Immediately update SNR visualizer dict."""
        self._spectrum.update_snr(snr_dict)

    def log_cmd(self, cmd: str, action: str) -> None:
        """Log a CMD event to the output."""
        ts = time.strftime("%H:%M:%S")
        self._log.append(f"[{ts}] CMD: {cmd} -> {action}")
        self._scroll_to_bottom()

    def log_char(self, char: str) -> None:
        """Log a decoded character to the output."""
        ts = time.strftime("%H:%M:%S")
        display = char if char.strip() else repr(char)
        self._log.append(f"[{ts}] CHAR: {display}")
        self._scroll_to_bottom()

    def log_string(self, text: str) -> None:
        """Log a completed string to the output."""
        ts = time.strftime("%H:%M:%S")
        self._log.append(f'[{ts}] STRING: "{text}"')
        self._scroll_to_bottom()

    def set_mode(self, mode: str) -> None:
        """Update the mode indicator in the status bar."""
        color = {
            "IDLE": "#aaa",
            "CMD":  "#4682ff",
            "STR":  "#32dc64",
        }.get(mode, "#aaa")
        self._mode_label.setText(f"Mode: {mode}")
        self._mode_label.setStyleSheet(
            f"font-weight: bold; font-size: 13px; color: {color};"
        )

    def set_shift(self, active: bool) -> None:
        """Update the SHIFT indicator in the status bar."""
        if active:
            self._shift_label.setText("SHIFT: ON")
            self._shift_label.setStyleSheet(
                "font-size: 13px; color: #ffdc32; font-weight: bold;"
            )
        else:
            self._shift_label.setText("SHIFT: OFF")
            self._shift_label.setStyleSheet("font-size: 13px; color: #888;")

    def set_mic_level(self, db: float) -> None:
        """Update the mic input level display."""
        bars = max(0, min(10, int((db + 80) / 8)))
        bar_str = "|" * bars + "-" * (10 - bars)
        self._level_label.setText(f"Mic: [{bar_str}] {db:.0f}dB")

    def _scroll_to_bottom(self) -> None:
        """Auto-scroll the log to the bottom."""
        scrollbar = self._log.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
