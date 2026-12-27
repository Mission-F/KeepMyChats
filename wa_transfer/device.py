"""Dialogo con l'iPhone: usbmuxd -> lockdownd -> mobilebackup2 (solo libreria standard)."""
import datetime
import os
import plistlib
import shutil
import socket
import ssl
import struct
import tempfile
import uuid
from pathlib import Path

from .lang import t

USBMUXD = "/var/run/usbmuxd"
LOCKDOWN_PORT = 62078
EMPTY = "___EmptyParameterString___"
CODE_SUCCESS, CODE_LOCAL_ERROR, CODE_REMOTE_ERROR, CODE_DATA = 0x00, 0x06, 0x0B, 0x0C
CHUNK = 1 << 20
MIN_FREE = 1 << 30


class DeviceError(Exception):
    pass


def recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        part = sock.recv(min(CHUNK, n - len(buf)))
        if not part:
            raise ConnectionError(t("il dispositivo ha chiuso la connessione"))
        buf += part
    return bytes(buf)


# ---------------------------------------------------------------- usbmuxd

def _mux_request(message, address=USBMUXD):
    """Invia una richiesta a usbmuxd; restituisce (socket, risposta)."""
    sock = socket.socket(socket.AF_UNIX)
    try:
        sock.settimeout(15)
        sock.connect(address)
        body = plistlib.dumps({"ClientVersionString": "wa-transfer", "ProgName": "wa-transfer", **message})
        sock.sendall(struct.pack("<IIII", 16 + len(body), 1, 8, 1) + body)
        size = struct.unpack("<IIII", recv_exact(sock, 16))[0]
        return sock, plistlib.loads(recv_exact(sock, size - 16))
    except BaseException:
        sock.close()
        raise


def list_devices():
    sock, reply = _mux_request({"MessageType": "ListDevices"})
    sock.close()
    # Solo USB: un backup via Wi-Fi è lento e si interrompe facilmente.
    return {d["Properties"]["SerialNumber"]: d["DeviceID"]
            for d in reply.get("DeviceList", []) if d["Properties"].get("ConnectionType") == "USB"}


def _pair_record(udid):
    sock, reply = _mux_request({"MessageType": "ReadPairRecord", "PairRecordID": udid})
    sock.close()
    if "PairRecordData" not in reply:
        raise DeviceError(t("iPhone non abbinato: sbloccalo, aprilo nel Finder e tocca «Autorizza»."))
    return plistlib.loads(reply["PairRecordData"])


def _connect(device_id, port):
    sock, reply = _mux_request({"MessageType": "Connect", "DeviceID": device_id,
                                "PortNumber": socket.htons(port)})
    if reply.get("Number") != 0:
        sock.close()
        raise DeviceError(t("connessione alla porta {port} rifiutata (codice {code})", port=port, code=reply.get("Number")))
    return sock


