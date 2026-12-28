"""Test senza telefono: backup sintetici e un finto iPhone che parla mobilebackup2."""
import ast
import contextlib
import fcntl
import io
import json
import os
import plistlib
import socket
import sqlite3
import string
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from wa_transfer import __main__ as cli
from wa_transfer import backup as B
from wa_transfer import jobs, lang
from wa_transfer.device import Backup2, DeviceError, PlistChannel, recv_exact
from wa_transfer.export import export

os.environ["KMC_LANG"] = "it"  # le prove non dipendono dalla lingua del Mac
APP = B.APPS["whatsapp"]
GROUP = "/private/var/mobile/Containers/Shared/AppGroup/0F1E"
LOCKDOWN = {"DeviceName": "Nuovo", "ProductVersion": "18.1", "UniqueDeviceID": "TARGET"}


def chat_db(path):
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE ZWACHATSESSION(Z_PK, ZCONTACTJID, ZPARTNERNAME, ZLASTMESSAGEDATE);
    CREATE TABLE ZWAGROUPMEMBER(Z_PK, ZCONTACTNAME, ZMEMBERJID);
    CREATE TABLE ZWAMEDIAITEM(Z_PK, ZMEDIALOCALPATH, ZTITLE, ZVCARDNAME, ZLATITUDE, ZLONGITUDE);
    CREATE TABLE ZWAMESSAGE(Z_PK, ZCHATSESSION, ZISFROMME, ZMESSAGETYPE, ZMESSAGEDATE, ZTEXT, ZGROUPMEMBER,
                            ZMEDIAITEM, ZSORT);
    INSERT INTO ZWACHATSESSION VALUES (1,'391@s.whatsapp.net','Anna <b>',2), (2,'9@g.us','Gruppo',1);
    INSERT INTO ZWAGROUPMEMBER VALUES (7,NULL,'392@s.whatsapp.net');
    INSERT INTO ZWAMEDIAITEM VALUES (5,'Media/391/a.jpg',NULL,NULL,NULL,NULL);
    INSERT INTO ZWAMESSAGE VALUES (1,1,0,0,0,'<script>x</script>',NULL,NULL,1), (2,1,1,1,60,NULL,NULL,5,2),
                                  (3,2,0,0,5,'ciao',7,NULL,1);""")
    db.commit()
    db.close()
    return Path(path).read_bytes()


def contents(tmp):
    d = APP.domain
    return [(d, "", 2, None), (d, "Message", 2, None),
            (d, "ChatStorage.sqlite", 1, chat_db(Path(tmp) / "chat.db")),
            (d, "Message/Media/391/a.jpg", 1, b"JPEG" * 100), (d, APP.excluded, 1, b"registrazione"),
            (d, "mancante.bin", 1, None),
            (B.HOME, "", 2, None), (B.HOME, "Library", 2, None), (B.HOME, "Library/Preferences", 2, None),
            (B.HOME, B.SETUP_PLIST, 1, b"setup"), (B.HOME, "Library/SMS/sms.db", 1, b"sms privati"),
            ("KeychainDomain", "keychain-backup.plist", 1, b"segreti")]


def pad(data):
    return data + bytes([16 - len(data) % 16] * (16 - len(data) % 16))


def make_backup(root, tmp, password=None):
    root = Path(root)
    root.mkdir(parents=True)
    class_key, bag = os.urandom(32), B.plain_keybag()
    manifest = {"IsEncrypted": bool(password), "Version": "10.0", "Lockdown": {"ProductVersion": "17.0", "DeviceName": "V"},
                "Applications": {APP.bundle: {"CFBundleVersion": "1"}, APP.group: {}, "com.altra": {}}}
    if password:
        num = lambda n: struct.pack(">I", n)
        k = B.hashlib.pbkdf2_hmac("sha256", password.encode(), b"d" * 20, 50, 32)
        k = B.hashlib.pbkdf2_hmac("sha1", k, b"s" * 20, 10, 32)
        bag = b"".join(t + num(len(v)) + v for t, v in [
            (b"VERS", num(5)), (b"UUID", b"u" * 16), (b"WRAP", num(0)), (b"SALT", b"s" * 20), (b"ITER", num(10)),
            (b"DPWT", num(1)), (b"DPIC", num(50)), (b"DPSL", b"d" * 20),
            (b"UUID", b"c" * 16), (b"CLAS", num(3)), (b"WRAP", num(2)), (b"WPKY", B.wrap(k, class_key))])
        mkey = os.urandom(32)
        manifest["ManifestKey"] = struct.pack("<I", 3) + B.wrap(class_key, mkey)
    manifest["BackupKeyBag"] = bag
    db = sqlite3.connect(root / "Manifest.db")
    db.execute("CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB)")
    for i, (domain, path, flags, data) in enumerate(contents(tmp)):
        fid = B.file_id(domain, path)
        archive = plistlib.loads(B.empty_file_blob(path, i))
        meta = archive["$objects"][1]
        meta["Size"] = len(data or b"")
        if data is not None:
            if password:
                key = os.urandom(32)
                meta["EncryptionKey"] = plistlib.UID(4)
                archive["$objects"].append({"NS.data": struct.pack("<I", 3) + B.wrap(class_key, key)})
                data = B.aes_cbc(key, pad(data), encrypt=True)
            p = B.disk_path(root, fid)
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(data)
        db.execute("INSERT INTO Files VALUES (?,?,?,?,?)",
                   (fid, domain, path, flags, plistlib.dumps(archive, fmt=plistlib.FMT_BINARY)))
    db.commit()
    db.close()
    if password:
        m = root / "Manifest.db"
        m.write_bytes(B.aes_cbc(mkey, m.read_bytes(), encrypt=True))
    (root / "Manifest.plist").write_bytes(plistlib.dumps(manifest))
    (root / "Status.plist").write_bytes(plistlib.dumps({"SnapshotState": "finished"}))
    return root


class FakePhone(threading.Thread):
    """Lato iPhone del protocollo, eseguito in un thread."""

    def __init__(self, test, script):
        super().__init__(daemon=True)
        self.host, mine = socket.socketpair()
        test.addCleanup(self.host.close)
        self.host.settimeout(10)
        mine.settimeout(10)
        self.ch, self.script, self.error, self.request = PlistChannel(mine, plistlib.FMT_BINARY), script, None, None

    def client(self, root, keep=None):
        self.start()
        return Backup2(PlistChannel(self.host, plistlib.FMT_BINARY), "UDID", root, keep)

    def run(self):
        try:
            self.ch.send(["DLMessageVersionExchange", 300, 0])
            assert self.ch.recv() == ["DLMessageVersionExchange", "DLVersionsOk", 300]
            self.ch.send(["DLMessageDeviceReady"])
            assert self.ch.recv()[1]["MessageName"] == "Hello"
            self.finish()
            self.request = self.ch.recv()[1]
            self.script(self)
        except Exception as e:
            self.error = e
        finally:
            self.ch.close()

    def finish(self, code=0):
        self.ch.send(["DLMessageProcessMessage", {"ErrorCode": code, "ErrorDescription": "x"}])

    def ask(self, *msg):
        self.ch.send(list(msg))
        reply = self.ch.recv()
        assert reply[0] == "DLMessageStatusResponse", reply
        return reply[1], reply[3]

    def tree(self, folder):
        """Tutti i file sotto `folder` secondo il Mac: {percorso: dimensione}."""
        out = {}
        for name, e in self.ask("DLContentsOfDirectory", folder)[1].items():
            if e["DLFileType"] == "DLFileTypeDirectory":
                out.update(self.tree(f"{folder}/{name}"))
            else:
                out[f"{folder}/{name}"] = e["DLFileSize"]
        return out

    def upload(self, files):
        self.ch.send(["DLMessageUploadFiles", {}, 50.0])
        s = self.ch.sock
        for device_path, rel, data in files:
            for t in (device_path.encode(), rel.encode()):
                s.sendall(struct.pack(">I", len(t)) + t)
            for i in range(0, len(data), 1000):
                s.sendall(struct.pack(">IB", len(data[i:i + 1000]) + 1, 0x0C) + data[i:i + 1000])
            s.sendall(struct.pack(">IB", 1, 0))
        s.sendall(struct.pack(">I", 0))
        return self.ch.recv()[1]

    def download(self, paths):
        self.ch.send(["DLMessageDownloadFiles", paths, {}, 10.0])
        out, s = {}, self.ch.sock
        while n := self.ch.u32():
            name, data = recv_exact(s, n).decode(), b""
            while True:
                n, code = struct.unpack(">IB", recv_exact(s, 5))
                block = recv_exact(s, n - 1)
                if code != 0x0C:
                    break
                data += block
            out[name] = data if code == 0 else None
        return out, self.ch.recv()[1]


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        log = mock.patch.object(jobs, "LOG", self.tmp / "log/KeepMyChats.log")
        log.start()
        self.addCleanup(log.stop)

    def drive(self, phone, action):
        try:
            action()
        finally:
            phone.join(10)
        self.assertIsNone(phone.error)


class Crypto(Base):
    def test_rfc3394_vector(self):
        kek, key = bytes(range(16)), bytes.fromhex("00112233445566778899aabbccddeeff")
        w = B.wrap(kek, key)
        self.assertEqual(w.hex(), "1fa68b0a8112b447aef34bd8fb5a7b829d3e862371d2cfe5")
        self.assertEqual(B.unwrap(kek, w), key)
        self.assertIsNone(B.unwrap(b"x" * 16, w))

    def test_plain_keybag_opens_with_empty_password_only(self):
        self.assertEqual(sorted(B.Keybag(B.plain_keybag(), "").keys), list(range(1, 12)))
        with self.assertRaises(B.PasswordError):
            B.Keybag(B.plain_keybag(), "x")

    def test_known_file_ids(self):
        self.assertEqual(B.file_id(APP.domain, "ChatStorage.sqlite"), "7c7fba66680ef796b916b067077cc246adacf01d")


class RestoreSet(Base):
    def check(self, password):
        src = make_backup(self.tmp / "src", self.tmp, password)
        before = {p: p.read_bytes() for p in src.rglob("*") if p.is_file()}
        dst = self.tmp / "dst"
        with B.Backup(src, password) as b:
            stats = B.build_restore_set(b, dst, APP, {"Target Identifier": "TARGET"}, LOCKDOWN)
        self.assertEqual(stats, {"files": 3, "missing": 1})
        with B.Backup(dst) as r:
            self.assertFalse(r.encrypted)
            rows = r.db.execute("SELECT domain, relativePath, flags, fileID, file FROM Files").fetchall()
            paths = {(d, p) for d, p, *_ in rows}
            self.assertNotIn((APP.domain, APP.excluded), paths)
            self.assertNotIn((B.HOME, "Library/SMS/sms.db"), paths)
            self.assertFalse(any(d == "KeychainDomain" for d, _ in paths))
            self.assertLessEqual({(APP.domain, s) for s in B.SIDE_FILES}, paths)
            for _, _, flags, fid, blob in rows:
                if flags == 1:
                    meta, _ = B._mbfile(blob)
                    self.assertNotIn("EncryptionKey", meta)
                    self.assertEqual(B.disk_path(dst, fid).stat().st_size, meta["Size"])
            self.assertEqual(set(r.manifest["Applications"]), {APP.bundle, APP.group})
            self.assertEqual(r.manifest["Lockdown"]["UniqueDeviceID"], "TARGET")
            totals = export(r, APP, self.tmp / "out")
        self.assertEqual(totals, {"chat": 2, "messaggi": 3, "allegati": 1})
        self.assertEqual({p: p.read_bytes() for p in src.rglob("*") if p.is_file()}, before)
        on_disk = {p.name for p in dst.rglob("*") if p.is_file() and len(p.name) == 40}
        self.assertEqual(on_disk, {r[3] for r in rows if r[2] == 1})

    def test_plain(self):
        self.check(None)

    def test_encrypted(self):
        self.check("segreta")

    def test_wrong_password(self):
        src = make_backup(self.tmp / "s", self.tmp, "giusta")
        with self.assertRaises(B.PasswordError):
            B.Backup(src, "sbagliata")

    def test_incomplete_backup_refused(self):
        src = make_backup(self.tmp / "s", self.tmp)
        (src / "Status.plist").write_bytes(plistlib.dumps({"SnapshotState": "uploading"}))
        with B.Backup(src) as b, self.assertRaises(B.BackupError):
            B.build_restore_set(b, self.tmp / "d", APP, {}, {})


class Export(Base):
    def test_html_and_json(self):
        with B.Backup(make_backup(self.tmp / "s", self.tmp)) as b:
            export(b, APP, self.tmp / "o")
        page = next((self.tmp / "o").glob("0001-*.html")).read_text()
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertEqual((self.tmp / "o/allegati/Media/391/a.jpg").read_bytes(), b"JPEG" * 100)
        group = json.loads(next((self.tmp / "o").glob("0002-*.json")).read_text())
        self.assertEqual(group["messages"][0]["sender"], "+392")


    def secret_chat(self):
        """Una chat singola e un gruppo pieni di dati personali, tutti inventati."""
        jid, other = "393331234567@s.whatsapp.net", "393479876543@s.whatsapp.net"
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        db.executescript(f"""
        CREATE TABLE ZWACHATSESSION(Z_PK, ZCONTACTJID, ZPARTNERNAME, ZLASTMESSAGEDATE);
        CREATE TABLE ZWAGROUPMEMBER(Z_PK, ZCHATSESSION, ZCONTACTNAME, ZMEMBERJID);
        CREATE TABLE ZWAPROFILEPUSHNAME(ZJID, ZPUSHNAME);
        CREATE TABLE ZWAMEDIAITEM(Z_PK, ZMEDIALOCALPATH, ZTITLE, ZVCARDNAME, ZLATITUDE, ZLONGITUDE);
        CREATE TABLE ZWAMESSAGE(Z_PK, ZCHATSESSION, ZISFROMME, ZMESSAGETYPE, ZMESSAGEDATE, ZTEXT, ZGROUPMEMBER, ZMEDIAITEM);
        INSERT INTO ZWACHATSESSION VALUES (1,'{jid}','Nicolò Bellini',9), (2,'{other[:12]}-160000@g.us','Quelli del lago',8);
        INSERT INTO ZWAPROFILEPUSHNAME VALUES ('{jid}','Nico B'), ('{other}','Zoe Marchetti');
        INSERT INTO ZWAGROUPMEMBER VALUES (1,2,'Nicolò Bellini','{jid}'), (2,2,NULL,'{other}');
        INSERT INTO ZWAMEDIAITEM VALUES (1,'Media/{jid}/a/foto.jpg',NULL,NULL,NULL,NULL), (2,NULL,NULL,NULL,45.1234,9.4321),
          (3,'Media/{jid}/b/x.vcf',NULL,'Zoe Marchetti',NULL,NULL);""")
        texts = [(1, 0, 0, "Sono Nicolo Bellini, scrivimi a nico.bellini@example.com", None, None),
                 (1, 1, 0, "NICOLÒ! Il numero è +39 333 123-4567 o 333.1234567? Ci vediamo il 28-12-2026", None, None),
                 (1, 0, 0, "https://wa.me/393331234567 e https://example.com/nicolobellini, ciao Franco", None, None),
                 (1, 0, 1, "Io, Nico", None, 1), (1, 0, 5, None, None, 2), (1, 0, 4, None, None, 3),
                 (2, 0, 0, "Benvenuti in quelli del LAGO, chiedete a @393331234567", 2, None),
                 (2, 0, 6, "393479876543@s.whatsapp.net", 2, None), (2, 0, 0, "Grazie Zoe Marchetti", 1, None)]
        db.executemany("INSERT INTO ZWAMESSAGE VALUES (?,?,?,?,?,?,?,?)",
                       [(i, c, me, kind, i, text, who, media) for i, (c, me, kind, text, who, media) in enumerate(texts)])
        source = mock.Mock()
        source.find.side_effect = lambda domain, path: (path, path)
        source.extract.side_effect = lambda a, b, target: (target.parent.mkdir(parents=True, exist_ok=True), target.write_bytes(b"x"))
        return db, source

    def exported(self, name, **options):
        db, source = self.secret_chat()
        out = self.tmp / name
        with mock.patch("wa_transfer.export.open_chat_db", lambda *_: contextlib.closing(db)):
            export(source, APP, out, **options)
        files = [p for p in out.rglob("*") if p.is_file()]
        text = "\n".join([str(p.relative_to(out)) for p in files] + [p.read_text() for p in files])
        return files, text

    def test_anonymous(self):
        secrets = ["nicol", "nico", "bellini", "zoe", "marchetti", "lago", "393331234567", "3331234567", "333 123",
                   "393479876543", "example.com ", "@example", "whatsapp.net", "45.1234", "9.4321", ".vcf", "franco"]
        _, plain = self.exported("chiaro")
        for word in secrets[:4] + secrets[6:7]:
            self.assertIn(word, plain.lower())  # la prova ha senso solo se i dati ci sono
        files, text = self.exported("tutte", anonymous=True, hide=["Franco", " "])
        for word in secrets:
            self.assertNotIn(word, text.lower())
        for word in ("Persona 1", "Persona 2", "Gruppo 1", "28-12-2026", "chiedete a @Persona 1", "ciao •••", "Sono Persona 1,"):
            self.assertIn(word, text)
        self.assertEqual([p.name for p in files if p.suffix == ".jpg"], ["000004.jpg"])
        _, one = self.exported("una", only=[1], anonymous=True, alias="Amico <3", hide=["Franco"])
        for word in secrets:
            self.assertNotIn(word, one.lower())
        self.assertIn("<h1>Amico &lt;3</h1>", one)

    def test_what_to_include(self):
        files, text = self.exported("poco", media=False, dates=False, data=False)
        self.assertEqual({p.suffix for p in files}, {".html"})
        self.assertNotIn("<time>", text)
        self.assertNotIn("<img", text)


class Protocol(Base):
    def test_filtered_backup(self):
        data = dict(((d, p), x) for d, p, f, x in contents(self.tmp) if x is not None)
        files = [(f"{GROUP}/{p}" if d == APP.domain else f"/var/mobile/{p}",
                  f"UDID/Snapshot/{B.file_id(d, p)[:2]}/{B.file_id(d, p)}", x) for (d, p), x in data.items()]

        def script(ph):
            assert ph.request["Options"] == {"ForceFullBackup": True}
            code, free = ph.ask("DLMessageGetFreeDiskSpace")
            assert code == 0 and free > 0
            assert ph.ask("DLMessageCreateDirectory", "UDID/Snapshot")[0] == 0
            assert ph.upload([*files, ("/x", "UDID/Snapshot/Manifest.db", b"db")]) == 0
            moves = {rel: rel.replace("Snapshot/", "") for _, rel, _ in files}
            sizes = {rel.replace("Snapshot/", ""): len(x) for _, rel, x in files}
            assert ph.ask("DLMessageMoveItems", moves)[0] == 0
            assert "Manifest.db" in ph.ask("DLContentsOfDirectory", "UDID/Snapshot")[1]
            # Come l'iPhone vero: ogni file dell'indice deve risultare sul Mac, o il backup fallisce (MBErrorDomain/205).
            seen = ph.tree("UDID")
            missing = [rel for rel in moves.values() if seen.get(rel) != sizes[rel]]
            assert not missing, f"205: Manifest references files not in backup {missing}"
            assert not [p for p in seen if p.startswith("UDID/Snapshot/") and len(p.rsplit("/")[-1]) == 40]
            assert ph.ask("DLMessageRemoveItems", ["UDID/Snapshot"])[0] == 0
            assert not [p for p in ph.tree("UDID") if "Snapshot" in p]
            ph.finish()
        phone = FakePhone(self, script)
        client = phone.client(self.tmp, B.receive_filter(APP))
        self.drive(phone, client.backup)
        saved = {p.name for p in (self.tmp / "UDID").rglob("*") if p.is_file()}
        self.assertIn(B.file_id(APP.domain, "ChatStorage.sqlite"), saved)
        self.assertIn(B.file_id(APP.domain, "Message/Media/391/a.jpg"), saved)
        self.assertNotIn(B.file_id(B.HOME, "Library/SMS/sms.db"), saved)
        self.assertNotIn(B.file_id("KeychainDomain", "keychain-backup.plist"), saved)
        self.assertEqual(client.discarded, 2)
        device = mock.Mock(values={"ProductVersion": "27.3.1", "ProductType": "iPhone19,7"})
        jobs.write_log("backup", device, client)
        text = jobs.LOG.read_text()
        self.assertIn("scartati 2, dichiarati 2", text)
        self.assertNotRegex(text, r"[0-9a-f]{40}|sms|Media")

    def test_restore_serves_files_and_reports_missing(self):
        (self.tmp / "UDID").mkdir()
        big = os.urandom(3_000_000)
        (self.tmp / "UDID/big").write_bytes(big)

        def script(ph):
            assert ph.request["Options"]["RemoveItemsNotRestored"] is False
            files, status = ph.download(["UDID/big", "UDID/assente"])
            assert files == {"UDID/big": big, "UDID/assente": None} and status == -13
            ph.finish()
        phone = FakePhone(self, script)
        client = phone.client(self.tmp)
        self.drive(phone, lambda: client.restore("UDID"))

    def test_path_escape_refused(self):
        phone = FakePhone(self, lambda ph: ph.ch.send(["DLMessageRemoveFiles", ["../../fuori"]]))
        client = phone.client(self.tmp)
        with self.assertRaises(DeviceError):
            client.backup()

    def test_phone_error_is_reported(self):
        phone = FakePhone(self, lambda ph: ph.finish(105))
        client = phone.client(self.tmp)
        with self.assertRaisesRegex(DeviceError, "105"):
            client.backup()


class RestoreCommand(Base):
    """Le protezioni devono fermare tutto prima di scrivere sul telefono."""

    def device(self, **over):
        d = mock.Mock(udid="TARGET", values=dict(LOCKDOWN), find_my_enabled=False, ios=(18, 1))
        d.app.return_value = {"CFBundleVersion": "1"}
        d.info_plist.return_value = {}
        for k, v in over.items():
            setattr(d, k, v)
        return d

    def attempt(self, device, answer):
        with B.Backup(make_backup(self.tmp / "p/s", self.tmp)) as b, mock.patch("builtins.input", return_value=answer), \
                contextlib.redirect_stdout(io.StringIO()):
            cli.do_restore(b, device, APP, self.tmp / "safe", True)

    def test_guards(self):
        cases = [(self.device(app=mock.Mock(return_value=None)), "SOSTITUISCI", DeviceError),
                 (self.device(find_my_enabled=True), "SOSTITUISCI", DeviceError),
                 (self.device(ios=(16, 0)), "SOSTITUISCI", DeviceError), (self.device(), "si", SystemExit)]
        for i, (device, answer, error) in enumerate(cases):
            self.tmp = self.tmp / str(i)
            self.tmp.mkdir()
            with self.subTest(i), self.assertRaises(error):
                self.attempt(device, answer)
            device.backup2.assert_not_called()

    def test_success_cleans_up(self):
        device = self.device()
        self.attempt(device, "SOSTITUISCI")
        device.backup2.return_value.restore.assert_called_once_with("TARGET")
        self.assertEqual([p.name for p in (self.tmp / "p").iterdir()], ["s"])


class Jobs(Base):
    def test_failed_backup_leaves_nothing(self):
        device = mock.Mock(udid="U", values={"DeviceName": "../A/B"})
        device.info_plist.return_value = {}
        device.backup2.return_value = mock.Mock(remote_errors=[], received=0, discarded=0)
        with self.assertRaises(B.BackupError):  # finito, ma senza chat
            jobs.backup(device, APP, self.tmp / "b", jobs.Reporter())
        self.assertEqual(list((self.tmp / "b").iterdir()), [])

    def test_leftovers_are_removed(self):
        def folder(name, mark=True, age=60):
            path = self.tmp / "b" / name
            (path / "UDID").mkdir(parents=True)
            (path / "UDID/file").write_bytes(b"x")
            if mark:
                (path / jobs.MARK).touch()
                os.utime(path / jobs.MARK, (time.time() - age,) * 2)
            return path
        dead, done, fresh, busy = folder("dead"), folder("done", mark=False), folder("fresh", age=0), folder("busy")
        inner = folder("done/.ripristino-x")
        with open(busy / jobs.MARK) as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            jobs.clean(self.tmp / "b", self.tmp / "non-esiste")
            self.assertEqual([p.exists() for p in (dead, done, fresh, busy, inner)], [False, True, True, True, False])
        self.assertTrue((done / "UDID/file").exists())

    def test_history_and_locate(self):
        root = make_backup(self.tmp / "b/2026/UDID", self.tmp)
        (self.tmp / "b/vuota").mkdir()
        h = jobs.history(self.tmp / "b", finder=self.tmp / "no")
        self.assertEqual([(x["path"], x["apps"], x["complete"]) for x in h["backups"]], [(str(root), ["whatsapp"], True)])
        self.assertEqual(jobs.locate(self.tmp / "b/2026"), root)
        self.assertIsNone(jobs.locate(self.tmp / "b/vuota"))


class Bridge(Base):
    def run_bridge(self, *lines):
        r = subprocess.run([sys.executable, "-B", "-m", "wa_transfer.bridge"], text=True, capture_output=True, timeout=30,
                           input="".join(json.dumps(x) + "\n" for x in lines), cwd=Path(__file__).parents[1])
        self.assertEqual(r.stderr, "")
        return [json.loads(x) for x in r.stdout.splitlines()]

    def test_view(self):
        path = str(make_backup(self.tmp / "s", self.tmp, "pw"))
        base = {"cmd": "view", "app": "whatsapp", "path": path}
        self.assertTrue(self.run_bridge({**base, "password": "no"})[-1]["password"])
        out = self.run_bridge({**base, "password": "pw"},
                              {"cmd": "messages", "id": 1, "query": {"chat": 1, "limit": 1}},
                              {"cmd": "messages", "id": 2, "query": {"search": "CIAO", "limit": 9}},
                              {"cmd": "messages", "id": 3, "query": {"search": "%", "limit": 9}},
                              {"cmd": "messages", "id": 4, "query": {"kinds": ["immagine"], "limit": 9}},
                              {"cmd": "file", "id": 5, "path": "Media/391/a.jpg"},
                              {"cmd": "file", "id": 6, "path": "../../x"})
        self.assertEqual([c["nome"] for c in out[0]["chats"]], ["Anna <b>", "Gruppo"])
        self.assertEqual([[m["id"] for m in e["messages"]] for e in out[1:5]], [[2], [3], [], [2]])
        self.assertTrue(out[5]["file"].endswith("Media/391/a.jpg"))
        self.assertIsNone(out[6]["file"])

    def test_export_filters(self):
        path = str(make_backup(self.tmp / "s", self.tmp))
        req = {"cmd": "export", "app": "whatsapp", "path": path}
        one = self.run_bridge({**req, "out": str(self.tmp / "o1"), "chats": [2]})[-1]
        self.assertEqual((one["chat"], one["messaggi"]), (1, 1))
        late = self.run_bridge({**req, "out": str(self.tmp / "o2"), "since": 978307200 + 30})[-1]
        self.assertEqual((late["chat"], late["messaggi"]), (1, 1))
        media = self.tmp / "o2/allegati/Media/391/a.jpg"
        self.assertEqual(media.stat().st_nlink, 1)  # modificarlo non deve toccare il backup

    def test_errors_are_events(self):
        out = self.run_bridge({"cmd": "locate", "path": str(self.tmp)})
        self.assertEqual(out[-1]["event"], "error")


class Language(unittest.TestCase):
    def test_every_text_is_translated(self):
        used = set()
        for file in Path(jobs.__file__).parent.glob("*.py"):
            for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t":
                    used |= {n.value for n in ast.walk(node.args[0]) if isinstance(n, ast.Constant)
                             and isinstance(n.value, str) and n.value not in ("tipo",)}
        self.assertEqual(used - set(lang.EN), set())
        fields = lambda text: {name for _, name, _, _ in string.Formatter().parse(text) if name}
        for italian, english in lang.EN.items():
            self.assertEqual(fields(italian), fields(english), italian)

    def test_language_follows_the_environment(self):
        for code, word in (("it", "Tu"), ("it_IT.UTF-8", "Tu"), ("en", "You"), ("fr", "You")):
            with mock.patch.dict(os.environ, {"KMC_LANG": code}):
                self.assertEqual(lang.t("Tu"), word)


if __name__ == "__main__":
    unittest.main()
