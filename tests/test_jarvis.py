import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

from jarvis import actions, brain, config, net, server, voice


def cfg(**kw):
    base = dict(groq_key="gk", fish_key="fk", fish_voice="vid", port=0)
    base.update(kw)
    return config.Config(**base)


class ConfigTest(unittest.TestCase):
    def test_reads_env_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            with open(p, "w", encoding="utf-8") as f:
                f.write("# c\nGROQ_API_KEY=abc\nFISH_VOICE_ID = \"v1\"\nPORT=9000\nUSER_TITLE=\n")
            c = config.load(p)
        self.assertEqual((c.groq_key, c.fish_voice, c.port, c.user_title), ("abc", "v1", 9000, "sir"))

    def test_environment_variables_work_without_env_file(self):
        os.environ["PORT"] = "9123"
        self.addCleanup(os.environ.pop, "PORT")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(config.load(os.path.join(d, "missing.env")).port, 9123)

    def test_bad_port_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            open(p, "w").write("PORT=abc\n")
            self.assertEqual(config.load(p).port, 8765)


class ActionsTest(unittest.TestCase):
    def setUp(self):
        self.launched, self.browsed = [], []
        self.a = actions.Actions(launch=self.launched.append, browse=self.browsed.append)

    def test_known_app_maps_to_target(self):
        self.a.open_app("Brave")
        self.a.open_app("the Spotify app")
        self.assertEqual(self.launched, ["brave", "spotify:"])

    def test_unknown_plain_app_is_passed_through(self):
        self.a.open_app("obs64")
        self.assertEqual(self.launched, ["obs64"])

    def test_shell_tricks_are_refused(self):
        for bad in ["calc & del /q C:\\", "a|b", "x > y", "%PATH%", "^"]:
            self.assertTrue(self.a.open_app(bad).startswith("Refused"), bad)
        self.assertEqual(self.launched, [])

    def test_open_website_adds_https_and_rejects_other_schemes(self):
        self.a.open_website("youtube.com")
        self.assertEqual(self.browsed, ["https://youtube.com"])
        self.assertTrue(self.a.open_website("file:///C:/x").startswith("Refused"))
        self.assertTrue(self.a.open_website("javascript:alert(1)").startswith("Refused"))

    def test_search_quotes_query(self):
        self.a.search_web("weather in ljubljana & more")
        self.assertIn("q=weather+in+ljubljana+%26+more", self.browsed[0])

    def test_run_dispatch_and_bad_args(self):
        self.assertIn("It is", self.a.run("get_time", {}))
        self.assertEqual(self.a.run("rm_rf", {}), "Unknown tool rm_rf.")
        self.assertEqual(self.a.run("open_app", {"nope": 1}), "Bad arguments for open_app.")


class FakeGroq:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers, payload, **kw):
        self.calls.append((url, headers, json.loads(json.dumps(payload))))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return {"choices": [{"message": r}]}


class BrainTest(unittest.TestCase):
    def test_plain_reply_and_history(self):
        g = FakeGroq({"content": "At your service, sir."})
        b = brain.Brain(cfg(), post=g)
        self.assertEqual(b.ask("hello"), "At your service, sir.")
        url, headers, payload = g.calls[0]
        self.assertEqual(url, brain.GROQ_URL)
        self.assertEqual(headers["Authorization"], "Bearer gk")
        self.assertEqual(payload["messages"][-1], {"role": "user", "content": "hello"})
        self.assertEqual(len(b.history), 2)

    def test_tool_call_runs_action_then_answers(self):
        launched = []
        g = FakeGroq(
            {"content": None, "tool_calls": [{"id": "c1", "type": "function",
             "function": {"name": "open_app", "arguments": "{\"name\": \"brave\"}"}}]},
            {"content": "Brave is open, sir."})
        b = brain.Brain(cfg(), post=g, actions=actions.Actions(launch=launched.append))
        self.assertEqual(b.ask("open brave"), "Brave is open, sir.")
        self.assertEqual(launched, ["brave"])
        second = g.calls[1][2]["messages"]
        self.assertEqual(second[-1]["role"], "tool")
        self.assertEqual(second[-1]["tool_call_id"], "c1")
        # history keeps only plain text turns
        self.assertEqual([m["role"] for m in b.history], ["user", "assistant"])

    def test_errors_become_spoken_messages_and_skip_history(self):
        cases = [(net.ApiError(401), "rejected"), (net.ApiError(429), "limit"),
                 (net.ApiError(0, "dns"), "can't reach"),
                 (net.ApiError(404, "model not found"), "GROQ_MODEL")]
        for err, words in cases:
            b = brain.Brain(cfg(), post=FakeGroq(err))
            self.assertIn(words, b.ask("hi"))
            self.assertEqual(b.history, [])

    def test_other_errors_show_groqs_own_message(self):
        body = '{"error":{"message":"tool call validation failed: the model did not follow the schema"}}'
        b = brain.Brain(cfg(), post=FakeGroq(net.ApiError(400, body)))
        reply = b.ask("hi")
        self.assertNotIn("GROQ_MODEL", reply)
        self.assertIn("tool call validation failed", reply)

    def test_decommissioned_model(self):
        body = '{"error":{"message":"The model x has been decommissioned","code":"model_decommissioned"}}'
        self.assertIn("GROQ_MODEL", brain.Brain(cfg(), post=FakeGroq(net.ApiError(400, body))).ask("hi"))

    def test_default_model_is_current(self):
        self.assertEqual(config.Config().groq_model, "openai/gpt-oss-120b")

    def test_missing_key(self):
        self.assertIn("Groq key", brain.Brain(cfg(groq_key="")).ask("hi"))

    def test_tool_loop_is_bounded(self):
        call = {"content": "", "tool_calls": [{"id": "x", "function": {"name": "get_time", "arguments": ""}}]}
        g = FakeGroq(*[call] * 4)
        self.assertIn("more steps", brain.Brain(cfg(), post=g).ask("loop"))


