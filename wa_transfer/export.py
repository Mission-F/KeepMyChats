"""Lettura delle chat ed esportazione in HTML e JSON, con gli allegati."""
import datetime
import html
import json
import re
from pathlib import Path

from .anonymous import Anonymizer
from .backup import open_chat_db
from .lang import EN, language, t

APPLE_EPOCH = 978307200  # Core Data conta i secondi dal 2001-01-01
KINDS = {0: "testo", 1: "immagine", 2: "video", 3: "audio", 4: "contatto", 5: "posizione", 6: "sistema",
         7: "link", 8: "documento", 10: "sistema", 11: "gif", 14: "eliminato", 15: "sticker"}
# Il file JSON ha sempre campi in inglese, così il formato non dipende dalla lingua.
FIELDS = {"chat": "chat", "data": "date", "mittente": "sender", "mio": "from_me", "tipo": "type", "testo": "text",
          "allegato": "original_path", "file": "file", "posizione": "location", "importante": "starred", "id": "id"}
STYLE = """:root{color-scheme:light;--ink:#1a1a2e;--dim:#5b6178;--acc:#c22b48;--line:#e3e6ef}
body{font:15px/1.45 -apple-system,sans-serif;color:var(--ink);margin:0;min-height:100vh;background:
radial-gradient(520px at 100% 0,#e9456012,transparent),radial-gradient(620px at 0 100%,#0f346014,transparent),#f8f9fc}
main{max-width:760px;margin:auto;padding:24px 16px}a{color:var(--acc)}.m{background:#fff;box-shadow:0 2px 8px #0f346014;
border-radius:16px;padding:9px 13px;margin:6px 0;width:fit-content;max-width:75%;overflow-wrap:anywhere}
.me{background:linear-gradient(#1d4a80,#0f3460);color:#fff;margin-left:auto}.me a,.me b,.me time{color:#ffffffd0}
.s{margin:12px auto;background:none;box-shadow:none;color:var(--dim);font-size:13px;text-align:center}
.m b{font-size:13px;display:block}.m:not(.me) b{color:var(--acc)}.m:not(.me) time{color:var(--dim)}
time{font-size:11px;display:block;text-align:right}img,video{max-width:100%;border-radius:10px}li{margin:8px 0}
.t{white-space:pre-wrap}"""


def _columns(db, table):
    return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}


def _pick(db, table, alias, names):
    """Le colonne cambiano con la versione di WhatsApp: quelle assenti diventano NULL."""
    have = _columns(db, table)
    return ", ".join(f"{alias}.{n} AS {n}" if n in have else f"NULL AS {n}" for n in names)


def _number(jid):
    return "+" + jid.split("@")[0] if jid and jid.endswith("@s.whatsapp.net") else jid


