from datetime import datetime
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, Static, Button, Input, Label, Collapsible
from textual.reactive import reactive
from textual.screen import Screen
import os
from main import spotify_ping, genius_ping


class SongItem(Static):
    def __init__(self, song_name: str, **kwargs):
        self.song_name = song_name
        self.expanded = False
        super().__init__(f"▶ {song_name}", **kwargs)
        self.add_class("song-item")
    
    def on_click(self) -> None:
        if self.expanded:
            self.collapse_item()
        else:
            self.expand_item()
    
    def expand_item(self) -> None:
        self.expanded = True
        self.update(f"▼ {self.song_name}\n\tsample text")
        self.add_class("expanded")
    
    def collapse_item(self) -> None:
        self.expanded = False
        self.update(f"▶ {self.song_name}")
        self.remove_class("expanded")


class AllSongsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.all_songs = []
        self.filtered_songs = []
        self.current_page = 1
        self.page_size = 50
        self.total_pages = 1
    CSS = """
    AllSongsScreen {
        layout: vertical;
    }
    
    .back-container {
        layout: horizontal;
        height: auto;
        padding: 1;
        background: $surface;
        align: center middle;
    }
    
    #search-songs {
        margin-left: 2;
        width: 1fr;
        height: 3;
    }
    
    .pagination-container {
        layout: horizontal;
        height: auto;
        padding: 1;
        background: $surface;
        align: center middle;
    }
    
    .pagination-info {
        width: 1fr;
        text-align: center;
        content-align: center middle;
    }
    
    .pagination-btn {
        min-width: 12;
        height: 3;
        margin: 0 1;
    }
    
    .songs-container {
        height: 1fr;
        background: $panel;
        padding: 1;
        overflow-y: auto;
    }
    
    .song-item {
        width: 100%;
        height: auto;
        padding: 0 1;
        margin: 0;
    }
    
    .song-item:hover {
        background: $primary 20%;
    }
    
    .song-item.expanded {
        background: $accent 10%;
    }
    
    #songs-list {
        height: auto;
    }
    
    .no-songs {
        text-align: center;
        color: $text-muted;
        margin-top: 5;
    }
    """
    
    def compose(self) -> ComposeResult:
        yield Header()
        
        with Container(classes="back-container"):
            yield Button("← Back to Main", variant="primary", id="back-btn")
            yield Input(placeholder="Search songs...", id="search-songs")
        
        with Container(classes="pagination-container"):
            yield Button("◀ Previous", variant="default", id="prev-btn", classes="pagination-btn")
            yield Static("Page 1 of 1", id="page-info", classes="pagination-info")
            yield Button("Next ▶", variant="default", id="next-btn", classes="pagination-btn")
        
        with ScrollableContainer(classes="songs-container"):
            yield Label("All Cached Songs:", id="songs-header")
            yield Container(id="songs-list")
        
        yield Footer()
    
    def on_mount(self) -> None:
        self.load_songs()
    
    def load_songs(self) -> None:
        self.all_songs = []
        if os.path.exists("tracknames.txt"):
            try:
                with open("tracknames.txt", "r", encoding="utf-8") as f:
                    self.all_songs = [line.strip() for line in f.readlines() if line.strip()]
            except Exception as e:
                self.all_songs = []
        
        self.filtered_songs = self.all_songs.copy()
        self.current_page = 1
        self.update_pagination_info()
        self.display_current_page()
    
    def update_pagination_info(self) -> None:
        if not self.filtered_songs:
            self.total_pages = 1
        else:
            self.total_pages = max(1, (len(self.filtered_songs) + self.page_size - 1) // self.page_size)
        
        self.current_page = max(1, min(self.current_page, self.total_pages))
        
        page_info = self.query_one("#page-info", Static)
        total_songs = len(self.filtered_songs)
        page_info.update(f"Page {self.current_page} of {self.total_pages} ({total_songs} songs)")
        
        prev_btn = self.query_one("#prev-btn", Button)
        next_btn = self.query_one("#next-btn", Button)
        
        prev_btn.disabled = self.current_page <= 1
        next_btn.disabled = self.current_page >= self.total_pages
    
    def display_current_page(self) -> None:
        songs_list = self.query_one("#songs-list", Container)
        songs_list.remove_children()
        
        if not self.filtered_songs:
            no_songs_msg = Static("No songs found", classes="no-songs")
            songs_list.mount(no_songs_msg)
            return

        start_idx = (self.current_page - 1) * self.page_size
        end_idx = min(start_idx + self.page_size, len(self.filtered_songs))
        
        current_page_songs = self.filtered_songs[start_idx:end_idx]
        
        for song in current_page_songs:
            song_item = SongItem(song)
            songs_list.mount(song_item)
    
    def filter_songs(self, search_term: str):
        if not search_term.strip():
            self.filtered_songs = self.all_songs.copy()
        else:
            search_lower = search_term.lower().strip()
            self.filtered_songs = []
            for song in self.all_songs:
                if search_lower in song.lower():
                    self.filtered_songs.append(song)

        self.current_page = 1
        self.update_pagination_info()
        self.display_current_page()
    
    def go_to_previous_page(self) -> None:
        if self.current_page > 1:
            self.current_page -= 1
            self.update_pagination_info()
            self.display_current_page()
    
    def go_to_next_page(self) -> None:
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.update_pagination_info()
            self.display_current_page()
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back-btn":
            self.app.pop_screen()
        elif event.button.id == "prev-btn":
            self.go_to_previous_page()
        elif event.button.id == "next-btn":
            self.go_to_next_page()
    
    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-songs":
            self.filter_songs(event.value)


class SpotifyLanguageApp(App):
    CSS = """
    Screen {
        layout: vertical;
    }
    
    .status-container {
        layout: vertical;
        height: auto;
        padding: 1;
        background: $surface;
        width: 100%;
    }
    
    .status-item {
        margin-bottom: 1;
    }
    
    .connected {
        color: $success;
    }
    
    .disconnected {
        color: $error;
    }
    
    .stats-container {
        layout: vertical;
        height: auto;
        padding: 1;
        background: $surface;
        width: 100%;
    }
    
    .stats-item {
        margin-bottom: 1;
    }
    
    .controls-container {
        layout: vertical;
        padding: 1;
        height: auto;
    }
    
    .search-container {
        layout: horizontal;
        height: auto;
        padding: 1;
    }
    
    .button-container {
        layout: horizontal;
        height: auto;
        padding: 1;
    }
    
    Input {
        margin-right: 1;
        height: 3;
        width: 1fr;
    }
    
    Button {
        margin-right: 1;
        min-width: 15;
        height: 3;
    }
    """


    genius_connected = reactive(False)
    spotify_connected = reactive(False)
    total_tracks = reactive(0)
    cached_tracks = reactive(0)
    lyrics_tracks = reactive(0)

    def compose(self) -> ComposeResult:
        yield Header()
        
        with Container(classes="status-container"):
            yield Label("API Status:", classes="status-item")
            yield Static("Genius: Disconnected", id="genius-status", classes="status-item disconnected")
            yield Static("Spotify: Disconnected", id="spotify-status", classes="status-item disconnected")
        
        with Container(classes="stats-container"):
            yield Label("Statistics:", classes="stats-item")
            yield Static("Total Tracks: 0", id="total-tracks", classes="stats-item")
            yield Static("Cached Tracks: 0", id="cached-tracks", classes="stats-item")
            yield Static("Tracks with Lyrics: 0", id="lyrics-tracks", classes="stats-item")

        with Container(classes="controls-container"):
            with Container(classes="search-container"):
                yield Input(placeholder="Search for language...", id="language-search")
                yield Button("Search", variant="primary", id="search-btn")

            with Container(classes="button-container"):
                yield Button("Refresh Cache", variant="default", id="refresh-btn")
                yield Button("Show All Songs", variant="success", id="show-all-btn")
        
        yield Footer()

    def on_mount(self) -> None:
        self.check_api_connections()
        self.update_statistics()

    def check_api_connections(self) -> None:
        try:
            self.genius_connected = genius_ping()
        except Exception:
            self.genius_connected = False
        
        try:
            self.spotify_connected = spotify_ping()
        except Exception:
            self.spotify_connected = False
    
        genius_status = self.query_one("#genius-status", Static)
        spotify_status = self.query_one("#spotify-status", Static)
        
        if self.genius_connected:
            genius_status.update("Genius: Connected")
            genius_status.remove_class("disconnected")
            genius_status.add_class("connected")
        else:
            genius_status.update("Genius: Disconnected")
            genius_status.remove_class("connected")
            genius_status.add_class("disconnected")
            
        if self.spotify_connected:
            spotify_status.update("Spotify: Connected")
            spotify_status.remove_class("disconnected")
            spotify_status.add_class("connected")
        else:
            spotify_status.update("Spotify: Disconnected")
            spotify_status.remove_class("connected")
            spotify_status.add_class("disconnected")


    def update_statistics(self) -> None:
        total_tracks = 0
        if self.spotify_connected:
                from main import sp
                results = sp.current_user_saved_tracks(limit=1)
                if results and 'total' in results:
                    total_tracks = results['total']
        else:
            total_tracks = 0

        cached_tracks = 0
        if os.path.exists("tracknames.txt"):
            try:
                with open("tracknames.txt", "r") as f:
                    lines = f.readlines()
                    cached_tracks = len([line.strip() for line in lines if line.strip()])
            except Exception:
                cached_tracks = 0

        lyrics_tracks = 0
        if os.path.exists("lyrics"):
            lyrics_files = [f for f in os.listdir("lyrics") if f.endswith(".txt")]
            lyrics_tracks = len(lyrics_files)
        
        self.total_tracks = total_tracks
        self.cached_tracks = cached_tracks
        self.lyrics_tracks = lyrics_tracks

        total_display = self.query_one("#total-tracks", Static)
        cached_display = self.query_one("#cached-tracks", Static)
        lyrics_display = self.query_one("#lyrics-tracks", Static)
        
        total_display.update(f"Total Tracks: {self.total_tracks}")
        cached_display.update(f"Cached Tracks: {self.cached_tracks}")
        lyrics_display.update(f"Tracks with Lyrics: {self.lyrics_tracks}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh-btn":
            self.refresh_cache()
        elif event.button.id == "search-btn":
            self.search_language()
        elif event.button.id == "show-all-btn":
            self.show_all_songs()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "language-search":
            self.search_language()

    def refresh_cache(self) -> None:
        pass

    def search_language(self) -> None:
        search_input = self.query_one("#language-search", Input)
        search_term = search_input.value.strip()
        
        if search_term:
            self.notify(f"Searching for language: {search_term}")
        else:
            self.notify("Please enter a language to search for")

    def show_all_songs(self) -> None:
        self.push_screen(AllSongsScreen())


if __name__ == "__main__":
    app = SpotifyLanguageApp()
    app.run()
