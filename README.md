# noir.

**Your PC, in your pocket.**

A lightweight, self-hosted Windows remote with a compact monochrome interface. Open it from a phone browser on your local network. No Noir cloud account, subscription or desktop browser required.

> Preview release — developed for Windows 11 / Python 3.12. The original implementation was tested on one Windows PC; the portable repository build requires additional Windows testing.

## Interface

<p align="center">
  <img src="screenshots/music.png" width="30%" alt="Music playback">
  <img src="screenshots/control.png" width="30%" alt="PC controls">
  <img src="screenshots/touch.png" width="30%" alt="Remote touchpad">
</p>

More views: [Bedtime controls](screenshots/bedtime.png) · [Keyboard and clipboard](screenshots/keyboard-clipboard.png). Screenshots show the original Windows-tested Compact interface.

## Features

- **Music:** YTM-RS playback, seek, current queue, search and play, recent tracks and sleep timer. Search results play immediately; adding global search results to the queue is not supported.
- **Display:** hardware brightness via DDC/CI, display on/off, and an optional native system tray brightness utility.
- **Audio:** Windows master volume, output switching and grouped per-application audio sessions.
- **Touch:** trackpad, clicks, scrolling, text entry and clipboard transfer.
- **Power:** lock, sleep, restart, shutdown, scheduled shutdown and bedtime mode.
- **Interface:** pure black, compact mobile layout, no frontend build chain.

## Quick start

Requires Windows 10/11 (Windows 11 tested in the original build), Python 3.12, and a phone on the same trusted private network. For music, install YTM-RS with its local WebSocket server enabled on port 26540. Music search uses YouTube Music via ytmusicapi and requires internet access. Other controls do not require YTM-RS.

Download or clone this repository, open PowerShell in its root, then run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m noir
```

Open the private URL printed in the terminal on your phone. On iOS you can add it to your home screen using Safari's Share menu. Keep the terminal open for manual operation. If Windows Firewall prompts, allow access on **Private networks only**. Never disable the firewall.

Optional tray utility (in a second terminal):

```powershell
.\.venv\Scripts\pythonw.exe brightness_tray.pyw
```

Optional installation into LocalAppData with login startup (run after manual testing):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

The installer creates a separate app directory, virtual environment and Startup shortcuts. It does not modify existing Noir or Acer tray installations. If another server is using port 8765, stop it or choose another port before running this build. To uninstall: run `uninstall.ps1` the same way. It removes this release's startup entries and processes; the installed files remain for manual removal.

## Configuration

Environment variables (set before launching; persistent user variables can be set using Windows Environment Variables settings):

| Variable | Default | Purpose |
| --- | --- | --- |
| `NOIR_BIND_IP` | Automatically selected IPv4 | Select a specific local interface |
| `NOIR_PORT` | `8765` | HTTP port |
| `NOIR_MONITOR` | `0` | DDC/CI monitor index or identifier |
| `NOIR_YTM_EXE` | `%LOCALAPPDATA%/Programs/ytm-rs/ytm-rs.exe` | Custom player path |

List supported external monitors after installing dependencies:

```powershell
.\.venv\Scripts\python.exe -c "import screen_brightness_control as s; print(s.list_monitors_info(method='vcp'))"
```

Enable DDC/CI in your monitor's on-screen menu if required. The tray and web remote share a mutex to serialize hardware access. Built-in laptop displays and unsupported monitor connections may not work. Audio output switching depends on the specified pycaw release and Windows audio APIs.

## Security

**Only run on a trusted private LAN.** Noir provides sensitive remote controls including clipboard access, keyboard input and shutdown. Its random URL token acts as a bearer credential. HTTP is not encrypted, so anyone able to observe the connection may capture it. Do not expose the port to the internet, forward it on your router, publish the URL, or share screenshots containing it. The server checks the request host and requires a custom request header for mutations; these checks are not a replacement for TLS or strong authentication. See [SECURITY.md](SECURITY.md).

## Implementation

`noir/server.py` contains the HTTP server, YTM-RS WebSocket bridge and Windows integration; `noir/index.html` contains the dependency-free mobile interface; `noir/display.py` handles shared monitor access; `brightness_tray.pyw` is an optional native tray utility. Audio operations use a dedicated COM worker with no idle polling. The music reader is activated by client requests or an active music timer.

An earlier local build measured about 47 MB working set and near-zero idle CPU on the developer's PC. These are observations, not a benchmark or guarantee for this release.

## Development

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Static and mocked tests do not replace real Windows hardware testing. See [TESTING.md](TESTING.md) for a release checklist. Contributions and issue reports are welcome; never attach private URLs, tokens or clipboard contents.

Noir is an independent project, not affiliated with YouTube, Google, Microsoft or YTM-RS.
