"""Esportazione anonima: toglie nomi, numeri e indirizzi email dai messaggi."""
import re
import unicodedata

from .lang import t

# Nell'ordine: indirizzi (anche gli identificativi di WhatsApp), numeri di almeno 8 cifre, parole.
TOKENS = re.compile(r"[^\s@<>()]+@[\w-]+(?:\.[\w-]+)*\.\w+|(?<!\d)\+?\d(?:[\s().\-\u200e\u2010-\u2015\u202a-\u202e\u2066-\u2069]{0,3}\d){7,}(?!\d)"
                    r"|[^\W\d_]+")
DATE = re.compile(r"(\d{1,2}[-.]\d{1,2}[-.]\d{4}|\d{4}[-.]\d{1,2}[-.]\d{1,2})(\s+\d{1,2})?")
# Parole brevi che stanno in molti nomi ma non identificano nessuno.
COMMON = {"del", "della", "dei", "dal", "dalla", "delle", "the", "and", "von", "van", "der"}
HIDDEN = "•••"


def _fold(word):
    """Senza maiuscole né accenti: «Nicolò» e «nicolo» sono la stessa parola."""
    return "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c)).casefold()


def _digits(text):
    return re.sub(r"\D", "", text.split("@")[0].split(":")[0]).removeprefix("00")


class Anonymizer:
    """Dà a ogni persona un nome di fantasia, sempre lo stesso in tutta l'esportazione."""

    def __init__(self, people, words=()):
        self.people = people  # identificativo -> nomi conosciuti
        self.aliases, self.persons, self.groups = {}, 0, 0
        words = sorted((w.strip() for w in words if w.strip()), key=len, reverse=True)
        self.extra = re.compile("|".join(rf"(?<!\w){re.escape(w)}(?!\w)" for w in words), re.I) if words else None
        self.words, self.numbers, self.title, self.repeats = {}, {}, None, None

    def alias(self, jid, chosen=None):
        if jid not in self.aliases:
            if chosen:
                self.aliases[jid] = chosen
            elif jid and jid.endswith("@g.us"):
                self.groups += 1
                self.aliases[jid] = t("Gruppo {n}", n=self.groups)
            else:
                self.persons += 1
                self.aliases[jid] = t("Persona {n}", n=self.persons)
        return self.aliases[jid]

    def enter(self, title, jid, members):
        """Prepara le sostituzioni per una chat."""
        self.words, self.numbers = {}, {}
        for person in dict.fromkeys(members):
            alias = self.alias(person)
            if _digits(person):
                self.numbers[_digits(person)] = alias
            for name in self.people.get(person, ()):
                parts = [_fold(p) for p in re.findall(r"[^\W\d_]+", name)]
                long = [p for p in parts if len(p) > 2 and p not in COMMON]
                for word in {*(long or parts), "".join(parts)} - {""}:
                    # Un nome che hanno in due non può indicare una persona sola.
                    self.words[word] = alias if self.words.get(word, alias) == alias else HIDDEN
        group = jid.endswith("@g.us") and len(title) > 2
        self.title = (re.compile(rf"(?<!\w){re.escape(title)}(?!\w)", re.I), self.alias(jid)) if group else None
        names = sorted({*self.words.values()}, key=len, reverse=True)
        self.repeats = re.compile(rf"({'|'.join(map(re.escape, names))})(?:\s+\1)+(?!\w)") if names else None

    def _token(self, m):
        text = m[0]
        if "@" in text:
            return self.numbers.get(_digits(text)) or t("[indirizzo nascosto]")
        if text[-1].isdigit():
            return text if DATE.fullmatch(text) else self.numbers.get(_digits(text)) or t("[numero nascosto]")
        return self.words.get(_fold(text), text)

    def clean(self, text):
        if not text:
            return text
        # I pezzi già sostituiti non vengono riletti: il nome scelto resta com'è.
        for rule, new in ((self.extra, HIDDEN), self.title or (None, "")):
            if rule:
                parts = rule.split(text)
                if len(parts) > 1:
                    return new.join(map(self.clean, parts))
        text = TOKENS.sub(self._token, text)
        return self.repeats.sub(r"\1", text) if self.repeats else text

    def message(self, m, author):
        m["mittente"] = m["mittente"] if m["mio"] else self.alias(author)
        # Avvisi, biglietti da visita e posizioni dicono quasi sempre chi è la persona.
        m["testo"] = None if m["tipo"] in ("sistema", "contatto", "posizione") else self.clean(m["testo"])
        m.pop("posizione", None)
        if m["tipo"] == "contatto" or (m["allegato"] or "").lower().endswith(".vcf"):
            m["allegato"] = None
