"""Alle Tests parallel starten (kein Testmodul):

    python3 -m tests.parallel               alle Tests, so viele Prozesse wie Kerne
    python3 -m tests.parallel -j 2          zwei Prozesse
    python3 -m tests.parallel robot gyro    nur Tests, deren Modulname eines der Wörter enthält (z.B. test_robot, test_gyro)

Jeder Prozess holt sich die nächste Testmethode, sobald er frei ist (die langsamen Module zuerst, damit am Ende keiner allein
nachläuft). Die Tests sind dafür gebaut: sie schreiben nur in Temp-Ordner, benutzen zufällige Ports und warten nicht in echter Zeit
(Fahrcode-Tests mit tests.fakes.SimClock). Ausgabe: Anzahl, Dauer, bei Fehlern deren vollständige Meldung. Exit-Code 1 bei Fehlern.
`python3 -m unittest discover -s tests` (alles nacheinander) funktioniert weiter.
"""
import argparse
import importlib
import io
import multiprocessing
import os
import sys
import time
import unittest
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOW_FIRST = ("test_run_log", "test_vision", "test_recordings")     # nur die Reihenfolge: diese Module brauchen je Test am längsten


def test_ids(words: list[str]) -> list[str]:
    """Namen aller Testmethoden (tests.test_x.Klasse.methode), langsame Module zuerst."""
    loader = unittest.TestLoader()
    ids = []

    def walk(suite):
        for test in suite:
            if isinstance(test, unittest.TestSuite):
                walk(test)
            else:
                ids.append(test.id())
    paths = sorted((ROOT / "tests").glob("test_*.py"), key=lambda p: (p.stem not in SLOW_FIRST, p.stem))
    for path in paths:
        name = f"tests.{path.stem}"
        if words and not any(w in name for w in words):
            continue
        walk(loader.loadTestsFromModule(importlib.import_module(name)))
    return ids


def run_one(test_id: str) -> tuple[str, int, int, int, str, float]:
    """Im Arbeitsprozess: eine Testmethode. Ergebnis: (Name, gelaufen, Fehler, übersprungen, Meldungen, Sekunden)."""
    t0 = time.monotonic()
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName(test_id))
    bad = len(result.failures) + len(result.errors) + len(result.unexpectedSuccesses)
    text = "\n".join(f"{kind}: {test.id()}\n{trace}" for kind, items in (("FAIL", result.failures), ("ERROR", result.errors))
                     for test, trace in items)
    return test_id, result.testsRun, bad, len(result.skipped), text, time.monotonic() - t0


def _init_worker():
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Tests parallel starten")
    parser.add_argument("-j", type=int, default=os.cpu_count() or 2, help="Anzahl Prozesse (Standard: Kerne)")
    parser.add_argument("--slowest", type=int, default=5, help="so viele langsamste Tests anzeigen")
    parser.add_argument("words", nargs="*", help="nur Testmodule, deren Name eines dieser Wörter enthält")
    args = parser.parse_args(argv)
    _init_worker()
    ids = test_ids(args.words)
    if not ids:
        print("Keine Tests gefunden")
        return 1
    start = time.monotonic()
    ran = bad = skipped = 0
    times = []
    # spawn: frische Prozesse (die Kameratests starten selbst Prozesse, das geht aus diesen Arbeitsprozessen)
    with ProcessPoolExecutor(max(1, args.j), mp_context=multiprocessing.get_context("spawn"), initializer=_init_worker) as pool:
        for future in as_completed([pool.submit(run_one, i) for i in ids]):
            test_id, n, failed, skip, text, seconds = future.result()
            ran, bad, skipped = ran + n, bad + failed, skipped + skip
            times.append((seconds, test_id))
            if failed:
                print(text, flush=True)
    wall = time.monotonic() - start
    for seconds, test_id in sorted(times, reverse=True)[:args.slowest]:
        print(f"  {seconds:5.1f} s  {test_id}")
    print(f"{ran} Tests in {wall:.1f} s mit {args.j} Prozessen (nacheinander {sum(t for t, _ in times):.0f} s), "
          f"{skipped} übersprungen: {f'{bad} FEHLER' if bad else 'alle OK'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