class VoiceTest(unittest.TestCase):
    def test_fish_request(self):
        seen = {}

        def post(url, headers, payload, **kw):
            seen.update(url=url, headers=headers, payload=payload, kw=kw)
            return b"MP3"
        self.assertEqual(voice.speak("Hello", cfg(), post=post), b"MP3")
        self.assertEqual(seen["url"], "https://api.fish.audio/v1/tts")
        self.assertEqual(seen["headers"]["Authorization"], "Bearer fk")
        self.assertEqual(seen["payload"]["reference_id"], "vid")
        self.assertEqual(seen["payload"]["format"], "mp3")
        self.assertTrue(seen["kw"]["raw"])


class FakeBrain:
    def __init__(self):
        self.asked, self.resets = [], 0

    def ask(self, text):
        self.asked.append(text)
        return "reply to " + text

    def reset(self):
        self.resets += 1


class ServerTest(unittest.TestCase):
    def start(self, tts=None):
        self.brain = FakeBrain()
        c = cfg()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(c, self.brain, tts))
        c.port = srv.server_address[1]
        srv.RequestHandlerClass = server.make_handler(c, self.brain, tts)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        self.port = c.port

    def req(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Content-Type": "application/json", "X-Jarvis": "1"}
        h.update(headers or {})
        conn.request(method, path, json.dumps(body) if body is not None else None, h)
        r = conn.getresponse()
        return r.status, r.read(), r.getheader("Content-Type")

    def test_page_and_status(self):
        self.start()
        code, body, ctype = self.req("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn(b"J.A.R.V.I.S.", body)
        code, body, _ = self.req("GET", "/api/status")
        self.assertEqual(json.loads(body), {"brain": True, "voice": False, "title": "sir", "lang": "en-US"})

    def test_chat(self):
        self.start()
        code, body, _ = self.req("POST", "/api/chat", {"text": " open brave "})
        self.assertEqual((code, json.loads(body)["reply"]), (200, "reply to open brave"))

    def test_rejects_other_websites_and_missing_header(self):
        self.start()
        self.assertEqual(self.req("POST", "/api/chat", {"text": "x"},
                                  {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/chat", {"text": "x"}, {"X-Jarvis": "0"})[0], 403)
        self.assertEqual(self.req("POST", "/api/chat", {"text": "x"}, {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/", headers={"Host": "evil.example:80"})[0], 403)
        self.assertEqual(self.brain.asked, [])

    def test_bad_and_empty_bodies(self):
        self.start()
        self.assertEqual(self.req("POST", "/api/chat", {"text": "  "})[0], 400)
        self.assertEqual(self.req("POST", "/api/chat", ["x"])[0], 400)

    def test_tts(self):
        self.start()
        self.assertEqual(self.req("POST", "/api/tts", {"text": "hi"})[0], 204)
        self.start(tts=lambda t: b"MP3:" + t.encode())
        code, body, ctype = self.req("POST", "/api/tts", {"text": "hi"})
        self.assertEqual((code, body, ctype), (200, b"MP3:hi", "audio/mpeg"))

    def test_tts_error_is_502(self):
        def boom(t):
            raise net.ApiError(402, "no credit")
        self.start(tts=boom)
        self.assertEqual(self.req("POST", "/api/tts", {"text": "hi"})[0], 502)

    def test_reset(self):
        self.start()
        self.assertEqual(self.req("POST", "/api/reset", {})[0], 200)
        self.assertEqual(self.brain.resets, 1)


if __name__ == "__main__":
    unittest.main()
