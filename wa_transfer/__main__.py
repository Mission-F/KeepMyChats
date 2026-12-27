import argparse
import getpass
import plistlib
import sys
from pathlib import Path

from . import jobs
from .backup import APPS, Backup, BackupError
from .device import Device, DeviceError, list_devices
from .export import export
from .lang import t

DEFAULT_DIR = jobs.DEFAULT_DIR


def open_backup(path):
    encrypted = False
    try:
        encrypted = plistlib.loads((Path(path) / "Manifest.plist").read_bytes()).get("IsEncrypted")
    except FileNotFoundError:
        pass  # l'errore chiaro lo da' Backup()
    return Backup(path, getpass.getpass(t("Password del backup cifrato: ")) if encrypted else None)


def choose(udid):
    if udid:
        return udid
    found = list(list_devices())
    if len(found) != 1:
        raise DeviceError(t("iPhone collegati via USB: {n}. Indica quale (vedi «devices»).", n=len(found)))
    return found[0]


class Console(jobs.Reporter):
    def phase(self, key, text):
        print(f"\n{text}")
        if key in ("backup", "copia"):
            print(" ", t("Tieni l'iPhone sbloccato e, se richiesto, digita il codice."))

    def progress(self, pct):
        print(f"\r  {pct:5.1f}%", end="", flush=True)

    def note(self, text):
        print(f"\n  {text}")


def do_restore(source, device, app, folder, skip_safety):
    problems = jobs.preflight(device, app, source.manifest.get("Lockdown", {}).get("ProductVersion"))
    if problems:
        raise DeviceError("; ".join(problems))
    name = device.values["DeviceName"]
    print("\n" + t("ATTENZIONE: le chat di {app} su «{name}» saranno SOSTITUITE e il telefono si riavvierà.",
                   app=app.name, name=name))
    word = t("SOSTITUISCI")
    if input(t("Scrivi {word} per continuare: ", word=word)).strip() != word:
        raise SystemExit(t("Annullato: nessuna modifica."))
    stats = jobs.restore(source, device, app, folder, Console(), not skip_safety)
    if stats["safety"]:
        print("\n" + t("Copia di sicurezza:"), stats["safety"])
    print("\n" + t("Fatto. Dopo il riavvio apri {app} su «{name}».", app=app.name, name=name))


def main(argv=None):
    # Comandi in inglese; quelli in italiano restano come sinonimi.
    p = argparse.ArgumentParser(prog="wa_transfer", description=t("WhatsApp da iPhone a iPhone, backup ed esportazione"))
    p.add_argument("--app", choices=APPS, default="whatsapp")
    p.add_argument("--folder", "--cartella", type=Path, default=DEFAULT_DIR,
                   help=t("dove tenere i backup ({path})", path=DEFAULT_DIR))
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, text, *aliases):
        s = sub.add_parser(name, aliases=aliases, help=text)
        s.set_defaults(run=name)
        return s

    command("devices", t("elenca gli iPhone collegati"), "dispositivi")
    s = command("backup", t("salva WhatsApp dal telefono"))
    s.add_argument("--udid")
    s.add_argument("--full", "--completo", action="store_true", help=t("conserva l'intero backup iOS"))
    s = command("export", t("chat in HTML e JSON da un backup"), "esporta")
    s.add_argument("backup", type=Path)
    s.add_argument("out", type=Path)
    s = command("restore", t("scrive un backup su un iPhone"), "ripristina")
    s.add_argument("backup", type=Path)
    s.add_argument("--to", "--a", metavar="UDID")
    s.add_argument("--no-safety-copy", "--senza-copia", action="store_true",
                   help=t("salta la copia di sicurezza della destinazione"))
    s = command("transfer", t("da un iPhone a un altro"), "trasferisci")
    s.add_argument("--from", "--da", dest="origin", metavar="UDID", required=True)
    s.add_argument("--to", "--a", metavar="UDID", required=True)
    s.add_argument("--no-safety-copy", "--senza-copia", action="store_true",
                   help=t("salta la copia di sicurezza della destinazione"))
    a = p.parse_args(argv)
    app = APPS[a.app]

    if a.run == "devices":
        for udid in list_devices():
            d = Device(udid)
            try:
                info = d.app(app.bundle)
                print(f"{udid}  {d.values['DeviceName']}  {d.values['ProductType']}  iOS {d.values['ProductVersion']}")
                yes, no = t("sì"), t("no")
                print(" ", t("{app}: {version}; backup cifrati: {encrypted}; Trova il mio iPhone attivo: {find_my}",
                             app=app.name, version=info["CFBundleShortVersionString"] if info else no,
                             encrypted=yes if d.encrypts_backups else no, find_my=yes if d.find_my_enabled else no))
            finally:
                d.close()
    elif a.run == "backup":
        print("\nBackup:", jobs.backup(Device(choose(a.udid)), app, a.folder, Console(), a.full))
    elif a.run == "export":
        with open_backup(a.backup) as b:
            n = export(b, app, a.out)
            print(t("Chat: {chats}, messaggi: {messages}, allegati: {files}", chats=n["chat"], messages=n["messaggi"],
                    files=n["allegati"]), "->", a.out / "index.html")
    elif a.run == "restore":
        with open_backup(a.backup) as b:
            do_restore(b, Device(choose(a.to)), app, a.folder, a.no_safety_copy)
    elif a.run == "transfer":
        if a.origin == a.to:
            raise DeviceError(t("origine e destinazione coincidono"))
        target = Device(a.to)  # controlla subito che ci siano entrambi
        root = jobs.backup(Device(a.origin), app, a.folder, Console())
        with open_backup(root) as b:
            target.close()
            do_restore(b, Device(a.to), app, a.folder, a.no_safety_copy)


if __name__ == "__main__":
    try:
        main()
    except (DeviceError, BackupError, OSError) as e:
        sys.exit(t("Errore: {error}", error=e))
    except KeyboardInterrupt:
        sys.exit("\n" + t("Interrotto."))
