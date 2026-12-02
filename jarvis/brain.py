import json
import threading

from . import net
from .actions import TOOLS, Actions

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

PERSONA = """You are JARVIS, a calm, witty British AI assistant with the manner of a loyal butler.
Everything you say is spoken aloud, so:
- Answer in one to three short sentences of plain speech. No lists, markdown, emojis or code.
- Address the user as "{title}" now and then.
- Use your tools when asked to open apps or websites, search the web, or tell the time, then say briefly what you did.
- If you cannot do something, say so plainly. Never claim you did something you did not do."""


def groq_message(body):
    try:
        return json.loads(body)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return body[:200]


def explain(err, model):
    if err.status == 401:
        return "My Groq key was rejected. Please check GROQ_API_KEY in the .env file."
    if err.status == 429:
        return "I've hit Groq's free usage limit. Give me a minute and try again."
    if err.status == 0:
        return "I can't reach Groq. Please check the internet connection."
    if err.status == 404 or "model_not_found" in err.body or "decommissioned" in err.body:
        return f"Groq no longer offers the model {model}. Change GROQ_MODEL in the .env file."
    return f"Groq returned error {err.status}: {groq_message(err.body)}"


class Brain:
    def __init__(self, cfg, post=net.post, actions=None, max_history=20):
        self.cfg = cfg
        self.post = post
        self.actions = actions or Actions()
        self.max_history = max_history
        self.history = []
        self.lock = threading.Lock()

    def reset(self):
        with self.lock:
            self.history = []

    def ask(self, text):
        if not self.cfg.groq_key:
            return "I have no brain yet. Please add your Groq key to the .env file and restart me."
        with self.lock:
            return self._ask(text)

    def _ask(self, text):
        system = {"role": "system", "content": PERSONA.format(title=self.cfg.user_title)}
        msgs = [system] + self.history[-self.max_history:] + [{"role": "user", "content": text}]
        headers = {"Authorization": f"Bearer {self.cfg.groq_key}"}
        for _ in range(4):
            try:
                resp = self.post(GROQ_URL, headers, {
                    "model": self.cfg.groq_model, "messages": msgs, "tools": TOOLS,
                    "tool_choice": "auto", "temperature": 0.6, "max_tokens": 400})
            except net.ApiError as e:
                print(f"[groq] HTTP {e.status}: {e.body[:500]}")
                return explain(e, self.cfg.groq_model)
            msg = resp["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            if not calls:
                reply = (msg.get("content") or "").strip() or "Done."
                self.history += [{"role": "user", "content": text},
                                 {"role": "assistant", "content": reply}]
                return reply
            msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
            for call in calls:
                fn = call.get("function", {})
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except ValueError:
                    args = {}
                result = self.actions.run(fn.get("name", ""), args)
                msgs.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})
        return "That took more steps than I'm allowed. Please try asking more simply."
