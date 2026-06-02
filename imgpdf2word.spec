# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for imgpdf2word.

Build command:
    pyinstaller imgpdf2word.spec --clean --noconfirm

Output:
    dist/imgpdf2word/imgpdf2word.exe  (launcher)
    dist/imgpdf2word/_internal/       (all bundled assets)
"""

import sys
from pathlib import Path

block_cipher = None

# SPECPATH is the directory containing this .spec file
SPEC_DIR = Path(SPECPATH).resolve()

# --- Tesseract data files ---
# Only bundle tesseract.exe + tessdata/ (NOT .dll files).
# DLLs are auto-collected by PyInstaller's binary analysis → placed in _internal/ root.
# This avoids ~127MB duplication (libtesseract-5.dll + libicudt75.dll appearing twice).
tesseract_datas = []
tesseract_dir = SPEC_DIR / 'tesseract'
if tesseract_dir.is_dir() and (tesseract_dir / 'tesseract.exe').exists():
    for root, dirs, files in os.walk(str(tesseract_dir)):
        rel_dir = os.path.relpath(root, str(tesseract_dir))
        dest_dir = os.path.join('tesseract', rel_dir)
        for f in files:
            # Skip DLLs — PyInstaller collects them from binary analysis
            if f.lower().endswith('.dll'):
                continue
            src = os.path.join(root, f)
            tesseract_datas.append((src, dest_dir))
    print(f"[spec] Bundling Tesseract ({len(tesseract_datas)} files, DLLs excluded) from: {tesseract_dir}")
else:
    print(f"[spec] WARNING: tesseract/tesseract.exe not found — OCR will not work in frozen build")
    print(f"           Run the Tesseract installer and copy files to: {tesseract_dir}")

a = Analysis(
    ['app.py'],
    pathex=[str(SPEC_DIR)],
    binaries=[],
    datas=[
        (str(SPEC_DIR / 'templates'), 'templates'),
        (str(SPEC_DIR / 'static'), 'static'),
    ] + tesseract_datas,
    hiddenimports=[
        # PyMuPDF
        'fitz',
        # Pillow
        'PIL', 'PIL.Image', 'PIL.ImageEnhance', 'PIL.ImageFilter',
        # pdf2docx
        'pdf2docx', 'pdf2docx.converter',
        # pytesseract
        'pytesseract',
        # python-docx
        'docx', 'docx.document', 'docx.shared', 'docx.enum',
        # numpy (PyMuPDF / opencv dependency)
        'numpy', 'numpy.core',
        # opencv (pdf2image dependency — may still be pulled in)
        'cv2',
        # lxml (pdf2docx dependency)
        'lxml', 'lxml.etree',
        # fonttools
        'fonttools',
        # Flask + Jinja2
        'jinja2.ext',
        # CLI utilities
        'click', 'fire', 'termcolor', 'colorama',
        'packaging', 'markupsafe',
        # Standard library modules that may be missed
        'json', 'uuid', 'shutil', 'logging',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'unittest', 'test', 'pydoc',
        'distutils', 'setuptools', 'pip',
        'xmlrpc',
        'pkg_resources', 'lib2to3',
        'venv', 'ensurepip',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='imgpdf2word',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                    # UPX can corrupt .pyd files
    console=True,                 # Show console for server status display
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='imgpdf2word',           # Output directory → dist/imgpdf2word/
)
