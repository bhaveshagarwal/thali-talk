"""Exercise the running Compose app with the shipped audio recordings."""

import json
import sys
import time
from http.client import HTTPConnection
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000").rstrip("/")
AUDIO = Path(__file__).resolve().parents[1] / "app" / "static" / "audio"


def get(path, body=None, content_type=None):
    headers = {"Content-Type": content_type} if content_type else {}
    with urlopen(Request(BASE + path, data=body, headers=headers), timeout=30) as response:
        return response.read()


def json_call(path, body=None, content_type=None):
    return json.loads(get(path, body, content_type))


def recording(name):
    start = time.monotonic()
    result = json_call("/api/transcribe", (AUDIO / f"{name}.wav").read_bytes(), "audio/wav")
    print(f"{name}: {result['text']} ({time.monotonic() - start:.2f}s)")
    return result["turn"]


def expect_error(status, path, body, content_type):
    try:
        get(path, body, content_type)
    except HTTPError as error:
        assert error.code == status, (error.code, error.read())
    else:
        raise AssertionError(f"Expected HTTP {status} at {path}")


assert b"What" in get("/")
origin = urlsplit(BASE)
if origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1"}:
    conn = HTTPConnection(origin.hostname, origin.port, timeout=5)
    try:
        port = f":{origin.port}" if origin.port else ""
        conn.request("GET", "/?demo=1", headers={"Host": f"0.0.0.0{port}"})
        response = conn.getresponse()
        assert response.status == 302
        assert response.getheader("Location") == f"http://localhost{port}/?demo=1"
    finally:
        conn.close()
assert json_call("/health") == {"status": "ready"}
meal = recording("dinner")
assert meal["kind"] == "options" and len(meal["options"]) == 3, meal
assert meal["servings"] == 2 and meal["excluded"] == ["garlic", "onion"], meal
choice = recording("choice")
assert choice == {"kind": "choice", "number": 2}, choice
recipe_id = meal["options"][choice["number"] - 1]["id"]
recipe = json_call(f"/api/recipes/{recipe_id}?servings={meal['servings']}")
assert recipe["name"] == "Palak and Paneer Chilla" and recipe["ingredients"], recipe
other = recording("chana")
assert other["kind"] == "options" and other["servings"] == 4, other
assert other["options"][0]["id"] == "chana-aloo", other
expect_error(415, "/api/transcribe", b"invalid", "text/plain")
expect_error(422, "/api/transcribe", b"invalid", "audio/wav")
expect_error(413, "/api/transcribe", b"x" * 1_000_001, "audio/wav")
assert recipe["nutrition"]["protein_g_per_serving"] > 0
audio = get("/api/speak", json.dumps({"text": "Dinner is ready."}).encode(), "application/json")
assert audio[:4] == b"RIFF" and len(audio) > 5_000
print("Recognition, synthesis, nutrition, second request, and audio error checks passed.")
