import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
import lyricsgenius
import argparse
import os
import asyncio
import aiohttp
from concurrent.futures import ThreadPoolExecutor

load_dotenv()

scope = "user-library-read"

sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope=scope))
genius = lyricsgenius.Genius(timeout=30, verbose=False)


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


async def process_tracks_async(artist_track_pairs):
    semaphore = asyncio.Semaphore(5)
    
    async def download_lyrics(artist, track):
        async with semaphore:
            safe_filename = f"{artist} - {track}".replace("/", "_").replace("\\", "_")
            filepath = os.path.join("lyrics", f"{safe_filename}.txt")
            
            if os.path.exists(filepath):
                return f"Skipped (exists): {artist} - {track}"
            

            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                try:
                    song = await loop.run_in_executor(executor, genius.search_song, track, artist)
                    if song:
                        await loop.run_in_executor(executor, song.save_lyrics, filepath, "txt")
                        return f"Downloaded: {artist} - {track}"
                    else:
                        return f"Not found: {artist} - {track}"
                except Exception as e:
                    return f"Error: {artist} - {track} ({str(e)})"
            

            await asyncio.sleep(0.5)

    tasks = [download_lyrics(artist, track) for artist, track in artist_track_pairs]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    for result in results:
        print(result)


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

            asyncio.run(process_tracks_async(artist_track_pairs))