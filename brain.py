import os
os.environ['no_proxy'] = 'localhost,127.0.0.1,11434'

import time
import threading
import subprocess
import webbrowser
from datetime import datetime
import ollama
import vlc
from yandex_music import Client
from dotenv import load_dotenv

# ==========================================
# 0. CONFIGURATION & CREDENTIALS
# ==========================================
load_dotenv()

# Paste your generated OAuth token here (from get_token.py)
YANDEX_TOKEN = os.getenv("YANDEX_TOKEN")

OBSIDIAN_VAULT_PATH = os.path.expanduser(r"~\Documents\ObsidianVault")

_yandex_client = None

# VLC Media Engine
_vlc_instance = vlc.Instance("--no-video", "--quiet")
_player = _vlc_instance.media_player_new()

_radio_thread = None
_stop_radio_flag = threading.Event()
_skip_track_flag = threading.Event()
_current_track = None

def get_yandex_client():
    global _yandex_client
    if _yandex_client is None:
        if not YANDEX_TOKEN:
            raise ValueError("YANDEX_TOKEN is not set in your .env file.")
        client = Client(YANDEX_TOKEN).init()
        _yandex_client = client
    return _yandex_client


def _stream_track_url(direct_url: str):
    """Feeds the direct HTTP stream link directly into VLC memory buffer."""
    media = _vlc_instance.media_new(direct_url)
    _player.set_media(media)
    _player.play()


def _playlist_worker(mode="vibe"):
    """Background worker that streams either My Vibe radio or Favorites queue."""
    global _current_track
    client = get_yandex_client()

    while not _stop_radio_flag.is_set():
        try:
            tracks_to_play = []

            if mode == "vibe":
                station = client.rotor_station_tracks('user:onyourwave')
                if station and station.sequence:
                    tracks_to_play = [item.track for item in station.sequence]
            elif mode == "favorites":
                likes = client.users_likes_tracks()
                if likes:
                    # Fetch full metadata for liked tracks
                    tracks_to_play = likes.fetch_tracks()

            if not tracks_to_play:
                time.sleep(2)
                continue

            for track in tracks_to_play:
                if _stop_radio_flag.is_set():
                    break

                _skip_track_flag.clear()
                _current_track = track
                track_title = f"{track.title} - {', '.join(a.name for a in track.artists)}"
                print(f"\n[STREAMING] Now playing: {track_title}")

                # Resolve direct CDN stream link
                download_info = track.get_specific_download_info(codec='mp3', bitrate_in_kbps=192)
                stream_url = download_info.get_direct_link()

                _stream_track_url(stream_url)
                time.sleep(1.5)

                # Monitor playback until ended, stopped, or skipped
                while not _stop_radio_flag.is_set() and not _skip_track_flag.is_set():
                    state = _player.get_state()
                    if state in (vlc.State.Ended, vlc.State.Error, vlc.State.Stopped):
                        break
                    time.sleep(0.4)

                # If user called skip, stop current stream to advance immediately
                if _skip_track_flag.is_set():
                    _player.stop()

            if mode == "favorites":
                # Don't loop infinitely on favorites unless re-triggered
                break

        except Exception as e:
            print(f"[STREAM ERROR] {str(e)}")
            time.sleep(2)


# ==========================================
# 1. TOOL DEFINITIONS
# ==========================================
def play_yandex_music(query: str) -> str:
    """Streams music directly from URLs into memory without saving files to disk."""
    global _radio_thread, _stop_radio_flag, _current_track
    clean_query = query.lower().strip()

    try:
        client = get_yandex_client()
    except Exception as e:
        return f"Authentication error: {str(e)}"

    is_general = clean_query in ["general", "my vibe", "моя волна", "music", "музыка", "default"]

    _stop_radio_flag.set()
    _player.stop()

    if _radio_thread and _radio_thread.is_alive():
        _radio_thread.join(timeout=1.0)

    _stop_radio_flag.clear()

    if is_general:
        _radio_thread = threading.Thread(target=_playlist_worker, args=("vibe",), daemon=True)
        _radio_thread.start()
        return "Started streaming your personal 'My Vibe' radio."

    else:
        try:
            search_res = client.search(query, type_='track')
            if not search_res.tracks or not search_res.tracks.results:
                return f"No tracks found matching '{query}'."

            track = search_res.tracks.results[0]
            _current_track = track
            track_title = f"{track.title} - {', '.join(a.name for a in track.artists)}"

            download_info = track.get_specific_download_info(codec='mp3', bitrate_in_kbps=192)
            stream_url = download_info.get_direct_link()

            _stream_track_url(stream_url)
            return f"Now streaming: {track_title}"

        except Exception as e:
            return f"Error streaming track: {str(e)}"