class Chats:
    """Interroga ChatStorage.sqlite."""

    def __init__(self, db):
        self.db = db
        self.names = {}
        if _columns(db, "ZWAPROFILEPUSHNAME") >= {"ZJID", "ZPUSHNAME"}:
            self.names = dict(db.execute("SELECT ZJID, ZPUSHNAME FROM ZWAPROFILEPUSHNAME").fetchall())
        self.select = ", ".join([
            "m.ZCHATSESSION AS ZCHATSESSION",
            _pick(db, "ZWAMESSAGE", "m", ["Z_PK", "ZISFROMME", "ZMESSAGETYPE", "ZMESSAGEDATE", "ZTEXT", "ZSTARRED"]),
            _pick(db, "ZWAGROUPMEMBER", "g", ["ZCONTACTNAME", "ZMEMBERJID"]),
            _pick(db, "ZWAMEDIAITEM", "i", ["ZMEDIALOCALPATH", "ZTITLE", "ZVCARDNAME", "ZLATITUDE", "ZLONGITUDE"])])
        self.order = "m.ZSORT" if "ZSORT" in _columns(db, "ZWAMESSAGE") else "m.ZMESSAGEDATE"
        self.titles = {}
        self.chats = []
        counts = dict(db.execute("SELECT ZCHATSESSION, count(*) FROM ZWAMESSAGE GROUP BY 1").fetchall())
        for c in db.execute("SELECT Z_PK, ZCONTACTJID, ZPARTNERNAME, ZLASTMESSAGEDATE FROM ZWACHATSESSION "
                            "WHERE ZCONTACTJID IS NOT NULL ORDER BY ZLASTMESSAGEDATE DESC").fetchall():
            title = c["ZPARTNERNAME"] or _number(c["ZCONTACTJID"])
            self.titles[c["Z_PK"]] = title
            last = c["ZLASTMESSAGEDATE"]
            self.chats.append({"id": c["Z_PK"], "nome": title, "jid": c["ZCONTACTJID"],
                               "gruppo": c["ZCONTACTJID"].endswith("@g.us"), "messaggi": counts.get(c["Z_PK"], 0),
                               "ultimo": last + APPLE_EPOCH if last else None})

    def _item(self, r):
        title = self.titles.get(r["ZCHATSESSION"], "")
        sender = t("Tu") if r["ZISFROMME"] else (
            r["ZCONTACTNAME"] or self.names.get(r["ZMEMBERJID"]) or _number(r["ZMEMBERJID"]) or title)
        when = r["ZMESSAGEDATE"]
        item = {"id": r["Z_PK"], "chat": r["ZCHATSESSION"], "istante": when + APPLE_EPOCH if when is not None else None,
                "mittente": sender, "autore": r["ZMEMBERJID"], "mio": bool(r["ZISFROMME"]),
                "tipo": KINDS.get(r["ZMESSAGETYPE"], f"altro ({r['ZMESSAGETYPE']})"),
                "testo": r["ZTEXT"] or r["ZTITLE"] or r["ZVCARDNAME"], "allegato": r["ZMEDIALOCALPATH"]}
        if r["ZMESSAGETYPE"] == 5 and r["ZLATITUDE"] is not None:
            item["posizione"] = [r["ZLATITUDE"], r["ZLONGITUDE"]]
        if r["ZSTARRED"]:
            item["importante"] = True
        return item

    def people(self):
        """Tutti i nomi conosciuti di ogni persona, e chi fa parte di ogni gruppo."""
        names, members = {}, {}
        for jid, name in self.names.items():
            names.setdefault(jid, set()).add(name or "")
        for c in self.chats:
            names.setdefault(c["jid"], set()).add(c["nome"])
        for r in self.db.execute(f"SELECT {_pick(self.db, 'ZWAGROUPMEMBER', 'g', ['ZCHATSESSION', 'ZMEMBERJID', 'ZCONTACTNAME'])} "
                                 "FROM ZWAGROUPMEMBER g").fetchall():
            if r["ZMEMBERJID"]:
                names.setdefault(r["ZMEMBERJID"], set()).add(r["ZCONTACTNAME"] or "")
                members.setdefault(r["ZCHATSESSION"], []).append(r["ZMEMBERJID"])
        return names, members

    def messages(self, chat=None, kinds=None, search=None, since=None, until=None, limit=None, offset=0):
        """Messaggi in ordine cronologico. Con limit: i più recenti, saltandone `offset`.

        since/until sono istanti Unix, con until escluso.
        """
        where, args = ["m.ZCHATSESSION IS NOT NULL"], []
        if chat is not None:
            where.append("m.ZCHATSESSION = ?")
            args.append(chat)
        if kinds:
            codes = [n for n, k in KINDS.items() if k in kinds]
            where.append(f"m.ZMESSAGETYPE IN ({','.join('?' * len(codes))})")
            args += codes
        if search:
            where.append("m.ZTEXT LIKE ? ESCAPE '\\'")
            args.append("%" + re.sub(r"([\\%_])", r"\\\1", search) + "%")
        for op, value in ((">=", since), ("<", until)):
            if value is not None:
                where.append(f"m.ZMESSAGEDATE {op} ?")
                args.append(value - APPLE_EPOCH)
        order = self.order if chat is not None else "m.ZMESSAGEDATE"
        sql = (f"SELECT {self.select} FROM ZWAMESSAGE m LEFT JOIN ZWAGROUPMEMBER g ON g.Z_PK = m.ZGROUPMEMBER "
               f"LEFT JOIN ZWAMEDIAITEM i ON i.Z_PK = m.ZMEDIAITEM WHERE {' AND '.join(where)} ORDER BY {order}")
        if limit is None:
            return [self._item(r) for r in self.db.execute(sql + ", m.Z_PK", args)]
        rows = self.db.execute(sql + " DESC, m.Z_PK DESC LIMIT ? OFFSET ?", [*args, limit, offset]).fetchall()
        return [self._item(r) for r in reversed(rows)]


def find_media(source, app, rel):
    """Riga del Manifest per un allegato citato nel database, o None."""
    if not rel or ".." in rel.split("/"):
        return None
    rel = rel.lstrip("/")
    return source.find(app.domain, "Message/" + rel) or source.find(app.domain, rel)


def _page(title, body):
    return (f'<!doctype html><html lang="{language()}"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width"><title>{html.escape(title)}</title><style>{STYLE}</style>'
            f"<main><h1>{html.escape(title)}</h1>{body}</main></html>")


def _kind(m):
    return t(m["tipo"]) if m["tipo"] in EN else t("altro")


