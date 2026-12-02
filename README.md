# JarvisAI

A voice assistant for Windows 11. Say **"Jarvis, …"** and it answers out loud. It can open apps and websites, search the web, and tell the time.

| Part | What runs it | Cost |
|---|---|---|
| Orb UI | `web/index.html`, opened in an Edge app window | free |
| Ears | Edge's built-in speech recognition | free |
| Brain | [Groq](https://console.groq.com) (`GROQ_MODEL`) | free tier |
| Voice | [Fish Audio](https://fish.audio) voice `FISH_VOICE_ID`, or the free Windows voice if no key | Fish free tier, then paid |
| Actions | `jarvis/actions.py` (open app / website, web search, time) | free |

No `pip install` is needed. It only uses the Python standard library.

## Setup (once)

1. Install **Python** from <https://www.python.org/downloads/>. Tick **"Add python.exe to PATH"**.
2. On this GitHub page, click **Code → Download ZIP**, and unzip it somewhere, e.g. `Documents\JarvisAI`.
3. Double-click **`start.bat`**. The first time, it creates `.env` and opens it in Notepad.
4. Paste your keys after the `=` signs, then save and close:
   - `GROQ_API_KEY=` your key from console.groq.com → API Keys
   - `FISH_API_KEY=` your key from fish.audio (optional; leave empty for the free Windows voice)
5. Double-click **`start.bat`** again.

## Using it

- Click the orb, and allow the microphone when asked.
- Say **"Jarvis, open Brave"**, **"Jarvis, what time is it"** or **"Jarvis, search for the weather in Ljubljana"**.
- After Jarvis answers, you have about 7 seconds to say a follow-up without saying "Jarvis" again.
- You can also type in the box at the bottom. **MIC** turns listening on and off.
- Close the black console window to shut Jarvis down.

## If something goes wrong

| Problem | Fix |
|---|---|
| "My Groq key was rejected" | Check `GROQ_API_KEY` in `.env`, then restart. |
| "Groq no longer offers the model" | Put a current model from console.groq.com/docs/models in `GROQ_MODEL`. |
| "Fish Audio voice failed" | Check `FISH_API_KEY` and your Fish Audio credit. The Windows voice is used meanwhile. |
| It doesn't hear you | It must run in **Edge**, which `start.bat` opens. Brave and Firefox can't do speech recognition. Check that the mic is allowed in the address bar. |
| An app won't open | Add it to `APPS` in `jarvis/actions.py` (spoken name → exe name or `app:` link). |

## Safety

- Keys live only in `.env`, which git ignores. Never share that file.
- The server only listens on your own PC (127.0.0.1), and only its own page can talk to it.
- Jarvis can't run arbitrary commands: only the four actions above, and app names are filtered.

## Developing

```bash
python -m unittest discover -s tests -t .
```
