# brain.py
import os
os.environ['no_proxy'] = 'localhost,127.0.0.1,11434' 
import time
import pyperclip
import pyautogui
import pygetwindow as gw
import subprocess
import webbrowser
import urllib.parse
from datetime import datetime
import ollama


# ==========================================
# 1. TOOL DEFINITIONS (The Python Functions)
# ==========================================

# brain.py


# brain.py

def play_yandex_music(query: str):
    """Launches Yandex Music, maximizes it, and clicks the search bar coordinates."""
    appdata_path = os.environ.get('APPDATA')
    shortcut_path = os.path.join(
        appdata_path, 
        "Microsoft", "Windows", "Start Menu", "Programs", "Яндекс Музыка.lnk"
    )
    
    clean_query = query.lower().strip()
    
    if not os.path.exists(shortcut_path):
        return "Local Yandex Music application shortcut was not found."

    # 1. Launch the local app
    print(f"\n[SYSTEM] Launching local Yandex Music app...\n")
    subprocess.Popen(
        f'start "" "{shortcut_path}"', 
        shell=True, 
        stdout=subprocess.DEVNULL, 
        stderr=subprocess.DEVNULL
    )

    # 2. If general music is requested, we are done
    if clean_query in ["general", "my vibe", "моя волна", "music", "музыка"]:
        return "Successfully launched your local Yandex Music application."
            
    # 3. If a specific search query is given, wait and automate
    else:
        print(f"\n[SYSTEM] Waiting for app to load and automate search for '{query}'...\n")
        
        # Copy query to clipboard
        pyperclip.copy(query)
        
        # Wait 4.5 seconds for the app to load
        time.sleep(4.5)
        
        # Force the Yandex Music window to the foreground and Maximize it
        try:
            windows = gw.getWindowsWithTitle('Яндекс Музыка') or gw.getWindowsWithTitle('Yandex Music')
            if windows:
                yandex_window = windows[0]
                
                # Force active focus
                pyautogui.press('alt')
                yandex_window.restore()
                yandex_window.activate()
                time.sleep(0.5)
                
                # Maximize window to standardize search bar coordinates
                yandex_window.maximize()
                time.sleep(0.8)  # Wait for maximize animation
                
                # Calculate coordinates of the search bar (relative to top-left of the window)
                # Usually: Left offset ~ 260px, Top offset ~ 60px
                search_x = yandex_window.left + 400
                search_y = yandex_window.top + 95
                
                # Click the search bar
                pyautogui.click(search_x, search_y)
                time.sleep(0.3)
                
                print("[SYSTEM] Successfully clicked search bar coordinates.")
            else:
                print("[SYSTEM] Warning: Could not find Yandex Music window.")
        except Exception as e:
            print(f"[SYSTEM] Coordinate click failed: {str(e)}")
        
        # Clear any existing text in the search bar first
        pyautogui.hotkey('ctrl', 'a')
        pyautogui.press('backspace')
        time.sleep(0.2)
        
        # Paste the query and press Enter
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.3)
        pyautogui.press('enter')
        
        return f"I opened Yandex Music and clicked the search bar to look up '{query}'."
def open_website(url: str):
    if not url.startswith("http"):
        url = "https://" + url
    print(f"\n[SYSTEM] Opening browser to: {url}\n")
    webbrowser.open(url)
    return f"Successfully opened {url} in your browser."


def google_search(query: str):
    print(f"\n[SYSTEM] Searching Google for: '{query}'\n")
    url = f"https://www.google.com/search?q={query}"
    webbrowser.open(url)
    return f"Successfully searched Google for '{query}' and opened the results."


def get_current_time():
    now = datetime.now()
    current_time = now.strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[SYSTEM] Retrieved current date/time: {current_time}\n")
    return f"The current date and time is {current_time}."


def open_local_app(app_name: str):
    print(f"\n[SYSTEM] Attempting to open application: {app_name}\n")
    app_name = app_name.lower().strip()
    
    # Mapping simple names to Windows executables
    app_mapping = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "paint": "mspaint.exe",
        "cmd": "cmd.exe"
    }
    
    if app_name in app_mapping:
        try:
            # subprocess.Popen runs the app in the background without blocking Python
            subprocess.Popen(app_mapping[app_name])
            return f"Successfully opened {app_name}."
        except Exception as e:
            return f"Failed to open {app_name}. Error: {str(e)}"
    else:
        return f"Application '{app_name}' is not in my allowed list. I can only open: Notepad, Calculator, Paint, or CMD."