def play_favorites() -> str:
    """Plays tracks from the user's Liked/Favorites playlist."""
    global _radio_thread, _stop_radio_flag
    try:
        get_yandex_client()
    except Exception as e:
        return f"Authentication error: {str(e)}"

    _stop_radio_flag.set()
    _player.stop()

    if _radio_thread and _radio_thread.is_alive():
        _radio_thread.join(timeout=1.0)

    _stop_radio_flag.clear()
    _radio_thread = threading.Thread(target=_playlist_worker, args=("favorites",), daemon=True)
    _radio_thread.start()
    return "Started playing your Favorites playlist."


def next_track() -> str:
    """Skips the currently playing track to the next song."""
    global _skip_track_flag
    if _player.is_playing() or _current_track:
        _skip_track_flag.set()
        return "Skipping to the next track."
    return "No music is currently playing to skip."


def like_current_track() -> str:
    """Adds the currently playing song to Favorites/Liked songs."""
    global _current_track
    if not _current_track:
        return "No track is currently playing to like."

    try:
        client = get_yandex_client()
        client.users_likes_tracks_add(_current_track.id)
        track_title = f"{_current_track.title} - {', '.join(a.name for a in _current_track.artists)}"
        return f"Added '{track_title}' to your Favorites."
    except Exception as e:
        return f"Failed to like track: {str(e)}"


def stop_music() -> str:
    """Stops music streaming completely."""
    global _stop_radio_flag, _current_track
    _stop_radio_flag.set()
    _current_track = None
    _player.stop()
    return "Music streaming stopped."


def pause_music() -> str:
    """Pauses or resumes current stream."""
    if _player.is_playing():
        _player.pause()
        return "Music paused."
    else:
        _player.play()
        return "Music resumed."

def open_website(url: str) -> str:
    """Opens a website in the default browser."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    print(f"\n[SYSTEM] Opening browser to: {url}\n")
    webbrowser.open(url)
    return f"Opened {url} in browser."


def google_search(query: str) -> str:
    """Searches Google using the default browser."""
    print(f"\n[SYSTEM] Searching Google for: '{query}'\n")
    url = f"https://www.google.com/search?q={query}"
    webbrowser.open(url)
    return f"Searched Google for '{query}'."


def get_current_time() -> str:
    """Returns the current date and time."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[SYSTEM] System time requested: {now}\n")
    return f"Current local date and time is {now}."


def open_local_app(app_name: str) -> str:
    """Launches approved local Windows applications."""
    print(f"\n[SYSTEM] Attempting to open application: {app_name}\n")
    app_name = app_name.lower().strip()

    app_mapping = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "paint": "mspaint.exe",
        "cmd": "cmd.exe"
    }

    if app_name in app_mapping:
        try:
            subprocess.Popen(app_mapping[app_name])
            return f"Successfully launched {app_name}."
        except Exception as e:
            return f"Failed to launch {app_name}: {str(e)}"
    return f"Application '{app_name}' is not in the whitelist (notepad, calculator, paint, cmd)."


def search_obsidian_notes(query: str) -> str:
    """Searches Markdown files inside the Obsidian vault for matching text."""
    if not os.path.exists(OBSIDIAN_VAULT_PATH):
        return f"Vault path '{OBSIDIAN_VAULT_PATH}' does not exist. Please configure it."

    matches = []
    query_lower = query.lower()

    for root, _, files in os.walk(OBSIDIAN_VAULT_PATH):
        for file in files:
            if file.endswith(".md"):
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, OBSIDIAN_VAULT_PATH)
                try:
                    with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        if query_lower in file.lower() or query_lower in content.lower():
                            matches.append(rel_path)
                except Exception:
                    continue

    if not matches:
        return f"No notes found matching '{query}'."
    return "Found matching notes:\n" + "\n".join(f"- {m}" for m in matches[:10])


def read_obsidian_note(note_rel_path: str) -> str:
    """Reads the contents of a specific Obsidian note file."""
    full_path = os.path.join(OBSIDIAN_VAULT_PATH, note_rel_path)
    if not os.path.exists(full_path):
        return f"Note '{note_rel_path}' not found."
    try:
        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()[:3000]
    except Exception as e:
        return f"Failed to read note: {str(e)}"


# Map strings to executable functions
tools_map = {
'play_yandex_music': play_yandex_music,
    'play_favorites': play_favorites,
    'next_track': next_track,
    'like_current_track': like_current_track,
    'stop_music': stop_music,
    'pause_music': pause_music,
    'open_website': open_website,
    'google_search': google_search,
    'get_current_time': get_current_time,
    'open_local_app': open_local_app,
    'search_obsidian_notes': search_obsidian_notes,
    'read_obsidian_note': read_obsidian_note
}


