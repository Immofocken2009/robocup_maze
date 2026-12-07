"""Einstellungen: Webseite, Netzwerk, Lüfter, Roboterprogramm (program/, main.py), verschlüsselte Aufzeichnungen."""
from pathlib import Path

from config.roboter import PROJECT_DIR

# --- Webseite ---
WEB_HOST = "0.0.0.0"        # 0.0.0.0 = auch von anderen Geräten im Netz erreichbar
WEB_PORT = 8000

# --- Netzwerk (Webseite, Reiter "Netzwerk") ---
NET_WIFI_PREFIX = "robocup-"    # WLAN-Verbindungen von der Seite heißen so, nur die löscht sie auch wieder
NET_WIFI_METRIC = 600           # Routenpriorität dieser Verbindungen, LAN hat 100 und gewinnt immer
NET_WIFI_POWERSAVE = 2          # WLAN-Energiesparen für diese Verbindungen: 2 = aus (NetworkManager: 0 Standard, 1 ignorieren, 3 an)
NET_QUERY_S = 15                # nmcli-Abfragen: so lange höchstens warten
NET_SCAN_S = 25                 # Netze suchen
NET_CONNECT_S = 30              # verbinden (nmcli -w)

# --- Lüfter (Fan-Anschluss vom Pi 5), eigene Regelung in hardware/fan.py ---
FAN_STEPS = [(45.0, 75), (52.0, 125), (60.0, 175), (68.0, 250)]   # ab °C -> Leistung (0-255)
FAN_HYST_C = 5.0            # erst so viel unter der Schwelle eine Stufe zurück
FAN_FULL_C = 75.0           # ab hier (und bei Lesefehler) volle Leistung
FAN_INTERVAL_S = 2.0        # so oft regeln
CPU_HOT_C = 75.0            # darüber Warnung auf der Webseite

# --- Roboterprogramm (main.py) ---
ROBOT_LINK_URL = f"ws://localhost:{WEB_PORT}/robot"   # dahin schickt main.py seine Daten
ROBOT_LINK_RETRY_S = 2.0    # Webseite nicht erreichbar: so oft neu versuchen
ROBOT_PUBLISH_S = 0.1       # höchstens so oft Daten an die Webseite schicken
IDLE_SENSOR_S = 0.3         # im Stand Sensoren so oft lesen (für die Anzeige)
HARDWARE_RETRY_S = 5.0      # Hardware antwortet nicht: so oft neu versuchen
RUN_ERROR_RETRIES = 2       # unerwarteter Fehler im Lauf (Programmfehler): so oft mit der Karte weiterfahren, dann Lauf beenden
HARDWARE_WAIT_S = 0.1       # im Lauf: antwortet ein Teil nicht (BrickPi3), so oft neu nachsehen bis es wieder da ist (Roboter wartet solange)
US_BLIND_RETRY_S = 0.5      # alle Ultraschallsensoren ohne Echo: so oft neu messen bis einer antwortet (Roboter steht solange)
US_RETRY_S = 1.0            # GPIO für den Ultraschall nicht nutzbar (lgpio-Fehler): so oft die Pins neu einrichten
BATTERY_LOW_V = 9.0         # darunter Warnung auf der Webseite
BATTERY_READ_S = 1.0        # Akkuspannung so oft lesen
SHUTDOWN_REC_WAIT_S = 3.0   # Beenden: so lange auf den Abschluss der Aufzeichnung warten (Motoren stehen dann schon; systemd beendet nach 5 s hart)

# --- Aufzeichnungen verschlüsselt ins Repo (tools/media_crypt.py, Entscheidung Projektinhaber 2026-12-01) ---
MEDIA_DIR = PROJECT_DIR / "media"                       # verschlüsselte Teile (im Repo, öffentlich, nur mit Schlüssel lesbar)
MEDIA_KEY_FILE = Path.home() / ".robocup_media.key"     # 256-Bit-Schlüssel, NUR lokal (nie ins Repo, Backup selbst machen!)
MEDIA_LIMIT_GB = 5.0                                    # so groß darf media/ höchstens werden (GitHub empfiehlt unter 1 GB, harte Grenze pro Datei 100 MB)
MEDIA_CHUNK_MB = 45                                     # Teile (GitHub warnt ab 50 MB, hart bei 100 MB pro Datei)