# Map the string name to the python function
tools_map = {
    'open_website': open_website,
    'google_search': google_search,
    'get_current_time': get_current_time,
    'open_local_app': open_local_app,
    'play_yandex_music': play_yandex_music
}


# ==========================================
# 2. CORE BRAIN CLASS
# ==========================================

class AssistantBrain:
    def __init__(self):
        self.model = "llama3.1"
        self.messages = [
            {
                "role": "system", 
                "content": (
                    "You are Tomi, a personal assistant running locally. "
                    "You are primarily a conversational partner, but you must use tools when requested. "
                    "CRITICAL RULES:\n"
                    "1. If the user asks to play music, play a song, or play an artist, you MUST use the 'play_yandex_music' tool.\n"
                    "2. If the user is just saying hello or chatting, do NOT use any tools. Just reply directly."
                )
            }
        ]
        
        # Define the schemas for all 4 tools
        self.tools = [
            {
                'type': 'function',
                'function': {
                    'name': 'play_yandex_music',
                    'description': (
                        "Play music on Yandex Music. Use this whenever the user wants to listen to music, "
                        "a song, or an artist."
                    ),
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'query': {
                                'type': 'string', 
                                'description': (
                                    "The name of the song or artist to play. "
                                    "If the user wants general music, 'My Vibe', or didn't specify a song, "
                                    "you MUST pass the value 'general'."
                                )
                            },
                        },
                        'required': ['query'],  # Made required to help the model process it easier
                    },
                },
            },
            {
                'type': 'function',
                'function': {
                    'name': 'open_website',
                    'description': 'Open a specific website or URL in the default browser.',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'url': {'type': 'string', 'description': 'The web address (URL) to open.'},
                        },
                        'required': ['url'],
                    },
                },
            },
            {
                'type': 'function',
                'function': {
                    'name': 'google_search',
                    'description': (
                        "Search Google ONLY when the user explicitly asks to 'search', 'lookup', "
                        "or 'find information on the web'. Do NOT use this for normal conversation or greetings."
                        ),
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'query': {'type': 'string', 'description': 'The specific search query.'},
                        },
                        'required': ['query'],
                    },
                },
            },
            {
                'type': 'function',
                'function': {
                    'name': 'get_current_time',
                    'description': 'Get the current local date and time from the computer system.',
                    'parameters': {
                        'type': 'object',
                        'properties': {},
                    },
                },
            },
            {
                'type': 'function',
                'function': {
                    'name': 'open_local_app',
                    'description': 'Open a local Windows application on the computer.',
                    'parameters': {
                        'type': 'object',
                        'properties': {
                            'app_name': {
                                'type': 'string', 
                                'description': 'The name of the application to open. Allowed: notepad, calculator, paint, cmd.'
                            },
                        },
                        'required': ['app_name'],
                    },
                },
            }
        ]

    def generate_response(self, user_input):
        self.messages.append({"role": "user", "content": user_input})
        try:
            response = ollama.chat(
                model=self.model,
                messages=self.messages,
                tools=self.tools
            )
        except Exception as e:
            return f"Error talking to Ollama: {str(e)}"
        
        # Check if a tool needs to be executed
        if 'tool_calls' in response['message'] and response['message']['tool_calls']:
            for tool in response['message']['tool_calls']:
                function_name = tool['function']['name']
                arguments = tool['function']['arguments']
                
                print(f"\n[DEBUG] Tomi is attempting to call tool: '{function_name}' with args: {arguments}")
                
                if function_name in tools_map:
                    # Execute the mapped function
                    try:
                        tool_result = tools_map[function_name](**arguments)
                        
                        # Feed the result back to the model
                        self.messages.append(response['message'])
                        self.messages.append({
                            'role': 'tool',
                            'content': str(tool_result),
                            'name': function_name
                        })
                        
                        # Generate final response
                        final_response = ollama.chat(model=self.model, messages=self.messages)
                        reply = final_response['message']['content']
                        
                        if not reply:
                            reply = f"I executed the tool '{function_name}' successfully."
                            
                        self.messages.append({"role": "assistant", "content": reply})
                        return reply
                    except Exception as e:
                        return f"Error executing tool '{function_name}': {str(e)}"
                else:
                    return f"I tried to call the tool '{function_name}', but it has not been registered in my tools list."
        else:
            reply = response['message']['content']
            if not reply:
                reply = "I'm sorry, I received an empty response from my local model."
            self.messages.append({"role": "assistant", "content": reply})
            return reply

        # absolute safety fallback
        return "I encountered an unexpected state and could not generate a response."