"""Operazioni complete, condivise da riga di comando e app grafica."""
import contextlib
import datetime
import fcntl
import json
import plistlib
import re
import shutil
import tempfile
import time
from pathlib import Path

from .backup import APPS, CHAT_DB, BackupError, build_restore_set, disk_path, file_id, receive_filter
from .device import DeviceError
from .lang import t

DEFAULT_DIR = Path.home() / "ChatBackups"
FINDER_DIR = Path.home() / "Library/Application Support/MobileSync/Backup"
LOG = Path.home() / "Library/Logs/KeepMyChats.log"
NOTE = "riepilogo.json"  # dati riassuntivi accanto al backup

MARK = ".in-corso"  # presente solo finché il contenuto della cartella è incompleto


@contextlib.contextmanager
def unfinished(folder):
    """Segna la cartella come incompleta e la elimina se qualcosa va storto.

    Il file resta bloccato finché il processo è vivo: così, dopo un blocco o uno spegnimento
    improvviso, clean() riconosce ciò che è rimasto a metà.
    """
    try:
        with open(folder / MARK, "w") as f:
            with contextlib.suppress(OSError):  # alcuni dischi di rete non hanno i blocchi
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        (folder / MARK).unlink()
    except BaseException:
        discard(folder)
        raise


def discard(folder):
    """Elimina una cartella lasciando il segno per ultimo, nel caso ci si fermi a metà."""
    with contextlib.suppress(OSError):
        for p in folder.iterdir():
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p, ignore_errors=True)
            elif p.name != MARK:
                p.unlink()
    shutil.rmtree(folder, ignore_errors=True)


def clean(*folders):
    """Elimina i resti di operazioni interrotte. Tocca solo cartelle con il nostro segno e non più in uso."""
    for folder in folders:
        with contextlib.suppress(OSError):
            for mark in [*folder.glob(f"*/{MARK}"), *folder.glob(f"*/*/{MARK}")]:
                with contextlib.suppress(OSError):
                    if mark.parent.is_symlink() or time.time() - mark.stat().st_mtime < 10:
                        continue  # appena creata: forse non è ancora bloccata
                    with open(mark) as f:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        discard(mark.parent)


def write_log(what, device, client, error=None):
    """Registro dell'ultima operazione, solo sul Mac: passaggi e numeri, mai nomi o contenuti di file."""
    with contextlib.suppress(Exception):  # il registro non deve mai far fallire l'operazione
        _write_log(what, device, client, error)


def _write_log(what, device, client, error):
    lines = [f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {what}: {'errore: ' + str(error) if error else 'riuscito'}",
             f"iOS {device.values.get('ProductVersion')} {device.values.get('ProductType')}",
             f"salvati {client.received}, scartati {client.discarded}, "
             f"dichiarati {sum(map(len, client.ghosts.values()))}, non inviati dall'iPhone {len(client.remote_errors)}",
             *(f"  {name} x{n}" for name, n in client.steps[-400:])]
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text("\n".join(lines) + "\n")


@contextlib.contextmanager
def session(what, device, client):
    """Chiude il collegamento e annota com'è andata."""
    try:
        yield
        write_log(what, device, client)
    except BaseException as e:
        write_log(what, device, client, e or type(e).__name__)
        raise
    finally:
        client.ch.close()


class Reporter:
    def phase(self, key, text):
        pass

    def progress(self, pct):
        pass

    def note(self, text):
        pass


def has_chats(root, app):
    return disk_path(root, file_id(app.domain, CHAT_DB)).is_file()


def folder_size(path):
    return sum(p.stat().st_size for p in Path(path).rglob("*") if p.is_file())


def backup(device, app, folder, ui, full=False, safety=False):
    name = re.sub(r"[/:\0]", "_", device.values.get("DeviceName", "iPhone")).lstrip(".")
    parent = Path(folder) / f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{name}"
    root = parent / device.udid
    root.mkdir(parents=True)
    with unfinished(parent):
        parent.chmod(0o700)
        (root / "Info.plist").write_bytes(plistlib.dumps(device.info_plist()))
        ui.phase("copia" if safety else "backup",
                 t("Copia di sicurezza di {name}" if safety else "Backup di {name}", name=device.values.get("DeviceName")))
        client = device.backup2(parent, None if full else receive_filter(app), ui.progress)
        with session("backup", device, client):
            client.backup()
        for e in client.remote_errors[:5]:
            ui.note(t("Avviso dall'iPhone: {text}", text=e))
        if not has_chats(root, app):
            raise BackupError(t("backup terminato ma senza chat di {app}: apri {app} sull'iPhone e controlla che le chat "
                                "ci siano, poi riprova", app=app.name))
        note = {"size": folder_size(root), "files": client.received, "discarded": client.discarded,
                "safety": safety, "full": full}
        (parent / NOTE).write_text(json.dumps(note))
    return root


