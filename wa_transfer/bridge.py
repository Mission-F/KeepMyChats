"""Canale fra l'app grafica e il motore: una riga JSON per messaggio.

La prima riga su stdin è la richiesta (così le password non passano dagli argomenti,
visibili agli altri processi). Su stdout escono eventi e, per ultimo, "result" o "error".
"""
import json
import shutil
import signal
import sys
import tempfile
from pathlib import Path

from . import jobs
from .backup import APPS, Backup, BackupError, PasswordError, open_chat_db
from .device import Device, DeviceError, list_devices
from .export import Chats, export, find_media
from .lang import t


def emit(event, **data):
    sys.stdout.write(json.dumps({"event": event, **data}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


class Events(jobs.Reporter):
    last = -1

    def phase(self, key, text):
        self.last = -1
        emit("phase", key=key, text=text)

    def progress(self, pct):
        if int(pct * 10) != self.last:
            self.last = int(pct * 10)
            emit("progress", value=max(0, min(100, pct)))

    def note(self, text):
        emit("note", text=text)


def devices(req):
    out = []
    for udid in list_devices():
        try:
            d = Device(udid)
        except (DeviceError, OSError) as e:
            out.append({"udid": udid, "name": "iPhone", "error": str(e)})
            continue
        try:
            apps = {}
            for key, app in APPS.items():
                info = d.app(app.bundle)
                if info:
                    apps[key] = info.get("CFBundleShortVersionString") or "?"
            out.append({"udid": udid, "name": d.values.get("DeviceName", "iPhone"), "model": d.values.get("ProductType"),
                        "ios": d.values.get("ProductVersion"), "apps": apps, "encrypted": d.encrypts_backups,
                        "find_my": d.find_my_enabled})
        except (DeviceError, OSError) as e:
            out.append({"udid": udid, "name": d.values.get("DeviceName", "iPhone"), "error": str(e)})
        finally:
            d.close()
    return {"devices": out}


def history(req):
    extra = [Path(p).parent for p in req.get("extra", [])]
    jobs.clean(Path(req["folder"]), jobs.FINDER_DIR, *extra)
    return jobs.history(req["folder"], req.get("extra", []))


def locate(req):
    root = jobs.locate(req["path"])
    if not root or not any(jobs.has_chats(root, a) for a in APPS.values()):
        raise BackupError(t("in questa cartella non c'è un backup iPhone con chat di WhatsApp"))
    return {"path": str(root)}


def backup(req):
    return {"path": str(jobs.backup(Device(req["udid"]), APPS[req["app"]], req["folder"], Events(),
                                    full=req.get("full", False)))}


def restore(req):
    with Backup(req["path"], req.get("password")) as source:
        return jobs.restore(source, Device(req["udid"]), APPS[req["app"]], req["folder"], Events(), req["safety"])


def transfer(req):
    app, origin = APPS[req["app"]], Device(req["from"])
    # Meglio scoprire subito un problema che dopo un'ora di backup.
    problems = jobs.preflight(Device(req["udid"]), app, origin.values["ProductVersion"])
    if problems:
        raise DeviceError("; ".join(problems))
    root = jobs.backup(origin, app, req["folder"], Events())
    emit("saved", path=str(root))
    return {**restore({**req, "path": str(root)}), "path": str(root)}


def export_chats(req):
    out = Path(req["out"])
    ui = Events()
    ui.phase("esporta", t("Esporto le chat"))
    created = not out.exists()
    try:
        with Backup(req["path"], req.get("password")) as source:
            totals = export(source, APPS[req["app"]], out, req.get("chats"), req.get("since"), req.get("until"),
                            ui.progress, **req.get("options", {}))
    except BaseException:
        if created:
            shutil.rmtree(out, ignore_errors=True)
        raise
    return {**totals, "out": str(out)}


def view(req):
    """Resta aperto e risponde alle domande dell'anteprima, una per riga."""
    app = APPS[req["app"]]
    with Backup(req["path"], req.get("password")) as source, open_chat_db(source, app) as db, \
            tempfile.TemporaryDirectory(prefix="wa-transfer-") as tmp:
        store = Chats(db)
        emit("ready", chats=store.chats)
        for line in sys.stdin:
            ask = json.loads(line)
            if ask["cmd"] == "messages":
                reply = {"messages": store.messages(**ask["query"])}
            else:  # file: copia temporanea, l'originale nel backup non viene mai aperto da altre app
                rel, row = ask["path"], find_media(source, app, ask["path"])
                target = Path(tmp) / (rel or "").lstrip("/")
                ok = row and (target.exists() or source.extract(*row, target))
                reply = {"file": str(target) if ok else None}
            emit("reply", id=ask["id"], **reply)
    return {}


COMMANDS = {"devices": devices, "history": history, "locate": locate, "backup": backup, "restore": restore,
            "transfer": transfer, "export": export_chats, "view": view}


def stop(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)  # un secondo segnale non deve fermare la pulizia
    sys.exit(1)


def main():
    signal.signal(signal.SIGTERM, stop)
    try:
        req = json.loads(sys.stdin.readline())
        emit("result", **COMMANDS[req["cmd"]](req))
    except PasswordError as e:
        emit("error", text=str(e), password=True)
    except (DeviceError, BackupError) as e:
        emit("error", text=str(e))
    except OSError as e:
        emit("error", text=t("Collegamento o disco: {error}", error=e))
    except Exception as e:
        emit("error", text=t("Errore imprevisto ({kind}): {error}", kind=type(e).__name__, error=e))


if __name__ == "__main__":
    main()
