"""
audio.py — Microphone capture and FFT peak detection with adaptive noise rejection.

Opens the default microphone via sounddevice, applies a Hanning window,
runs numpy FFT, slices to the ultrasonic band, finds peaks above threshold
with prominence filtering, requires temporal confirmation across consecutive
frames, merges harmonic clusters, and fires a callback with (freq, dB) tuples.

Four-layer noise rejection:
  1. Absolute threshold   — peaks below THRESHOLD_DB are ignored
  2. Peak prominence       — peaks must stand 10 dB above their spectral neighbours
  3. Adaptive Baseline     — peaks must be X dB above their own rolling historical average
  4. Temporal confirmation — peaks must persist for N consecutive FFT frames
"""

import numpy as np
import sounddevice as sd
from scipy.signal import find_peaks
from typing import Callable, Optional
from collections import defaultdict, deque

from frequencies import (
    SAMPLE_RATE, FFT_SIZE, THRESHOLD_DB, PEAK_PROMINENCE_DB,
    CONFIRM_FRAMES, ADAPTIVE_WINDOW_FRAMES, ADAPTIVE_THRESHOLD_DB,
    MIN_FREQ, MAX_FREQ, ALL_TONE_FREQS, freq_match,
)


class AudioCapture:
    """Captures microphone audio and emits confirmed frequency peaks."""

    def __init__(
        self,
        callback: Callable[[list[tuple[float, float]]], None],
        device: Optional[int] = None,
    ) -> None:
        """
        Args:
            callback: Called on each audio chunk with a list of
                      (frequency_hz, amplitude_db) tuples for confirmed peaks.
            device:   Sounddevice device index. None = system default mic.
        """
        self._callback = callback
        self._device = device
        self._stream: Optional[sd.InputStream] = None

        # Precompute frequency axis for the FFT
        self._freqs = np.fft.rfftfreq(FFT_SIZE, d=1.0 / SAMPLE_RATE)

        # Compute bin indices for our band slice
        self._min_bin = int(np.searchsorted(self._freqs, MIN_FREQ))
        self._max_bin = int(np.searchsorted(self._freqs, MAX_FREQ)) + 1

        # Hanning window
        self._window = np.hanning(FFT_SIZE)

        # Temporal confirmation: tone_freq → consecutive frame count
        self._confirm_counts: dict[int, int] = defaultdict(int)

        # Configurable adaptive threshold
        self.adaptive_threshold_db: float = ADAPTIVE_THRESHOLD_DB

        # Adaptive baseline: tone_freq → rolling history of dB values
        self._noise_history: dict[int, deque[float]] = {
            f: deque(maxlen=ADAPTIVE_WINDOW_FRAMES) for f in ALL_TONE_FREQS
        }

    def start(self) -> None:
        """Open the microphone stream and begin capturing."""
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            blocksize=FFT_SIZE,
            channels=1,
            dtype="float32",
            device=self._device,
            callback=self._audio_callback,
        )
        self._stream.start()

    def stop(self) -> None:
        """Stop and close the microphone stream."""
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def set_adaptive_threshold(self, db: float) -> None:
        """Update the required dB jump above the moving average baseline."""
        self.adaptive_threshold_db = db

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: object,
        status: sd.CallbackFlags,
    ) -> None:
        """Sounddevice callback — runs on each audio chunk."""
        if status:
            pass  # Silently handle xruns

        # Flatten mono input
        signal = indata[:, 0].copy()

        # Apply Hanning window
        if len(signal) < FFT_SIZE:
            signal = np.pad(signal, (0, FFT_SIZE - len(signal)))
        signal = signal[:FFT_SIZE] * self._window

        # FFT → magnitude in dB
        spectrum = np.fft.rfft(signal)
        magnitude = np.abs(spectrum)

        # Avoid log(0) by clamping
        magnitude = np.maximum(magnitude, 1e-10)
        db = 20.0 * np.log10(magnitude)

        # Slice to our frequency band
        band_db = db[self._min_bin:self._max_bin]
        band_freqs = self._freqs[self._min_bin:self._max_bin]

        # ── 1. Update rolling noise baseline for all known tones ──
        # We sample the maximum dB in a ±50 Hz window around each target frequency.
        # This ensures we track the physical peak tip even if it falls between FFT bins.
        current_tone_levels: dict[int, float] = {}
        for tone_freq in ALL_TONE_FREQS:
            bin_min = int(np.searchsorted(self._freqs, tone_freq - 50.0))
            bin_max = int(np.searchsorted(self._freqs, tone_freq + 50.0)) + 1
            if bin_min < bin_max:
                val_db = 20.0 * np.log10(max(np.max(np.abs(spectrum[bin_min:bin_max])), 1e-10))
            else:
                val_db = -100.0
            self._noise_history[tone_freq].append(val_db)
            current_tone_levels[tone_freq] = val_db

        # ── 2. Find local maxima above absolute threshold with prominence ──
        if len(band_db) < 3:
            self._callback([])
            return

        peak_indices, properties = find_peaks(
            band_db,
            height=THRESHOLD_DB,
            prominence=PEAK_PROMINENCE_DB,
            distance=3,  # minimum 3 bins (~32 Hz) between peaks
        )

        if len(peak_indices) == 0:
            self._confirm_counts.clear()
            self._callback([])
            return

        # ── 3. Match detected peaks to known tones and check Adaptive Baseline ──
        detected_tones: dict[int, float] = {}
        for i in peak_indices:
            freq_hz = float(band_freqs[i])
            amp_db = float(band_db[i])
            
            for tone_freq in ALL_TONE_FREQS:
                if freq_match(freq_hz, tone_freq, tolerance=50.0):
                    # Check against its rolling average baseline
                    history = self._noise_history[tone_freq]
                    baseline = sum(history) / len(history) if history else -100.0

                    if amp_db >= baseline + self.adaptive_threshold_db:
                        # Passed adaptive check! Keep the strongest if multiple
                        if tone_freq not in detected_tones or amp_db > detected_tones[tone_freq]:
                            detected_tones[tone_freq] = amp_db
                    break

        if not detected_tones:
            self._confirm_counts.clear()
            self._callback([])
            return

        # ── 4. Temporal confirmation ──
        active_tones = set(detected_tones.keys())
        stale = [t for t in self._confirm_counts if t not in active_tones]
        for t in stale:
            del self._confirm_counts[t]
        for tone in active_tones:
            self._confirm_counts[tone] += 1

        # Only emit peaks that have been confirmed for N consecutive frames
        confirmed_peaks: list[tuple[float, float]] = []
        for tone_freq, count in self._confirm_counts.items():
            if count >= CONFIRM_FRAMES and tone_freq in detected_tones:
                confirmed_peaks.append((float(tone_freq), detected_tones[tone_freq]))

        # Merge confirmed peaks within ±100 Hz (suppress harmonic ghosts)
        merged = self._merge_peaks(confirmed_peaks, merge_distance=100.0)

        # ── 5. Reject Intermodulation Products (IM3) ──
        # The protocol strictly uses 2 simultaneous tones.
        # If speaker distortion creates phantom peaks (e.g. 2*F1 - F2),
        # they will be weaker than the fundamentals.
        if len(merged) > 2:
            merged = sorted(merged, key=lambda p: p[1], reverse=True)[:2]

        self._callback(merged)

    @staticmethod
    def _merge_peaks(
        peaks: list[tuple[float, float]],
        merge_distance: float = 100.0,
    ) -> list[tuple[float, float]]:
        """Merge peaks within ±merge_distance Hz, keeping the strongest."""
        if not peaks:
            return []

        # Sort by frequency
        sorted_peaks = sorted(peaks, key=lambda p: p[0])
        merged: list[tuple[float, float]] = []

        cluster_freq, cluster_db = sorted_peaks[0]

        for freq, db in sorted_peaks[1:]:
            if freq - cluster_freq <= merge_distance:
                # Same cluster — keep the stronger peak
                if db > cluster_db:
                    cluster_freq, cluster_db = freq, db
            else:
                # New cluster — emit previous, start new
                merged.append((cluster_freq, cluster_db))
                cluster_freq, cluster_db = freq, db

        # Emit last cluster
        merged.append((cluster_freq, cluster_db))
        return merged
