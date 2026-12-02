"""Aufzeichnungen (logs/*.cam, *.jsonl.gz) verschlüsselt ins Repo legen (media/), Schlüssel nur lokal.

    python3 -m tools.media_crypt upload            neue Dateien aus logs/ verschlüsseln nach media/ (git add macht der Hook)
    python3 -m tools.media_crypt list              was schon verschlüsselt liegt
    python3 -m tools.media_crypt decrypt [Name ...] [--out Ordner]   entschlüsseln (ohne Name: alles) nach logs/restored/
    python3 -m tools.media_crypt verify            alle Teile prüfen (Tags, Prüfsummen)

Verfahren: AES-256-GCM (authentifiziert), Schlüssel 256 Bit zufällig in config.MEDIA_KEY_FILE (außerhalb des Repos, Rechte 600).
Daraus per HKDF-SHA256 drei Teilschlüssel (Daten, Dateinamen, Manifest). Jede Datei wird in Teile zu MEDIA_CHUNK_MB zerlegt (GitHub
nimmt keine Dateien über 100 MB), jedes Teil mit eigenem Zufalls-Nonce verschlüsselt; Kopfdaten (Dateikennung, Teilnummer, Anzahl) stehen
als zugehörige Daten im Tag, ein vertauschtes, gelöschtes oder fremdes Teil fällt beim Entschlüsseln auf. Dateinamen im Repo sind
HMAC-Kennungen; Klartextnamen, Größen, Prüfsummen stehen nur im verschlüsselten Manifest. Sichtbar bleiben Anzahl und Größe der Teile.
Gesamtgröße von media/ höchstens MEDIA_LIMIT_GB (5): wird sie überschritten, lädt das Werkzeug nichts mehr dazu und meldet es.
SCHLÜSSEL SICHERN: ohne die Schlüsseldatei sind die Daten unwiederbringlich verloren (ein Backup ausdrücklich nicht im Repo!).
"""
import hashlib
import hmac
import json
import os
import struct
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

import config

LOG_DIR = config.PROJECT_DIR / "logs"
MAGIC = b"RCM1"
MANIFEST = "manifest.enc"
SUFFIXES = (".cam", ".jsonl.gz")


