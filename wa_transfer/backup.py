"""Formato del backup iOS: indice dei file, decifratura e riduzione alla sola WhatsApp."""
import contextlib
import ctypes
import hashlib
import os
import plistlib
import shutil
import sqlite3
import struct
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from .lang import t


class BackupError(Exception):
    pass


class PasswordError(BackupError):
    pass


@dataclass(frozen=True)
class App:
    name: str
    bundle: str
    group: str

    @property
    def domain(self):
        return f"AppDomainGroup-{self.group}"

    @property
    def excluded(self):
        # Preferenze legate alla registrazione del vecchio telefono: non vanno copiate.
        return f"Library/Preferences/{self.group}.plist"


APPS = {
    "whatsapp": App("WhatsApp", "net.whatsapp.WhatsApp", "group.net.whatsapp.WhatsApp.shared"),
    "business": App("WhatsApp Business", "net.whatsapp.WhatsAppSMB", "group.net.whatsapp.WhatsAppSMB.shared"),
}
CHAT_DB = "ChatStorage.sqlite"
SIDE_FILES = [f"{db}.sqlite-{s}" for db in ("ChatStorage", "ContactsV2") for s in ("wal", "shm")]
HOME = "HomeDomain"
SETUP_PLIST = "Library/Preferences/com.apple.purplebuddy.plist"  # stato di «Impostazione assistita»


def file_id(domain, path):
    return hashlib.sha1(f"{domain}-{path}".encode()).hexdigest()


def disk_path(root, fid):
    return Path(root) / fid[:2] / fid


def receive_filter(app):
    """iOS invia sempre il backup intero: decide, file per file, cosa scrivere su disco.

    Il nome nel backup è SHA1("dominio-percorso"). Del file si conosce il percorso
    assoluto sull'iPhone, quindi si prova ogni sua parte finale finche' l'hash torna.
    """
    setup = file_id(HOME, SETUP_PLIST)

    def keep(device_path, backup_path):
        name = backup_path.rsplit("/", 1)[-1]
        if len(name) != 40 or name == setup:
            return True  # Manifest.db, Info.plist, Status.plist...
        parts = device_path.strip("/").split("/")
        return any(file_id(app.domain, "/".join(parts[i:])) == name for i in range(len(parts)))
    return keep


# ------------------------------------------------- crittografia (CommonCrypto)

_cc = None


def _lib():
    global _cc
    if _cc is None:
        _cc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        sz, p = ctypes.c_size_t, ctypes.c_char_p
        _cc.CCCrypt.argtypes = [ctypes.c_uint32] * 3 + [p, sz, p, p, sz, ctypes.c_void_p, sz, ctypes.POINTER(sz)]
        _cc.CCSymmetricKeyWrap.argtypes = _cc.CCSymmetricKeyUnwrap.argtypes = [ctypes.c_uint32, p, sz, p, sz, p, sz, ctypes.c_void_p,
                                             ctypes.POINTER(sz)]
    return _cc


def aes_cbc(key, data, iv=bytes(16), encrypt=False):
    out, moved = ctypes.create_string_buffer(len(data) or 1), ctypes.c_size_t()
    rc = _lib().CCCrypt(0 if encrypt else 1, 0, 0, key, len(key), iv, data, len(data), out, len(data),
                        ctypes.byref(moved))
    if rc:
        raise BackupError(t("errore AES {code}", code=rc))
    return out.raw[:moved.value]


def unwrap(kek, wrapped):
    """AES Key Unwrap (RFC 3394); None se la chiave è sbagliata."""
    out, size = ctypes.create_string_buffer(len(wrapped)), ctypes.c_size_t(len(wrapped) - 8)
    rc = _lib().CCSymmetricKeyUnwrap(1, b"\xa6" * 8, 8, kek, len(kek), wrapped, len(wrapped), out,
                                     ctypes.byref(size))
    return None if rc else out.raw[:size.value]


def wrap(kek, key):
    out, size = ctypes.create_string_buffer(len(key) + 8), ctypes.c_size_t(len(key) + 8)
    if _lib().CCSymmetricKeyWrap(1, b"\xa6" * 8, 8, kek, len(kek), key, len(key), out, ctypes.byref(size)):
        raise BackupError(t("errore AES Key Wrap"))
    return out.raw[:size.value]


def plain_keybag():
    """Keybag per un backup non cifrato: chiavi nuove, protette dalla password vuota.

    È così anche nei backup in chiaro. Non si riusano le chiavi del backup cifrato di partenza.
    """
    num = lambda n: struct.pack(">I", n)
    salt, iterations = os.urandom(20), 10000
    kek = hashlib.pbkdf2_hmac("sha1", b"", salt, iterations, 32)
    items = [(b"VERS", num(3)), (b"TYPE", num(0x40000001)), (b"UUID", os.urandom(16)), (b"HMCK", os.urandom(40)),
             (b"WRAP", num(0)), (b"SALT", salt), (b"ITER", num(iterations))]
    for cls in range(11, 0, -1):
        items += [(b"UUID", os.urandom(16)), (b"CLAS", num(cls)), (b"WRAP", num(3 if cls > 4 else 2)), (b"KTYP", num(0)),
                  (b"WPKY", wrap(kek, os.urandom(32)))]
    return b"".join(tag + num(len(value)) + value for tag, value in items)