def _tls(sock, pair):
    """TLS reciproco con i certificati scambiati al momento dell'abbinamento."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # certificati autofirmati, canale locale via USB
    try:
        ctx.set_ciphers("ALL:@SECLEVEL=0")
    except ssl.SSLError:  # il Python di sistema usa LibreSSL, che non conosce SECLEVEL
        ctx.set_ciphers("ALL")
    fd, name = tempfile.mkstemp()  # permessi 0600
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(pair["HostCertificate"] + b"\n" + pair["HostPrivateKey"])
        ctx.load_cert_chain(name)
    finally:
        os.unlink(name)
    return ctx.wrap_socket(sock)


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)


class PlistChannel:
    """Messaggi plist preceduti dalla lunghezza a 32 bit big-endian."""

    def __init__(self, sock, fmt=plistlib.FMT_XML):
        self.sock, self.fmt = sock, fmt

    def send(self, obj):
        data = plistlib.dumps(obj, fmt=self.fmt)
        self.sock.sendall(struct.pack(">I", len(data)) + data)

    def recv(self):
        return plistlib.loads(recv_exact(self.sock, self.u32()))

    def u32(self):
        return struct.unpack(">I", recv_exact(self.sock, 4))[0]

    def close(self):
        self.sock.close()


# --------------------------------------------------------------- lockdownd

class Device:
    def __init__(self, udid):
        devices = list_devices()
        if udid not in devices:
            raise DeviceError(t("iPhone {udid} non collegato via USB", udid=udid))
        self.udid, self.device_id = udid, devices[udid]
        self.pair = _pair_record(udid)
        self.lockdown = PlistChannel(_connect(self.device_id, LOCKDOWN_PORT))
        reply = self._ask("StartSession", HostID=self.pair["HostID"], SystemBUID=self.pair["SystemBUID"])
        if reply.get("EnableSessionSSL"):
            self.lockdown.sock = _tls(self.lockdown.sock, self.pair)
        self.values = self.get()

    def _ask(self, request, **fields):
        self.lockdown.send({"Label": "wa-transfer", "Request": request, **fields})
        reply = self.lockdown.recv()
        if "Error" in reply:
            hint = {"PasswordProtected": t(" (sblocca l'iPhone)"),
                    "InvalidHostID": t(" (ripeti l'abbinamento dal Finder)")}.get(reply["Error"], "")
            raise DeviceError(f"{request}: {reply['Error']}{hint}")
        return reply

    def get(self, domain=None, key=None, default=None):
        fields = {k: v for k, v in (("Domain", domain), ("Key", key)) if v}
        try:
            return self._ask("GetValue", **fields).get("Value", default)
        except DeviceError:
            if key:
                return default
            raise

    def service(self, name, fmt=plistlib.FMT_XML):
        fields = {"Service": name}
        if "EscrowBag" in self.pair:
            fields["EscrowBag"] = self.pair["EscrowBag"]
        reply = self._ask("StartService", **fields)
        sock = _connect(self.device_id, reply["Port"])
        if reply.get("EnableServiceSSL"):
            sock = _tls(sock, self.pair)
        return PlistChannel(sock, fmt)

    @property
    def ios(self):
        return tuple(int(x) for x in self.values["ProductVersion"].split("."))

    @property
    def encrypts_backups(self):
        return bool(self.get("com.apple.mobile.backup", "WillEncrypt", False))

    @property
    def find_my_enabled(self):
        return bool(self.get("com.apple.fmip", "IsAssociated", False))

    def app(self, bundle):
        """Metadati dell'app installata, o None."""
        ch = self.service("com.apple.mobile.installation_proxy")
        try:
            ch.send({"Command": "Lookup", "ClientOptions": {
                "BundleIDs": [bundle],
                "ReturnAttributes": ["CFBundleIdentifier", "CFBundleVersion", "CFBundleShortVersionString"]}})
            while True:
                reply = ch.recv()
                if "Error" in reply:
                    raise DeviceError(t("elenco app: {error}", error=reply["Error"]))
                if "LookupResult" in reply:
                    return reply["LookupResult"].get(bundle)
                if reply.get("Status") == "Complete":
                    return None
        finally:
            ch.close()

    def info_plist(self):
        v = self.values
        info = {
            "Build Version": v.get("BuildVersion"), "Device Name": v.get("DeviceName"),
            "Display Name": v.get("DeviceName"), "GUID": uuid.uuid4().hex.upper(),
            "ICCID": v.get("IntegratedCircuitCardIdentity"),
            "IMEI": v.get("InternationalMobileEquipmentIdentity"),
            "Last Backup Date": datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0),
            "Product Type": v.get("ProductType"), "Product Version": v.get("ProductVersion"),
            "Serial Number": v.get("SerialNumber"), "Target Identifier": self.udid, "Target Type": "Device",
            "Unique Identifier": self.udid.upper(), "iTunes Version": "12.12",
            "iTunes Files": {}, "iTunes Settings": {}, "Applications": {}, "Installed Applications": [],
        }
        return {k: x for k, x in info.items() if x is not None}

    def backup2(self, root, keep=None, progress=None):
        ch = self.service("com.apple.mobilebackup2", plistlib.FMT_BINARY)
        ch.sock.settimeout(3600)  # l'iPhone può attendere a lungo il codice di sblocco
        return Backup2(ch, self.udid, root, keep, progress)

    def close(self):
        self.lockdown.close()


# ----------------------------------------------------------- mobilebackup2

