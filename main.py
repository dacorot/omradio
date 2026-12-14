import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtGui import QGuiApplication

from backend import Backend
from theme import Theme


def main():
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Material")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("omradio")
    app.setApplicationVersion("0.2.0")
    app.setDesktopFileName("omradio")
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "share/omradio.svg")))
    QQuickStyle.setStyle("Material")
    engine = QQmlApplicationEngine()
    theme = Theme()
    backend = Backend()
    engine.rootContext().setContextProperty("theme", theme)
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "src/Main.qml")))
    if not engine.rootObjects():
        return 1
    backend.refreshStations()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
