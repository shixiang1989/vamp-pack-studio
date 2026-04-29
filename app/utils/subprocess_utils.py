from __future__ import annotations

import os
import platform
import subprocess
from typing import Any


def _windows_startupinfo() -> subprocess.STARTUPINFO | None:
    if platform.system() != 'Windows':
        return None
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = 0
    return startupinfo


def popen_kwargs() -> dict[str, Any]:
    """Return kwargs that suppress console windows on Windows.

    Safe to unpack into subprocess.Popen(...).
    """
    if platform.system() != 'Windows':
        return {}

    kwargs: dict[str, Any] = {
        'startupinfo': _windows_startupinfo(),
    }

    creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    if creationflags:
        kwargs['creationflags'] = creationflags

    return kwargs


def run_kwargs() -> dict[str, Any]:
    """Return kwargs that suppress console windows on Windows.

    Safe to unpack into subprocess.run(...).
    """
    return popen_kwargs()


def qprocess_hide_console(process) -> None:
    """Best-effort suppression of the extra console window for QProcess on Windows."""
    if platform.system() != 'Windows':
        return

    modifier = getattr(process, 'setCreateProcessArgumentsModifier', None)
    if modifier is None:
        return

    def _apply(args) -> None:
        args.flags |= 0x08000000  # CREATE_NO_WINDOW
        if hasattr(args, 'startupInfo') and args.startupInfo is not None:
            args.startupInfo.dwFlags |= 0x00000001  # STARTF_USESHOWWINDOW
            args.startupInfo.wShowWindow = 0

    modifier(_apply)