class Backup2:
    """In mobilebackup2 comanda il telefono: il computer fa da file server per la cartella `root`."""

    def __init__(self, channel, udid, root, keep=None, progress=None):
        self.ch, self.udid, self.root = channel, udid, Path(root).resolve()
        self.keep = keep                              # filtro (percorso_iphone, percorso_backup) -> bool
        self.progress = progress or (lambda pct: None)
        self.received = self.discarded = 0
        self.remote_errors = []
        # File scartati dal filtro: {cartella: {nome: (dimensione, data)}}. Alla fine l'iPhone confronta l'elenco
        # dei file sul Mac con il suo indice e, se ne manca uno, annulla il backup (MBErrorDomain/205).
        self.ghosts = {}
        self.steps = []                               # [messaggio, quante volte di seguito]: per il registro
        self._handshake()

    def _handshake(self):
        hello = self.ch.recv()
        if hello[0] != "DLMessageVersionExchange":
            raise DeviceError(t("risposta inattesa: {reply}", reply=hello[0]))
        self.ch.send(["DLMessageVersionExchange", "DLVersionsOk", hello[1]])
        if self.ch.recv()[0] != "DLMessageDeviceReady":
            raise DeviceError(t("l'iPhone non è pronto"))
        self._process({"MessageName": "Hello", "SupportedProtocolVersions": [2.0, 2.1]})
        reply = self.ch.recv()[1]
        if reply.get("ErrorCode"):
            raise DeviceError(t("versione del protocollo rifiutata: {reply}", reply=reply))

    def _process(self, message):
        self.ch.send(["DLMessageProcessMessage", message])

    def _status(self, code=0, text=None, payload=None):
        self.ch.send(["DLMessageStatusResponse", code, text or EMPTY, payload if payload is not None else {}])

    def _path(self, rel):
        """Percorso locale; rifiuta qualunque uscita dalla cartella di backup."""
        path = Path(os.path.normpath(self.root / rel.lstrip("/")))
        if path != self.root and self.root not in path.parents:
            raise DeviceError(t("percorso non consentito: {path}", path=repr(rel)))
        return path

    # -- operazioni

    def backup(self):
        self._process({"MessageName": "Backup", "TargetIdentifier": self.udid,
                       "Options": {"ForceFullBackup": True}})
        self._serve()

    def restore(self, source):
        """`source`: nome della sottocartella di root da ripristinare."""
        self._process({"MessageName": "Restore", "TargetIdentifier": self.udid, "SourceIdentifier": source,
                       "Options": {"RestoreSystemFiles": True, "RestoreShouldReboot": True,
                                   "RestoreDontCopyBackup": True,
                                   # Mai True: cancellerebbe tutto ciò che non è nel backup.
                                   "RemoveItemsNotRestored": False,
                                   # Impostazioni e rullino del telefono restano come sono.
                                   "RestorePreserveSettings": True, "RestorePreserveCameraRoll": True}})
        self._serve()

    def _serve(self):
        handlers = {
            "DLMessageDownloadFiles": self._send_files, "DLMessageUploadFiles": self._receive_files,
            "DLMessageGetFreeDiskSpace": self._free_space, "DLContentsOfDirectory": self._list_dir,
            "DLMessageCreateDirectory": self._mkdir, "DLMessageMoveFiles": self._move,
            "DLMessageMoveItems": self._move, "DLMessageRemoveFiles": self._remove,
            "DLMessageRemoveItems": self._remove, "DLMessageCopyItem": self._copy,
        }
        while True:
            msg = self.ch.recv()
            name = msg[0]
            if self.steps and self.steps[-1][0] == name:
                self.steps[-1][1] += 1
            else:
                self.steps.append([name, 1])
            if name == "DLMessageProcessMessage":
                result = msg[1]
                if result.get("ErrorCode"):
                    raise DeviceError(t("errore {code}: {text}", code=result["ErrorCode"],
                                        text=result.get("ErrorDescription", "")))
                try:
                    self.ch.send(["DLMessageDisconnect", EMPTY])
                except OSError:
                    pass  # dopo il ripristino il telefono può già essere in riavvio
                return
            if name == "DLMessageDisconnect":
                raise DeviceError(t("l'iPhone ha interrotto l'operazione"))
            if name in handlers:
                pct = next((x for x in msg[2:] if isinstance(x, float)), None)
                if pct is not None:
                    self.progress(pct)
                handlers[name](msg)
            else:
                self._status(-1, "Operation not supported")

    # -- richieste del telefono

    def _send_files(self, msg):
        errors = {}
        for rel in msg[1]:
            name = rel.encode()
            self.ch.sock.sendall(struct.pack(">I", len(name)) + name)
            try:
                f = open(self._path(rel), "rb")
            except OSError as e:
                code = {2: -6, 17: -7, 20: -8, 21: -9, 62: -10, 5: -11, 28: -15}.get(e.errno, -1)
                text = e.strerror.encode()
                errors[rel] = {"DLFileErrorString": e.strerror, "DLFileErrorCode": code}
                self.ch.sock.sendall(struct.pack(">IB", len(text) + 1, CODE_LOCAL_ERROR) + text)
                continue
            with f:
                while block := f.read(CHUNK):
                    self.ch.sock.sendall(struct.pack(">IB", len(block) + 1, CODE_DATA) + block)
            self.ch.sock.sendall(struct.pack(">IB", 1, CODE_SUCCESS))
        self.ch.sock.sendall(struct.pack(">I", 0))
        self._status(-13, "Multi status", errors) if errors else self._status()

    def _receive_files(self, msg):
        while n := self.ch.u32():
            device_path = recv_exact(self.ch.sock, n).decode("utf-8", "replace")
            n = self.ch.u32()
            if not n:
                break
            rel = recv_exact(self.ch.sock, n).decode()
            out, path, size = None, self._path(rel), 0
            if self.keep is None or self.keep(device_path, rel):
                if shutil.disk_usage(self.root).free < MIN_FREE:
                    raise DeviceError(t("spazio insufficiente sul disco del Mac"))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.unlink(missing_ok=True)
                self._ghost_pop(path)
                out = open(path, "wb")
                self.received += 1
            else:
                self.discarded += 1
            try:
                while n := self.ch.u32():
                    code = recv_exact(self.ch.sock, 1)[0]
                    left = n - 1
                    if code != CODE_DATA:
                        text = recv_exact(self.ch.sock, left)
                        if code == CODE_REMOTE_ERROR:
                            size = None  # non inviato: non va dichiarato come presente
                            self.remote_errors.append(f"{device_path}: {text.decode('utf-8', 'replace')}")
                        break
                    while left:
                        block = recv_exact(self.ch.sock, min(CHUNK, left))
                        left -= len(block)
                        size += len(block)
                        if out:
                            out.write(block)
            finally:
                if out:
                    out.close()
            if out is None and size is not None:
                self.ghosts.setdefault(path.parent, {})[path.name] = (size, _now())
        self._status()

    def _ghost_pop(self, path):
        """Dimentica il file scartato `path`; restituisce i suoi dati, o None."""
        names = self.ghosts.get(path.parent, {})
        entry = names.pop(path.name, None)
        if entry and not names:
            del self.ghosts[path.parent]
        return entry

    def _ghosts_below(self, path):
        return [d for d in self.ghosts if d == path or path in d.parents]

    def _free_space(self, msg):
        free = shutil.disk_usage(self.root).free
        # L'iPhone confronta questo valore con il backup INTERO, ma col filtro ne salviamo
        # solo una parte: lo spazio vero lo controlla _receive_files.
        self._status(0, None, max(free, 1 << 42) if self.keep else free)

    def _list_dir(self, msg):
        path = self._path(msg[1])
        out = {name: {"DLFileType": "DLFileTypeRegular", "DLFileSize": size, "DLFileModificationDate": date}
               for name, (size, date) in self.ghosts.get(path, {}).items()}
        out.update({d.name: {"DLFileType": "DLFileTypeDirectory", "DLFileSize": 0, "DLFileModificationDate": _now()}
                    for d in self.ghosts if d.parent == path})
        if path.is_dir():
            for e in os.scandir(path):
                st = e.stat()
                kind = "Directory" if e.is_dir() else "Regular" if e.is_file() else "Unknown"
                out[e.name] = {"DLFileType": f"DLFileType{kind}", "DLFileSize": st.st_size,
                               "DLFileModificationDate": datetime.datetime.fromtimestamp(
                                   int(st.st_mtime), datetime.timezone.utc).replace(tzinfo=None)}
        self._status(0, None, out)

    def _mkdir(self, msg):
        self._path(msg[1]).mkdir(parents=True, exist_ok=True)
        self._status()

    def _delete(self, path):
        if path == self.root:
            raise DeviceError(t("rimozione della cartella di backup rifiutata"))
        if not self._ghost_pop(path) and path.is_dir():
            for d in self._ghosts_below(path):
                del self.ghosts[d]
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)

    def _move(self, msg):
        for src, dst in msg[1].items():
            a, b = self._path(src), self._path(dst)
            ghost = self._ghost_pop(a)
            if ghost:
                self._delete(b)
                self.ghosts.setdefault(b.parent, {})[b.name] = ghost
            elif a.exists():
                self._delete(b)
                if a.is_dir():
                    for d in self._ghosts_below(a):
                        self.ghosts[b / d.relative_to(a)] = self.ghosts.pop(d)
                b.parent.mkdir(parents=True, exist_ok=True)
                os.replace(a, b)
            elif self.keep is None:  # col filtro attivo può essere un file che l'iPhone non è riuscito a inviare
                return self._status(-6, "No such file or directory")
        self._status()

    def _remove(self, msg):
        for rel in msg[1]:
            self._delete(self._path(rel))
        self._status()

    def _copy(self, msg):
        a, b = self._path(msg[1]), self._path(msg[2])
        if a.is_dir():
            shutil.copytree(a, b, dirs_exist_ok=True)
        elif a.exists():
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a, b)
        self._status()
