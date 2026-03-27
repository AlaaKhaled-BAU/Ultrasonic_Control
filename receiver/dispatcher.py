"""
dispatcher.py — Maps decoded commands/strings to OS-level actions.

Target OS: Linux Mint (Cinnamon desktop).
Uses subprocess for system commands, pyautogui for typing strings.
"""

import subprocess
import logging
from typing import Optional

import pyautogui

from frequencies import KEYSTROKE_ACTIONS

logger = logging.getLogger(__name__)


class Dispatcher:
    """Executes OS actions from decoded ultrasonic commands."""

    def __init__(self) -> None:
        self.last_string: str = ""

    def handle_cmd(self, cmd_name: str) -> None:
        """Execute the OS action mapped to cmd_name.

        Args:
            cmd_name: One of CMD_1 through CMD_6.
        """
        logger.info(f"Dispatching command: {cmd_name}")

        try:
            if cmd_name == "CMD_1":
                self._lock_screen()
            elif cmd_name == "CMD_2":
                self._open_browser()
            elif cmd_name == "CMD_3":
                self._volume_up()
            elif cmd_name == "CMD_4":
                self._volume_down()
            elif cmd_name == "CMD_5":
                self._screenshot()
            elif cmd_name == "CMD_6":
                self._run_last_string()
            else:
                logger.warning(f"Unknown command: {cmd_name}")
        except Exception as e:
            logger.error(f"Command {cmd_name} failed: {e}")

    def handle_string(self, text: str) -> None:
        """Type the decoded string at the current cursor position.

        Args:
            text: The complete decoded string to type.
        """
        logger.info(f"Typing string: {text!r}")
        self.last_string = text
        try:
            pyautogui.typewrite(text, interval=0.05)
        except Exception as e:
            logger.error(f"Failed to type string: {e}")

    def handle_keystroke(self, kbd_name: str) -> None:
        """Execute an instant keyboard stroke via xdotool.

        Args:
            kbd_name: One of the KBD_* names from KEYSTROKE_PAIRS.
        """
        key_str = KEYSTROKE_ACTIONS.get(kbd_name)
        if not key_str:
            logger.warning(f"Unknown keystroke: {kbd_name}")
            return
        logger.info(f"Keystroke: {kbd_name} -> xdotool key {key_str}")
        try:
            subprocess.Popen(["xdotool", "key", key_str])
        except FileNotFoundError:
            logger.error("xdotool not found. Install with: sudo apt install xdotool")

    # ── Private command implementations ──

    def _lock_screen(self) -> None:
        """Lock the screen using Cinnamon screensaver."""
        try:
            subprocess.Popen(["cinnamon-screensaver-command", "--lock"])
        except FileNotFoundError:
            logger.warning("cinnamon-screensaver-command not found, "
                           "falling back to xdg-screensaver")
            subprocess.Popen(["xdg-screensaver", "lock"])

    def _open_browser(self) -> None:
        """Open the default web browser."""
        subprocess.Popen(["xdg-open", "https://www.google.com"])

    def _volume_up(self) -> None:
        """Increase system volume by 5%."""
        subprocess.Popen(["amixer", "-D", "pulse", "sset", "Master", "5%+"])

    def _volume_down(self) -> None:
        """Decrease system volume by 5%."""
        subprocess.Popen(["amixer", "-D", "pulse", "sset", "Master", "5%-"])

    def _screenshot(self) -> None:
        """Take a screenshot after 1 second delay."""
        try:
            subprocess.Popen(["scrot", "-d", "1"])
        except FileNotFoundError:
            logger.warning("scrot not found, falling back to gnome-screenshot")
            subprocess.Popen(["gnome-screenshot"])

    def _run_last_string(self) -> None:
        """Run the last received string as a terminal command."""
        if not self.last_string:
            logger.warning("CMD_6: no previous string to execute")
            return
        logger.info(f"Running terminal command: {self.last_string!r}")
        subprocess.Popen(self.last_string, shell=True)
