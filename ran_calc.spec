# PyInstaller spec for the RAN Calculator (NR / LTE).
#
# Build with:
#   Windows: .venv\Scripts\python.exe -m PyInstaller ran_calc.spec --noconfirm
#   Linux:   tools/build_linux_portable.sh (see README.md)
#
# Produces dist\RanCalc.exe (Windows) / dist/RanCalc (Linux) as a single
# standalone file.
import os
import sys

block_cipher = None

a = Analysis(
    ["app/main.py"],
    pathex=["."],
    binaries=[],
    datas=[
        ("app/data/bands_fr1.json", "app/data"),
        ("app/data/bands_fr2.json", "app/data"),
        ("app/data/bands_ntn.json", "app/data"),
        ("app/data/band_notes.json", "app/data"),
        ("app/data/arfcn_steps.json", "app/data"),
        ("app/data/gscn_steps.json", "app/data"),
        ("app/data/lte_bands.json", "app/data"),
        ("app/data/lte_band_notes.json", "app/data"),
        ("app/data/lte_earfcn.json", "app/data"),
        ("app/assets/icon.png", "app/assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

if sys.platform.startswith("linux"):
    # Don't bundle *build host* system libraries (anything PyInstaller's
    # dependency scanner resolved via the build machine's own ldconfig,
    # rather than from our pinned PySide6/shiboken6 wheels or the Python
    # interpreter itself). On a fresh/bleeding-edge build host these can
    # require a far newer glibc than PySide6/Qt actually need (observed:
    # libstdc++.so.6 plus ~100 transitively-pulled libs - GTK3, X11, cairo,
    # pango, dbus, kerberos, systemd, OpenSSL, etc., reportedly needed via
    # Qt's optional GTK3 theming/Wayland platform plugins - requiring up to
    # GLIBC_2.43, even though PySide6/shiboken6 themselves only need
    # GLIBCXX_3.4.29 / glibc 2.34, matching any glibc 2.34+ distro, e.g.
    # Ubuntu 22.04's own GCC 11 runtime). Excluding them here makes the app
    # use the *target* system's own (compatible) copies at runtime instead
    # of ones hard-baked in from the build host - the same libraries any
    # Linux desktop already relies on for every other GTK/Qt app installed
    # via its package manager (see docs/README-dist.txt for the requirement
    # list this produces).
    _kept_prefixes = ("PySide6/", "shiboken6/", "lib-dynload/")

    def _is_kept_linux_binary(dest_name):
        base = os.path.basename(dest_name)
        return dest_name.startswith(_kept_prefixes) or base.startswith("libpython")

    a.binaries = [entry for entry in a.binaries if _is_kept_linux_binary(entry[0])]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="RanCalc",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # PyInstaller can embed an icon only on Windows and macOS; Linux uses the
    # bundled icon.png as the window icon (app/main.py).
    icon="app/assets/icon.ico" if sys.platform in ("win32", "darwin") else None,
)
