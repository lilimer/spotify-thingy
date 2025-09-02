import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
import lyricsgenius
import argparse
import os

load_dotenv()

scope = "user-library-read"

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope=scope))
genius = lyricsgenius.Genius(timeout=30)


class SpotifyPing:
    def __init__(self, spotify_client):
        self.sp = spotify_client
    
    def ping(self):
        try:
            results = self.sp.current_user_saved_tracks(limit=1)
            return True
        except Exception:
            return False


class GeniusPing:
    def __init__(self, genius_client):
        self.genius = genius_client
    
    def ping(self):
        try:
            artist = self.genius.search_artist('Andy Shauf', max_songs=0)
            return True
        except Exception:
            return False


spotify_ping = SpotifyPing(sp)
genius_ping = GeniusPing(genius)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Get Spotify tracks by language')
    parser.add_argument('--refresh', action='store_true', help='Refresh the cache')
    args = parser.parse_args()

    os.makedirs("lyrics", exist_ok=True)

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
        with open("tracknames.txt", "r") as f:
            lines = f.readlines()
            formatted_lines = [line.strip() for line in lines]
            artist_track_pairs = [line.split(" – ") for line in formatted_lines if " – " in line]
            for artist, track in artist_track_pairs:
                safe_filename = f"{artist} - {track}".replace("/", "_").replace("\\", "_")
                filepath = os.path.join("lyrics", f"{safe_filename}.txt")
                
                if os.path.exists(filepath):
                    continue

                song = genius.search_song(track, artist)
                if song:
                    song.save_lyrics(filename=filepath, extension="txt")
            print(artist_track_pairs)