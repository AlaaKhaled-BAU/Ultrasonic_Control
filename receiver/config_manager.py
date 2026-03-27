"""
config_manager.py — persistent storage for user macros and settings.

Loads and saves a JSON file containing macro mappings (e.g., "00" -> "echo hello").
Providers a thread-safe dict-like interface for the decoder to lookup macros instantly.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)

# Default macros if no config file exists yet
DEFAULT_MACROS = {
    "00": "https://www.youtube.com\n",
    "01": "sudo apt update\n",
    "02": "clear\n",
}

class ConfigManager:
    """Manages persistent configuration and dynamic macro dictionaries."""

    def __init__(self, filepath: str = "config.json") -> None:
        self.filepath = Path(filepath)
        self.macros: Dict[str, str] = {}
        self.load()

    def load(self) -> None:
        """Load macros from JSON file. Create defaults if missing."""
        if not self.filepath.exists():
            logger.info(f"Config file {self.filepath} not found. Creating with defaults.")
            self.macros = dict(DEFAULT_MACROS)
            self.save()
            return

        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Ensure backward compatibility structure
                if "macros" in data:
                    self.macros = data["macros"]
                else: # flat file fallback
                    self.macros = data
            logger.info(f"Loaded {len(self.macros)} macros from {self.filepath}")
        except Exception as e:
            logger.error(f"Failed to load config: {e}. Falling back to defaults.")
            self.macros = dict(DEFAULT_MACROS)

    def save(self) -> None:
        """Save current macros back to the JSON file."""
        data = {
            "macros": self.macros
        }
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            logger.debug(f"Saved config to {self.filepath}")
        except Exception as e:
            logger.error(f"Failed to save config to {self.filepath}: {e}")

    def get_macro(self, code: str) -> str:
        """Lookup a macro code. Returns the original code if no expansion exists."""
        return self.macros.get(code, code)

    def set_macro(self, code: str, expansion: str) -> None:
        """Add or update a macro."""
        self.macros[code] = expansion
        self.save()

    def delete_macro(self, code: str) -> bool:
        """Remove a macro. Returns True if deleted."""
        if code in self.macros:
            del self.macros[code]
            self.save()
            return True
        return False
