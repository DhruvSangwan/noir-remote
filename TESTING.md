# Release checklist

- [ ] Fresh Windows 11 / Python 3.12 dependency installation (including exact pycaw version).
- [ ] Manual startup, token generation, private firewall access, phone connection and home-screen shortcut.
- [ ] Reject invalid host, missing token and missing mutation header.
- [ ] YTM-RS offline/online transitions; playback, seek, search, queue, timer.
- [ ] DDC/CI read/write, non-default monitor selection, tray and remote concurrently.
- [ ] Master volume, duplicate session grouping, output switching, clean COM exit.
- [ ] Trackpad, Unicode input, clipboard, display and power actions (save work before testing).
- [ ] Installer, logout/login, uninstaller; no duplicate processes.
- [ ] Verify on a second Windows PC and monitor before claiming general compatibility.
- [ ] Choose a license and confirm rights to all included code before advertising as open source.

The packaged version has static checks and mocked tests only in the build environment. The original Compact version was tested by its developer on Windows.
