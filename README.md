# 🎮 Nexus Game Library Manager & Sorter

Nexus is a premium, high-fidelity game library manager and sorter built using **pywebview** for a native console-like desktop app experience. It aggregates and sorts game titles from multiple sources, specifically including **Steam Library Auto-Scanning**, **Xenia Canary (Xbox 360) Emulated Games**, and **Custom PC/Console Executables**, keeping track of all your play history in a unified, beautifully styled dashboard.

---

## ✨ Features

- **📊 Unified System Terminal (Dashboard)**:
  - High-fidelity statistics: total games cataloged, total hours tracked, favorites pinned, and conquered (completed) titles.
  - Interactive platform breakdown visual bars.
  - Play status summary (Unplayed, Playing, Backlog, Completed).
  - Quick-launch recently played panel with direct play button.
- **🚀 Advanced Steam Integration**:
  - Automatically queries OS registries/standard directories to detect your Steam installation.
  - Parses `steamapps/libraryfolders.vdf` to crawl multiple custom Steam library drives.
  - Parses Steam `.acf` manifests dynamically to fetch game AppIDs, titles, and installation directory structures.
  - Automatically queries Steam's official CDN to retrieve high-resolution vertical library cover capsules (`600x900`).
- **🙅 Xenia Canary Xbox 360 Emulation Scanner**:
  - Point the app to your Xenia Canary executable and ROMs folder.
  - Recursively scans ROM directory structures for `.iso`, `.xex`, and other compatible disk formats.
  - Auto-imports titles with their real file names and launches them seamlessly through Xenia.
- **💻 Custom Game Manager**:
  - Add and manage titles from any platform (PC, Nintendo Switch, PS3, etc.).
  - Browse and set custom executables, launch arguments, custom box-art URLs, genres, release years, developers, and personal play notes.
- **⏱️ Dual Playtime Tracking**:
  - **Direct Process Tracking**: For emulators or executables launched directly, Nexus polls the spawned subprocess state.
  - **Steam Process Scan Tracking**: For Steam titles launched via `steam://` URL protocols, a background monitor scans the active system process table (via `psutil`) matching on the game's manifest installation directory to count play seconds accurately.
  - **Manual Session Stop**: If a game uses complex third-party launcher loops, the active session overlay allows clicking "Stop Tracking" at any point to manually save session duration.
- **🎨 Elite Gamer UI**:
  - Modern deep-slate aesthetic with pulsing neon violet and green highlights.
  - Dynamic as-you-type fuzzy searching.
  - Advanced library sorting (Alphabetical A-Z/Z-A, Playtime, Last Played, Rating).
  - Quick-filter status tabs (All, Unplayed, Playing, Completed, Backlog).
  - Native file/folder picker integration for paths (no manual typing needed).

---

## 🛠️ Repository Architecture

The app is built using a clean separation of concerns:

- `main.py`: The entry point. Initializes pywebview, manages native file dialog prompts, and acts as the bridge connecting frontend JavaScript events with backend Python routines.
- `game_manager.py`: Core system manager. Handles persistent state (`library.json`), scans file directories, parses Steam files, launches games, and administers background process monitoring threads.
- `library.json`: The database stores settings (Steam path, Xenia paths) and metadata schemas for all cataloged games.
- `gui/`: Web-based front-end interface:
  - `index.html`: Structural frame utilizing Tailwind CSS and FontAwesome CDNs.
  - `app.js`: Reactive UI state binder powered by Alpine.js. Calls pywebview Python functions asynchronously and updates stats/lists dynamically.
  - `style.css`: Custom game card hover states, glassmorphism templates, and glowing animation frames.

---

## 🚀 Getting Started

### 📋 Prerequisites

To run this desktop app, you need Python 3 installed. Install the following libraries:

```bash
pip install pywebview psutil
```

### 🏃 Running the Application

Execute the entry file:

```bash
python3 main.py
```

---

## 💡 Quick Start Tutorial

On first launch, Nexus includes an interactive **"Nexus Library Guide & Tutorial"** title pre-loaded in your library. 
1. **Try Playtime Tracking**: Hover over the card, click the purple **Play** button, and watch the full-screen "Active Session Tracker" start its stopwatch. Click **Stop Tracking** to add those seconds to the title's playtime database.
2. **Scan Your Steam Library**: Go to **Settings & Scanners**, adjust the Steam path (if not auto-detected), and click **Run Steam Scanner**. Watch as your library loads instantly with official box cover art.
3. **Configure Emulators**: Enter your `xenia_canary.exe` location and ROM directory, and click **Scan Xenia Canary ROMs** to populate your Xbox 360 library.
