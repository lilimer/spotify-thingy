from datetime import datetime
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, Static, Button, Input, Label, Collapsible, ProgressBar
from textual.reactive import reactive
from textual.screen import Screen
from textual.timer import Timer
from textual.message import Message
from textual import on
import os
import threading
import json
from main import spotify_ping, genius_ping, refresh_track_cache, analyze_languages


LANGUAGE_CODES = {
    'af': 'Afrikaans',
    'ar': 'Arabic',
    'bg': 'Bulgarian',
    'bn': 'Bengali',
    'ca': 'Catalan',
    'cs': 'Czech',
    'cy': 'Welsh',
    'da': 'Danish',
    'de': 'German',
    'el': 'Greek',
    'en': 'English',
    'es': 'Spanish',
    'et': 'Estonian',
    'fa': 'Persian',
    'fi': 'Finnish',
    'fr': 'French',
    'gu': 'Gujarati',
    'he': 'Hebrew',
    'hi': 'Hindi',
    'hr': 'Croatian',
    'hu': 'Hungarian',
    'id': 'Indonesian',
    'it': 'Italian',
    'ja': 'Japanese',
    'kn': 'Kannada',
    'ko': 'Korean',
    'lt': 'Lithuanian',
    'lv': 'Latvian',
    'mk': 'Macedonian',
    'ml': 'Malayalam',
    'mr': 'Marathi',
    'ne': 'Nepali',
    'nl': 'Dutch',
    'no': 'Norwegian',
    'pa': 'Punjabi',
    'pl': 'Polish',
    'pt': 'Portuguese',
    'ro': 'Romanian',
    'ru': 'Russian',
    'sk': 'Slovak',
    'sl': 'Slovenian',
    'so': 'Somali',
    'sq': 'Albanian',
    'sv': 'Swedish',
    'sw': 'Swahili',
    'ta': 'Tamil',
    'te': 'Telugu',
    'th': 'Thai',
    'tl': 'Filipino',
    'tr': 'Turkish',
    'uk': 'Ukrainian',
    'ur': 'Urdu',
    'vi': 'Vietnamese',
    'zh-cn': 'Chinese (Simplified)',
    'zh-tw': 'Chinese (Traditional)'
}


class LanguageSuggestion(Static):    
    def __init__(self, language_name: str, language_code: str, search_term: str = "", **kwargs):
        self.language_name = language_name
        self.language_code = language_code
        self.search_term = search_term.lower()
        
        display_text = self._create_highlighted_text(language_name, search_term)
        super().__init__(display_text, **kwargs)
        self.add_class("language-suggestion")
    
    def _create_highlighted_text(self, text: str, search_term: str) -> str:
        if not search_term:
            return text
        
        text_lower = text.lower()
        search_lower = search_term.lower()
        pos = text_lower.find(search_lower)
        
        if pos == -1:
            return text
        
        before = text[:pos]
        match = text[pos:pos + len(search_term)]
        after = text[pos + len(search_term):]
        
        return f"{before}[bold]{match}[/bold]{after}"
    
    def on_click(self) -> None:
        """When clicked, send message to parent to select this language"""
        self.post_message(LanguageAutocomplete.LanguageSelected(self.language_code, self.language_name))


class LanguageAutocomplete(Container):    
    class LanguageSelected(Message):
        def __init__(self, language_code: str, language_name: str):
            super().__init__()
            self.language_code = language_code
            self.language_name = language_name
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.visible = False
        self.add_class("language-autocomplete")
    
    def compose(self) -> ComposeResult:
        with ScrollableContainer(id="suggestions-container"):
            yield Container(id="suggestions-list")
    
    def show_suggestions(self, search_term: str):
        if not search_term.strip():
            self.hide_suggestions()
            return
        
        search_lower = search_term.lower().strip()
        suggestions_list = self.query_one("#suggestions-list", Container)
        suggestions_list.remove_children()
        
        matching_languages = []
        for code, name in LANGUAGE_CODES.items():
            if search_lower in name.lower() or search_lower in code.lower():
                matching_languages.append((name, code))
        
        def sort_key(item):
            name, code = item
            name_lower = name.lower()
            code_lower = code.lower()
            
            if name_lower == search_lower or code_lower == search_lower:
                return (0, name) 
            elif name_lower.startswith(search_lower) or code_lower.startswith(search_lower):
                return (1, name)
            else:
                return (2, name)
        
        matching_languages.sort(key=sort_key)
        if matching_languages:
            for name, code in matching_languages:
                suggestion = LanguageSuggestion(name, code, search_term)
                suggestions_list.mount(suggestion)
            
            num_suggestions = len(matching_languages)
            dynamic_height = min(num_suggestions, 15)
            
            suggestions_container = self.query_one("#suggestions-container", ScrollableContainer)
            suggestions_container.styles.height = dynamic_height
            
            self.visible = True
            self.display = True
        else:
            self.hide_suggestions()
    
    def hide_suggestions(self):
        """Hide the suggestions dropdown"""
        self.visible = False
        self.display = False
        suggestions_list = self.query_one("#suggestions-list", Container)
        suggestions_list.remove_children()


