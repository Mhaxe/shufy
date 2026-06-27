# ⚡ Shufy — Self-Hosted UI For You

A modern, beginner-friendly SSH file manager for the desktop. Stop typing `ls`, `cd`, and `scp` all day — Shufy gives you a clean UI to browse, edit, upload, and download files on any remote Linux server over SSH.

![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-yellow)

---

## ✨ Features

- **SSH File Explorer** — Browse your remote server's file system with a clean list or grid view
- **File Editor** — Open and edit remote files directly in the browser without downloading
- **Upload & Download** — Transfer files to and from your server with native OS dialogs in the desktop app
- **Terminal** — Run commands on your server with persistent working directory tracking (`cd` actually works)
- **Sudo Support** — Automatically handles sudo commands (`systemctl`, `ufw`, `apt`, `chmod`, etc.)
- **Saved Profiles** — Save SSH connection details and load them in one click
- **Symlink Detection** — Symlinks are detected and displayed correctly
- **Dark Terminal UI** — JetBrains Mono + Syne fonts with a green accent aesthetic

---

## 🚀 Getting Started

### Option 1 — Download the Installer (Windows)

1. Go to [Releases](https://github.com/Mhaxe/shufy/releases)
2. Download the latest `Shufy_Setup.exe`
3. Run the installer and launch Shufy from your desktop

### Option 2 — Run from Source

**Requirements**
- Python 3.10+
- A virtual environment (recommended)

```bash
git clone https://github.com/Mhaxe/shufy.git
cd shufy
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
cd shufy
python main.py
```

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| Backend | Django 6 |
| SSH / SFTP | Paramiko |
| Desktop Wrapper | PyWebView |
| Bundling | PyInstaller |
| Installer | Inno Setup |
| Frontend | Vanilla JS + Django Templates |

---

## 📁 Project Structure

```
shufy/
├── main.py               # App entry point — starts Django + pywebview window
├── shufy/
│   ├── settings.py       # Django settings
│   └── urls.py
├── explorer/
│   ├── views.py          # All SSH, SFTP, terminal logic
│   ├── urls.py
│   └── templates/
│       └── explorer/
│           ├── connect.html
│           ├── explorer.html
│           └── edit.html
├── requirements.txt
└── LICENSE
```

---

## ⚙️ Building from Source

**1. Install PyInstaller**
```bash
pip install pyinstaller
```

**2. Build the executable**
```bash
pyinstaller --noconfirm --onedir --windowed --name "Shufy" --icon "shufy.ico" --collect-all requests --add-data "explorer\templates;templates" --add-data "shufy;shufy" main.py
```

**3. Test the build**
```bash
dist\Shufy\Shufy.exe
```

**4. Build the installer**

Open your `.iss` file in Inno Setup Compiler and hit `Ctrl+F9`.

---

## 🔒 Security Notes

- SSH passwords are stored in the Django session only — never written to disk in plaintext
- Saved profiles are stored locally in `%APPDATA%\Shufy\profiles.json`
- This app is intended for personal/internal use — do not expose the Django server to a public network

---

## 🤝 Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you'd like to change.

1. Fork the repo
2. Create your branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

---

## 📄 License

[MIT](./LICENSE) — Copyright © 2026 Xam

---

## 📋 Changelog

### v1.3 — June 2026

- Added grid view for file explorer
- Fixed app icon
- Fixed file downloads in the desktop app — now uses pywebview JS bridge with a native OS save dialog
- File too large error now shows an alert instead of a blank error page
- Terminal `cd` command now tracks working directory across commands
- Terminal sudo commands now work correctly (`ufw`, `systemctl`, `apt`, `chmod`, and more)
- Fixed PyInstaller bundling — templates, database path, and auto migrations on first run