<img src="app/icon.png" width="128" alt="">

# KeepMyChats: Chat Backup & Transfer

**Sposta le chat di WhatsApp da un iPhone all'altro, salvale sul Mac e rileggile quando vuoi.**

Gratis, funziona interamente sul tuo Mac, senza account. *[Read in English](README.md)*

![La schermata iniziale con le quattro azioni](docs/home-it.png)

## Cosa puoi fare

- **Trasferire**: copia chat, foto, video e audio dal vecchio iPhone al nuovo.
- **Salvare**: conserva sul Mac i dati WhatsApp di un iPhone. Il telefono viene solo letto.
- **Ripristinare**: rimetti un backup su un iPhone senza toccare le altre app.
- **Leggere ed esportare**: sfoglia le chat, cerca, filtra per periodo o tipo, esporta in pagine web e JSON.

Funziona con WhatsApp e WhatsApp Business, non con i telefoni Android. È in italiano e in inglese, secondo la
lingua del Mac.

## Stato del progetto

Prima versione. Tutto è provato con telefoni simulati. Su un iPhone vero finora è stato provato solo il collegamento:
**backup, ripristino e trasferimento non sono ancora confermati**. Prima di ripristinare o trasferire, fai un backup
completo del telefono di destinazione con il Finder.

## Installazione

Servono macOS 13 o successivo, Python 3 e gli strumenti di Xcode (`xcode-select --install`). Questi comandi scaricano il progetto
e creano l'app in Applicazioni:

    git clone https://github.com/Mission-F/KeepMyChats.git
    cd KeepMyChats
    ./build.sh /Applications

## Passare a un nuovo iPhone

1. Sul nuovo iPhone installa WhatsApp e accedi con lo stesso numero.
2. Disattiva «Trova il mio iPhone» sul nuovo telefono; potrai riattivarlo alla fine.
3. Controlla che abbia la stessa versione di iOS del vecchio, o una successiva.
4. Collega entrambi gli iPhone, sbloccali e tocca «Autorizza».
5. Apri KeepMyChats e scegli **Passa a un altro iPhone**.

Le chat già presenti sul nuovo telefono vengono **sostituite**, non unite. Di norma l'app ne salva prima una copia.
Puoi chiudere la finestra: l'app continua nella barra dei menu e lì mostra l'avanzamento.

## Privacy

L'app non carica nulla online e funziona senza internet. L'unica eccezione dipende da te: se apri una posizione
ricevuta in chat, le coordinate vengono inviate a Mappe di Apple. I backup stanno in `~/ChatBackups` e, se sull'iPhone
non sono attivi i backup codificati, **può leggerli chiunque usi il tuo account sul Mac**.

Usala solo con i tuoi telefoni o con il permesso del proprietario.

## Licenza

[MIT](LICENSE): puoi usarla, modificarla e condividerla liberamente.

---

Progetto indipendente, non affiliato a WhatsApp, Meta o Apple, né approvato da loro.
