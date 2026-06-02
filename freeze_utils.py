"""
freeze_utils.py — Freeze-aware path utilities

All path resolution that differs between development and PyInstaller-frozen
environments goes here. Every other module imports from this single source.

Usage:
    from freeze_utils import is_frozen, get_bundle_dir, get_data_dir

    bundle = get_bundle_dir()      # read-only assets: templates, static, tesseract
    writable = get_data_dir('uploads')  # runtime writable directories
"""

import os
import sys


def is_frozen() -> bool:
    """Return True if running inside a PyInstaller bundle."""
    return getattr(sys, 'frozen', False)


def get_bundle_dir() -> str:
    """
    Directory containing read-only bundled assets.

    Dev mode:  the project root (where this file lives).
    Frozen:    sys._MEIPASS — the _internal/ directory extracted by PyInstaller.
               This is where templates/, static/, and tesseract/ are placed.
    """
    if is_frozen():
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def get_app_root() -> str:
    """
    The application installation root.

    Dev mode:  same as bundle dir.
    Frozen:    directory that contains imgpdf2word.exe (the install folder).
    """
    if is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_data_dir(subdir: str = None) -> str:
    """
    Writable data directory for uploads, outputs, etc.

    Dev mode:  project-relative (./uploads, ./outputs).
    Frozen:    %APPDATA%/imgpdf2word/<subdir> — always user-writable,
               even when the app is installed under Program Files.

    Creates the directory tree if it doesn't exist.
    """
    if is_frozen():
        base = os.path.join(
            os.environ.get('APPDATA', os.path.expanduser('~')),
            'imgpdf2word'
        )
    else:
        base = os.path.dirname(os.path.abspath(__file__))

    if subdir:
        base = os.path.join(base, subdir)

    os.makedirs(base, exist_ok=True)
    return base