def _record(m):
    return {**{FIELDS[k]: v for k, v in m.items()}, "type": EN.get(m["tipo"], m["tipo"].replace("altro", "other"))}


def _render(m):
    out = [] if m["mio"] or m["tipo"] == "sistema" else [f"<b>{html.escape(m['mittente'])}</b>"]
    if m.get("file"):
        url = html.escape(m["file"], quote=True)
        out.append({"immagine": f'<a href="{url}"><img loading="lazy" src="{url}"></a>',
                    "sticker": f'<img loading="lazy" width="140" src="{url}">',
                    "video": f'<video controls preload="none" src="{url}"></video>',
                    "gif": f'<video controls loop preload="none" src="{url}"></video>',
                    "audio": f'<audio controls preload="none" src="{url}"></audio>',
                    }.get(m["tipo"], f'<a href="{url}">{t('Apri allegato')}</a>'))
    elif m["allegato"]:
        out.append("<i>[" + html.escape(t("{kind}: non presente nel backup", kind=_kind(m))) + "]</i>")
    if m.get("posizione"):
        lat, lon = m["posizione"]
        out.append(t("Posizione: {place}", place=f"{lat}, {lon}"))
    if m["testo"]:
        out.append(f'<div class="t">{html.escape(m["testo"])}</div>')
    elif not m["allegato"] and not m.get("posizione"):
        out.append(f"<i>[{html.escape(_kind(m))}]</i>")
    stamp = (m["data"] or "") + (" ★" if m.get("importante") else "")
    stamp = f"<time>{stamp}</time>" if stamp else ""
    cls = "m s" if m["tipo"] == "sistema" else "m me" if m["mio"] else "m"
    return f'<div class="{cls}">{"".join(out)}{stamp}</div>'


def export(source, app, out, only=None, since=None, until=None, progress=lambda pct: None, *,
           anonymous=False, alias=None, hide=(), media=True, dates=True, data=True):
    """only: id delle chat da esportare (None = tutte).

    anonymous: nomi di fantasia al posto di nomi e numeri; alias è quello scelto, se la chat è una sola,
    e hide sono altre parole da nascondere. media, dates, data: allegati, date e copia JSON.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    totals, links = {"chat": 0, "messaggi": 0, "allegati": 0}, []
    with open_chat_db(source, app) as db:
        store = Chats(db)
        chosen = [c for c in store.chats if only is None or c["id"] in only]
        if anonymous:
            names, members = store.people()
            mask = Anonymizer(names, hide)
            if len(chosen) == 1 and (alias or "").strip():
                mask.alias(chosen[0]["jid"], alias.strip())
        for n, chat in enumerate(chosen, 1):
            rows = store.messages(chat["id"], since=since, until=until)
            if not rows and (since is not None or until is not None):
                continue  # nessun messaggio nel periodo scelto
            title, jid = chat["nome"], chat["jid"]
            if anonymous:
                inside = [*members.get(chat["id"], ()), *(m["autore"] for m in rows if m["autore"])] if chat["gruppo"] else [jid]
                title = mask.alias(jid)
                mask.enter(chat["nome"], jid, inside)
            slug = f"{n:04d}-" + (re.sub(r"[^\w-]+", "_", title).strip("_")[:50] or "chat")
            for k, m in enumerate(rows, 1):
                when, author = m.pop("istante"), m.pop("autore")
                m["data"] = None if when is None or not dates else datetime.datetime.fromtimestamp(when).isoformat(" ", "seconds")
                if anonymous:
                    mask.message(m, author or jid)
                if not media:
                    m["allegato"] = None
                row = find_media(source, app, m["allegato"])
                # Il percorso originale contiene il numero di telefono.
                name = f"{n:04d}/{k:06d}{Path(m['allegato'] or '').suffix}" if anonymous else (m["allegato"] or "").lstrip("/")
                target = t("allegati") + "/" + name
                if row and ((out / target).exists() or source.extract(*row, out / target)):
                    m["file"] = target
                    totals["allegati"] += 1
            (out / f"{slug}.html").write_text(_page(title, "".join(map(_render, rows))), encoding="utf-8")
            if anonymous:
                jid = None
                for m in rows:
                    m["allegato"] = None
            if data:
                (out / f"{slug}.json").write_text(
                    json.dumps({"name": title, "jid": jid, "messages": [_record(m) for m in rows]}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
            links.append(f'<li><a href="{html.escape(slug, quote=True)}.html">{html.escape(title)}</a> '
                         f"({len(rows)})</li>")
            totals["chat"] += 1
            totals["messaggi"] += len(rows)
            progress(100 * n / len(chosen))
    (out / "index.html").write_text(_page(t("Chat di {app}", app=app.name), f"<ul>{''.join(links)}</ul>"), encoding="utf-8")
    return totals
