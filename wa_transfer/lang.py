"""Testi in italiano (la chiave) e in inglese. Un test controlla che non manchi nessuna traduzione."""
import os


def language():
    """L'app indica la propria lingua in KMC_LANG; da terminale vale quella del sistema."""
    for name in ("KMC_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(name):
            return "it" if os.environ[name].lower().startswith("it") else "en"
    return "en"


def t(text, /, **values):
    if language() != "it":
        text = EN[text]
    return text.format(**values) if values else text


EN = {
    # device.py
    "il dispositivo ha chiuso la connessione": "the device closed the connection",
    "iPhone non abbinato: sbloccalo, aprilo nel Finder e tocca «Autorizza».":
        "iPhone not paired: unlock it, open it in Finder and tap “Trust”.",
    "connessione alla porta {port} rifiutata (codice {code})": "connection to port {port} refused (code {code})",
    "iPhone {udid} non collegato via USB": "iPhone {udid} is not connected over USB",
    " (sblocca l'iPhone)": " (unlock the iPhone)",
    " (ripeti l'abbinamento dal Finder)": " (pair it again from Finder)",
    "elenco app: {error}": "app list: {error}",
    "risposta inattesa: {reply}": "unexpected reply: {reply}",
    "l'iPhone non è pronto": "the iPhone is not ready",
    "versione del protocollo rifiutata: {reply}": "protocol version refused: {reply}",
    "percorso non consentito: {path}": "path not allowed: {path}",
    "errore {code}: {text}": "error {code}: {text}",
    "l'iPhone ha interrotto l'operazione": "the iPhone stopped the operation",
    "spazio insufficiente sul disco del Mac": "not enough free space on the Mac",
    "rimozione della cartella di backup rifiutata": "refused to remove the backup folder",
    # backup.py
    "errore AES {code}": "AES error {code}",
    "errore AES Key Wrap": "AES Key Wrap error",
    "password del backup errata": "wrong backup password",
    "chiave del file non valida": "invalid file key",
    "{path} non è una cartella di backup iOS (manca Manifest.db)": "{path} is not an iOS backup folder (Manifest.db is missing)",
    "backup cifrato: serve la password": "encrypted backup: a password is needed",
    "Manifest.db illeggibile: {error}": "cannot read Manifest.db: {error}",
    "{path} non è vuota": "{path} is not empty",
    "nessuna chat di {app} in questo backup": "no {app} chats in this backup",
    "il backup di partenza è incompleto": "the source backup is incomplete",
    # jobs.py
    "Backup di {name}": "Backing up {name}",
    "Copia di sicurezza di {name}": "Safety copy of {name}",
    "Avviso dall'iPhone: {text}": "Warning from the iPhone: {text}",
    "backup terminato ma senza chat di {app}: apri {app} sull'iPhone e controlla che le chat ci siano, poi riprova":
        "the backup finished but has no {app} chats: open {app} on the iPhone, check that the chats are there, then try again",
    "installa {app} su «{name}» e accedi con lo stesso numero": "install {app} on “{name}” and sign in with the same number",
    "disattiva «Trova il mio iPhone» su «{name}»: potrai riattivarlo alla fine":
        "turn off Find My iPhone on “{name}”: you can turn it back on afterwards",
    "aggiorna «{name}»: ha iOS {ios}, le chat vengono da iOS {origin}":
        "update “{name}”: it has iOS {ios}, the chats come from iOS {origin}",
    "copia di sicurezza non riuscita, il telefono non è stato modificato: {error}":
        "the safety copy failed, the phone has not been changed: {error}",
    "Preparo i dati da ripristinare": "Preparing the data to restore",
    "File elencati ma assenti nel backup, saltati: {n}": "Files listed but missing from the backup, skipped: {n}",
    "Scrivo le chat su {name}": "Writing the chats to {name}",
    # bridge.py
    "in questa cartella non c'è un backup iPhone con chat di WhatsApp": "this folder has no iPhone backup with WhatsApp chats",
    "Esporto le chat": "Exporting the chats",
    "Collegamento o disco: {error}": "Connection or disk: {error}",
    "Errore imprevisto ({kind}): {error}": "Unexpected error ({kind}): {error}",
    # export.py
    "Tu": "You",
    "Apri allegato": "Open attachment",
    "{kind}: non presente nel backup": "{kind}: not in the backup",
    "Posizione: {place}": "Location: {place}",
    "allegati": "attachments",
    "Chat di {app}": "{app} chats",
    # anonymous.py
    "Persona {n}": "Person {n}",
    "Gruppo {n}": "Group {n}",
    "[numero nascosto]": "[hidden number]",
    "[indirizzo nascosto]": "[hidden address]",
    "testo": "text", "immagine": "image", "video": "video", "audio": "audio", "contatto": "contact",
    "posizione": "location", "sistema": "system", "link": "link", "documento": "document", "gif": "gif",
    "eliminato": "deleted", "sticker": "sticker", "altro": "other",
    # riga di comando
    "Password del backup cifrato: ": "Password of the encrypted backup: ",
    "iPhone collegati via USB: {n}. Indica quale (vedi «devices»).":
        "iPhones connected over USB: {n}. Say which one (see “devices”).",
    "Tieni l'iPhone sbloccato e, se richiesto, digita il codice.": "Keep the iPhone unlocked and enter its passcode if asked.",
    "ATTENZIONE: le chat di {app} su «{name}» saranno SOSTITUITE e il telefono si riavvierà.":
        "WARNING: the {app} chats on “{name}” will be REPLACED and the phone will restart.",
    "SOSTITUISCI": "REPLACE",
    "Scrivi {word} per continuare: ": "Type {word} to continue: ",
    "Annullato: nessuna modifica.": "Cancelled: nothing was changed.",
    "Copia di sicurezza:": "Safety copy:",
    "Fatto. Dopo il riavvio apri {app} su «{name}».": "Done. After the restart, open {app} on “{name}”.",
    "WhatsApp da iPhone a iPhone, backup ed esportazione": "Move WhatsApp between iPhones, back it up and export it",
    "dove tenere i backup ({path})": "where to keep the backups ({path})",
    "elenca gli iPhone collegati": "list the connected iPhones",
    "salva WhatsApp dal telefono": "save WhatsApp from the phone",
    "conserva l'intero backup iOS": "keep the whole iOS backup",
    "chat in HTML e JSON da un backup": "turn a backup into HTML and JSON",
    "scrive un backup su un iPhone": "write a backup to an iPhone",
    "da un iPhone a un altro": "from one iPhone to another",
    "salta la copia di sicurezza della destinazione": "skip the safety copy of the destination",
    "sì": "yes", "no": "no",
    "{app}: {version}; backup cifrati: {encrypted}; Trova il mio iPhone attivo: {find_my}":
        "{app}: {version}; encrypted backups: {encrypted}; Find My iPhone on: {find_my}",
    "Chat: {chats}, messaggi: {messages}, allegati: {files}": "Chats: {chats}, messages: {messages}, attachments: {files}",
    "origine e destinazione coincidono": "origin and destination are the same iPhone",
    "Errore: {error}": "Error: {error}",
    "Interrotto.": "Interrupted.",
}
