<p align="center"><img src="assets/logo/margus-logo.png" alt="Margus logo" width="220"></p>

<h1 align="center">Margus — Voice Assistant + AI Agent</h1>

A free voice assistant and AI agent for Windows. You talk to **Anadia**, who answers in real time in Urdu, Hindi or English. Bigger jobs go to **Margus**, an agent that works on your laptop in the background and asks you before anything important.

![Anadia and Margus](characters/vroid/lineup.jpg)

## What it can do

- **Talk naturally.** Live voice conversation that you can interrupt. It understands Urdu, Hindi and English, and mixes of them.
- **Run your laptop.** Open and close apps, change the volume, play music on YouTube, take screenshots, lock the PC, and check the battery, time and weather.
- **Remember things for you.** Reminders, notes, and a private memory of what you tell it. All of it stays on your PC.
- **Send WhatsApp messages safely.** It prepares the message and sends it only after you say yes.
- **See your screen or camera** when you turn that on, so you can ask about what is in front of you.
- **Do big jobs (optional).** With your own Anthropic key, Margus can build websites and software, write research reports, plan content, and work with files. Jobs run in their own folder, have a spending limit, and stop to ask you before they post, send, buy, log in or delete.
- **3D characters.** Anadia (three outfits) and Margus stand on the home screen and react as you talk. You can turn 3D off in Settings.

## Requirements

- Windows 10 or 11, 64-bit
- A microphone and speakers, and an internet connection
- A free **Google Gemini API key** for the voice: get one at [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
- Optional: an **Anthropic API key** for big jobs: [console.anthropic.com](https://console.anthropic.com/settings/keys). This one is paid by usage, and you set a spending limit per job.

## Install

1. Open the [latest release](https://github.com/itsanusrafiq/margus-voice-assistant/releases/latest) and download **MargusSetup.exe**.
2. Run it. It installs for your Windows user only and needs no admin rights.
3. Windows may show a SmartScreen warning because the installer is not code-signed. Choose **More info**, then **Run anyway**.
4. On first start, Anadia asks your name and city and helps you paste your Gemini key. Then press **Start** and talk.

The installer asks whether Margus should start with Windows. You can change that later in **Settings > Startup**.

- **Updates:** Margus checks GitHub for new versions by itself and tells you. Press the button in **Settings > Updates** and it downloads the installer, checks it, installs and opens again.
- **Problems:** use **Settings > Help > Report a problem**. You see the whole report first, and your keys, chats and contacts are never in it.
- **Uninstall:** use **Windows Settings > Apps**. It asks whether to delete your Margus data too; the default keeps it.

### Why does Windows warn about the installer?
The installer is not code-signed yet, so Windows SmartScreen shows "Windows protected your PC" for a new download. It is the same file that GitHub built from this source; you can compare it with the SHA-256 on the release page. Choose **More info**, then **Run anyway**. The warning fades as more people download the same version.

## Privacy

- Nothing personal ships with Margus. Your keys, contacts, memory, reminders and notes are created on your PC and stay there.
- Your API keys are locked with Windows encryption (DPAPI) and are never shown again after you save them.
- When you talk, your voice goes to Google Gemini to be understood and answered. When you give Margus a big job, the job goes to Anthropic. Nothing is sent anywhere else.
- Margus never types passwords, OTPs or card numbers, and it asks before it sends, posts, buys or deletes anything.

## Optional extras

Some features need programs that are not included in the installer. Without them, Margus still works, and those parts stay hidden.

| Feature | What it needs |
|---|---|
| Wake word ("Anadia" while voice is off) | whisper.cpp: run `setup-whispercpp.bat` (downloads about 475 MB) |
| Margus's own live browser | agent-browser with Chromium |
| Video work in big jobs | [ffmpeg](https://ffmpeg.org) on your PATH |
| Hermes background agent | Hermes agent |

## Build from source

You need Windows and Python 3.13.

```powershell
pip install -r requirements.txt pyinstaller
.\build-prod-run.ps1
```

- The script runs `tests/smoke_static.py` first and stops if it fails.
- The app is built in `softbuild\public\Margus`. The build also stops if it finds a key, contacts or a database file in it.
- `margus-pkg.iss` (Inno Setup) turns that folder into `MargusSetup.exe`.
- Set `MARGUS_PY=python` if you do not have the `py -3.13` launcher.

GitHub Actions (`.github/workflows/windows-installer.yml`) builds and tests the installer on a clean Windows machine on every push. It installs the app silently, starts it, and checks that it runs. On `main`, it then publishes the installer as the latest release.

### Code layout

- `assistant_app.py`: the main app, its tools, and the local WebSocket server (127.0.0.1 only)
- `live_mode.py`: live voice (Gemini Live)
- `margus_brain3.py`: the job agent (Claude Agent SDK)
- `ui_host.py`: the window
- `ui_redesign/build/`: the interface source; `assemble.py` builds it into `margus_ui.html`
- `chars3d/`, `vendor3d/`: the 3D characters and three.js; editable VRoid originals are in `characters/vroid/`
- `brain/`, `skills/`, `playbooks/`: knowledge the assistant uses
- `tests/`: the smoke test and the fresh-install check

### Private additions

Put your own private knowledge in `personal/` (ignored by git), using the same layout (`personal/brain`, `personal/skills`, `personal/playbooks`). `build-prod-run.ps1 -Personal` builds a version that includes it in `softbuild\dist\Margus`. Do not share that build.

## Third-party software

Margus uses open-source software. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

Margus is free to download and use. The source code is shared so you can see how it works, but it may not be copied, changed and redistributed, or sold, without permission. All rights reserved.