def preflight(device, app, origin_ios):
    """Problemi che impediscono il ripristino su questo telefono."""
    name, problems = device.values.get("DeviceName"), []
    if not device.app(app.bundle):
        problems.append(t("installa {app} su «{name}» e accedi con lo stesso numero", app=app.name, name=name))
    if device.find_my_enabled:
        problems.append(t("disattiva «Trova il mio iPhone» su «{name}»: potrai riattivarlo alla fine", name=name))
    if tuple(int(x) for x in (origin_ios or "0").split(".")) > device.ios:
        problems.append(t("aggiorna «{name}»: ha iOS {ios}, le chat vengono da iOS {origin}", name=name,
                          ios=device.values["ProductVersion"], origin=origin_ios))
    return problems


def restore(source, device, app, folder, ui, safety=True):
    problems = preflight(device, app, source.manifest.get("Lockdown", {}).get("ProductVersion"))
    if problems:
        raise DeviceError("; ".join(problems))
    if not has_chats(source.root, app):
        raise BackupError(t("nessuna chat di {app} in questo backup", app=app.name))
    saved = None
    if safety:
        try:
            saved = backup(device, app, folder, ui, safety=True)
        except BackupError as e:
            raise BackupError(t("copia di sicurezza non riuscita, il telefono non è stato modificato: {error}",
                                error=e)) from e
    ui.phase("prepara", t("Preparo i dati da ripristinare"))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    # Accanto al backup i file vengono collegati invece che copiati; se la cartella
    # non è scrivibile (backup del Finder) si usa quella dei backup.
    try:
        work = Path(tempfile.mkdtemp(prefix=".ripristino-", dir=source.root.parent))
    except OSError:
        work = Path(tempfile.mkdtemp(prefix=".ripristino-", dir=folder))
    with unfinished(work):
        stats = build_restore_set(source, work / device.udid, app, device.info_plist(), device.values)
        if stats["missing"]:
            ui.note(t("File elencati ma assenti nel backup, saltati: {n}", n=stats["missing"]))
        ui.phase("ripristino", t("Scrivo le chat su {name}", name=device.values.get("DeviceName")))
        client = device.backup2(work, None, ui.progress)
        with session("ripristino", device, client):
            client.restore(device.udid)
    discard(work)
    return {**stats, "safety": str(saved) if saved else None}


def _describe(root, origin):
    info, manifest, status, note = {}, {}, {}, {}
    for name, into in (("Info.plist", info), ("Manifest.plist", manifest), ("Status.plist", status)):
        with contextlib.suppress(OSError, ValueError):
            into.update(plistlib.loads((root / name).read_bytes()))
    with contextlib.suppress(OSError, ValueError):
        note = json.loads((root.parent / NOTE).read_text())
    date = info.get("Last Backup Date")
    return {"path": str(root), "container": str(root.parent if note else root), "origin": origin,
            "device": info.get("Device Name") or "iPhone", "model": info.get("Product Type"),
            "ios": info.get("Product Version"), "size": note.get("size"), "safety": note.get("safety", False),
            "date": date.replace(tzinfo=datetime.timezone.utc).timestamp() if date else root.stat().st_mtime,
            "encrypted": bool(manifest.get("IsEncrypted")), "complete": status.get("SnapshotState") == "finished",
            "apps": [k for k, app in APPS.items() if has_chats(root, app)]}


def history(folder, extra=(), finder=FINDER_DIR):
    """Backup utilizzabili: quelli dell'app, quelli del Finder e quelli importati."""
    found, blocked = {}, False
    for base, origin in ((Path(folder), "app"), (Path(finder), "finder")):
        try:
            entries = [p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")]
        except FileNotFoundError:
            continue
        except PermissionError:
            blocked = blocked or origin == "finder"
            continue
        for p in entries:
            for root in [p, *(q for q in p.iterdir() if q.is_dir())] if origin == "app" else [p]:
                if (root / "Manifest.db").is_file():
                    found[str(root)] = _describe(root, origin)
    for p in extra:
        root = locate(p)
        if root and str(root) not in found:
            found[str(root)] = _describe(root, "importato")
    items = sorted((x for x in found.values() if x["apps"]), key=lambda x: -x["date"])
    return {"backups": items, "finder_blocked": blocked}


def locate(path):
    """Cartella del backup a partire da quella scelta dall'utente (se stessa o un livello sotto)."""
    path = Path(path)
    with contextlib.suppress(OSError):
        for root in [path, *(q for q in path.iterdir() if q.is_dir())]:
            if (root / "Manifest.db").is_file():
                return root
    return None
