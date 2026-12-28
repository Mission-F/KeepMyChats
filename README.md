<p align="center">
  <img src="docs/hero.png" alt="KeepMyChats: your WhatsApp chats, safe on your Mac and ready for your next iPhone">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/price-%240%2C%20free-F9F871" alt="Price: $0, free">
  <img src="https://img.shields.io/badge/macOS-13%20or%20later-0F3460" alt="macOS 13 or later">
  <img src="https://img.shields.io/badge/WhatsApp%20%26%20Business-iPhone-0F3460" alt="WhatsApp and WhatsApp Business for iPhone">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-E94560" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/Mission-F/KeepMyChats/releases/latest/download/KeepMyChats.dmg"><img src="https://img.shields.io/badge/Download%20free%20for%20Mac-E94560?style=for-the-badge&logo=apple&logoColor=white" height="40" alt="Download free for Mac"></a>
</p>

<h3 align="center">It’s free. All of it.</h3>

<p align="center">KeepMyChats costs nothing: no subscription, no paid version, no trial that runs out, no ads.<br>Backup, transfer, restore, search and export are all included, and the code is open.</p>

<p align="center">
  <b>English</b> · <a href="README.it.md">Italiano</a> · <a href="https://keepmychats.eu">Website</a>
</p>

<br>

<table>
  <tr>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-save.png" height="66" alt=""><br><b>Save to Mac</b><br><sub>Back up chats, photos, videos and voice messages. The phone is only read.</sub><br><br></td>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-move.png" height="66" alt=""><br><b>Move to another iPhone</b><br><sub>Take your chats from the old iPhone to the new one.</sub><br><br></td>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-restore.png" height="66" alt=""><br><b>Restore to iPhone</b><br><sub>Put a saved backup back, leaving your other apps alone.</sub><br><br></td>
    <td width="25%" align="center" valign="top"><br><img src="docs/icon-read.png" height="66" alt=""><br><b>Read and export</b><br><sub>Browse and search your chats, then keep them as web pages.</sub><br><br></td>
  </tr>
</table>

<br>

<h3 align="center">It always tells you what to do next</h3>

<p align="center">Connect the phone, follow the numbered steps, press one button.<br>If something is missing, KeepMyChats says what it is and how to fix it.</p>

<p align="center"><img src="docs/transfer.png" width="820" alt="The transfer page: check the direction, prepare the new iPhone, start"></p>

<h3 align="center">You can see where your chats are going</h3>

<p align="center">Every stage is on screen. Close the window and it carries on in the menu bar.<br>Cancel, and nothing half-finished is left on your Mac.</p>

<p align="center"><img src="docs/job.png" width="820" alt="A transfer in progress, with four stages and a progress bar"></p>

<h3 align="center">Your chats, without your phone</h3>

<p align="center">Open a backup to search messages, filter by date or look through photos and documents.<br>Export what matters as web pages and JSON, with names and phone numbers hidden if you want.</p>

<p align="center"><img src="docs/chats.png" width="820" alt="A backup open on the Mac, with the list of chats and a conversation"></p>

<br>

## Install

1. **[Download KeepMyChats](https://github.com/Mission-F/KeepMyChats/releases/latest/download/KeepMyChats.dmg)** (25 MB). It works on Apple silicon and Intel Macs with macOS 13 or later, and needs nothing else.
2. **Open the file** and drag KeepMyChats onto the Applications folder next to it.
3. **Open the app.** The first time, macOS will block it: see below.

The app is in English and Italian and follows the language of your Mac.

### The first time you open it

macOS warns that it cannot verify the app. That is because KeepMyChats is not signed with a paid Apple developer account, so Apple has not checked it. You only need to do this once per version:

- **macOS 15 or later:** close the warning, open *System Settings → Privacy & Security*, scroll down and click **Open Anyway**.
- **macOS 13 or 14:** right-click the app, choose **Open**, then **Open** again.

Do this only with a copy downloaded from this page. If you would rather not, you can build the app yourself from the code.

<details>
<summary><b>Install with Homebrew</b></summary>
<br>

```bash
brew install --cask mission-f/tap/keepmychats
```

The first time you open it, macOS shows the same warning.
</details>

<details>
<summary><b>Build it from the code</b></summary>
<br>

You need [Python 3](https://www.python.org/downloads/) and Apple's build tools. In Terminal:

```bash
xcode-select --install     # only needed once
git clone https://github.com/Mission-F/KeepMyChats.git
cd KeepMyChats
./build.sh /Applications
```
</details>

## Moving to a new iPhone

1. **On the new iPhone**, install WhatsApp and sign in with the same number.
2. **Turn off Find My iPhone** on the new phone. You can turn it back on afterwards.
3. **Check iOS**: the new phone needs the same version as the old one, or a later one.
4. **Connect both iPhones**, unlock them and tap *Trust*.
5. **Open KeepMyChats** and choose *Move to another iPhone*.

The chats already on the new phone are **replaced**, not merged. Unless you turn it off, the app saves a copy of them first.

## Your privacy

- **Nothing is uploaded.** There is no account and no server, and it works offline. The one exception is up to you:
  opening a location someone shared sends its coordinates to Apple Maps.
- **Backups stay in your home folder**, in `ChatBackups`. Unless encrypted backups are turned on for your iPhone,
  anyone who can use your Mac account can read them.
- **Use it only with your own phones**, or with the owner's permission.

## Questions

<details>
<summary><b>Does it work with Android?</b></summary>
<br>
No. It uses the backup system built into iOS, so both phones must be iPhones.
</details>

<details>
<summary><b>Why does a backup take so long?</b></summary>
<br>
The iPhone always sends its whole backup. KeepMyChats keeps only WhatsApp and discards the rest as it arrives, unless you ask for the whole iPhone.
</details>

<details>
<summary><b>How does it work?</b></summary>
<br>

It never contacts WhatsApp's servers and does not break its encryption.

1. It connects over USB and asks the iPhone for a backup, the same way Finder does.
2. iOS names each file with a hash of its location. The app recognises WhatsApp's files from that.
3. To restore, it builds a small backup that contains only WhatsApp, addressed to the destination phone.
4. The iPhone restores it without erasing anything else, then restarts.
</details>

<details>
<summary><b>I'd like to look at the code</b></summary>
<br>

| | |
|---|---|
| `app/` | The Mac app, in SwiftUI |
| `app/en.lproj/` | English texts of the app. Copy this folder to add a language |
| `wa_transfer/device.py` | Communication with the iPhone |
| `wa_transfer/backup.py` | The iOS backup format and decryption |
| `wa_transfer/export.py` | Reading and exporting chats |
| `wa_transfer/anonymous.py` | Hiding names and numbers in exports |
| `wa_transfer/jobs.py` | Complete operations, shared by the app and the command line |
| `wa_transfer/lang.py` | English texts of the engine |
| `build.sh`, `release.sh` | Build the app for this Mac, or the version to download |
| `site/` | The website |
| `tests/` | Tests with made-up data and a simulated iPhone |

The engine uses only Python's standard library, and also runs from the command line:

```bash
python3 -m wa_transfer --help
python3 -m unittest discover -s tests -t .
```
</details>

<br>

<p align="center"><sub>Released under the <a href="LICENSE">MIT license</a>. Independent project, not affiliated with or endorsed by WhatsApp, Meta or Apple.<br>The names and messages in the pictures are made up.</sub></p>
