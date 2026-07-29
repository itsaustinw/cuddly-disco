import os
import sys
import webview
from game_manager import GameManager

class Api:
    def __init__(self, manager):
        self.manager = manager
        self.window = None

    def set_window(self, window):
        self.window = window

    # NATIVE PICKER DIALOGS
    def select_folder(self):
        """Opens a native OS folder selection dialog."""
        if not self.window:
            return ""
        try:
            result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
            if result and len(result) > 0:
                # Returns path as string
                return result[0]
        except Exception as e:
            print(f"Exception in select_folder: {e}")
        return ""

    def select_file(self):
        """Opens a native OS file selection dialog (filtering for executable targets)."""
        if not self.window:
            return ""
        try:
            # Custom file types filter
            file_types = ('Executable Files (*.exe;*.xex;*.iso;*.sh;*.app)', 'All Files (*.*)')
            result = self.window.create_file_dialog(webview.OPEN_DIALOG, file_types=file_types)
            if result and len(result) > 0:
                return result[0]
        except Exception as e:
            print(f"Exception in select_file: {e}")
        return ""

    # CORE LIBRARY GETTERS & SETTERS
    def get_games(self):
        """Returns the dictionary of all library games."""
        return self.manager.library.get("games", {})

    def get_settings(self):
        """Returns the dictionary of manager settings."""
        return self.manager.library.get("settings", {})

    def save_settings(self, settings):
        """Saves settings configuration block."""
        return self.manager.update_settings(settings)

    # GAME ACTION HANDLERS
    def scan_steam(self, custom_path=None):
        """Runs the automated Steam scanning algorithm and returns scanned items."""
        return self.manager.scan_steam_games(custom_path)

    def scan_xenia(self, roms_path=None, xenia_path=None):
        """Runs Xenia ROM-directory recursive scanner and returns scanned items."""
        return self.manager.scan_xenia_games(roms_path, xenia_path)

    def add_game(self, game_data):
        """Saves a new custom title to the database."""
        return self.manager.add_game(game_data)

    def update_game(self, game_id, game_data):
        """Updates metadata attributes for a game."""
        return self.manager.update_game(game_id, game_data)

    def delete_game(self, game_id):
        """Removes a game from the database."""
        return self.manager.delete_game(game_id)

    # LAUNCHER & PROCESS MONITORING
    def launch_game(self, game_id):
        """Launches the selected game and maps lifetime states to JS triggers."""
        
        def on_start(gid):
            if self.window:
                try:
                    # Notify frontend that the process has successfully started
                    self.window.evaluate_js(f"if (window.onGameStarted) window.onGameStarted('{gid}');")
                except Exception as e:
                    print(f"JS evaluate_js onGameStarted failed: {e}")

        def on_stop(gid, minutes):
            if self.window:
                try:
                    # Notify frontend that process closed, conveying elapsed playtime minutes
                    self.window.evaluate_js(f"if (window.onGameStopped) window.onGameStopped('{gid}', {minutes});")
                except Exception as e:
                    print(f"JS evaluate_js onGameStopped failed: {e}")

        success, message = self.manager.launch_game(game_id, on_start_cb=on_start, on_stop_cb=on_stop)
        return success, message

    def stop_game(self, game_id):
        """Manually force-stops playtime tracking from front-end request."""
        return self.manager.stop_game_tracking(game_id)


def main():
    # Set the working directory to the folder containing this main.py file
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    
    # Initialize Core GameManager
    manager = GameManager()
    
    # Instantiate custom API binding
    api = Api(manager)
    
    # Create the pywebview GUI window
    # By passing 'gui/index.html' relative to the directory, pywebview spins up its
    # own micro web server (using bottle) locally. This solves ALL local file CORS issues!
    window = webview.create_window(
        title="Nexus Game Library Manager",
        url="gui/index.html",
        js_api=api,
        width=1200,
        height=800,
        min_size=(1000, 650),
        resizable=True,
        background_color='#0b0f19' # deep-slate matching HTML background
    )
    
    # Connect window instance reference back to API for dialogs / JS invocation
    api.set_window(window)
    
    # Launch pywebview app loop
    # We specify gui='qt' or let pywebview auto-choose the best available web renderer.
    webview.start(debug=True)

if __name__ == "__main__":
    main()
