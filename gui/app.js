// Front-end state management and API integration
document.addEventListener('alpine:init', () => {
    Alpine.data('appState', () => ({
        // State
        games: {},
        settings: {
            steam_path: "",
            xenia_path: "",
            xenia_roms_path: "",
            theme: "dark"
        },
        activeTab: 'library', // 'dashboard', 'library', 'settings'
        searchQuery: '',
        platformFilter: 'all',
        statusFilter: 'all',
        sortBy: 'title_asc',
        
        // Modals / Overlays
        showAddModal: false,
        showEditModal: false,
        selectedGame: {},
        newGame: {
            title: '',
            platform: 'PC',
            executable: '',
            arguments: '',
            cover_url: '',
            genre: '',
            release_year: '',
            developer: '',
            notes: '',
            rating: 0,
            status: 'unplayed',
            favorite: false
        },
        
        // Running state
        runningGameId: null,
        runningGame: null,
        playTimer: 0, // seconds elapsed in current session
        timerInterval: null,
        
        // Status indicator toasts
        toast: {
            show: false,
            message: '',
            type: 'info' // 'success', 'error', 'info'
        },
        
        // Scanner loaders
        scanningSteam: false,
        scanningXenia: false,
        savingSettings: false,
        
        // Initialize App
        async init() {
            console.log("App state initializing...");
            
            // Check if pywebview is already loaded, otherwise listen for it
            if (window.pywebview && window.pywebview.api) {
                await this.refreshData();
            } else {
                window.addEventListener('pywebviewready', async () => {
                    await this.refreshData();
                });
            }
            
            // Bind Python callbacks to window functions
            window.onGameStarted = (gameId) => {
                this.handleGameStarted(gameId);
            };
            window.onGameStopped = (gameId, minutes) => {
                this.handleGameStopped(gameId, minutes);
            };
        },
        
        // Show notification toast
        showToast(message, type = 'info') {
            this.toast.message = message;
            this.toast.type = type;
            this.toast.show = true;
            setTimeout(() => {
                this.toast.show = false;
            }, 4000);
        },
        
        // Fetch fresh games and settings from Python backend
        async refreshData() {
            try {
                if (!window.pywebview || !window.pywebview.api) return;
                
                // Get settings
                const settingsData = await window.pywebview.api.get_settings();
                if (settingsData) {
                    this.settings = settingsData;
                }
                
                // Get games
                const gamesData = await window.pywebview.api.get_games();
                if (gamesData) {
                    this.games = gamesData;
                }
            } catch (err) {
                console.error("Error refreshing data:", err);
                this.showToast("Failed to connect to backend service.", "error");
            }
        },
        
        // File and Folder pickers using Native Dialogs
        async pickFolder(field) {
            try {
                const path = await window.pywebview.api.select_folder();
                if (path) {
                    this.settings[field] = path;
                    this.showToast(`Selected directory: ${path}`, 'success');
                }
            } catch (err) {
                console.error("Error picking folder:", err);
            }
        },
        
        async pickFile(field, isNewGame = false) {
            try {
                const path = await window.pywebview.api.select_file();
                if (path) {
                    if (isNewGame) {
                        this.newGame[field] = path;
                    } else if (this.showEditModal) {
                        this.selectedGame[field] = path;
                    } else {
                        this.settings[field] = path;
                    }
                    this.showToast(`Selected executable: ${path}`, 'success');
                }
            } catch (err) {
                console.error("Error picking file:", err);
            }
        },
        
        // Scan Steam Library
        async scanSteam() {
            if (this.scanningSteam) return;
            this.scanningSteam = true;
            this.showToast("Scanning Steam library...", "info");
            
            try {
                const result = await window.pywebview.api.scan_steam(this.settings.steam_path);
                await this.refreshData();
                this.showToast(`Steam scan complete. Added/Updated ${result.length} games.`, 'success');
            } catch (err) {
                console.error("Steam scan error:", err);
                this.showToast("Error scanning Steam library.", "error");
            } finally {
                this.scanningSteam = false;
            }
        },
        
        // Scan Xenia ROMs Folder
        async scanXenia() {
            if (this.scanningXenia) return;
            this.scanningXenia = true;
            this.showToast("Scanning Xenia Canary ROM folder...", "info");
            
            try {
                const result = await window.pywebview.api.scan_xenia(this.settings.xenia_roms_path, this.settings.xenia_path);
                await this.refreshData();
                this.showToast(`Xenia scan complete. Added/Updated ${result.length} ROMs.`, 'success');
            } catch (err) {
                console.error("Xenia scan error:", err);
                this.showToast("Error scanning Xenia games.", "error");
            } finally {
                this.scanningXenia = false;
            }
        },
        
        // Settings Save
        async saveSettings() {
            this.savingSettings = true;
            try {
                await window.pywebview.api.save_settings(this.settings);
                this.showToast("Settings saved successfully!", "success");
            } catch (err) {
                console.error("Settings save error:", err);
                this.showToast("Failed to save settings.", "error");
            } finally {
                this.savingSettings = false;
            }
        },
        
        // Launch Game
        async launchGame(gameId) {
            this.showEditModal = false;
            try {
                const [success, message] = await window.pywebview.api.launch_game(gameId);
                if (success) {
                    this.showToast(`Launching ${this.games[gameId].title}...`, "success");
                } else {
                    this.showToast(message || "Failed to launch game", "error");
                }
            } catch (err) {
                console.error("Launch game error:", err);
                this.showToast("Exception while launching game.", "error");
            }
        },
        
        // Manual Force stop tracking
        async forceStopGame() {
            if (!this.runningGameId) return;
            try {
                await window.pywebview.api.stop_game(this.runningGameId);
                this.showToast("Stopped tracking game.", "info");
                this.handleGameStopped(this.runningGameId, (this.playTimer / 60));
            } catch (err) {
                console.error("Force stop game error:", err);
            }
        },
        
        // Callbacks from Python process monitoring
        handleGameStarted(gameId) {
            console.log("Python reported game started:", gameId);
            this.runningGameId = gameId;
            this.runningGame = this.games[gameId];
            this.playTimer = 0;
            
            // Refresh DB states
            this.refreshData();
            
            // Start local stopwatch timer
            if (this.timerInterval) clearInterval(this.timerInterval);
            this.timerInterval = setInterval(() => {
                this.playTimer++;
            }, 1000);
        },
        
        handleGameStopped(gameId, minutes) {
            console.log(`Python reported game stopped: ${gameId}, played ${minutes} mins`);
            if (this.runningGameId === gameId) {
                this.runningGameId = null;
                this.runningGame = null;
                if (this.timerInterval) {
                    clearInterval(this.timerInterval);
                    this.timerInterval = null;
                }
                this.playTimer = 0;
            }
            
            this.refreshData();
            const roundedMins = Math.round(minutes * 10) / 10;
            this.showToast(`Session closed. Added ${roundedMins} minutes to playtime!`, "success");
        },
        
        // CRUD Operations on Games
        openAddGameModal() {
            this.newGame = {
                title: '',
                platform: 'PC',
                executable: '',
                arguments: '',
                cover_url: '',
                genre: '',
                release_year: '',
                developer: '',
                notes: '',
                rating: 0,
                status: 'unplayed',
                favorite: false
            };
            this.showAddModal = true;
        },
        
        async saveCustomGame() {
            if (!this.newGame.title.trim()) {
                this.showToast("Game title is required!", "error");
                return;
            }
            
            try {
                await window.pywebview.api.add_game(this.newGame);
                await this.refreshData();
                this.showAddModal = false;
                this.showToast(`Added custom game: ${this.newGame.title}`, "success");
            } catch (err) {
                console.error("Add game error:", err);
                this.showToast("Failed to add custom game.", "error");
            }
        },
        
        openEditGameModal(game) {
            this.selectedGame = JSON.parse(JSON.stringify(game)); // deep copy
            this.showEditModal = true;
        },
        
        async updateGameDetails() {
            if (!this.selectedGame.title.trim()) {
                this.showToast("Game title is required!", "error");
                return;
            }
            
            try {
                await window.pywebview.api.update_game(this.selectedGame.id, this.selectedGame);
                await this.refreshData();
                this.showEditModal = false;
                this.showToast(`Updated game details for ${this.selectedGame.title}`, "success");
            } catch (err) {
                console.error("Update game error:", err);
                this.showToast("Failed to update game details.", "error");
            }
        },
        
        async deleteGame(gameId, title) {
            if (confirm(`Are you sure you want to delete ${title} from your library?`)) {
                try {
                    await window.pywebview.api.delete_game(gameId);
                    await this.refreshData();
                    this.showEditModal = false;
                    this.showToast(`Deleted ${title} from library`, "info");
                } catch (err) {
                    console.error("Delete game error:", err);
                    this.showToast("Failed to delete game.", "error");
                }
            }
        },
        
        async toggleFavorite(game) {
            const newFav = !game.favorite;
            try {
                await window.pywebview.api.update_game(game.id, { favorite: newFav });
                await this.refreshData();
                this.showToast(newFav ? `Added ${game.title} to favorites` : `Removed ${game.title} from favorites`, "success");
            } catch (err) {
                console.error("Toggle favorite error:", err);
            }
        },
        
        async updateRating(game, rating) {
            try {
                await window.pywebview.api.update_game(game.id, { rating: rating });
                await this.refreshData();
                this.showToast(`Updated rating for ${game.title}`, "success");
            } catch (err) {
                console.error("Update rating error:", err);
            }
        },
        
        // Filtering and Sorting logic on games
        get filteredGames() {
            const list = Object.values(this.games);
            
            return list
                .filter(game => {
                    // Search Query match
                    if (this.searchQuery.trim()) {
                        const query = this.searchQuery.toLowerCase();
                        return (game.title && game.title.toLowerCase().includes(query)) ||
                               (game.genre && game.genre.toLowerCase().includes(query)) ||
                               (game.developer && game.developer.toLowerCase().includes(query)) ||
                               (game.platform && game.platform.toLowerCase().includes(query));
                    }
                    return true;
                })
                .filter(game => {
                    // Platform filter match
                    if (this.platformFilter === 'all') return true;
                    if (this.platformFilter === 'favorites') return game.favorite;
                    return game.platform === this.platformFilter;
                })
                .filter(game => {
                    // Status filter match
                    if (this.statusFilter === 'all') return true;
                    return game.status === this.statusFilter;
                })
                .sort((a, b) => {
                    // Sort comparator
                    if (this.sortBy === 'title_asc') {
                        return (a.title || '').localeCompare(b.title || '');
                    } else if (this.sortBy === 'title_desc') {
                        return (b.title || '').localeCompare(a.title || '');
                    } else if (this.sortBy === 'playtime_desc') {
                        return (b.playtime || 0) - (a.playtime || 0);
                    } else if (this.sortBy === 'playtime_asc') {
                        return (a.playtime || 0) - (b.playtime || 0);
                    } else if (this.sortBy === 'last_played_desc') {
                        return (b.last_played || '').localeCompare(a.last_played || '');
                    } else if (this.sortBy === 'rating_desc') {
                        return (b.rating || 0) - (a.rating || 0);
                    }
                    return 0;
                });
        },
        
        // Statistics and Analytics calculations for the dashboard
        get stats() {
            const list = Object.values(this.games);
            const totalGames = list.length;
            
            let totalHours = 0;
            let favCount = 0;
            const platformCounts = {};
            const statusCounts = { unplayed: 0, playing: 0, completed: 0, backlog: 0 };
            
            list.forEach(g => {
                totalHours += (g.playtime || 0) / 60.0;
                if (g.favorite) favCount++;
                
                // Platforms
                const plat = g.platform || 'Other';
                platformCounts[plat] = (platformCounts[plat] || 0) + 1;
                
                // Status
                const status = g.status || 'unplayed';
                statusCounts[status] = (statusCounts[status] || 0) + 1;
            });
            
            // Recently played
            const recentlyPlayed = [...list]
                .filter(g => g.last_played)
                .sort((a, b) => b.last_played.localeCompare(a.last_played))
                .slice(0, 5);
                
            return {
                totalGames,
                totalHours: Math.round(totalHours * 10) / 10,
                favCount,
                platformCounts,
                statusCounts,
                recentlyPlayed
            };
        },
        
        // Helper to format playtime in seconds/minutes to nice text
        formatDuration(minutes) {
            if (!minutes || minutes <= 0) return 'Unplayed';
            if (minutes < 1) return '< 1 min';
            if (minutes < 60) return `${Math.round(minutes)} min`;
            const hours = Math.round((minutes / 60) * 10) / 10;
            return `${hours} hrs`;
        },
        
        formatSessionTimer(seconds) {
            const h = Math.floor(seconds / 3600);
            const m = Math.floor((seconds % 3600) / 60);
            const s = seconds % 60;
            return [
                h > 0 ? String(h).padStart(2, '0') : null,
                String(m).padStart(2, '0'),
                String(s).padStart(2, '0')
            ].filter(Boolean).join(':');
        },
        
        formatDate(isoString) {
            if (!isoString) return 'Never';
            try {
                const date = new Date(isoString);
                return date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
            } catch (e) {
                return isoString;
            }
        },
        
        getUniquePlatforms() {
            const platforms = new Set();
            Object.values(this.games).forEach(g => {
                if (g.platform) platforms.add(g.platform);
            });
            return Array.from(platforms);
        }
    }));
});
