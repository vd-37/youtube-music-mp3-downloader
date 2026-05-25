"""
YouTube to MP3 Downloader

Usage:
    # Download from links.json:
    python youtube_downloader.py

    # Scrape a playlist, save to links.json, then download:
    python youtube_downloader.py "https://www.youtube.com/playlist?list=PLAYLIST_ID"

    # Scrape a playlist and only save links (no download):
    python youtube_downloader.py "https://www.youtube.com/playlist?list=PLAYLIST_ID" --save-only

Requirements:
    pip install yt-dlp

Note: ffmpeg must be installed on your system for audio conversion.
    sudo apt install ffmpeg
"""
# Check
import os
import sys
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from yt_dlp import YoutubeDL

MAX_WORKERS = 8  # Number of parallel downloads

LINKS_FILE = "links.json"
OUTPUT_PATH = "/home/vinayaka.dayanand@syndigo.com/personal/songs"


def extract_playlist_urls(playlist_url: str) -> list[str]:
    """Scrape all video URLs from a YouTube playlist."""
    opts = {
        'quiet': True,
        'extract_flat': True,
        'skip_download': True,
    }

    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(playlist_url, download=False)
        if 'entries' in info:
            urls = [
                entry.get('url') or f"https://www.youtube.com/watch?v={entry['id']}"
                for entry in info['entries']
                if entry and entry.get('id')
            ]
            print(f"Found {len(urls)} videos in: {info.get('title', 'Unknown Playlist')}")
            return urls
        else:
            return [playlist_url]  # Single video


def download_mp3(url: str, output_path: str):
    os.makedirs(output_path, exist_ok=True)

    opts = {
        'format': 'bestaudio/best',
        'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'quiet': False,
    }

    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        print(f"\nDownloaded: {info.get('title', 'Unknown')}")


if __name__ == "__main__":
    args = sys.argv[1:]
    save_only = "--save-only" in args
    playlist_url = next((a for a in args if not a.startswith("--")), None)

    if playlist_url:
        print(f"Scraping playlist: {playlist_url}\n")
        urls = extract_playlist_urls(playlist_url)
        with open(LINKS_FILE, "w") as f:
            json.dump(urls, f, indent=2)
        print(f"Saved {len(urls)} URL(s) to {LINKS_FILE}\n")
        if save_only:
            sys.exit(0)
    else:
        with open(LINKS_FILE, "r") as f:
            raw_urls = [u for u in json.load(f) if u.strip()]  # skip empty strings

        urls = []
        for u in raw_urls:
            if "list=" in u:
                print(f"Detected playlist, expanding: {u}")
                urls.extend(extract_playlist_urls(u))
            else:
                urls.append(u)

    print(f"Downloading {len(urls)} track(s) with {MAX_WORKERS} parallel workers...\n")

    def download_task(args):
        i, url = args
        print(f"[{i}/{len(urls)}] Starting: {url}")
        try:
            download_mp3(url, OUTPUT_PATH)
            return (i, url, None)
        except Exception as e:
            return (i, url, str(e))

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(download_task, (i, url)): url for i, url in enumerate(urls, 1)}
        for future in as_completed(futures):
            i, url, error = future.result()
            if error:
                print(f"  ✗ [{i}] Failed: {error}")
