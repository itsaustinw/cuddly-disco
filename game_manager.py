import os
import json
import re
import platform
import subprocess
import time
import threading
import webbrowser
import uuid
import psutil

class GameManager:
    def __init__(self, data_file='library.json'):
        self.data_file = os.path.abspath(data_file)
        self.library = {
            "settings": {
                "steam_path": "",
                "xenia_path": "",
                "xenia_roms_path": "",
                "theme": "dark"
            },
            "games": {}
        }
        self.running_games = {} # game_id -> { "start_time": float, "thread": Thread, "stop_flag": Event }
        self.load_library()
        
        # Try to auto-detect Steam path if not set
        if not self.library["settings"].get("steam_path"):
            detected = self.detect_steam_path()
            if detected:
                self.library["settings"]["steam_path"] = detected
                self.save_library()

    def load_library(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if "settings" in data:
                        self.library["settings"].update(data["settings"])
                    if "games" in data:
                        self.library["games"] = data["games"]
            except Exception as e:
                print(f"Error loading library JSON: {e}")
                # Keep defaults

    def save_library(self):
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.library, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving library JSON: {e}")

    def detect_steam_path(self):
        sys_plat = platform.system()
        if sys_plat == "Windows":
            paths = [
                r"C:\Program Files (x86)\Steam",
                r"C:\Program Files\Steam",
                r"D:\Steam",
                r"D:\SteamLibrary"
            ]
            try:
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
                path, _ = winreg.QueryValueEx(key, "SteamPath")
                if path:
                    paths.insert(0, os.path.normpath(path))
            except Exception:
                pass
            for p in paths:
                if os.path.exists(p):
                    return p
        elif sys_plat == "Linux":
            paths = [
                os.path.expanduser("~/.steam/steam"),
                os.path.expanduser("~/.local/share/Steam"),
                os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.steam/steam"),
            ]
            for p in paths:
                if os.path.exists(p):
                    return p
        elif sys_plat == "Darwin":
            paths = [
                os.path.expanduser("~/Library/Application Support/Steam"),
            ]
            for p in paths:
                if os.path.exists(p):
                    return p
        return ""

    def find_steam_libraries(self, steam_path):
        libraries = [steam_path]
        vdf_path = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
        if not os.path.exists(vdf_path):
            return libraries
        
        try:
            with open(vdf_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            # Match paths inside libraryfolders.vdf
            paths = re.findall(r'"path"\s+"([^"]+)"', content)
            for p in paths:
                norm_p = os.path.normpath(p.replace("\\\\", "\\"))
                if os.path.exists(norm_p) and norm_p not in libraries:
                    libraries.append(norm_p)
        except Exception as e:
            print(f"Error parsing libraryfolders.vdf: {e}")
        return libraries

    def scan_steam_games(self, custom_path=None):
        steam_path = custom_path or self.library["settings"].get("steam_path")
        if not steam_path or not os.path.exists(steam_path):
            return []

        libraries = self.find_steam_libraries(steam_path)
        scanned_games = []

        for lib in libraries:
            steamapps_dir = os.path.join(lib, "steamapps")
            if not os.path.exists(steamapps_dir):
                continue
            
            for file in os.listdir(steamapps_dir):
                if file.endswith(".acf") and file.startswith("appmanifest_"):
                    acf_path = os.path.join(steamapps_dir, file)
                    game_info = self.parse_acf(acf_path)
                    if game_info:
                        game_id = f"steam_{game_info['appid']}"
                        
                        # High-resolution vertical library capsule image URL from Steam CDN
                        cover_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{game_info['appid']}/library_600x900.jpg"
                        # Fallback list for the UI
                        header_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{game_info['appid']}/header.jpg"
                        
                        game_data = {
                            "id": game_id,
                            "appid": game_info["appid"],
                            "title": game_info["name"],
                            "platform": "Steam",
                            "installdir": game_info["installdir"],
                            "executable": f"steam://rungameid/{game_info['appid']}",
                            "arguments": "",
                            "cover_url": cover_url,
                            "header_url": header_url,
                            "genre": "Steam Game",
                            "release_year": "N/A",
                            "developer": "N/A",
                            "playtime": 0.0, # in minutes
                            "last_played": "",
                            "status": "unplayed",
                            "rating": 0,
                            "favorite": False,
                            "notes": ""
                        }
                        scanned_games.append(game_data)
                        
        # Merge scanned games into library
        added_count = 0
        for g in scanned_games:
            gid = g["id"]
            if gid not in self.library["games"]:
                self.library["games"][gid] = g
                added_count += 1
            else:
                # Update keys that might have been missing or keep current ones
                # Preserve playtime and status, but update manifest fields if needed
                self.library["games"][gid]["installdir"] = g["installdir"]
                self.library["games"][gid]["executable"] = g["executable"]
                if not self.library["games"][gid].get("cover_url"):
                    self.library["games"][gid]["cover_url"] = g["cover_url"]
                if not self.library["games"][gid].get("header_url"):
                    self.library["games"][gid]["header_url"] = g["header_url"]
        
        if added_count > 0:
            self.save_library()
            
        return scanned_games

    def parse_acf(self, filepath):
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            print(f"Error reading acf file {filepath}: {e}")
            return None
        
        # Simple robust extraction
        appid_match = re.search(r'"appid"\s+"([^"]+)"', content)
        name_match = re.search(r'"name"\s+"([^"]+)"', content)
        installdir_match = re.search(r'"installdir"\s+"([^"]+)"', content)
        
        if appid_match and name_match:
            return {
                "appid": appid_match.group(1),
                "name": name_match.group(1),
                "installdir": installdir_match.group(1) if installdir_match else name_match.group(1)
            }
        return None

    def scan_xenia_games(self, roms_path=None, xenia_path=None):
        roms_path = roms_path or self.library["settings"].get("xenia_roms_path")
        xenia_path = xenia_path or self.library["settings"].get("xenia_path")
        
        if not roms_path or not os.path.exists(roms_path):
            return []
            
        scanned_games = []
        extensions = (".iso", ".xex", ".canary", ".gpd", ".pir")
        
        # Walk recursively
        for root, dirs, files in os.walk(roms_path):
            for file in files:
                if any(file.lower().endswith(ext) for ext in extensions):
                    rom_full_path = os.path.join(root, file)
                    base_name = os.path.splitext(file)[0]
                    
                    # Create unique ID based on file path hash or base name
                    game_id = f"xenia_{hash(rom_full_path) & 0xffffffff}"
                    
                    # Placeholder or default Xbox 360 covers
                    cover_url = "" # Let the UI handle placeholder
                    
                    game_data = {
                        "id": game_id,
                        "title": base_name,
                        "platform": "Xenia Canary",
                        "executable": xenia_path if xenia_path else "xenia_canary.exe",
                        "arguments": f'"{rom_full_path}"',
                        "rom_path": rom_full_path,
                        "cover_url": cover_url,
                        "genre": "Xbox 360",
                        "release_year": "N/A",
                        "developer": "N/A",
                        "playtime": 0.0,
                        "last_played": "",
                        "status": "unplayed",
                        "rating": 0,
                        "favorite": False,
                        "notes": ""
                    }
                    scanned_games.append(game_data)
                    
        # Merge scans
        added_count = 0
        for g in scanned_games:
            gid = g["id"]
            if gid not in self.library["games"]:
                self.library["games"][gid] = g
                added_count += 1
            else:
                self.library["games"][gid]["rom_path"] = g["rom_path"]
                self.library["games"][gid]["arguments"] = g["arguments"]
                if xenia_path:
                    self.library["games"][gid]["executable"] = xenia_path
                    
        if added_count > 0:
            self.save_library()
            
        return scanned_games

    def add_game(self, game_data):
        game_id = game_data.get("id") or f"custom_{uuid.uuid4().hex[:8]}"
        game_data["id"] = game_id
        
        # Ensure default fields are present
        defaults = {
            "title": "Unknown Game",
            "platform": "PC",
            "executable": "",
            "arguments": "",
            "cover_url": "",
            "genre": "",
            "release_year": "N/A",
            "developer": "N/A",
            "playtime": 0.0,
            "last_played": "",
            "status": "unplayed",
            "rating": 0,
            "favorite": False,
            "notes": ""
        }
        for k, v in defaults.items():
            if k not in game_data:
                game_data[k] = v
                
        self.library["games"][game_id] = game_data
        self.save_library()
        return game_data

    def delete_game(self, game_id):
        if game_id in self.library["games"]:
            del self.library["games"][game_id]
            self.save_library()
            return True
        return False

    def update_game(self, game_id, game_data):
        if game_id in self.library["games"]:
            self.library["games"][game_id].update(game_data)
            self.save_library()
            return True
        return False

    def update_settings(self, settings):
        self.library["settings"].update(settings)
        self.save_library()
        return self.library["settings"]

    def launch_game(self, game_id, on_start_cb=None, on_stop_cb=None):
        if game_id not in self.library["games"]:
            print(f"Game ID {game_id} not found in library.")
            return False, "Game not found in library"
            
        game = self.library["games"][game_id]
        platform_type = game.get("platform")
        executable = game.get("executable")
        arguments = game.get("arguments", "")
        
        # If already running, don't launch again
        if game_id in self.running_games:
            return False, "Game is already running"

        print(f"Launching game: {game['title']} ({platform_type})")
        
        start_time = time.time()
        stop_flag = threading.Event()
        
        # Update last played and status in the DB
        game["last_played"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        if game["status"] == "unplayed":
            game["status"] = "playing"
        self.save_library()
        
        if on_start_cb:
            on_start_cb(game_id)
            
        # Launch according to platform type
        process = None
        if platform_type == "Steam":
            # For Steam, launch via webbrowser protocol steam://rungameid/<appid>
            try:
                webbrowser.open(executable)
                # Since steam:// launch is fire-and-forget, we need process scanning to track playtime
                # Create a background thread to look for running process matching 'installdir'
                installdir = game.get("installdir", "")
                t = threading.Thread(target=self._monitor_steam_process, args=(game_id, installdir, start_time, stop_flag, on_stop_cb))
                t.daemon = True
                self.running_games[game_id] = {
                    "start_time": start_time,
                    "thread": t,
                    "stop_flag": stop_flag,
                    "type": "steam"
                }
                t.start()
                return True, "Launched Steam game and started monitoring process"
            except Exception as e:
                return False, f"Failed to launch Steam game: {e}"
        else:
            # Custom, Emulator, or Xenia Canary - launch directly with subprocess
            try:
                # If Xenia is not absolute path, try to run it
                # Split args properly (supporting quoted ROM paths)
                cmd = [executable]
                if arguments:
                    # Parse command line arguments properly, maintaining quotes
                    import shlex
                    # On Windows, we should split correctly without breaking drive letters or backslashes
                    try:
                        args_list = shlex.split(arguments, posix=(platform.system() != "Windows"))
                        cmd.extend(args_list)
                    except Exception:
                        cmd.append(arguments)
                
                print(f"Subprocess command: {cmd}")
                process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                t = threading.Thread(target=self._monitor_subprocess, args=(game_id, process, start_time, stop_flag, on_stop_cb))
                t.daemon = True
                self.running_games[game_id] = {
                    "start_time": start_time,
                    "thread": t,
                    "stop_flag": stop_flag,
                    "process": process,
                    "type": "direct"
                }
                t.start()
                return True, "Launched game successfully"
            except Exception as e:
                return False, f"Failed to launch executable '{executable}': {e}"

    def stop_game_tracking(self, game_id):
        """Allows manual force-stopping of playtime tracking from frontend."""
        if game_id in self.running_games:
            info = self.running_games[game_id]
            info["stop_flag"].set()
            
            # If direct process is running, optionally terminate it or just stop tracking
            if info["type"] == "direct" and "process" in info:
                try:
                    info["process"].terminate()
                except Exception:
                    pass
            
            # The thread will clean up and update playtime
            return True
        return False

    def _monitor_subprocess(self, game_id, process, start_time, stop_flag, on_stop_cb):
        """Monitors a directly launched subprocess."""
        while not stop_flag.is_set():
            # Check if subprocess exited
            if process.poll() is not None:
                break
            time.sleep(1.0)
            
        elapsed_seconds = time.time() - start_time
        elapsed_minutes = round(elapsed_seconds / 60.0, 2)
        
        # Update database
        if game_id in self.library["games"]:
            self.library["games"][game_id]["playtime"] = round(self.library["games"][game_id].get("playtime", 0.0) + elapsed_minutes, 2)
            self.save_library()
            
        if game_id in self.running_games:
            del self.running_games[game_id]
            
        if on_stop_cb:
            on_stop_cb(game_id, elapsed_minutes)

    def _monitor_steam_process(self, game_id, installdir, start_time, stop_flag, on_stop_cb):
        """Monitors Steam games by scanning running processes matching installation directory."""
        # Wait a few seconds for Steam to actually launch the game process
        time.sleep(10.0)
        
        pids_to_track = set()
        game_detected = False
        scan_count = 0
        
        while not stop_flag.is_set() and scan_count < 30: # Check for up to 60 seconds
            pids_to_track = self._find_matching_pids(installdir)
            if pids_to_track:
                game_detected = True
                print(f"Detected running process for Steam game '{installdir}': PIDs {pids_to_track}")
                break
            scan_count += 1
            time.sleep(2.0)
            
        if not game_detected:
            print(f"Could not automatically detect running process for Steam game '{installdir}' within 60s. Playtime will track manually / run until stopped.")
            # Keep monitoring as running, let user stop or we will just wait until they press Stop
            while not stop_flag.is_set():
                time.sleep(2.0)
        else:
            # Game was detected, now monitor those PIDs until they are all gone
            while not stop_flag.is_set():
                # Check if any of our tracked PIDs are still running and match installdir
                still_running = False
                for pid in list(pids_to_track):
                    if psutil.pid_exists(pid):
                        try:
                            p = psutil.Process(pid)
                            # Verify it still matches just in case PID was recycled
                            cmdline = " ".join(p.cmdline())
                            if installdir.lower() in cmdline.lower() or installdir.lower() in p.name().lower():
                                still_running = True
                                break
                        except Exception:
                            pids_to_track.remove(pid)
                    else:
                        pids_to_track.remove(pid)
                
                if not still_running:
                    # Let's do one quick scan to see if it launched a different sub-process or child
                    new_pids = self._find_matching_pids(installdir)
                    if new_pids:
                        pids_to_track = new_pids
                    else:
                        # No processes left running, game has exited!
                        print(f"All processes for Steam game '{installdir}' have closed.")
                        break
                        
                time.sleep(3.0)

        # Finished running
        elapsed_seconds = time.time() - start_time
        elapsed_minutes = round(elapsed_seconds / 60.0, 2)
        
        if game_id in self.library["games"]:
            self.library["games"][game_id]["playtime"] = round(self.library["games"][game_id].get("playtime", 0.0) + elapsed_minutes, 2)
            self.save_library()
            
        if game_id in self.running_games:
            del self.running_games[game_id]
            
        if on_stop_cb:
            on_stop_cb(game_id, elapsed_minutes)

    def _find_matching_pids(self, installdir):
        pids = set()
        if not installdir:
            return pids
        for proc in psutil.process_iter(['pid', 'name', 'exe', 'cmdline']):
            try:
                name = proc.info.get('name') or ''
                exe = proc.info.get('exe') or ''
                cmdline = proc.info.get('cmdline') or []
                cmdline_str = " ".join(cmdline)
                
                # We check if installdir matches name, executable, or command line
                if (installdir.lower() in name.lower() or 
                    (exe and installdir.lower() in exe.lower()) or 
                    installdir.lower() in cmdline_str.lower()):
                    # Filter out Steam itself and other false positives
                    if "steam.exe" not in name.lower() and "steamwebhelper" not in name.lower():
                        pids.add(proc.info['pid'])
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return pids