class SongItem(Static):
    def __init__(self, song_name: str, track_data: dict = {}, **kwargs):
        self.song_name = song_name
        self.track_data = track_data or {}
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
        lang_code = self.track_data.get('lang', 'UNKNOWN')
        artist = self.track_data.get('artist', 'Unknown Artist')
        track = self.track_data.get('track', 'Unknown Track')
        fuzzy = self.track_data.get('fuzzy', None)

        lang_name = LANGUAGE_CODES.get(lang_code, lang_code)
        lang_display = f"{lang_name} ({lang_code})" if lang_code != 'UNKNOWN' else 'UNKNOWN'
        
        details = f"▼ {self.song_name}\n"
        details += f"\tArtist: {artist}\n"
        details += f"\tTrack: {track}\n"
        details += f"\tLanguage: {lang_display}\n"
        if fuzzy:
            details += f"\tFuzzy: {fuzzy}"
            
        self.update(details)
        self.add_class("expanded")
    
    def collapse_item(self) -> None:
        self.expanded = False
        self.update(f"▶ {self.song_name}")
        self.remove_class("expanded")


class LanguageProgressScreen(Screen):
    BINDINGS = [("escape", "cancel", "Cancel")]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.progress = 0
        self.total = 0
        self.status_text = "Starting..."
        self.cancelled = False
        
    CSS = """
    LanguageProgressScreen {
        align: center middle;
        background: rgba(0, 0, 0, 0.5);
    }
    
    .progress-container {
        width: 60;
        height: 10;
        background: $surface;
        border: solid $primary;
        padding: 2;
    }
    
    .progress-title {
        text-style: bold;
        text-align: center;
        margin-bottom: 1;
        color: $text;
    }
    
    .progress-status {
        text-align: center;
        margin-bottom: 1;
        color: $text-muted;
    }
    
    .progress-bar {
        margin-bottom: 2;
    }
    
    .cancel-container {
        text-align: center;
    }
    """
    
    def compose(self) -> ComposeResult:
        with Container(classes="progress-container"):
            yield Static("Analyzing Languages", classes="progress-title")
            yield Static(self.status_text, id="language-progress-status", classes="progress-status")
            yield ProgressBar(total=100, id="language-progress-bar", classes="progress-bar")
            with Container(classes="cancel-container"):
                yield Button("Cancel", variant="error", id="cancel-lang-btn")
    
    def update_progress(self, current: int, total: int, status: str):
        if self.cancelled:
            return
            
        self.progress = current
        self.total = total
        self.status_text = status
        
        progress_bar = self.query_one("#language-progress-bar", ProgressBar)
        status_widget = self.query_one("#language-progress-status", Static)
        
        if total > 0:
            percentage = (current / total) * 100
            progress_bar.update(progress=percentage)
            status_widget.update(f"{status} ({current}/{total} files)")
        else:
            status_widget.update(status)
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel-lang-btn":
            self.cancel_operation()
    
    def action_cancel(self) -> None:
        self.cancel_operation()
    
    def cancel_operation(self) -> None:
        self.cancelled = True
        status_widget = self.query_one("#language-progress-status", Static)
        status_widget.update("Cancelling...")
        self.app.pop_screen()


