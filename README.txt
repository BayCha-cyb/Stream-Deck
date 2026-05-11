╔══════════════════════════════════════════╗
║           REMOTE DECK - README           ║
╚══════════════════════════════════════════╝

── HOW TO BUILD THE .EXE ──────────────────

  1. Make sure Python is installed
  2. Double-click  build.bat
  3. Wait ~1 minute for it to finish
  4. Your app is ready at:  dist\RemoteDeck.exe

── HOW TO RUN ─────────────────────────────

  1. Double-click  dist\RemoteDeck.exe
  2. A tray icon appears in the bottom-right
     corner of your taskbar (system tray)
  3. The tray icon shows your phone URL, e.g:
        http://192.168.1.101:5000
  4. Open that URL on your phone's browser
  5. Done — your phone is now a remote deck!

── HOW TO QUIT ────────────────────────────

  Right-click the tray icon → Quit Remote Deck

── ADDING MORE APPS TO config.json ───────

  config.json lives next to RemoteDeck.exe.
  Add entries like this to add launch buttons:

  {
    "id": "spotify",
    "name": "Spotify",
    "icon": "🎵",
    "color_class": "music",
    "command": "start spotify",
    "process": "spotify.exe"
  }

── FILES ──────────────────────────────────

  app.py          - Main server code
  config.json     - App launch configuration
  build.bat       - Builds the .exe (run once)
  templates/      - HTML files
  static/         - CSS, JS, icons

══════════════════════════════════════════
