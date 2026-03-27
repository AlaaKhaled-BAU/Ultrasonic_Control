"""
test_fec.py — Unit tests for Reed-Solomon FEC encode/decode round-trip.

Tests the Python-side FEC codec and validates that it can:
1. Round-trip encode → decode with no errors
2. Correct 1-2 injected symbol errors
3. Gracefully fail on 3+ errors (beyond nsym/2 capacity)
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'receiver'))

import pytest
from fec import FECCodec, RS_ALPHABET, CHAR_TO_INT, RS_NSYM


@pytest.fixture
def codec():
    return FECCodec(nsym=RS_NSYM)


class TestFECRoundTrip:
    """Test basic encode/decode without errors."""

    def test_simple_string(self, codec):
        """HELLO should round-trip cleanly."""
        chars = ['H', 'E', 'L', 'L', 'O']
        # Simulate what the JS encoder does:
        # 1. Convert to ints
        data_ints = [CHAR_TO_INT[c] for c in chars]
        # 2. RS encode using reedsolo (same as JS side)
        from reedsolo import RSCodec
        rs = RSCodec(RS_NSYM)
        encoded_bytes = rs.encode(bytes(data_ints))

        # 3. Convert parity to hex pairs (same as JS rsEncodeChars)
        parity_bytes = encoded_bytes[len(chars):]
        encoded_chars = list(chars)
        for b in parity_bytes:
            hi = (b >> 4) & 0x0F
            lo = b & 0x0F
            encoded_chars.append(f"{hi:X}")
            encoded_chars.append(f"{lo:X}")

        # Decode
        text, errors = codec.decode(encoded_chars)
        assert text == "HELLO"
        assert errors == 0

    def test_numbers(self, codec):
        """Numeric string round-trip."""
        chars = ['1', '2', '3']
        data_ints = [CHAR_TO_INT[c] for c in chars]
        from reedsolo import RSCodec
        rs = RSCodec(RS_NSYM)
        encoded_bytes = rs.encode(bytes(data_ints))

        parity_bytes = encoded_bytes[len(chars):]
        encoded_chars = list(chars)
        for b in parity_bytes:
            hi = (b >> 4) & 0x0F
            lo = b & 0x0F
            encoded_chars.append(f"{hi:X}")
            encoded_chars.append(f"{lo:X}")

        text, errors = codec.decode(encoded_chars)
        assert text == "123"
        assert errors == 0


class TestFECErrorCorrection:
    """Test error injection and recovery."""

    def _encode_chars(self, chars):
        """Helper: simulate the JS RS encoder output."""
        data_ints = [CHAR_TO_INT[c] for c in chars]
        from reedsolo import RSCodec
        rs = RSCodec(RS_NSYM)
        encoded_bytes = rs.encode(bytes(data_ints))

        parity_bytes = encoded_bytes[len(chars):]
        encoded_chars = list(chars)
        for b in parity_bytes:
            hi = (b >> 4) & 0x0F
            lo = b & 0x0F
            encoded_chars.append(f"{hi:X}")
            encoded_chars.append(f"{lo:X}")
        return encoded_chars

    def test_correct_1_error(self, codec):
        """Corrupt 1 data symbol — should recover."""
        encoded = self._encode_chars(['H', 'E', 'L', 'L', 'O'])
        # Corrupt the 'E' → 'Z'
        encoded[1] = 'Z'
        text, errors = codec.decode(encoded)
        assert text == "HELLO"
        assert errors >= 1

    def test_correct_2_errors(self, codec):
        """Corrupt 2 data symbols — should still recover (nsym=4 → max 2)."""
        encoded = self._encode_chars(['H', 'E', 'L', 'L', 'O'])
        # Corrupt 'H' → 'A' and 'O' → '0'
        encoded[0] = 'A'
        encoded[4] = '0'
        text, errors = codec.decode(encoded)
        assert text == "HELLO"
        assert errors >= 2

    def test_uncorrectable_3_errors(self, codec):
        """Corrupt 3 data symbols — should fail gracefully."""
        encoded = self._encode_chars(['H', 'E', 'L', 'L', 'O'])
        # Corrupt 3 positions
        encoded[0] = 'A'
        encoded[2] = 'Z'
        encoded[4] = '0'
        text, errors = codec.decode(encoded)
        # Either it miscorrects or returns -1 (uncorrectable)
        # We just verify it doesn't crash
        assert isinstance(text, str)


class TestFECEdgeCases:
    """Test edge cases."""

    def test_short_message_no_fec(self, codec):
        """Messages shorter than parity size pass through unchanged."""
        chars = ['A', 'B']
        assert not codec.is_fec_message(chars)

    def test_empty_message(self, codec):
        """Empty input returns empty string."""
        text, errors = codec.decode([])
        assert text == ""
        assert errors == 0

    def test_alphabet_coverage(self):
        """Every char in the alphabet has a unique integer mapping."""
        assert len(RS_ALPHABET) == len(set(RS_ALPHABET))
        assert len(CHAR_TO_INT) == len(RS_ALPHABET)