class ProgressScreen(Screen):
    BINDINGS = [("escape", "cancel", "Cancel")]
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.progress = 0
        self.total = 0
        self.status_text = "Starting..."
        self.cancelled = False
        
    CSS = """
    ProgressScreen {
        align: center middle;
        background: rgba(0, 0, 0, 0.5);
    }
    
    .progress-container {
        width: 60;
        height: 10;
        background: $surface;
        border: solid $primary;
        padding: 2;
    }
    
    .progress-title {
        text-style: bold;
        text-align: center;
        margin-bottom: 1;
        color: $text;
    }
    
    .progress-status {
        text-align: center;
        margin-bottom: 1;
        color: $text-muted;
    }
    
    .progress-bar {
        margin-bottom: 2;
    }
    
    .cancel-container {
        text-align: center;
    }
    """
    
    def compose(self) -> ComposeResult:
        with Container(classes="progress-container"):
            yield Static("Refreshing Track Cache", classes="progress-title")
            yield Static(self.status_text, id="progress-status", classes="progress-status")
            yield ProgressBar(total=100, id="progress-bar", classes="progress-bar")
            with Container(classes="cancel-container"):
                yield Button("Cancel", variant="error", id="cancel-btn")
    
    def update_progress(self, current: int, total: int, status: str):
        if self.cancelled:
            return
            
        self.progress = current
        self.total = total
        self.status_text = status
        
        progress_bar = self.query_one("#progress-bar", ProgressBar)
        status_widget = self.query_one("#progress-status", Static)
        
        if total > 0:
            percentage = (current / total) * 100
            progress_bar.update(progress=percentage)
            status_widget.update(f"{status} ({current}/{total} tracks)")
        else:
            status_widget.update(status)
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel-btn":
            self.cancel_operation()
    
    def action_cancel(self) -> None:
        self.cancel_operation()
    
    def cancel_operation(self) -> None:
        self.cancelled = True
        status_widget = self.query_one("#progress-status", Static)
        status_widget.update("Cancelling...")
        self.app.pop_screen()