def load_key(create: bool = False) -> bytes:
    path = config.MEDIA_KEY_FILE
    if path.exists():
        key = bytes.fromhex(path.read_text().strip())
        if len(key) != 32:
            raise SystemExit(f"Schlüsseldatei {path} ist kaputt (nicht 32 Byte)")
        return key
    if not create:
        raise SystemExit(f"Schlüsseldatei {path} fehlt: die Daten sind ohne sie nicht lesbar")
    path.parent.mkdir(parents=True, exist_ok=True)
    key = os.urandom(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(key.hex() + "\n")
    print(f"NEUER SCHLÜSSEL in {path} angelegt (Rechte 600). Jetzt sichern, ohne ihn ist alles unlesbar!", file=sys.stderr)
    return key


def subkey(key: bytes, purpose: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"robocup-media/" + purpose).derive(key)


def file_id(key: bytes, name: str) -> str:
    return hmac.new(subkey(key, b"name"), name.encode(), hashlib.sha256).hexdigest()[:32]


def _aad(fid: str, index: int, total: int) -> bytes:
    return fid.encode() + struct.pack(">II", index, total)


def encrypt_blob(key: bytes, fid: str, index: int, total: int, data: bytes) -> bytes:
    nonce = os.urandom(12)
    return MAGIC + nonce + AESGCM(subkey(key, b"data")).encrypt(nonce, data, _aad(fid, index, total))


def decrypt_blob(key: bytes, fid: str, index: int, total: int, blob: bytes) -> bytes:
    if blob[:4] != MAGIC:
        raise ValueError("kein RCM1-Teil")
    return AESGCM(subkey(key, b"data")).decrypt(blob[4:16], blob[16:], _aad(fid, index, total))


def read_manifest(key: bytes) -> dict:
    path = config.MEDIA_DIR / MANIFEST
    if not path.exists():
        return {}
    blob = path.read_bytes()
    return json.loads(AESGCM(subkey(key, b"manifest")).decrypt(blob[4:16], blob[16:], b"manifest"))


def write_manifest(key: bytes, manifest: dict):
    nonce = os.urandom(12)
    data = json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode()
    (config.MEDIA_DIR / MANIFEST).write_bytes(MAGIC + nonce + AESGCM(subkey(key, b"manifest")).encrypt(nonce, data, b"manifest"))


def media_bytes() -> int:
    return sum(p.stat().st_size for p in config.MEDIA_DIR.glob("*.enc")) if config.MEDIA_DIR.exists() else 0


def candidates(manifest: dict, settle_s: float = 120.0) -> list[Path]:
    """Dateien in logs/, die noch nicht hochgeladen sind und seit settle_s nicht mehr beschrieben wurden (laufende Aufzeichnung)."""
    if not LOG_DIR.is_dir():
        return []                       # z.B. frischer Klon ohne logs/: nichts hochzuladen
    done = {v["name"] for v in manifest.values()}
    found = []
    for path in sorted(LOG_DIR.iterdir()):
        if path.is_file() and path.name.endswith(SUFFIXES) and path.name not in done:
            if time.time() - path.stat().st_mtime >= settle_s:
                found.append(path)
    return found


def upload() -> int:
    key = load_key(create=True)
    config.MEDIA_DIR.mkdir(exist_ok=True)
    manifest = read_manifest(key)
    limit = int(config.MEDIA_LIMIT_GB * 1024 ** 3)
    chunk = config.MEDIA_CHUNK_MB * 1024 ** 2
    done = 0
    for path in candidates(manifest):
        size = path.stat().st_size
        parts = max(1, -(-size // chunk))
        if media_bytes() + size + parts * 32 > limit:
            print(f"Limit {config.MEDIA_LIMIT_GB} GB erreicht: {path.name} und alle weiteren bleiben lokal", file=sys.stderr)
            break
        fid = file_id(key, path.name)
        sha = hashlib.sha256()
        with path.open("rb") as f:
            for index in range(parts):
                data = f.read(chunk)
                sha.update(data)
                (config.MEDIA_DIR / f"{fid}.{index:03d}.enc").write_bytes(encrypt_blob(key, fid, index, parts, data))
        manifest[fid] = {"name": path.name, "size": size, "parts": parts, "sha256": sha.hexdigest(), "t": int(path.stat().st_mtime)}
        write_manifest(key, manifest)           # nach jeder Datei: bei Abbruch bleibt alles Verschlüsselte auffindbar
        print(f"verschlüsselt: {path.name} ({size / 1e6:.1f} MB, {parts} Teile)")
        done += 1
    return done


def restore(fid: str, entry: dict, key: bytes, out: Path | None):
    """Teile entschlüsseln und gegen Größe und SHA-256 aus dem Manifest prüfen; out=None: nur prüfen, nichts schreiben."""
    sha, total = hashlib.sha256(), 0
    f = None
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        f = out.open("wb")
    try:
        for index in range(entry["parts"]):
            data = decrypt_blob(key, fid, index, entry["parts"], (config.MEDIA_DIR / f"{fid}.{index:03d}.enc").read_bytes())
            sha.update(data)
            total += len(data)
            if f:
                f.write(data)
    finally:
        if f:
            f.close()
    if sha.hexdigest() != entry["sha256"] or total != entry["size"]:
        raise ValueError(f"{entry['name']}: Prüfsumme stimmt nicht")


def main(argv: list[str]):
    cmd = argv[0] if argv else "upload"
    if cmd == "upload":
        n = upload()
        print(f"{n} neue Datei(en), media/ jetzt {media_bytes() / 1e6:.0f} MB von {config.MEDIA_LIMIT_GB * 1024:.0f} MB")
    elif cmd == "list":
        key = load_key()
        for fid, e in sorted(read_manifest(key).items(), key=lambda kv: kv[1]["name"]):
            print(f"{e['name']:36} {e['size'] / 1e6:8.1f} MB {e['parts']} Teile")
    elif cmd in ("decrypt", "verify"):
        key = load_key()
        out = LOG_DIR / "restored"
        names = [a for a in argv[1:] if not a.startswith("--")]
        if "--out" in argv:
            out = Path(argv[argv.index("--out") + 1])
            names = [n for n in names if n != str(out)]
        bad = 0
        for fid, e in sorted(read_manifest(key).items(), key=lambda kv: kv[1]["name"]):
            if names and e["name"] not in names:
                continue
            target = out / e["name"] if cmd == "decrypt" else None
            try:
                restore(fid, e, key, target)
                print(("entschlüsselt: " if cmd == "decrypt" else "ok: ") + e["name"])
            except Exception as err:
                bad += 1
                print(f"FEHLER {e['name']}: {err}", file=sys.stderr)
        raise SystemExit(1 if bad else 0)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
