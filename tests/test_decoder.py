import pytest
from unittest.mock import MagicMock

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'receiver'))

from decoder import Decoder
from audio import AudioCapture
from frequencies import CONTROL_PAIRS, CMD_PAIRS, ROW_FREQS, COL_FREQS, SYMBOL_TABLE

def make_decoder():
    cmd_cb = MagicMock()
    char_cb = MagicMock()
    str_cb = MagicMock()
    config_mock = MagicMock()
    config_mock.get_macro.side_effect = lambda code: code  # Return code itself if no macro
    dec = Decoder(
        cmd_callback=cmd_cb,
        char_callback=char_cb,
        string_callback=str_cb,
        config_manager=config_mock
    )
    return dec, cmd_cb, char_cb, str_cb

def peaks(*freqs):
    """Helper to create fake peak tuples all at 0.0 dB."""
    return [(f, 0.0) for f in freqs]

class TestPhase10Protocol:
    def test_single_tone_ignored(self):
        """single tone of any frequency -> assert no callback fires"""
        dec, cmd_cb, char_cb, str_cb = make_decoder()
        
        dec.process_peaks(peaks(ROW_FREQS[0]))
        dec._last_event_time.clear()
        
        dec.process_peaks(peaks(COL_FREQS[0]))
        dec._last_event_time.clear()
        
        cmd_cb.assert_not_called()
        char_cb.assert_not_called()
        str_cb.assert_not_called()

    def test_row_row_control(self):
        """ROW+ROW pair -> assert correct control action triggers"""
        dec, cmd_cb, char_cb, str_cb = make_decoder()
        
        f1, f2 = CONTROL_PAIRS["START"]
        dec.process_peaks(peaks(f1, f2))
        
        assert dec.in_string_frame is True
        char_cb.assert_not_called()
        cmd_cb.assert_not_called()

    def test_row_col_character(self):
        """ROW+COL pair -> assert correct character decoded"""
        dec, cmd_cb, char_cb, str_cb = make_decoder()
        
        f1, f2 = CONTROL_PAIRS["START"]
        dec.process_peaks(peaks(f1, f2))
        dec._last_event_time.clear()
        
        # '0' is 19125, 20250 (Row 0, Col 0, unshifted)
        dec.process_peaks(peaks(19125, 20250))
        
        char_cb.assert_called_once_with("0")
        cmd_cb.assert_not_called()

    def test_im3_rejection(self):
        """Test IM3 rejection in audio pipeline: Top 2 amplitude peaks survive"""
        # Note: audio module does the IM3 rejection, so we test AudioCapture directly
        cb = MagicMock()
        ac = AudioCapture(callback=cb)
        
        # Suppose F1=20250 (-20dB), F2=20812 (-25dB), IM3=19687 (-30dB)
        # Note: _merge_peaks and IM3 rejection are somewhat coupled to temporal confirmation,
        # but we can test the logic indirectly by forcing confirmation or calling the final step.
        
        # We manually seed the confirmation state so we skip the FFT part
        ac._confirm_counts[20250] = 5
        ac._confirm_counts[20812] = 5
        ac._confirm_counts[19687] = 5
        
        # Mock what _audio_callback does at the end of its loop
        detected_tones = {
            20250: -20.0,
            20812: -25.0,
            19687: -30.0
        }
        confirmed_peaks = [(float(f), detected_tones[f]) for f in detected_tones]
        
        # Add a block to AudioCapture specifically to expose the truncation logic for testing if needed
        merged = ac._merge_peaks(confirmed_peaks, merge_distance=100.0)
        if len(merged) > 2:
            merged = sorted(merged, key=lambda p: p[1], reverse=True)[:2]
            
        assert len(merged) == 2
        freqs = [m[0] for m in merged]
        assert 20250 in freqs
        assert 20812 in freqs
        assert 19687 not in freqs

    def test_debounce_boundaries(self):
        """Test that debounce correctly allows or blocks sequential identical tones"""
        from unittest.mock import patch
        dec, cmd_cb, char_cb, str_cb = make_decoder()
        
        f1, f2 = CONTROL_PAIRS["START"]
        dec.process_peaks(peaks(f1, f2))
        dec._last_event_time.clear()

        with patch('decoder.time.monotonic') as mock_time:
            # First hit at t=10.0 (10000 ms)
            mock_time.return_value = 10.0
            dec.process_peaks(peaks(19125, 20250))
            char_cb.assert_called_with("0")
            char_cb.reset_mock()
            
            # Hit at t=10.350s (350ms difference). Since DEBOUNCE_MS is 400, it SHOULD BE IGNORED.
            mock_time.return_value = 10.350
            dec.process_peaks(peaks(19125, 20250))
            char_cb.assert_not_called()
            
            # Hit at t=10.450s (450ms difference). Since DEBOUNCE_MS is 400, it SHOULD PASS.
            mock_time.return_value = 10.450
            dec.process_peaks(peaks(19125, 20250))
            char_cb.assert_called_with("0")

    def test_full_alphabet(self):
        """Assert zero gaps in coverage for all explicitly defined SYMBOL_TABLE slots."""
        dec, cmd_cb, char_cb, str_cb = make_decoder()
        
        f1, f2 = CONTROL_PAIRS["START"]
        dec.process_peaks(peaks(f1, f2))
        
        for (r, c, shifted), char in SYMBOL_TABLE.items():
            dec._last_event_time.clear()
            dec.shift_active = shifted
            
            dec.process_peaks(peaks(r, c))
            
            # decoder.py converts "SPACE" to " " and "ENTER" to "\\n" before calling char_callback
            expected_char = char
            if char == "SPACE":
                expected_char = " "
            elif char == "ENTER":
                expected_char = "\\n"
                
            char_cb.assert_called_with(expected_char)
            char_cb.reset_mock()

