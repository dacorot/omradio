import json
import os
import tempfile
import unicodedata
import re
from pathlib import Path
from urllib.parse import urlencode

from PySide6.QtCore import QObject, Property, QUrl, Signal, Slot
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest


VALLE_DE_ABURRA = {"medellin", "bello", "barbosa", "girardota", "copacabana", "envigado", "itagui", "sabaneta", "la estrella", "caldas"}
ALLOWED_CITIES = {"bogota", "barranquilla"} | VALLE_DE_ABURRA


def normalized(value):
    return "".join(character for character in unicodedata.normalize("NFD", value.casefold()) if unicodedata.category(character) != "Mn")


def clean_name(value):
    name = re.sub(r"\s+", " ", str(value or "")).strip(" -–—")
    if name.isupper() or name.islower():
        name = name.title()
    replacements = {"Fm": "FM", "Am": "AM", "Hd": "HD", "Medellin": "Medellín", "Bogota": "Bogotá", "Estereo": "Estéreo"}
    for old, new in replacements.items():
        name = re.sub(rf"\b{old}\b", new, name, flags=re.IGNORECASE)
    return name


def name_key(value):
    return re.sub(r"[^a-z0-9]", "", normalized(value))


def folder_for(city, department):
    if normalized(department) == "antioquia" and normalized(city) not in VALLE_DE_ABURRA:
        return "Antioquia"
    return city


def make_station(name, url, tag, city, favorite=False, folder=None):
    return {"name": clean_name(name), "url": url, "tag": tag, "city": city, "folder": folder or city, "favorite": favorite}


class Backend(QObject):
    stationsChanged = Signal()
    selectedIndexChanged = Signal()
    loadingChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_index = 0
        self._loading = False
        self._pending = 0
        self._remote_seen = set()
        self._network = QNetworkAccessManager(self)
        self._favorites_path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "omradio" / "favorites.json"
        self._favorite_urls = self._load_favorites()
        self._stations = [
            make_station("Estrella Estéreo 104.3", "http://audio.estrellacolombia.com:8006/", "104.3 FM", "Medellín", folder="Medellín"),
            make_station("Radio Paradise", "https://stream.radioparadise.com/mp3-192", "Eclectic mix", "Internacional"),
            make_station("Groove Salad", "https://ice1.somafm.com/groovesalad-128-mp3", "SomaFM · chill", "Internacional"),
            make_station("Secret Agent", "https://ice1.somafm.com/secretagent-128-mp3", "SomaFM · downtempo", "Internacional"),
            make_station("Lush", "https://ice1.somafm.com/lush-128-mp3", "SomaFM · dreamy", "Internacional"),
            make_station("Drone Zone", "https://ice1.somafm.com/dronezone-128-mp3", "SomaFM · ambient", "Internacional"),
        ]
        self._apply_favorites()

    def _load_favorites(self):
        try:
            return set(json.loads(self._favorites_path.read_text()).get("urls", []))
        except (OSError, ValueError, AttributeError):
            return set()

    def _save_favorites(self):
        self._favorites_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix="favorites-", dir=self._favorites_path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                json.dump({"urls": sorted(self._favorite_urls)}, output)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self._favorites_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def _apply_favorites(self):
        for station in self._stations:
            station["favorite"] = station["url"] in self._favorite_urls

    def _sort_stations(self):
        self._stations.sort(key=lambda station: (station["folder"].casefold(), not station["favorite"], station["name"].casefold()))

    @Property("QVariantList", notify=stationsChanged)
    def stations(self):
        return self._stations

    @Property(int, notify=selectedIndexChanged)
    def selectedIndex(self):
        return self._selected_index

    @Property(str, notify=selectedIndexChanged)
    def stationName(self):
        return self._stations[self._selected_index]["name"] if self._stations else ""

    @Property(QUrl, notify=selectedIndexChanged)
    def streamUrl(self):
        return QUrl(self._stations[self._selected_index]["url"]) if self._stations else QUrl()

    @Property(bool, notify=loadingChanged)
    def loading(self):
        return self._loading

    @Slot(int)
    def selectStation(self, index):
        if 0 <= index < len(self._stations) and index != self._selected_index:
            self._selected_index = index
            self.selectedIndexChanged.emit()

    @Slot(str, QUrl)
    def addStation(self, name, url):
        name = name.strip()
        if not name or not url.isValid() or not url.scheme():
            return
        self._stations.append(make_station(name, url.toString(), "Custom stream", "Personalizadas", folder="Personalizadas"))
        self._sort_stations()
        self.stationsChanged.emit()

    @Slot(int)
    def toggleFavorite(self, index):
        if not 0 <= index < len(self._stations):
            return
        station = self._stations[index]
        station["favorite"] = not station["favorite"]
        if station["favorite"]:
            self._favorite_urls.add(station["url"])
        else:
            self._favorite_urls.discard(station["url"])
        self._save_favorites()
        self.stationsChanged.emit()

    @Slot()
    def refreshStations(self):
        if self._loading:
            return
        self._loading = True
        self._pending = 2
        self.loadingChanged.emit()
        for city in (None, "Medellin"):
            params = {"countrycode": "CO", "hidebroken": "true", "limit": "1000", "order": "clickcount", "reverse": "true"}
            if city:
                params["city"] = city
            request = QNetworkRequest(QUrl("https://de1.api.radio-browser.info/json/stations/search?" + urlencode(params)))
            reply = self._network.get(request)
            reply.finished.connect(lambda reply=reply: self._received(reply))

    def _received(self, reply):
        if reply.error() == QNetworkReply.NetworkError.NoError:
            try:
                for item in json.loads(bytes(reply.readAll())):
                    name = clean_name(item.get("name", ""))
                    stream = (item.get("url_resolved") or item.get("url") or "").strip()
                    if not name or not stream or any(station["url"] == stream or name_key(station["name"]) == name_key(name) for station in self._stations):
                        continue
                    city = (item.get("city") or item.get("state") or "Colombia").strip()
                    department = (item.get("state") or "").strip()
                    city_key = normalized(city)
                    department_key = normalized(department)
                    if department_key == "antioquia":
                        folder = folder_for(city, department)
                    elif city_key in {"bogota", "barranquilla"}:
                        folder = "Bogotá" if city_key == "bogota" else "Barranquilla"
                    else:
                        continue
                    if stream in self._remote_seen:
                        continue
                    self._remote_seen.add(stream)
                    self._stations.append(make_station(name, stream, "Radio Browser", city, stream in self._favorite_urls, folder))
            except (ValueError, TypeError):
                pass
        reply.deleteLater()
        self._pending -= 1
        if self._pending:
            return
        self._sort_stations()
        self._selected_index = 0
        self._remote_seen.clear()
        self._loading = False
        self.stationsChanged.emit()
        self.selectedIndexChanged.emit()
        self.loadingChanged.emit()
