<p align="center">
  <img src="docs/hero-it.png" alt="KeepMyChats: le tue chat WhatsApp, al sicuro sul Mac e pronte per il prossimo iPhone">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/prezzo-0%20%E2%82%AC%2C%20gratis-F9F871" alt="Prezzo: 0 €, gratis">
  <img src="https://img.shields.io/badge/macOS-13%20o%20successivo-0F3460" alt="macOS 13 o successivo">
  <img src="https://img.shields.io/badge/WhatsApp%20e%20Business-iPhone-0F3460" alt="WhatsApp e WhatsApp Business per iPhone">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licenza-MIT-E94560" alt="Licenza MIT"></a>
</p>

<p align="center">
  <a href="https://github.com/Mission-F/KeepMyChats/releases/latest/download/KeepMyChats.dmg"><img src="https://img.shields.io/badge/Scarica%20gratis%20per%20Mac-E94560?style=for-the-badge&logo=apple&logoColor=white" height="40" alt="Scarica gratis per Mac"></a>
</p>

<h3 align="center">È gratis. Tutto quanto.</h3>

<p align="center">KeepMyChats non costa nulla: niente abbonamento, niente versione a pagamento, niente prova che scade, niente pubblicità.<br>Backup, trasferimento, ripristino, ricerca ed esportazione sono tutti inclusi, e il codice è aperto.</p>

<p align="center">
  <a href="README.md">English</a> · <b>Italiano</b> · <a href="https://keepmychats.eu/it/">Sito</a>
</p>

<br>

<table>
  <tr>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-save.png" height="66" alt=""><br><b>Salva sul Mac</b><br><sub>Copia chat, foto, video e messaggi vocali. Il telefono viene solo letto.</sub><br><br></td>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-move.png" height="66" alt=""><br><b>Passa a un altro iPhone</b><br><sub>Porta le chat dal vecchio iPhone al nuovo.</sub><br><br></td>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-restore.png" height="66" alt=""><br><b>Ripristina su iPhone</b><br><sub>Rimetti un backup sul telefono senza toccare le altre app.</sub><br><br></td>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-read.png" height="66" alt=""><br><b>Leggi ed esporta</b><br><sub>Sfoglia le chat, cerca nei messaggi e conservali come pagine web.</sub><br><br></td>
  </tr>
</table>

<br>

<h3 align="center">Ti dice sempre cosa fare</h3>

<p align="center">Colleghi il telefono, segui i passi numerati, premi un pulsante.<br>Se manca qualcosa, KeepMyChats ti dice cosa e come rimediare.</p>

<p align="center"><img src="docs/transfer-it.png" width="820" alt="La pagina di trasferimento: controlli la direzione, prepari il nuovo iPhone, avvii"></p>

<h3 align="center">Vedi dove stanno andando le tue chat</h3>

<p align="center">Ogni fase è sullo schermo. Se chiudi la finestra, continua nella barra dei menu.<br>Se annulli, sul Mac non resta nulla di incompleto.</p>

<p align="center"><img src="docs/job-it.png" width="820" alt="Un trasferimento in corso, con quattro fasi e la barra di avanzamento"></p>

<h3 align="center">Le tue chat, senza telefono</h3>

<p align="center">Apri un backup per cercare nei messaggi, filtrare per data o sfogliare foto e documenti.<br>Esporta quello che ti serve in pagine web e JSON, nascondendo nomi e numeri se vuoi.</p>

<p align="center"><img src="docs/chats-it.png" width="820" alt="Un backup aperto sul Mac, con l'elenco delle chat e una conversazione"></p>

<br>

## Installazione