class Keybag:
    def __init__(self, blob, password):
        attrs, classes, current, pos = {}, [], None, 0
        while pos + 8 <= len(blob):
            tag, size = blob[pos:pos + 4], struct.unpack(">I", blob[pos + 4:pos + 8])[0]
            value = blob[pos + 8:pos + 8 + size]
            pos += 8 + size
            if tag == b"UUID" and b"UUID" in attrs:  # dal secondo UUID iniziano le classi
                current = {}
                classes.append(current)
            (attrs if current is None else current)[tag] = value
        num = lambda b: int.from_bytes(b, "big")
        key = password.encode()
        if b"DPSL" in attrs:
            key = hashlib.pbkdf2_hmac("sha256", key, attrs[b"DPSL"], num(attrs[b"DPIC"]), 32)
        key = hashlib.pbkdf2_hmac("sha1", key, attrs[b"SALT"], num(attrs[b"ITER"]), 32)
        self.keys = {}
        for c in classes:
            if b"WPKY" in c and num(c[b"WRAP"]) & 2:
                plain = unwrap(key, c[b"WPKY"])
                if plain is None:
                    raise PasswordError(t("password del backup errata"))
                self.keys[num(c[b"CLAS"])] = plain

    def file_key(self, protection_class, wrapped):
        key = unwrap(self.keys[protection_class], wrapped)
        if key is None:
            raise BackupError(t("chiave del file non valida"))
        return key


# ----------------------------------------------------------- lettura backup

