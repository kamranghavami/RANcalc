"""Application entry point.

Run with:
    python -m app.main
"""
import importlib.util
import os
import sys
from pathlib import Path


def _ensure_qt_plugin_path() -> None:
    """Work around a Qt bug that breaks plugin discovery when the install
    path contains a comma (e.g. a corporate "OneDrive - Company, Inc" folder).

    Qt's internal QSettings/qt.conf-based path resolution uses the INI file
    format, which treats an unquoted comma in a value as a *list* separator.
    When the PySide6 install path contains a comma, Qt silently truncates it
    to the text before the first comma and then fails to find the plugins
    directory (QLibraryInfo.path(PluginsPath) returns a mangled path).
    Setting QT_PLUGIN_PATH explicitly bypasses that lookup entirely.
    """
    if os.environ.get("QT_PLUGIN_PATH"):
        return
    spec = importlib.util.find_spec("PySide6")
    if spec is None or not spec.submodule_search_locations:
        return
    package_dir = Path(next(iter(spec.submodule_search_locations)))
    plugins_dir = package_dir / "plugins"
    if plugins_dir.is_dir():
        os.environ["QT_PLUGIN_PATH"] = str(plugins_dir)


_ensure_qt_plugin_path()

from PySide6.QtGui import QIcon  # noqa: E402 (must follow the workaround above)
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.gui.main_window import MainWindow  # noqa: E402


def _icon_path() -> Path:
    """Locate the app icon, whether running from source or a PyInstaller bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    base_dir = Path(meipass) if meipass else Path(__file__).resolve().parent
    return base_dir / "assets" / "icon.png"


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RAN Calculator")
    app.setWindowIcon(QIcon(str(_icon_path())))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
