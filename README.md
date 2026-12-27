<img src="app/icon.png" width="128" alt="">

# KeepMyChats: Chat Backup & Transfer

**Move your WhatsApp chats from one iPhone to another, back them up on your Mac, and read them whenever you like.**

Free, runs entirely on your Mac, no account needed. *[Leggi in italiano](README.it.md)*

![The home screen, with its four actions](docs/home.png)

## What you can do

- **Transfer**: copy chats, photos, videos and voice messages from your old iPhone to your new one.
- **Back up**: save the WhatsApp data of an iPhone on your Mac. The phone is only read, never changed.
- **Restore**: put a saved backup back on an iPhone, leaving your other apps alone.
- **Read and export**: browse chats, search messages, filter by date or type, and export them as web pages and JSON.

It works with WhatsApp and WhatsApp Business. The app is in English and Italian, and
follows the language of your Mac.

![Reading the chats in a backup](docs/chats.png)

## Project status

Early version. Everything is tested with simulated phones. On a real iPhone only the connection has been tried so far:
**backup, restore and transfer have not been confirmed yet**. Make a full backup of the destination phone in Finder
before restoring or transferring.

## What you need

- a Mac with macOS 13 or later, and Python 3
- a USB cable for each iPhone
- Xcode Command Line Tools, to build the app (`xcode-select --install`)

It does not work with Android phones.

## Install

This downloads the project and creates `KeepMyChats.app` in Applications:

    git clone https://github.com/Mission-F/KeepMyChats.git
    cd KeepMyChats
    ./build.sh /Applications

## Transfer to a new iPhone

1. On the new iPhone, install WhatsApp and sign in with the same phone number.
2. Turn off Find My iPhone on the new phone. You can turn it back on afterwards.
3. Check that the new phone runs the same iOS version as the old one, or a later one.
4. Connect both iPhones, unlock them, and tap Trust.
5. Open KeepMyChats and choose **Move to another iPhone**.

The chats already on the new phone are **replaced**, not merged. By default the app saves a copy of them first.
The old phone sends its whole backup and the app keeps only WhatsApp, so this can take a while. You can close the
window: the app carries on in the menu bar and shows its progress there.

## Your privacy

The app uploads nothing and works offline. The one exception is up to you: opening a shared location sends its
coordinates to Apple Maps. Backups are stored in `~/ChatBackups`.
Unless encrypted backups are turned on for your iPhone, **anyone who can use your Mac account can read them**.

Only use it with your own phones, or with the owner's permission.

## How it works

The app uses the standard local backup built into iOS. It does not touch WhatsApp's servers or break its encryption.

1. It connects over USB and asks the iPhone for a backup, the same way Finder does.
2. iOS names each file with a hash of its location. The app recognises WhatsApp's files and discards the rest.
3. To restore, it builds a small backup that contains only WhatsApp and is addressed to the destination phone.
4. The iPhone restores that backup without erasing anything else, then restarts.

| Folder | Contents |
|---|---|
| `app/` | the Mac interface, in SwiftUI |
| `wa_transfer/device.py` | communication with the iPhone |
| `wa_transfer/backup.py` | the iOS backup format and decryption |
| `wa_transfer/export.py` | reading and exporting chats |
| `app/en.lproj/` | English texts of the interface. To add a language, copy this folder |
| `wa_transfer/lang.py` | English texts of the engine |
| `wa_transfer/jobs.py` | complete operations, shared by the app and the command line |
| `tests/` | tests with made-up data and a simulated iPhone |

The engine also works from the command line: `python3 -m wa_transfer --help`

Run the tests with `python3 -m unittest discover -s tests -t .`

## License

[MIT](LICENSE): free to use, change and share.

---

KeepMyChats is an independent project, not affiliated with or endorsed by WhatsApp, Meta or Apple.