class Backup:
    """Backup iOS in sola lettura; se cifrato, decifra al volo."""

    def __init__(self, root, password=None):
        self.root = Path(root)
        if not (self.root / "Manifest.db").is_file():
            raise BackupError(t("{path} non è una cartella di backup iOS (manca Manifest.db)", path=root))
        self.manifest = plistlib.loads((self.root / "Manifest.plist").read_bytes())
        self.encrypted = bool(self.manifest.get("IsEncrypted"))
        self.keybag = None
        self._tmp = tempfile.TemporaryDirectory(prefix="wa-transfer-")
        self.db_path = Path(self._tmp.name) / "Manifest.db"
        try:
            if self.encrypted:
                if password is None:
                    raise PasswordError(t("backup cifrato: serve la password"))
                self.keybag = Keybag(self.manifest["BackupKeyBag"], password)
                mk = self.manifest["ManifestKey"]
                key = self.keybag.file_key(struct.unpack("<I", mk[:4])[0], mk[4:])
                self._decrypt(self.root / "Manifest.db", self.db_path, key)
            else:
                shutil.copyfile(self.root / "Manifest.db", self.db_path)
            self.db = sqlite3.connect(self.db_path)
            self.db.execute("SELECT count(*) FROM Files").fetchone()
        except sqlite3.DatabaseError as e:
            self._tmp.cleanup()
            raise BackupError(t("Manifest.db illeggibile: {error}", error=e)) from e
        except BaseException:
            self._tmp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()
        self._tmp.cleanup()

    @staticmethod
    def _decrypt(src, dst, key, size=None):
        iv = bytes(16)
        with open(src, "rb") as i, open(dst, "wb") as o:
            while block := i.read(1 << 20):
                block = block[:len(block) // 16 * 16]
                if not block:
                    break
                o.write(aes_cbc(key, block, iv))
                iv = block[-16:]
            if size is not None:
                o.truncate(size)

    def find(self, domain, path):
        return self.db.execute("SELECT fileID, file FROM Files WHERE domain=? AND relativePath=? AND flags=1",
                               (domain, path)).fetchone()

    def extract(self, fid, blob, dst, link=False):
        """Copia in chiaro un file del backup. False se manca su disco.

        link=True evita la copia con un hard link: solo per file che nessuno modificherà.
        """
        src, dst = disk_path(self.root, fid), Path(dst)
        if not src.is_file():
            return False
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.unlink(missing_ok=True)
        if self.encrypted:
            meta, objects = _mbfile(blob)
            if "EncryptionKey" in meta:
                wrapped = objects[meta["EncryptionKey"].data]["NS.data"]
                key = self.keybag.file_key(meta["ProtectionClass"], wrapped[4:])
                self._decrypt(src, dst, key, meta["Size"])
                return True
        if link:
            with contextlib.suppress(OSError):  # altro volume: si copia
                os.link(src, dst)
                return True
        shutil.copyfile(src, dst)
        return True


# ------------------------------------------------- metadati MBFile e riduzione

def _mbfile(blob):
    archive = plistlib.loads(blob)
    objects = archive["$objects"]
    return objects[archive["$top"]["root"].data], objects


def _plain_blob(blob):
    """Metadati di un file ora in chiaro: via chiave di cifratura e digest."""
    archive = plistlib.loads(blob)
    root = archive["$objects"][archive["$top"]["root"].data]
    root.pop("EncryptionKey", None)
    root.pop("Digest", None)
    return plistlib.dumps(archive, fmt=plistlib.FMT_BINARY)


def empty_file_blob(path, inode):
    now, uid = int(time.time()), plistlib.UID
    return plistlib.dumps({
        "$version": 100000, "$archiver": "NSKeyedArchiver", "$top": {"root": uid(1)},
        "$objects": ["$null", {
            "$class": uid(3), "RelativePath": uid(2), "Size": 0, "Mode": 0o100644, "UserID": 501, "GroupID": 501,
            "InodeNumber": inode, "Birth": now, "LastModified": now, "LastStatusChange": now, "ProtectionClass": 3,
        }, path, {"$classname": "MBFile", "$classes": ["MBFile", "NSObject"]}],
    }, fmt=plistlib.FMT_BINARY)


def build_restore_set(source, dst, app, info, lockdown):
    """Crea in `dst` un backup ripristinabile che contiene soltanto WhatsApp.

    source: Backup; info: Info.plist del telefono di destinazione; lockdown: suoi valori.
    """
    dst = Path(dst)
    if dst.exists() and any(dst.iterdir()):
        raise BackupError(t("{path} non è vuota", path=dst))
    chat = source.find(app.domain, CHAT_DB)
    if not chat or not disk_path(source.root, chat[0]).is_file():
        raise BackupError(t("nessuna chat di {app} in questo backup", app=app.name))
    status = plistlib.loads((source.root / "Status.plist").read_bytes())
    if status.get("SnapshotState") != "finished":
        raise BackupError(t("il backup di partenza è incompleto"))
    dst.mkdir(parents=True, exist_ok=True)

    source.db.commit()
    db = sqlite3.connect(dst / "Manifest.db")
    stats = {"files": 0, "missing": 0}
    try:
        source.db.backup(db)
        db.execute("DELETE FROM Files WHERE NOT ((domain=? AND relativePath<>?) OR (domain=? AND "
                   "((flags=2 AND relativePath IN ('', 'Library', 'Library/Preferences')) OR relativePath=?)))",
                   (app.domain, app.excluded, HOME, SETUP_PLIST))
        for fid, flags, blob in db.execute("SELECT fileID, flags, file FROM Files").fetchall():
            if flags != 1:
                continue
            if not source.extract(fid, blob, disk_path(dst, fid), link=True):
                # Un indice che cita file assenti fa fallire il ripristino (MBErrorDomain/205).
                db.execute("DELETE FROM Files WHERE fileID=?", (fid,))
                stats["missing"] += 1
                continue
            if source.encrypted:
                db.execute("UPDATE Files SET file=? WHERE fileID=?", (_plain_blob(blob), fid))
            stats["files"] += 1
        # WAL/SHM vuoti: altrimenti SQLite applicherebbe al nuovo database il
        # journal rimasto sul telefono di destinazione, corrompendo le chat.
        for i, name in enumerate(SIDE_FILES):
            fid = file_id(app.domain, name)
            if not db.execute("SELECT 1 FROM Files WHERE fileID=?", (fid,)).fetchone():
                db.execute("INSERT INTO Files (fileID, domain, relativePath, flags, file) VALUES (?,?,?,1,?)",
                           (fid, app.domain, name, empty_file_blob(name, 3000000 + i)))
                path = disk_path(dst, fid)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")
        db.commit()
        db.execute("VACUUM")
    finally:
        db.close()

    manifest = dict(source.manifest)
    manifest["IsEncrypted"] = False
    manifest.pop("ManifestKey", None)
    if source.encrypted:
        manifest["BackupKeyBag"] = plain_keybag()
    apps = manifest.get("Applications", {})
    manifest["Applications"] = {k: apps[k] for k in (app.bundle, app.group) if k in apps}
    manifest["Lockdown"] = {**manifest.get("Lockdown", {}), **{
        k: lockdown[k] for k in ("BuildVersion", "DeviceName", "ProductType", "ProductVersion",
                                 "SerialNumber", "UniqueDeviceID") if k in lockdown}}
    for name, data in (("Manifest.plist", manifest), ("Info.plist", info), ("Status.plist", status)):
        (dst / name).write_bytes(plistlib.dumps(data, fmt=plistlib.FMT_BINARY))
    return stats


@contextlib.contextmanager
def open_chat_db(source, app):
    """Apre una copia di ChatStorage.sqlite, WAL compreso."""
    with tempfile.TemporaryDirectory(prefix="wa-transfer-") as tmp:
        for suffix in ("", "-wal"):
            row = source.find(app.domain, CHAT_DB + suffix)
            if row:
                source.extract(*row, Path(tmp) / (CHAT_DB + suffix))
        if not (Path(tmp) / CHAT_DB).exists():
            raise BackupError(t("nessuna chat di {app} in questo backup", app=app.name))
        db = sqlite3.connect(Path(tmp) / CHAT_DB)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()
