"""Einstellungen: Kamera vorne (Orientierung) und die Kamera als Bewegungssinn (CAM_ASSIST)."""

# --- Kamera vorne (Orientierung), vision/ ---
# Camera Module v1 (OV5647, fester Fokus, ca. 54° x 41°). Zeigt bisher nur an, die Auswertung steuert noch nichts.
CAM_ENABLED = True
CAM_SIZE = (320, 240)       # Bildgröße für Auswertung und Webseite (Breite, Höhe)
CAM_FPS = 15                # Bilder pro Sekunde der Kamera
CAM_PUBLISH_S = 0.15        # höchstens so oft ein Bild an die Webseite (nur wenn ein Browser zuschaut)
CAM_JPEG_QUALITY = 70
CAM_ROTATE_180 = True       # Kamera ist kopfüber eingebaut: Bild um 180° drehen (macht der ISP, kostet nichts)
CAM_HFOV_DEG = 54.0         # horizontaler Bildwinkel (Winkel der Kanten zur Fahrtrichtung)
CAM_DARK_LEVEL = 25         # mittlere Helligkeit (0-255) darunter = zu dunkel, keine Kantensuche
CAM_LINE_GRAD_MIN = 4      # Boden/Wand-Linie: kleinster senkrechter Helligkeitssprung (an 100 eingezeichneten Bildern geeicht, 2026-12-06)
CAM_EDGE_GRAD_MIN = 5      # Wandkanten: kleinster waagerechter Helligkeitssprung
CAM_EDGE_SHARE = 0.35      # Wandkanten: so viel Anteil der Linie muss aus Sprüngen bestehen (Kanten dürfen schräg stehen)
CAM_EDGE_SLANT = 0.30      # Wandkanten: größte Schräge (Pixel in x je Bildzeile, 0,3 sind etwa 17 Grad)
CAM_BLUR_LAPVAR = 2.5      # darunter ist das Bild unscharf (Varianz des Laplace-Bildes): keine Linien und Kanten melden
CAM_LINE_TOL_PX = 3.0       # so weit darf ein Punkt von der Boden/Wand-Linie weg sein und zählt noch
CAM_LINE_MIN_SPAN = 0.25    # eine Linie muss so viel der Bildbreite überspannen
CAM_RECORD_MODE = "normal"   # Bilder im Lauf aufzeichnen: "debug" = Rohbilder in voller Auflösung, "normal" = wie CAM_SIZE, "aus"
CAM_DEBUG_SIZE = (2592, 1944)   # volle Auflösung vom Sensor (OV5647), im Modus "debug"
CAM_DEBUG_FPS = 1.0         # Bilder pro Sekunde im Modus "debug" (ca. 480 pro 8-Minuten-Lauf)
CAM_DEBUG_QUALITY = 92      # JPEG-Qualität im Modus "debug"
CAM_REC_FPS = 15.0          # Bilder pro Sekunde im Modus "normal"
CAM_REC_QUALITY = 90        # JPEG-Qualität im Modus "normal"
CAM_REC_CHECK_EVERY = 50    # alle so viele Bilder den freien Platz prüfen
CAM_REC_QUEUE_MAX = 3       # mehr Bilder warten aufs Schreiben: weitere werden verworfen (gezählt), die Fahrt hat Vorrang
CAM_RETRY_S = 2.0           # Kamera fehlt oder ist ausgefallen: so oft neu versuchen
CAM_HANG_S = 10.0           # Kamera-Prozess meldet sich so lange nicht (hängt): beenden und neu starten
CAM_START_S = 20.0          # so lange darf der Kamera-Prozess zum Starten brauchen (Interpreter, numpy, picamera2 laden)
CAM_REC_MIN_FREE_MB = 2000  # weniger Platz frei auf der Karte: nicht (mehr) aufzeichnen, Warnung
CAM_MOTION_MIN = 1.5        # mittlere Bildänderung (0-255) ab der "bewegt sich" gilt
# Kamera als Bewegungssinn (Plan plaene/kamera_fahrverhalten, Stufen S1-S3, Beschreibung in docs/projekt/sensoren.md)
CAM_ASSIST = 1              # 0 = aus (wie ohne Kamera, nichts neu aufgezeichnet), 1 = Prüfer läuft mit und meldet (Spur "bewegung_urteil"),
                            # 2 = "festgefahren" löst den vorhandenen Rückzug früher aus. 3 (neue Rückzugsarten) ist noch nicht gebaut
CAM_RATE_WINDOW_S = 0.2     # Fenster, über das die Raten (Encoder, Gyro, Kamera) für den Prüfer gemittelt werden
CAM_STALE_POLLS = 200       # so viele Abfragen in Folge ohne neue Probe: Kamera schweigt, Prüfer fängt neu an und behauptet nichts
CAM_PROBE_MAX = 64          # höchstens so viele Proben warten im Aufpasser (ältere fliegen raus)
CAM_PROBE_MAX_AGE_S = 0.5   # ältere Probe wird beim Abholen verworfen (z.B. nach Neustart vom Kamera-Prozess)