class LanguageResultsScreen(Screen):
    
    def __init__(self, language_term: str, **kwargs):
        super().__init__(**kwargs)
        self.language_term = language_term
        self.all_songs = []
        self.current_page = 1
        self.page_size = 20
        self.total_pages = 1
        
    CSS = """
    LanguageResultsScreen {
        layout: vertical;
        background: rgba(0, 0, 0, 0.8);
        align: center middle;
    }
    
    .modal-container {
        width: 80%;
        height: 80%;
        background: $surface;
        border: solid $primary;
        padding: 1;
        layout: vertical;
    }
    
    .modal-header {
        height: auto;
        background: $primary;
        color: white;
        text-align: center;
        text-style: bold;
        padding: 1;
        margin-bottom: 1;
    }
    
    .modal-controls {
        layout: horizontal;
        height: auto;
        padding: 1;
        background: $panel;
        align: center middle;
        margin-bottom: 1;
    }
    
    .modal-pagination {
        layout: horizontal;
        height: auto;
        padding: 1;
        background: $panel;
        align: center middle;
        margin-top: 1;
    }
    
    .modal-songs-container {
        height: 1fr;
        background: $background;
        padding: 1;
        overflow-y: auto;
        border: solid $accent;
    }
    
    .modal-pagination-info {
        width: 1fr;
        text-align: center;
        content-align: center middle;
    }
    
    .modal-btn {
        min-width: 12;
        height: 3;
        margin: 0 1;
    }
    
    .modal-songs-list {
        height: auto;
    }
    
    .modal-no-songs {
        text-align: center;
        color: $text-muted;
        margin-top: 5;
    }
    """
    
    def compose(self) -> ComposeResult:
        with Container(classes="modal-container"):
            yield Static(f"Songs in: {self.language_term}", classes="modal-header")
            
            with Container(classes="modal-controls"):
                yield Button("Close", variant="error", id="close-modal-btn", classes="modal-btn")
            
            with Container(classes="modal-pagination"):
                yield Button("◀ Previous", variant="default", id="modal-prev-btn", classes="modal-btn")
                yield Static("Page 1 of 1", id="modal-page-info", classes="modal-pagination-info")
                yield Button("Next ▶", variant="default", id="modal-next-btn", classes="modal-btn")
            
            with ScrollableContainer(classes="modal-songs-container"):
                yield Container(id="modal-songs-list", classes="modal-songs-list")
    
    def on_mount(self) -> None:
        self.load_songs()
    
    def load_songs(self) -> None:
        """Load all songs that match the language term"""
        self.all_songs = []
        self.track_data_map = {}
        
        if os.path.exists("tracknames.json"):
            try:
                with open("tracknames.json", "r", encoding="utf-8") as f:
                    track_data = json.load(f)
                    
                search_lower = self.language_term.lower()
                
                for key, data in track_data.items():
                    lang_code = data.get('lang', '').lower()
                    lang_name = LANGUAGE_CODES.get(data.get('lang', ''), '').lower()
                    
                    if search_lower in lang_code or search_lower in lang_name:
                        display_name = f"{data['artist']} – {data['track']}"
                        self.all_songs.append(display_name)
                        self.track_data_map[display_name] = data
            except Exception as e:
                self.all_songs = []
                self.track_data_map = {}
        
        self.current_page = 1
        self.update_pagination_info()
        self.display_current_page()
    
    def update_pagination_info(self) -> None:
        """Update pagination controls and info"""
        if not self.all_songs:
            self.total_pages = 1
        else:
            self.total_pages = max(1, (len(self.all_songs) + self.page_size - 1) // self.page_size)
        
        self.current_page = max(1, min(self.current_page, self.total_pages))
        
        page_info = self.query_one("#modal-page-info", Static)
        total_songs = len(self.all_songs)
        page_info.update(f"Page {self.current_page} of {self.total_pages} ({total_songs} songs)")
        
        prev_btn = self.query_one("#modal-prev-btn", Button)
        next_btn = self.query_one("#modal-next-btn", Button)
        
        prev_btn.disabled = self.current_page <= 1
        next_btn.disabled = self.current_page >= self.total_pages
    
    def display_current_page(self) -> None:
        """Display songs for the current page"""
        songs_list = self.query_one("#modal-songs-list", Container)
        songs_list.remove_children()
        
        if not self.all_songs:
            no_songs_msg = Static(f"No songs found for '{self.language_term}'", classes="modal-no-songs")
            songs_list.mount(no_songs_msg)
            return

        start_idx = (self.current_page - 1) * self.page_size
        end_idx = min(start_idx + self.page_size, len(self.all_songs))
        
        current_page_songs = self.all_songs[start_idx:end_idx]
        
        for song in current_page_songs:
            track_data = self.track_data_map.get(song, {})
            song_item = SongItem(song, track_data)
            songs_list.mount(song_item)
    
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
        if event.button.id == "close-modal-btn":
            self.app.pop_screen()
        elif event.button.id == "modal-prev-btn":
            self.go_to_previous_page()
        elif event.button.id == "modal-next-btn":
            self.go_to_next_page()
    
    def on_key(self, event) -> None:
        """Handle ESC key to close modal"""
        if event.key == "escape":
            self.app.pop_screen()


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
        margin-left: 1;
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
        min-width: 10;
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
        self.track_data_map = {}
        
        if os.path.exists("tracknames.json"):
            try:
                import json
                with open("tracknames.json", "r", encoding="utf-8") as f:
                    track_data = json.load(f)
                    for key, data in track_data.items():
                        display_name = f"{data['artist']} – {data['track']}"
                        self.all_songs.append(display_name)
                        self.track_data_map[display_name] = data
            except Exception as e:
                self.all_songs = []
                self.track_data_map = {}
        elif os.path.exists("tracknames.txt"):
            try:
                with open("tracknames.txt", "r", encoding="utf-8") as f:
                    self.all_songs = [line.strip() for line in f.readlines() if line.strip()]
                    self.track_data_map = {}
            except Exception as e:
                self.all_songs = []
                self.track_data_map = {}
        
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
            track_data = self.track_data_map.get(song, {})
            song_item = SongItem(song, track_data)
            songs_list.mount(song_item)
    
    def filter_songs(self, search_term: str):
        if not search_term.strip():
            self.filtered_songs = self.all_songs.copy()
        else:
            search_lower = search_term.lower().strip()
            self.filtered_songs = []
            for song in self.all_songs:
                track_data = self.track_data_map.get(song, {})
                lang_code = track_data.get('lang', '').lower()
                lang_name = LANGUAGE_CODES.get(track_data.get('lang', ''), '').lower()
                
                if (search_lower in song.lower() or 
                    search_lower in lang_code or
                    search_lower in lang_name):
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
        background: $background;
    }
    
    .main-content {
        layout: vertical;
        padding: 1;
        height: auto;
        background: $background;
    }
    
    .title-section {
        height: auto;
        text-align: center;
        padding: 1 0;
        background: $primary;
        color: $text;
        margin-bottom: 1;
    }
    
    .title-text {
        text-style: bold;
        content-align: center middle;
        color: white;
    }
    
    .subtitle-text {
        content-align: center middle;
        color: $text-muted;
        margin-top: 1;
    }
    
    .info-grid {
        layout: horizontal;
        height: auto;
        margin-bottom: 1;
    }
    
    .status-container {
        layout: vertical;
        height: auto;
        padding: 1;
        background: $surface;
        width: 1fr;
        margin-right: 1;
        border: solid $primary;
    }
    
    .stats-container {
        layout: vertical;
        height: auto;
        padding: 1;
        background: $surface;
        width: 1fr;
        margin-left: 1;
        border: solid $accent;
    }
    
    .section-title {
        text-style: bold;
        color: $text;
        margin-bottom: 1;
        text-align: center;
        background: $primary 20%;
        padding: 0 1;
    }
    
    .status-item {
        margin-bottom: 0;
        padding: 0;
        background: $panel;
    }
    
    .stats-item {
        margin-bottom: 0;
        padding: 0;
        background: $panel;
        text-align: center;
    }
    
    .connected {
        color: $success;
        text-style: bold;
    }
    
    .disconnected {
        color: $error;
        text-style: bold;
    }
    
    .controls-container {
        layout: vertical;
        padding: 1;
        height: auto;
        background: $surface;
        border: solid $accent;
        margin-top: 1;
    }
    
    .controls-title {
        text-style: bold;
        color: $text;
        margin-bottom: 1;
        text-align: center;
        background: $accent 20%;
        padding: 0;
    }
    
    .search-container {
        layout: vertical;
        height: auto;
        padding: 0;
        margin-bottom: 1;
        background: $panel;
    }
    
    .search-input-row {
        layout: horizontal;
        height: auto;
        padding: 0;
        background: $panel;
    }
    
    .language-autocomplete {
        display: none;
        width: 100%;
        height: auto;
        max-height: 15;
        background: $surface;
        border: solid $primary;
        border-top: none;
        margin-top: 0;
        padding: 0;
        overflow: hidden;
    }
    
    .language-autocomplete #suggestions-container {
        height: auto;
        max-height: 15;
        padding: 0;
        scrollbar-size: 1 1;
        overflow-y: auto;
    }
    
    .language-suggestion {
        width: 100%;
        height: 1;
        min-height: 1;
        padding: 0 1;
        margin: 0;
        background: $surface;
        color: $text;
        content-align: left middle;
    }
    
    .language-suggestion:hover {
        background: $primary 30%;
        color: white;
    }
    
    .language-suggestion:focus {
        background: $accent 50%;
        color: white;
    }
    
    .button-container {
        layout: horizontal;
        height: auto;
        padding: 0;
        background: $panel;
        align: center middle;
    }
    
    .button-row {
        layout: horizontal;
        height: auto;
        padding: 0;
        margin-bottom: 1;
        background: $panel;
        align: center middle;
    }
    
    Input {
        margin-right: 1;
        height: 3;
        width: 1fr;
        border: solid $primary;
    }
    
    Input:focus {
        border: solid $accent;
    }
    
    Button {
        margin: 0 1;
        min-width: 12;
        height: 3;
    }
    
    Button:hover {
        text-style: bold;
    }
    
    #search-btn {
        background: $primary;
        color: white;
    }
    
    #refresh-btn {
        background: $warning;
        color: white;
    }
    
    #show-all-btn {
        background: $success;
        color: white;
    }
    
    #analyze-languages-btn {
        background: $accent;
        color: white;
    }
    """


    genius_connected = reactive(False)
    spotify_connected = reactive(False)
    total_tracks = reactive(0)
    cached_tracks = reactive(0)
    lyrics_tracks = reactive(0)
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with ScrollableContainer(classes="main-content"):
            with Container(classes="info-grid"):
                with Container(classes="status-container"):
                    yield Static("API Connections", classes="section-title")
                    yield Static("Genius: Disconnected", id="genius-status", classes="status-item disconnected")
                    yield Static("Spotify: Disconnected", id="spotify-status", classes="status-item disconnected")
                
                with Container(classes="stats-container"):
                    yield Static("Music Library Stats", classes="section-title")
                    yield Static("Total Tracks: 0", id="total-tracks", classes="stats-item")
                    yield Static("Cached Tracks: 0", id="cached-tracks", classes="stats-item")
                    yield Static("Tracks with Lyrics: 0", id="lyrics-tracks", classes="stats-item")
                    yield Static("Language Cache: 0", id="language-cache", classes="stats-item")
            with Container(classes="controls-container"):
                with Container(classes="search-container"):
                    with Container(classes="search-input-row"):
                        yield Input(placeholder="Search for language code", id="language-search")
                        yield Button("Search", variant="primary", id="search-btn")
                    yield LanguageAutocomplete(id="language-autocomplete")

                with Container(classes="button-row"):
                    yield Button("Refresh Cache", variant="default", id="refresh-btn")
                    yield Button("Show All Songs", variant="success", id="show-all-btn")
                
                with Container(classes="button-row"):
                    yield Button("Analyze Languages", variant="default", id="analyze-languages-btn")
        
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


    def get_language_stats_from_json(self):
        if not os.path.exists("tracknames.json"):
            return {}
        
        try:
            with open("tracknames.json", "r", encoding='utf-8') as f:
                track_data = json.load(f)
            
            stats = {}
            for data in track_data.values():
                lang = data.get('lang', 'UNKNOWN')
                if lang != 'UNKNOWN':
                    stats[lang] = stats.get(lang, 0) + 1
            
            return stats
        except Exception:
            return {}
    
    def get_language_count_from_json(self):
        stats = self.get_language_stats_from_json()
        return sum(stats.values())
    
    def get_tracks_by_language_from_json(self, search_term):
        if not os.path.exists("tracknames.json"):
            return []
        
        try:
            with open("tracknames.json", "r", encoding='utf-8') as f:
                track_data = json.load(f)
            
            matching_tracks = []
            search_lower = search_term.lower()
            
            for key, data in track_data.items():
                lang = data.get('lang', '').lower()
                lang_name = LANGUAGE_CODES.get(data.get('lang', ''), '').lower()
                
                if search_lower in lang or search_lower in lang_name:
                    artist = data.get('artist', '')
                    track = data.get('track', '')
                    lang_display = LANGUAGE_CODES.get(data.get('lang', ''), data.get('lang', 'UNKNOWN'))
                    matching_tracks.append(f"{artist} – {track} ({lang_display})")
            
            return matching_tracks
        except Exception:
            return []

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
        if os.path.exists("tracknames.json"):
            try:
                import json
                with open("tracknames.json", "r", encoding='utf-8') as f:
                    track_data = json.load(f)
                    cached_tracks = len(track_data)
            except Exception:
                cached_tracks = 0

        lyrics_tracks = 0
        if os.path.exists("lyrics"):
            lyrics_files = [f for f in os.listdir("lyrics") if f.endswith(".txt")]
            lyrics_tracks = len(lyrics_files)
        
        language_cache_count = self.get_language_count_from_json()
        
        self.total_tracks = total_tracks
        self.cached_tracks = cached_tracks
        self.lyrics_tracks = lyrics_tracks

        total_display = self.query_one("#total-tracks", Static)
        cached_display = self.query_one("#cached-tracks", Static)
        lyrics_display = self.query_one("#lyrics-tracks", Static)
        language_display = self.query_one("#language-cache", Static)
        
        total_display.update(f"Total Tracks: {self.total_tracks}")
        cached_display.update(f"Cached Tracks: {self.cached_tracks}")
        lyrics_display.update(f"Tracks with Lyrics: {self.lyrics_tracks}")
        language_display.update(f"Language Cache: {language_cache_count}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "refresh-btn":
            self.refresh_cache()
        elif event.button.id == "search-btn":
            self.search_language()
        elif event.button.id == "show-all-btn":
            self.show_all_songs()
        elif event.button.id == "analyze-languages-btn":
            self.analyze_languages()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "language-search":
            self.search_language()
    
    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "language-search":
            autocomplete = self.query_one("#language-autocomplete", LanguageAutocomplete)
            if event.value.strip():
                autocomplete.show_suggestions(event.value)
            else:
                autocomplete.hide_suggestions()
    
    @on(LanguageAutocomplete.LanguageSelected)
    def on_language_selected(self, message: LanguageAutocomplete.LanguageSelected) -> None:
        """Handle language selection from autocomplete"""
        search_input = self.query_one("#language-search", Input)
        search_input.value = message.language_name
        
        autocomplete = self.query_one("#language-autocomplete", LanguageAutocomplete)
        autocomplete.hide_suggestions()
        
        self.search_language()
    
    def on_click(self, event) -> None:
        """Hide autocomplete when clicking outside of it"""
        autocomplete = self.query_one("#language-autocomplete", LanguageAutocomplete)
        search_input = self.query_one("#language-search", Input)
        
        if (event.widget != search_input and 
            not autocomplete.query("#suggestions-list").first() and
            autocomplete.visible):
            autocomplete.hide_suggestions()

    def refresh_cache(self) -> None:
        if not self.spotify_connected:
            self.notify("Spotify not connected!", severity="error")
            return
            
        progress_screen = ProgressScreen()
        self.push_screen(progress_screen)

        def refresh_worker():
            cache_generator = refresh_track_cache()
            if hasattr(cache_generator, '__iter__'):
                for current, total in cache_generator:
                    if progress_screen.cancelled:
                        self.call_from_thread(self.on_refresh_complete, False, "Operation cancelled")
                        return
                        

                    self.call_from_thread(
                        progress_screen.update_progress, 
                        current, total, "Downloading tracks..."
                    )
                

                if progress_screen.cancelled:
                    self.call_from_thread(self.on_refresh_complete, False, "Operation cancelled")
                    return
                

                self.call_from_thread(self.on_refresh_complete, True, "Cache refresh completed!")
            else:
                success, message = cache_generator
                self.call_from_thread(self.on_refresh_complete, success, message)
        
        thread = threading.Thread(target=refresh_worker)
        thread.daemon = True
        thread.start()
    
    def on_refresh_complete(self, success: bool, message: str):
        self.pop_screen()
        self.update_statistics()

        if success:
            self.notify(message, severity="information")
        else:
            self.notify(message, severity="error")

    def search_language(self) -> None:
        search_input = self.query_one("#language-search", Input)
        search_term = search_input.value.strip()
        
        if not search_term:
            self.notify("Please enter a language to search for", severity="warning")
            return
        
        self.push_screen(LanguageResultsScreen(search_term))

    def show_all_songs(self) -> None:
        self.push_screen(AllSongsScreen())
    
    def analyze_languages(self) -> None:
        if not os.path.exists("tracknames.json"):
            self.notify("No track data found! Run refresh cache first.", severity="error")
            return
        
        try:
            with open("tracknames.json", "r", encoding='utf-8') as f:
                track_data = json.load(f)
            
            tracks_needing_analysis = sum(1 for data in track_data.values() if data.get('lang') == 'UNKNOWN')
            
            if tracks_needing_analysis == 0:
                self.notify("All tracks already have language data!", severity="information")
                return
        except Exception as e:
            self.notify(f"Error reading track data: {str(e)}", severity="error")
            return
        
        self.notify(f"Analyzing {tracks_needing_analysis} tracks...", severity="information")
        
        progress_screen = LanguageProgressScreen()
        self.push_screen(progress_screen)
        
        def language_worker():
            try:
                def progress_callback(current, total, status):
                    if not progress_screen.cancelled:
                        self.call_from_thread(
                            progress_screen.update_progress,
                            current, total, status
                        )
                
                success, message = analyze_languages(progress_callback=progress_callback)
                
                if progress_screen.cancelled:
                    self.call_from_thread(self.on_language_analysis_complete, False, "Operation cancelled")
                    return
                
                stats = self.get_language_stats_from_json()
                if stats:
                    top_languages = sorted(stats.items(), key=lambda x: x[1], reverse=True)[:3]
                    top_lang_names = []
                    for lang_code, count in top_languages:
                        lang_name = LANGUAGE_CODES.get(lang_code, lang_code)
                        top_lang_names.append(f"{lang_name}: {count}")
                    top_lang_str = ", ".join(top_lang_names)
                    message += f" Top languages: {top_lang_str}"
                
                self.call_from_thread(self.on_language_analysis_complete, success, message)
                
            except Exception as e:
                self.call_from_thread(self.on_language_analysis_complete, False, f"Error: {str(e)}")
        
        thread = threading.Thread(target=language_worker)
        thread.daemon = True
        thread.start()
    
    def on_language_analysis_complete(self, success: bool, message: str):
        self.pop_screen()
        self.update_statistics()
        
        if success:
            self.notify(message, severity="information")
        else:
            self.notify(message, severity="error")


if __name__ == "__main__":
    app = SpotifyLanguageApp()
    app.run()