# ==========================================
# 2. ASSISTANT BRAIN
# ==========================================

class AssistantBrain:
    def __init__(self, model: str = "llama3.1"):
        self.model = model
        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are Tomi, a private desktop assistant running locally on Windows. "
                    "You control Yandex Music for all music streaming. You do NOT use Spotify. "
                    "When a tool completes, reply in direct natural conversational English. "
                    "NEVER output raw JSON brackets or function call schemas to the user."
                )
            }
        ]

        self.tools = [
            {
                'type': 'function',
                'function': {
                    'name': 'play_yandex_music',
                    'description': "Stream music directly in background. Use when user wants to play music, a song, or 'My Vibe'.",
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'query': {
                                'type': 'string',
                                'description': "The song or artist name. If general music or 'My Vibe', pass 'general'."
                            }
                        },
                        'required': ['query']
                    }
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'stop_music',
                    'description': 'Stop playing music completely.',
                    'parameters': {'type': 'object', 'properties': {}}
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'play_favorites',
                    'description': 'Play the user\'s personal Favorites or Liked Songs playlist.',
                    'parameters': {'type': 'object', 'properties': {}}
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'next_track',
                    'description': 'Skip to the next song in the queue or radio.',
                    'parameters': {'type': 'object', 'properties': {}}
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'like_current_track',
                    'description': 'Like or add the currently playing song to Favorites.',
                    'parameters': {'type': 'object', 'properties': {}}
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'open_website',
                    'description': 'Open a specific URL in the default browser.',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'url': {'type': 'string', 'description': 'The complete URL to open.'}
                        },
                        'required': ['url']
                    }
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'google_search',
                    'description': 'Search Google when explicit web research or queries are requested.',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'query': {'type': 'string', 'description': 'The query text to search.'}
                        },
                        'required': ['query']
                    }
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'get_current_time',
                    'description': 'Get the current local date and time.',
                    'parameters': {'type': 'object', 'properties': {}}
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'open_local_app',
                    'description': 'Open an approved local Windows application (notepad, calculator, paint, cmd).',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'app_name': {'type': 'string', 'description': 'Name of the app.'}
                        },
                        'required': ['app_name']
                    }
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'search_obsidian_notes',
                    'description': 'Search local Obsidian vault Markdown files by query.',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'query': {'type': 'string', 'description': 'Topic or keyword to find in notes.'}
                        },
                        'required': ['query']
                    }
                }
            },
            {
                'type': 'function',
                'function': {
                    'name': 'read_obsidian_note',
                    'description': 'Read the raw Markdown content of a specific note path returned by search_obsidian_notes.',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'note_rel_path': {'type': 'string', 'description': 'Relative file path to the note.'}
                        },
                        'required': ['note_rel_path']
                    }
                }
            }
        ]

    def generate_response(self, user_input: str) -> str:
        self.messages.append({"role": "user", "content": user_input})

        try:
            response = ollama.chat(
                model=self.model,
                messages=self.messages,
                tools=self.tools
            )
        except Exception as e:
            return f"Ollama connection error: {str(e)}"

        message = response.get('message', {})
        tool_calls = message.get('tool_calls', [])

        if not tool_calls:
            reply = message.get('content') or "I have processed your request."
            self.messages.append({"role": "assistant", "content": reply})
            return reply

        self.messages.append(message)

        for tool in tool_calls:
            function_name = tool['function']['name']
            arguments = tool['function'].get('arguments', {})

            print(f"\n[TOOL EXEC] Invoking '{function_name}' with {arguments}")

            if function_name in tools_map:
                try:
                    tool_result = tools_map[function_name](**arguments)
                except Exception as e:
                    tool_result = f"Error executing {function_name}: {str(e)}"
            else:
                tool_result = f"Tool '{function_name}' is not registered."

            print(f"[TOOL RESULT] {tool_result}\n")

            self.messages.append({
                'role': 'tool',
                'content': str(tool_result),
                'name': function_name
            })

        try:
            final_response = ollama.chat(
                model=self.model,
                messages=self.messages
            )
            final_reply = final_response.get('message', {}).get('content', '')
            
            if final_reply.strip().startswith("{") and "name" in final_reply:
                final_reply = "Started streaming playback."
            elif not final_reply:
                final_reply = "Action completed."

            self.messages.append({"role": "assistant", "content": final_reply})
            return final_reply
        except Exception as e:
            return f"Error retrieving final response: {str(e)}"