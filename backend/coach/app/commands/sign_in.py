"""Sign in from a browser on this computer, to try the API before the app has pages.
Shows Google's button, then prints the token to use at /docs."""

import json
import os
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx

from ..services.google import client_ids

PORT = 8001  # http://localhost:8001 must be an allowed origin of the client ID
API = f"http://127.0.0.1:{os.getenv('PORT', '8000')}"
PAGE = """<!doctype html>
<meta charset="utf-8"><title>Sign in to Apex</title>
<body style="font: 18px system-ui; display: grid; place-content: center; height: 90vh">
<h1>Sign in to Apex</h1>
<div id="g_id_onload" data-client_id="CLIENT_ID" data-callback="done" data-auto_prompt="false"></div>
<div class="g_id_signin"></div>
<p id="result"></p>
<script>
  async function done(answer) {
    const res = await fetch("/", { method: "POST", body: answer.credential });
    document.getElementById("result").textContent = await res.text();
  }
</script>
<script src="https://accounts.google.com/gsi/client" async></script>
"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, text: str, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Referrer-Policy", "no-referrer-when-downgrade")  # Google needs it
        self.end_headers()
        self.wfile.write(text.encode())

    def do_GET(self) -> None:
        self._send(PAGE.replace("CLIENT_ID", escape(client_ids()[0])), "text/html")

    def do_POST(self) -> None:
        id_token = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        try:
            res = httpx.post(f"{API}/auth/google", json={"idToken": id_token}, timeout=20)
            body = res.json()
        except (httpx.HTTPError, json.JSONDecodeError):
            return self._send(f"The API at {API} didn't answer. Is it running?", "text/plain")
        if res.status_code != 200:
            return self._send(f"Not signed in: {body['detail']}", "text/plain")
        print(f"\nSigned in as {body['email']}. Your token:\n\n{body['token']}\n")
        self._send("Signed in. Your token is in the terminal.", "text/plain")

    def log_message(self, *_) -> None:
        pass


if __name__ == "__main__":
    client_ids()  # stop now if it isn't set
    print(f"Open http://localhost:{PORT} and sign in. Press Ctrl+C to quit.", flush=True)
    try:
        HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print()
