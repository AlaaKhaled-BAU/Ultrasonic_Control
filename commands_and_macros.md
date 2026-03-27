# Ultrasonic Commands & Macros Reference

## System Commands (COL + COL)
These are triggered by the dedicated CMD buttons on the transmitter or via specific frequency pairs.

| ID | Action | Frequency Pair (Hz) |
| :--- | :--- | :--- |
| **CMD_1** | Lock Screen | (20250, 20437) |
| **CMD_2** | Open Browser | (20250, 20625) |
| **CMD_3** | Volume Up | (20250, 20812) |
| **CMD_4** | Volume Down | (20437, 20625) |
| **CMD_5** | Screenshot | (20437, 20812) |
| **CMD_6** | Run Last String | (20625, 20812) |

## Instant Keystrokes (ROW + ROW)
These fire instantly — no START/END framing required. Dispatched via `xdotool key`.

| ID | Action | xdotool Key | Frequency Pair (Hz) |
| :--- | :--- | :--- | :--- |
| **KBD_UP** | Arrow Up | `Up` | (19125, 20062) |
| **KBD_DOWN** | Arrow Down | `Down` | (19312, 19500) |
| **KBD_LEFT** | Arrow Left | `Left` | (19312, 19687) |
| **KBD_RIGHT** | Arrow Right | `Right` | (19312, 19875) |
| **KBD_ENTER** | Enter | `Return` | (19312, 20062) |
| **KBD_ESC** | Escape | `Escape` | (19500, 19687) |
| **KBD_TAB** | Tab | `Tab` | (19500, 19875) |
| **KBD_COPY** | Ctrl+C | `ctrl+c` | (19500, 20062) |
| **KBD_PASTE** | Ctrl+V | `ctrl+v` | (19687, 19875) |
| **KBD_UNDO** | Ctrl+Z | `ctrl+z` | (19687, 20062) |
| **KBD_WIN** | Super/Win Key | `super` | (19875, 20062) |

## Dictionary Macros (STR Sequence)
These are character sequences that the receiver automatically expands upon receiving an `END` tone.

> **Note:** Macros are now dynamically managed via the receiver's **Macros** tab in the GUI.
> They are stored in `receiver/config.json` and can be added, edited, or deleted at runtime.

### Default Macros

| Code | Expansion | Use Case |
| :--- | :--- | :--- |
| **00** | `https://www.youtube.com\n` | Quick YouTube Launch |
| **01** | `sudo apt update\n` | System Update |
| **02** | `clear\n` | Clear Terminal |

### Hardware Dictionary Compression (Invisible)
The transmitter automatically compresses the 4 most common English words into 2-character escape codes to save ultrasonic bandwidth over the air.
- `/1` → ` THE `
- `/2` → ` AND `
- `/3` → ` TO `
- `/4` → ` OF `

## Control Tones (ROW + ROW)
Used for protocol overhead and state management.

| Name | Frequency Pair (Hz) | Function |
| :--- | :--- | :--- |
| **START** | (19125, 19312) | Begins a character string segment |
| **END** | (19125, 19500) | Finalizes string and triggers execution/macros |
| **SHIFT** | (19125, 19687) | Modifies the *next* character to the shifted set |
| **BACKSPACE** | (19125, 19875) | Deletes the last character from the current buffer |

## Reed-Solomon FEC
When **FEC** is enabled on the transmitter (🛡️ toggle):
- Each message is RS-encoded with **4 parity symbols**
- Parity is transmitted as **8 extra hex characters** (2 per parity byte)
- The receiver can automatically **correct up to 2 corrupted characters**
- If corruption exceeds 2 characters, the raw (uncorrected) data is used
- FEC status is logged in the receiver UI (green = corrected, red = uncorrectable)

---
## 🚀 Expansion Space (Available Slots)

### 1. Instant Keystroke / Control Slots (ROW + ROW)
We have 6 ROW frequencies, giving us **15** unique dual-tone combinations.
- **Used**: 15 / 15 (4 Control + 11 Keystrokes) — **FULL**
- To add more instant keys, we would need a 7th ROW frequency.

### 2. Dictionary Macros (STR Sequences)
Because macros are simply regular character strings (like "00" or "XY"), the space is virtually **unlimited**.
- **Default**: 3 (00, 01, 02)
- **Available**: **1,000+ combinations** (managed via GUI)

### 3. System Commands (COL + COL)
- **Used**: 6 / 6 — **FULL**
- To add more, we would need a 5th COL frequency.

---
*Note: The 6x4 Character Matrix handles all standard letters (A-Z) and numbers (0-9). Full symbol mappings can be found in `receiver/frequencies.py`.*
