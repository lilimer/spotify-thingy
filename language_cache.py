import json
import os
from typing import Dict, Optional
from main import get_language


class LanguageCache:
    def __init__(self, cache_file: str = "language_cache.json"):
        self.cache_file = cache_file
        self.cache = self._load_cache()
    
    def _load_cache(self) -> Dict[str, str]:
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}
    
    def _save_cache(self) -> None:
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving cache: {e}")
    
    def get_language_for_song(self, song_name: str) -> Optional[str]:
        return self.cache.get(song_name)
    
    def set_language_for_song(self, song_name: str, language: str) -> None:
        self.cache[song_name] = language
        self._save_cache()
    
    def analyze_lyrics_file(self, lyrics_file_path: str, song_name: str) -> str:
        if not os.path.exists(lyrics_file_path):
            return "unknown"
        
        try:
            with open(lyrics_file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()

            lines = content.split('\n')
            filtered_lines = []
            for line in lines:
                line = line.strip()
                if (line and 
                    not line.startswith('[') and 
                    not line.endswith(']') and
                    'genius.com' not in line.lower() and
                    'lyrics' not in line.lower() and
                    len(line) > 2):
                    filtered_lines.append(line)

            filtered_content = ' '.join(filtered_lines)
            
            if len(filtered_content) < 10:
                return "unknown"

            detected_language = get_language(filtered_content)
            return detected_language
            
        except Exception as e:
            print(f"Error analyzing {lyrics_file_path}: {e}")
            return "unknown"
    
    def process_all_lyrics(self, lyrics_dir: str = "lyrics", progress_callback=None) -> Dict[str, str]:
        """Process all lyrics files and detect languages"""
        if not os.path.exists(lyrics_dir):
            return {}
        
        lyrics_files = [f for f in os.listdir(lyrics_dir) if f.endswith('.txt')]
        total_files = len(lyrics_files)
        processed = 0
        results = {}
        
        for filename in lyrics_files:
            song_name = filename[:-4]
            
            cached_language = self.get_language_for_song(song_name)
            if cached_language:
                results[song_name] = cached_language
                processed += 1
                if progress_callback:
                    progress_callback(processed, total_files, f"Using cached: {song_name}")
                continue

            lyrics_file_path = os.path.join(lyrics_dir, filename)
            detected_language = self.analyze_lyrics_file(lyrics_file_path, song_name)
            

            self.set_language_for_song(song_name, detected_language)
            results[song_name] = detected_language
            
            processed += 1
            if progress_callback:
                progress_callback(processed, total_files, f"Processed: {song_name} -> {detected_language}")
        
        return results
    
    def clear_cache(self) -> None:
        self.cache = {}
        if os.path.exists(self.cache_file):
            os.remove(self.cache_file)
    
    def get_all_cached_languages(self) -> Dict[str, str]:
        return self.cache.copy()
    
    def get_stats(self) -> Dict[str, int]:
        if not self.cache:
            return {}
        
        language_counts = {}
        for language in self.cache.values():
            language_counts[language] = language_counts.get(language, 0) + 1
        
        return language_counts
