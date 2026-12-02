"""Things Jarvis can do on your PC. Deliberately small: no arbitrary commands."""
import datetime
import re
import subprocess
import sys
import urllib.parse
import webbrowser

# Spoken name -> what Windows "start" understands (exe name or app protocol).
APPS = {
    "brave": "brave",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "firefox": "firefox",
    "notepad": "notepad",
    "calculator": "calculator:",
    "paint": "mspaint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "files": "explorer",
    "settings": "ms-settings:",
    "task manager": "taskmgr",
    "spotify": "spotify:",
    "discord": "discord:",
    "steam": "steam://open/main",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "camera": "microsoft.windows.camera:",
    "clock": "ms-clock:",
    "store": "ms-windows-store:",
    "vs code": "code",
    "visual studio code": "code",
}

SAFE_NAME = re.compile(r"^[a-z0-9 ._+-]{1,40}$")

TOOLS = [
    {"type": "function", "function": {
        "name": "open_app",
        "description": "Open an application on the user's Windows PC, e.g. brave, spotify, notepad, calculator, discord.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "App name, e.g. 'brave'"}}, "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "open_website",
        "description": "Open a website in the default browser.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "e.g. youtube.com"}}, "required": ["url"]}}},
    {"type": "function", "function": {
        "name": "search_web",
        "description": "Search the web in the default browser.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_time",
        "description": "Get the current local date and time.",
        "parameters": {"type": "object", "properties": {}}}},
]


def _start(target):
    if sys.platform == "win32":
        # "start" finds installed apps (App Paths) and app protocols like spotify:
        subprocess.Popen(["cmd", "/c", "start", "", target], creationflags=0x08000000)
    else:
        webbrowser.open(target)


class Actions:
    def __init__(self, launch=_start, browse=webbrowser.open, now=datetime.datetime.now):
        self.launch = launch
        self.browse = browse
        self.now = now

    def open_app(self, name=""):
        key = re.sub(r"\s+", " ", str(name).strip().lower())
        key = re.sub(r"^(the )|( app)$", "", key).strip()
        target = APPS.get(key)
        if target is None:
            if not SAFE_NAME.match(key):
                return f"Refused: '{name}' is not a plain app name."
            target = key
        try:
            self.launch(target)
        except OSError as e:
            return f"Could not open {key}: {e}"
        return f"Asked Windows to open {key}."

    def open_website(self, url=""):
        url = str(url).strip()
        scheme = re.match(r"^([a-z][a-z0-9+.-]*):(?!\d)", url, re.I)
        if scheme and scheme.group(1).lower() not in ("http", "https"):
            return f"Refused: '{url}' is not a web address."
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url
        parts = urllib.parse.urlparse(url)
        if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
            return f"Refused: '{url}' is not a web address."
        self.browse(url)
        return f"Opened {parts.netloc}."

    def search_web(self, query=""):
        query = str(query).strip()
        if not query:
            return "Nothing to search for."
        self.browse("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))
        return f"Searched the web for {query}."

    def get_time(self):
        return self.now().strftime("It is %A %d %B %Y, %H:%M.")

    def run(self, name, args):
        fn = {"open_app": self.open_app, "open_website": self.open_website,
              "search_web": self.search_web, "get_time": self.get_time}.get(name)
        if fn is None:
            return f"Unknown tool {name}."
        try:
            return fn(**(args if isinstance(args, dict) else {}))
        except TypeError:
            return f"Bad arguments for {name}."
