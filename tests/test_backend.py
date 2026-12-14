import os
import tempfile
import unittest

from PySide6.QtCore import QCoreApplication, QUrl

from backend import Backend, clean_name, folder_for


class BackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_has_medellin_station_and_can_play_selection(self):
        backend = Backend()
        estrella = next(station for station in backend.stations if "Estrella" in station["name"])
        self.assertEqual(estrella["city"], "Medellín")
        backend.selectStation(0)
        self.assertTrue(backend.streamUrl.isValid())

    def test_favorites_are_persisted(self):
        with tempfile.TemporaryDirectory() as config:
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = config
            try:
                backend = Backend()
                backend.toggleFavorite(0)
                again = Backend()
                self.assertTrue(again.stations[0]["favorite"])
            finally:
                if old is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = old

    def test_can_add_stream(self):
        backend = Backend()
        before = len(backend.stations)
        backend.addStation("Mi emisora", QUrl("https://example.com/radio.mp3"))
        self.assertEqual(len(backend.stations), before + 1)

    def test_antioquia_folder_keeps_valle_cities_separate(self):
        self.assertEqual(folder_for("Medellín", "Antioquia"), "Medellín")
        self.assertEqual(folder_for("Envigado", "Antioquia"), "Medellín")
        self.assertEqual(folder_for("Caldas", "Antioquia"), "Medellín")
        self.assertEqual(folder_for("Rionegro", "Antioquia"), "Antioquia")
        self.assertEqual(folder_for("Bogotá", "Cundinamarca"), "Colombia")
        self.assertEqual(folder_for("Barranquilla", "Atlántico"), "Colombia")

    def test_names_are_normalized(self):
        self.assertEqual(clean_name("  ESTRELLA   ESTEREO 104.3 FM "), "Estrella Estéreo 104.3 FM")


if __name__ == "__main__":
    unittest.main()
