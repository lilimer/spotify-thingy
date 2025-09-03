import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
from langdetect import detect
import lyricsgenius
import argparse
import os
import json

load_dotenv()

scope = "user-library-read"

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope=scope))
genius = lyricsgenius.Genius(timeout=30)


def spotify_ping():
    try:
        results = sp.current_user_saved_tracks(limit=1)
        return True
    except Exception:
        return False


def genius_ping():
    try:
        artist = genius.search_artist('Andy Shauf', max_songs=0)
        return True
    except Exception:
        return False


def refresh_track_cache():
    if not spotify_ping():
        return False, "Spotify not connected"

    initial_results = sp.current_user_saved_tracks(limit=1)
    if not initial_results:
        return False, "Failed to fetch tracks"
    
    total_tracks = initial_results['total']
    tracks_written = 0
    o = 0
    
    track_data = {}
    
    while True:
        results = sp.current_user_saved_tracks(offset=o, limit=20)
        if not results or not results.get('items'):
            break

        for idx, item in enumerate(results['items']):
            track = item['track']
            artist = track['artists'][0]['name']
            track_name = track['name']
            key = f"{artist} - {track_name}"
            
            track_data[key] = {
                "artist": artist,
                "track": track_name,
                "lang": "UNKNOWN",
                "fuzzy": None
            }
            tracks_written += 1
        
        o += 20
        if not results.get('next'):
            break
            
        yield tracks_written, total_tracks

    with open("tracknames.json", "w", encoding='utf-8') as f:
        json.dump(track_data, f, indent=2, ensure_ascii=False)


def analyze_languages(progress_callback=None):
    if not os.path.exists("tracknames.json"):
        return False

    with open("tracknames.json", "r", encoding='utf-8') as f:
        track_data = json.load(f)

    not_found_file = os.path.join("lyrics", "not_found", "tracknames.txt")
    not_found_tracks = set()
    if os.path.exists(not_found_file):
        with open(not_found_file, "r", encoding='utf-8') as f:
            not_found_tracks = set(line.strip() for line in f.readlines() if line.strip())

    tracks_to_analyze = []
    for key, data in track_data.items():
        if data.get('lang') == 'UNKNOWN':
            tracks_to_analyze.append((key, data))
    
    if not tracks_to_analyze:
        return True
    
    total_tracks = len(tracks_to_analyze)
    processed = 0

    for key, data in tracks_to_analyze:
        artist = data['artist']
        track_name = data['track']
        safe_filename = f"{artist} - {track_name}".replace("/", "_").replace("\\", "_")
        filepath = os.path.join("lyrics", f"{safe_filename}.txt")
        
        lang_detected = None
        is_fuzzy = False

        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding='utf-8') as f:
                    lyrics_content = f.read()
                    if lyrics_content.strip():
                        lang_detected = get_language(lyrics_content)
            except Exception:
                pass

        if not lang_detected or lang_detected == "unknown":
            if track_name in not_found_tracks:
                try:
                    lang_detected = get_language(track_name)
                    is_fuzzy = True
                except Exception:
                    lang_detected = "unknown"
        
        if lang_detected and lang_detected != "unknown":
            track_data[key]['lang'] = lang_detected
            if is_fuzzy:
                track_data[key]['fuzzy'] = True
        
        processed += 1

        if progress_callback:
            status = f"Analyzing {artist} - {track_name}"
            progress_callback(processed, total_tracks, status)
    
    with open("tracknames.json", "w", encoding='utf-8') as f:
        json.dump(track_data, f, indent=2, ensure_ascii=False)
    
    return True


def get_language(text):
    try:
        return detect(text)
    except Exception:
        return "unknown"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Get Spotify tracks by language')
    parser.add_argument('--refresh', action='store_true', help='Refresh the cache')
    args = parser.parse_args()

    os.makedirs("lyrics", exist_ok=True)
    os.makedirs("lyrics/not_found", exist_ok=True)

    o = 0
    refresh_cache = args.refresh

    if refresh_cache:
        with open("tracknames.txt", "w") as f:
            while True:
                results = sp.current_user_saved_tracks(offset=o)
                if not results or not results.get('items'):
                    break
                for idx, item in enumerate(results['items']):
                    track = item['track']
                    f.write(f"{track['artists'][0]['name']} – {track['name']}\n")
                o += 20
                if len(results['items']) < 20:
                    break

    if os.path.exists("tracknames.txt"):
        not_found_file = os.path.join("lyrics", "not_found", "tracknames.txt")
        existing_not_found = set()
        if os.path.exists(not_found_file):
            with open(not_found_file, "r") as f:
                existing_not_found = set(line.strip() for line in f.readlines() if line.strip())
        
        with open("tracknames.txt", "r") as f:
            lines = f.readlines()
            formatted_lines = [line.strip() for line in lines]
            artist_track_pairs = [line.split(" – ") for line in formatted_lines if " – " in line]
            for artist, track in artist_track_pairs:
                safe_filename = f"{artist} - {track}".replace("/", "_").replace("\\", "_")
                filepath = os.path.join("lyrics", f"{safe_filename}.txt")

                if os.path.exists(filepath) or track in existing_not_found:
                    continue

                song = genius.search_song(track, artist)
                if song:
                    song.save_lyrics(filename=filepath, extension="txt")
                else:
                    with open(not_found_file, "a") as f:
                        f.write(f"{track}\n")
                    existing_not_found.add(track)
