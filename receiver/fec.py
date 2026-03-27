"""
fec.py — Reed-Solomon Forward Error Correction wrapper.

Uses the `reedsolo` library to decode RS-encoded character sequences
received via the ultrasonic channel.

The encoding alphabet and GF(256) parameters must match
transmitter/reed_solomon.js exactly.
"""

import logging
from typing import Optional
from reedsolo import RSCodec, ReedSolomonError

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════
# SHARED ALPHABET — must match transmitter/reed_solomon.js exactly
# ══════════════════════════════════════════════════════════════════

RS_ALPHABET = [
    '0','1','2','3','4','5','6','7','8','9',
    'A','B','C','D','E','F','G','H','I','J',
    'K','L','M','N','O','P','Q','R','S','T',
    'U','V','W','X','Y','Z',
    'SPACE','ENTER',
    '.','-','!','?','@','#','_','/',':','\\'
]

CHAR_TO_INT = {c: i for i, c in enumerate(RS_ALPHABET)}
INT_TO_CHAR = {i: c for i, c in enumerate(RS_ALPHABET)}

RS_NSYM = 4  # must match JS side


class FECCodec:
    """Reed-Solomon encoder/decoder for the ultrasonic character stream."""

    def __init__(self, nsym: int = RS_NSYM) -> None:
        self.nsym = nsym
        self.codec = RSCodec(nsym)

    def decode(self, chars: list[str]) -> tuple[str, int]:
        """Decode a received character buffer that includes RS parity.

        The transmitter sends: [data_chars...] + [parity as hex pairs]
        Each parity symbol is encoded as 2 hex chars (0-9, A-F).
        So parity takes nsym*2 chars at the end of the buffer.

        Args:
            chars: The full received character buffer (data + parity hex).

        Returns:
            (decoded_text, errors_corrected)
            If FEC fails, returns the raw text with errors_corrected = -1.
        """
        parity_char_count = self.nsym * 2  # each parity byte = 2 hex chars

        if len(chars) <= parity_char_count:
            # Too short to contain parity — return raw
            text = self._chars_to_text(chars)
            return text, 0

        # Split data and parity hex
        data_chars = chars[:-parity_char_count]
        parity_hex_chars = chars[-parity_char_count:]

        # Convert data chars → GF(256) ints
        data_ints = []
        for c in data_chars:
            idx = CHAR_TO_INT.get(c)
            if idx is not None:
                data_ints.append(idx)
            else:
                logger.warning(f"[FEC] Unknown char '{c}', mapping to 0")
                data_ints.append(0)

        # Convert parity hex pairs → GF(256) ints
        parity_ints = []
        for i in range(0, len(parity_hex_chars), 2):
            hi_char = parity_hex_chars[i]
            lo_char = parity_hex_chars[i + 1] if i + 1 < len(parity_hex_chars) else '0'
            hi = int(hi_char, 16) if hi_char in '0123456789ABCDEF' else 0
            lo = int(lo_char, 16) if lo_char in '0123456789ABCDEF' else 0
            parity_ints.append((hi << 4) | lo)

        # Reconstruct the full RS codeword
        codeword = bytes(data_ints + parity_ints)

        try:
            decoded_bytes, _, errata_pos = self.codec.decode(codeword)
            errors_corrected = len(errata_pos)

            # Convert decoded ints back to characters
            decoded_chars = []
            for b in decoded_bytes:
                char = INT_TO_CHAR.get(b, '?')
                decoded_chars.append(char)

            text = self._chars_to_text(decoded_chars)

            if errors_corrected > 0:
                logger.info(f"[FEC] Corrected {errors_corrected} error(s)")

            return text, errors_corrected

        except ReedSolomonError as e:
            logger.warning(f"[FEC] Uncorrectable errors: {e}. Returning raw data.")
            text = self._chars_to_text(data_chars)
            return text, -1

    def is_fec_message(self, chars: list[str]) -> bool:
        """Check if a message is long enough to potentially contain FEC parity."""
        return len(chars) > self.nsym * 2

    @staticmethod
    def _chars_to_text(chars: list[str]) -> str:
        """Convert internal char representations to display text."""
        result = []
        for c in chars:
            if c == 'SPACE':
                result.append(' ')
            elif c == 'ENTER':
                result.append('\n')
            else:
                result.append(c)
        return ''.join(result)
