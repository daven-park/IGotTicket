"""Loopback-only synthetic TLS peer. Never emit request metadata."""
import hmac
import json
import os
from pathlib import Path
import time
import ssl
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SUBMISSION_ID = "a45c2a3f-e338-4708-afa7-75e695b294fc"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("X-Practice-Service", ""), os.environ["PRACTICE_BRIDGE_SECRET"]):
            return self.reply(403, None)
        if self.path == "/internal/points/challenge":
            grant = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if not (self.headers.get("Content-Type") == "application/json"
                    and (grant.keys() == {"userId", "resultId", "reachedRound"}
                         or (grant.keys() == {"userId", "resultId", "reachedRound", "submissionId"}
                             and grant["submissionId"] == SUBMISSION_ID))
                    and grant["userId"] in (1, 2) and isinstance(grant["resultId"], int)
                    and grant["resultId"] > 0 and grant["reachedRound"] == 2
                    and self.headers.get("Authorization") is None):
                return self.reply(400, None)
        control = Path(sys.argv[3])
        if control.exists():
            mode = control.read_text()
            if mode == "timeout":
                time.sleep(3)
                return
            status, value, operation = json.loads(mode)
            if operation is None or operation == self.path:
                return self.reply(status, value)
        if self.path == "/internal/practice/identity":
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            caller = {"first": 1, "deleted": 2}.get(token)
            return self.reply(200 if caller else 401, caller)
        if self.path == "/internal/practice/names" and self.headers.get("X-Practice-Ids") == "1,2":
            return self.reply(200, {"1": "Synthetic player"})
        if self.path == "/internal/points/challenge":
            return self.reply(200, {"pointsGranted": 20 if grant.get("submissionId") == SUBMISSION_ID else 10})
        self.reply(400, None)

    def reply(self, status, value):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())


server = ThreadingHTTPServer(("127.0.0.1", 18443), Handler)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(sys.argv[1], sys.argv[2])
server.socket = tls.wrap_socket(server.socket, server_side=True)
server.serve_forever()
