/**
 * reed_solomon.js — Pure GF(2^8) Reed-Solomon encoder for the Ultrasonic TX.
 *
 * This is a self-contained implementation with no dependencies.
 * It encodes data symbols into data + parity symbols using the same
 * GF(256) arithmetic that the Python `reedsolo` library uses.
 *
 * Primitive polynomial: 0x11d (x^8 + x^4 + x^3 + x^2 + 1)
 * This matches reedsolo's default.
 */

// ════════════════════════════════════════════════════════════════
// SHARED ALPHABET — must match receiver/fec.py exactly
// ════════════════════════════════════════════════════════════════

const RS_ALPHABET = [
    '0','1','2','3','4','5','6','7','8','9',
    'A','B','C','D','E','F','G','H','I','J',
    'K','L','M','N','O','P','Q','R','S','T',
    'U','V','W','X','Y','Z',
    'SPACE','ENTER',
    '.','-','!','?','@','#','_','/',':','\\'
];

const RS_CHAR_TO_INT = {};
const RS_INT_TO_CHAR = {};
for (let i = 0; i < RS_ALPHABET.length; i++) {
    RS_CHAR_TO_INT[RS_ALPHABET[i]] = i;
    RS_INT_TO_CHAR[i] = RS_ALPHABET[i];
}

const RS_NSYM = 4; // parity symbols — corrects up to nsym/2 = 2 errors

// ════════════════════════════════════════════════════════════════
// GF(2^8) ARITHMETIC
// ════════════════════════════════════════════════════════════════

const GF_EXP = new Uint8Array(512); // anti-log table
const GF_LOG = new Uint8Array(256); // log table
const PRIM = 0x11d; // primitive polynomial

(function initGaloisTables() {
    let x = 1;
    for (let i = 0; i < 255; i++) {
        GF_EXP[i] = x;
        GF_LOG[x] = i;
        x <<= 1;
        if (x & 0x100) x ^= PRIM;
    }
    // Extend the exp table for convenience (avoids modulo)
    for (let i = 255; i < 512; i++) {
        GF_EXP[i] = GF_EXP[i - 255];
    }
})();

function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
}

// ════════════════════════════════════════════════════════════════
// POLYNOMIAL OPERATIONS
// ════════════════════════════════════════════════════════════════

function polyMul(p, q) {
    const r = new Uint8Array(p.length + q.length - 1);
    for (let j = 0; j < q.length; j++) {
        for (let i = 0; i < p.length; i++) {
            r[i + j] ^= gfMul(p[i], q[j]);
        }
    }
    return r;
}

/**
 * Build the RS generator polynomial for `nsym` parity symbols.
 * g(x) = (x - α^0)(x - α^1)...(x - α^(nsym-1))
 */
function rsGeneratorPoly(nsym) {
    let g = new Uint8Array([1]);
    for (let i = 0; i < nsym; i++) {
        g = polyMul(g, new Uint8Array([1, GF_EXP[i]]));
    }
    return g;
}

// ════════════════════════════════════════════════════════════════
// RS ENCODING
// ════════════════════════════════════════════════════════════════

/**
 * Encode an array of GF(256) integers. Returns data + parity.
 * @param {number[]} data - Array of integers (0–255)
 * @param {number} nsym - Number of parity symbols
 * @returns {number[]} - data + parity array
 */
function rsEncodeInts(data, nsym) {
    const gen = rsGeneratorPoly(nsym);
    // Dividend = data padded with nsym zeros
    const msg = new Uint8Array(data.length + nsym);
    for (let i = 0; i < data.length; i++) msg[i] = data[i];

    // Polynomial long division
    for (let i = 0; i < data.length; i++) {
        const coef = msg[i];
        if (coef !== 0) {
            for (let j = 1; j < gen.length; j++) {
                msg[i + j] ^= gfMul(gen[j], coef);
            }
        }
    }

    // Result = original data + remainder (parity)
    const result = new Array(data.length + nsym);
    for (let i = 0; i < data.length; i++) result[i] = data[i];
    for (let i = 0; i < nsym; i++) result[data.length + i] = msg[data.length + i];
    return result;
}

// ════════════════════════════════════════════════════════════════
// PUBLIC API (character-level)
// ════════════════════════════════════════════════════════════════

/**
 * Encode an array of character strings (from stringBuffer) with RS parity.
 * Characters not in the alphabet are skipped.
 *
 * @param {string[]} chars - e.g. ['H','E','L','L','O']
 * @returns {string[]} - e.g. ['H','E','L','L','O', parity1, parity2, parity3, parity4]
 */
function rsEncodeChars(chars) {
    // Convert chars → ints
    const dataInts = [];
    for (const c of chars) {
        const idx = RS_CHAR_TO_INT[c];
        if (idx !== undefined) {
            dataInts.push(idx);
        } else {
            console.warn(`[RS] Unknown char '${c}', mapping to 0`);
            dataInts.push(0);
        }
    }

    // RS encode
    const encoded = rsEncodeInts(dataInts, RS_NSYM);

    // Convert back to chars. Parity symbols may map outside our 48 alphabet
    // if the GF(256) math produces values >= 48. We need a strategy.
    // Solution: transmit parity as index offset using our existing chars.
    // We'll use a two-char encoding for any parity value: high nibble + low nibble
    // mapped to our first 16 chars (0-9, A-F).
    //
    // SIMPLER approach: since our data values are all < 48, and parity can be 0-255,
    // we transmit parity symbols as two hex-like chars each.
    // This costs 2 chars per parity symbol instead of 1, but is fully compatible
    // with our existing 48-char alphabet.

    const result = [];
    // Original data chars
    for (let i = 0; i < chars.length; i++) {
        result.push(chars[i]);
    }

    // Parity as hex pairs (each parity byte = 2 chars from 0-9,A-F)
    for (let i = chars.length; i < encoded.length; i++) {
        const val = encoded[i];
        const hi = (val >> 4) & 0x0F; // 0-15
        const lo = val & 0x0F;         // 0-15
        // Map 0-9 → '0'-'9', 10-15 → 'A'-'F'
        result.push(hi < 10 ? String(hi) : String.fromCharCode(55 + hi));
        result.push(lo < 10 ? String(lo) : String.fromCharCode(55 + lo));
    }

    return result;
}
