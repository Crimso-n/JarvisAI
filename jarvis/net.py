import json
import urllib.error
import urllib.request


class ApiError(Exception):
    def __init__(self, status, body=""):
        super().__init__(f"HTTP {status}: {body[:200]}")
        self.status = status
        self.body = body


def post(url, headers, payload, timeout=30, raw=False):
    """POST JSON. Returns parsed JSON, or bytes when raw=True. Raises ApiError."""
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "JarvisAI/1.0", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        raise ApiError(e.code, e.read().decode("utf-8", "replace")) from None
    except (urllib.error.URLError, OSError) as e:
        raise ApiError(0, str(e)) from None
    return body if raw else json.loads(body)