1. **[Scarica KeepMyChats](https://github.com/Mission-F/KeepMyChats/releases/latest/download/KeepMyChats.dmg)** (25 MB). Funziona sui Mac con chip Apple e Intel, da macOS 13 in poi, e non serve altro.
2. **Apri il file** e trascina KeepMyChats sulla cartella Applicazioni lì accanto.
3. **Apri l'app.** La prima volta macOS la bloccherà: leggi qui sotto.

L'app è in italiano e in inglese, secondo la lingua del Mac.

### La prima volta che la apri

macOS avvisa che non può verificare l'app. Succede perché KeepMyChats non è firmata con un account sviluppatore Apple a pagamento, quindi Apple non l'ha controllata. Basta farlo una volta per ogni versione:

- **macOS 15 o successivo:** chiudi l'avviso, apri *Impostazioni di Sistema → Privacy e sicurezza*, scorri in basso e fai clic su **Apri comunque**.
- **macOS 13 o 14:** fai clic destro sull'app, scegli **Apri**, poi ancora **Apri**.

Fallo solo con una copia scaricata da questa pagina. Se preferisci, puoi creare tu l'app dal codice.

<details>
<summary><b>Installare con Homebrew</b></summary>
<br>

```bash
brew install --cask mission-f/tap/keepmychats
```

Alla prima apertura macOS mostra lo stesso avviso.
</details>

<details>
<summary><b>Creare l'app dal codice</b></summary>
<br>

Servono [Python 3](https://www.python.org/downloads/) e gli strumenti di sviluppo Apple. Nel Terminale:

```bash
xcode-select --install     # solo la prima volta
git clone https://github.com/Mission-F/KeepMyChats.git
cd KeepMyChats
./build.sh /Applications
```
</details>

## Passare a un nuovo iPhone

1. **Sul nuovo iPhone** installa WhatsApp e accedi con lo stesso numero.
2. **Disattiva «Trova il mio iPhone»** sul nuovo telefono. Potrai riattivarlo alla fine.
3. **Controlla iOS**: il nuovo telefono deve avere la stessa versione del vecchio, o una successiva.
4. **Collega entrambi gli iPhone**, sbloccali e tocca *Autorizza*.
5. **Apri KeepMyChats** e scegli *Passa a un altro iPhone*.

Le chat già presenti sul nuovo telefono vengono **sostituite**, non unite. Se non lo disattivi, l'app ne salva prima una copia.

## La tua privacy

- **Nulla viene caricato online.** Non ci sono account né server, e funziona senza internet. L'unica eccezione dipende
  da te: se apri una posizione ricevuta in chat, le coordinate vanno a Mappe di Apple.
- **I backup restano nella tua cartella Inizio**, in `ChatBackups`. Se sull'iPhone non sono attivi i backup codificati,
  può leggerli chiunque usi il tuo account sul Mac.
- **Usala solo con i tuoi telefoni**, o con il permesso del proprietario.

## Domande

<details>
<summary><b>Funziona con Android?</b></summary>
<br>
No. Usa il sistema di backup di iOS, quindi entrambi i telefoni devono essere iPhone.
</details>

<details>
<summary><b>Perché un backup richiede tempo?</b></summary>
<br>
L'iPhone invia sempre il suo backup completo. KeepMyChats conserva solo WhatsApp e scarta il resto man mano che arriva, a meno che tu non chieda tutto l'iPhone.
</details>

<details>
<summary><b>Come funziona?</b></summary>
<br>

Non contatta mai i server di WhatsApp e non ne viola la cifratura.

1. Si collega via USB e chiede un backup all'iPhone, come fa il Finder.
2. iOS dà a ogni file un nome ricavato dalla sua posizione. Da quello l'app riconosce i file di WhatsApp.
3. Per ripristinare, prepara un piccolo backup con solo WhatsApp, destinato al telefono scelto.
4. L'iPhone lo ripristina senza cancellare altro, poi si riavvia.
</details>

<details>
<summary><b>Vorrei guardare il codice</b></summary>
<br>

| | |
|---|---|
| `app/` | L'app per Mac, in SwiftUI |
| `app/en.lproj/` | Testi inglesi dell'app. Copia questa cartella per aggiungere una lingua |
| `wa_transfer/device.py` | Comunicazione con l'iPhone |
| `wa_transfer/backup.py` | Formato dei backup di iOS e decifratura |
| `wa_transfer/export.py` | Lettura ed esportazione delle chat |
| `wa_transfer/anonymous.py` | Nomi e numeri nascosti nelle esportazioni |
| `wa_transfer/jobs.py` | Operazioni complete, usate dall'app e dalla riga di comando |
| `wa_transfer/lang.py` | Testi inglesi del motore |
| `build.sh`, `release.sh` | Creano l'app per questo Mac, o la versione da scaricare |
| `site/` | Il sito web |
| `tests/` | Prove con dati inventati e un iPhone simulato |

Il motore usa solo la libreria standard di Python e funziona anche da riga di comando:

```bash
python3 -m wa_transfer --help
python3 -m unittest discover -s tests -t .
```
</details>

<br>

<p align="center"><sub>Distribuito con <a href="LICENSE">licenza MIT</a>. Progetto indipendente, non affiliato a WhatsApp, Meta o Apple, né approvato da loro.<br>I nomi e i messaggi nelle immagini sono inventati.</sub></p>
