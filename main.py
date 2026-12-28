# Author: Sowtyy
# Version: 1.1.1
# Date: 2026/12/26

from time import sleep
import requests
import json
import os
import os.path
import re

OUTPUT_DIR_PATH = "output"
OUTPUT_SONGS_DIR_PATH = os.path.join(OUTPUT_DIR_PATH, "songs")
OUTPUT_DOWNLOADED_SONGS_FILE_PATH = os.path.join(OUTPUT_DIR_PATH, "downloaded-song-ids.json")
REQUEST_SLEEP_TIME = 1.0
REQUEST_TIMEOUT = 30
REQUEST_DOWNLOAD_ATTEMPTS = 5
MSR_BASE_URL = "https://monster-siren.hypergryph.com"

def try_func(func, default = None):
  try:
    return func()
  except:
    return default

def bytes_to_human_size_str(byte: float):
  for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
    if byte < 1024.0:
      return f"{byte:.1f} {unit}"
    byte /= 1024.0
  return f"{byte / 1024.0:.1f} PB"

def sanitize_file_name(name: str, *, replacement: str = "_", default: str = "_"):
  sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', replacement, name)
  sanitized = sanitized.strip(" .")
  return sanitized if sanitized else default

def build_backspace_str(number: int):
  result = ""
  for _ in range(number):
    result += "\b"
  return result

def create_dir_if_not_exists(path: str):
  os.makedirs(path, exist_ok = True)

def read_file_json(path: str):
  with open(path, "r", encoding="utf-8") as file:
    return json.load(file)

def write_file_json(path: str, value):
  dir_path = os.path.dirname(path)
  file_name = os.path.basename(path)
  temp_path = os.path.join(dir_path, file_name + ".tmp")
  with open(temp_path, "w", encoding = "utf-8") as file:
    json.dump(value, file, indent = 2, ensure_ascii = False)
  os.replace(temp_path, path)

def fetch_bytes_and_stream_to_file(url: str, path: str):
  for attempt in range(REQUEST_DOWNLOAD_ATTEMPTS):
    attempt_number = attempt + 1
    try:
      with requests.get(url, stream = True, timeout = REQUEST_TIMEOUT) as response:
        response.raise_for_status()
        size = int(response.headers.get("Content-Length") or 0)
        fetched_size = 0
        with open(path, "wb") as file:
          for chunk in response.iter_content(chunk_size = 128 * 1024):
            if not chunk:
              continue
            file.write(chunk)
            fetched_size += len(chunk)
            yield fetched_size, size
      return
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout, requests.exceptions.ChunkedEncodingError):
      if attempt_number >= REQUEST_DOWNLOAD_ATTEMPTS:
        raise
      sleep(REQUEST_SLEEP_TIME * attempt_number)

def fetch_json(url: str):
  response = requests.get(url, timeout = REQUEST_TIMEOUT)
  response.raise_for_status()
  r_json = response.json()
  return r_json

def get_songs_json():
  url = f"{MSR_BASE_URL}/api/songs"
  r_json = fetch_json(url)
  data_json = r_json["data"]["list"]
  return data_json

def get_full_song_json(id: str):
  url = f"{MSR_BASE_URL}/api/song/{id}"
  r_json = fetch_json(url)
  data_json = r_json["data"]
  return data_json

def sleep_for_request():
  sleep(REQUEST_SLEEP_TIME)

def main():
  print("Getting song data...", end = " ", flush = True)

  songs_json = get_songs_json()
  songs_json_len = len(songs_json)
  print(f"Got {songs_json_len} songs.")
  
  sleep_for_request()

  print("Checking downloaded songs...", end = " ", flush = True)
  downloaded_song_ids: list[str] = try_func(lambda: read_file_json(OUTPUT_DOWNLOADED_SONGS_FILE_PATH), [])

  print(f"Found {len(downloaded_song_ids)} / {songs_json_len} downloaded songs.")

  songs_json_to_download = []

  for song_json in songs_json:
    song_id = song_json.get("cid")
    if song_id not in downloaded_song_ids:
      songs_json_to_download.append(song_json)

  songs_json_to_download_len = len(songs_json_to_download)

  if songs_json_to_download_len < 1:
    print("All songs were already downloaded, nothing left to download.")
    return
  
  print("Starting song downloads...")
  create_dir_if_not_exists(OUTPUT_SONGS_DIR_PATH)

  skipped_song_count = 0
  
  for i, song_json in enumerate(songs_json_to_download):
    song_number = i + 1
    song_id = song_json.get("cid")
    song_name = song_json.get("name")
    
    if not song_id:
      print(f"Song id for #{song_number} - {song_name} not found, skipping...", flush = True)
      skipped_song_count += 1
      continue

    if not song_name:
      song_name = song_id
    
    print(f"#{song_number} / {songs_json_to_download_len} - {song_name}...", end = " ", flush = True)

    full_song_json = get_full_song_json(song_id)
    print("Got details...", end = " ", flush = True)
    
    song_source_url = full_song_json.get("sourceUrl")
    
    if not song_source_url:
      print("File URL not found, skipping...", flush = True)
      skipped_song_count += 1
      sleep_for_request()
      continue
    
    song_source_extension = song_source_url.rsplit(".", 1)[1]
    song_file_name = f"{sanitize_file_name(song_name, replacement = '', default = song_id)}.{song_source_extension}"
    song_file_path = os.path.join(OUTPUT_SONGS_DIR_PATH, song_file_name)
    
    sleep_for_request()
    
    print("Downloading to file...", end = " ", flush = True)
    
    for fetched_size, total_size in fetch_bytes_and_stream_to_file(song_source_url, song_file_path):
      to_print_str = f"{fetched_size / total_size:.0%} {bytes_to_human_size_str(fetched_size)}..."
      print(f"{to_print_str}{build_backspace_str(len(to_print_str))}", end = "", flush = True)
    else:
      print(flush = True)
    
    downloaded_song_ids.append(song_id)
    write_file_json(OUTPUT_DOWNLOADED_SONGS_FILE_PATH, downloaded_song_ids)

    sleep_for_request()

  print(f"Done. Downloaded {len(downloaded_song_ids)} / {songs_json_len} songs in total, skipped {skipped_song_count} this session.")

if __name__ == "__main__":
  main()
