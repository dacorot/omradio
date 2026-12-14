import re
from PySide6.QtCore import QObject, Property, Signal
from PySide6.QtGui import QColor


class Theme(QObject):
    changed = Signal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self._colors = {"selection": QColor("#3a3a3a"), "muted": QColor("#9a9a9a"), "lighter_background": QColor("#202020")}
        self._accent = QColor("#FFD60A")
        self._background = QColor("#161616")
        self._foreground = QColor("#f5f5f5")
        self._read()

    def _read(self):
        try:
            path = __import__("pathlib").Path.home() / ".local/state/omarchy/current/theme/colors.toml"
            for line in path.read_text().splitlines():
                match = re.match(r"\s*([\w-]+)\s*=\s*[\"']?(#[0-9a-fA-F]{6})", line)
                if not match:
                    continue
                color = QColor(match.group(2))
                key = match.group(1)
                if key == "accent": self._accent = color
                elif key in ("background", "bg"): self._background = color
                elif key == "foreground": self._foreground = color
                elif key in ("selection", "color1"): self._colors["selection"] = color
        except OSError:
            pass

    @Property(QColor, notify=changed)
    def accent(self): return self._accent

    @Property(QColor, notify=changed)
    def accentForeground(self): return QColor("black") if self._accent.lightness() > 150 else QColor("white")

    @Property(QColor, notify=changed)
    def background(self): return self._background

    @Property(QColor, notify=changed)
    def foreground(self): return self._foreground

    @Property(bool, notify=changed)
    def light(self): return self._background.lightness() > 150

    @Property(int, notify=changed)
    def radius(self): return 0

    @Property("QVariantMap", notify=changed)
    def colors(self): return self._colors
