#!/usr/bin/env python3
"""Offline tests for the cross-platform plumbing (no network, no browser).  Run:  python3 applyq/test_platform.py
(Windows: py applyq/test_platform.py)

Covers the Windows path handling in candidate.py and the DevTools WebSocket client in cdp.py, against a tiny
in-process WebSocket server (so it runs anywhere, Chrome or not).
"""
import base64
import hashlib
import json
import os
import socket
import struct
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate  # noqa: E402
import cdp  # noqa: E402

FAILS = []
COUNT = [0]


def check(name, got, want):
    COUNT[0] += 1
    if got != want:
        FAILS.append("FAIL  %s: got %r, want %r" % (name, got, want))


# ---------- candidate.win_path / JSON hint ----------
real_name = os.name
try:
    os.name = "nt"
    check("git-bash path", candidate.win_path("/c/Users/jo/Documents/resume.pdf"), "C:/Users/jo/Documents/resume.pdf")
    check("drive root", candidate.win_path("/d"), "D:/")
    check("windows path kept", candidate.win_path("C:/Users/jo/r.pdf"), "C:/Users/jo/r.pdf")
    check("tilde kept", candidate.win_path("~/r.pdf"), "~/r.pdf")
finally:
    os.name = real_name
check("posix untouched", candidate.win_path("/c/Users/jo") if os.name != "nt" else "/c/Users/jo", "/c/Users/jo")

with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "profile.jsonc")
    with open(p, "w", encoding="utf-8") as f:
        f.write('{\n  // comment\n  "files": {"resume": "C:\\Users\\jo\\resume.pdf"}\n}\n')
    try:
        candidate.load(p)
        check("backslash path rejected", "accepted", "SystemExit")
    except SystemExit as e:
        check("backslash hint", "forward slashes" in str(e), True)
    with open(p, "w", encoding="utf-8") as f:
        f.write('{"name": {"first": "Zo\u00eb"}, "files": {"resume": "C:/Users/jo/resume.pdf"}}')
    check("utf-8 profile", candidate.load(p)["name"]["first"], "Zo\u00eb")
    with open(p, "w", encoding="utf-8-sig") as f:       # Notepad "UTF-8 with BOM"
        f.write('{"name": {"first": "Zo\u00eb"}}')
    check("utf-8 BOM profile", candidate.load(p)["name"]["first"], "Zo\u00eb")
    with open(p, "w", encoding="cp1252") as f:          # old Notepad "ANSI"
        f.write('{"name": {"first": "Zo\u00eb"}}')
    try:
        candidate.load(p)
        check("ansi profile rejected", "accepted", "SystemExit")
    except SystemExit as e:
        check("ansi profile message", "Save as" in str(e), True)

# ---------- cdp.owner_problem: the remembered per-run browser id short-circuits the check ----------
with tempfile.TemporaryDirectory() as d:
    os.environ["JAK_CHROME_PROFILE"] = d
    v = {"Browser": "Chrome/1", "webSocketDebuggerUrl": "ws://127.0.0.1:%d/devtools/browser/abc" % cdp.PORT}
    with open(os.path.join(d, "jak_verified_browser"), "w") as f:
        f.write("abc")
    check("verified browser id", cdp.owner_problem(v), None)
    check("profile path match", cdp._norm(d + "/Default").startswith(cdp._norm(d)), True)
    del os.environ["JAK_CHROME_PROFILE"]


# ---------- cdp WebSocket client vs a minimal server ----------
def _server(sock, frames_out):
    conn, _ = sock.accept()
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += conn.recv(4096)
    key = [ln.split(b":", 1)[1].strip() for ln in buf.split(b"\r\n") if ln.lower().startswith(b"sec-websocket-key")][0]
    acc = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
    conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                 b"Sec-WebSocket-Accept: " + acc + b"\r\n\r\n")

    def read_frame():
        def n(k):
            out = b""
            while len(out) < k:
                c = conn.recv(k - len(out))
                if not c:
                    raise EOFError
                out += c
            return out
        b1, b2 = n(2)
        ln = b2 & 0x7F
        if ln == 126:
            ln = struct.unpack("!H", n(2))[0]
        elif ln == 127:
            ln = struct.unpack("!Q", n(8))[0]
        mask = n(4)
        data = bytes(x ^ mask[i % 4] for i, x in enumerate(n(ln)))
        return b1 & 0x0F, data

    def send(op, data, fin=True):
        hdr = bytes([(0x80 if fin else 0) | op])
        if len(data) < 126:
            hdr += bytes([len(data)])
        elif len(data) < 65536:
            hdr += bytes([126]) + struct.pack("!H", len(data))
        else:
            hdr += bytes([127]) + struct.pack("!Q", len(data))
        conn.sendall(hdr + data)

    try:
        while True:
            op, data = read_frame()
            if op == 8:
                break
            if op == 10:
                frames_out.append(("pong", data))
                continue
            msg = json.loads(data.decode("utf-8"))
            frames_out.append(("call", msg["method"], len(data)))
            send(1, json.dumps({"method": "Some.event", "params": {}}).encode())       # an event first
            send(9, b"hi")                                                            # a ping
            reply = json.dumps({"id": msg["id"], "result": {"echo": msg["params"]}}, ensure_ascii=False).encode()
            half = len(reply) // 2
            send(1, reply[:half], fin=False)                                          # fragmented reply
            send(0, reply[half:], fin=True)
    except EOFError:
        pass
    conn.close()


srv = socket.socket()
srv.bind(("127.0.0.1", 0))
srv.listen(1)
port = srv.getsockname()[1]
seen = []
t = threading.Thread(target=_server, args=(srv, seen), daemon=True)
t.start()
ws = cdp.WS("ws://127.0.0.1:%d/devtools/page/X" % port, timeout=10)
big = "\u00e9" * 40000 + "x" * 30000                     # > 65535 bytes on the wire: 8-byte length path
r1 = ws.call("Runtime.evaluate", {"expression": "1+1"})
r2 = ws.call("Runtime.evaluate", {"expression": big})
ws.close()
t.join(5)
srv.close()
check("small call", r1, {"echo": {"expression": "1+1"}})
check("big call (len)", len(r2["echo"]["expression"]), len(big))
check("big call (text)", r2["echo"]["expression"] == big, True)
check("pong sent", ("pong", b"hi") in seen, True)
check("calls seen", [s[1] for s in seen if s[0] == "call"], ["Runtime.evaluate", "Runtime.evaluate"])

# ---------- chrome.py value formatting (as AppleScript would print it) ----------
src = (Path(__file__).resolve().parent / "chrome.py").read_text(encoding="utf-8")
start = src.index("def _as_text(v):")
ns = {"_json": json}
exec(src[start:src.index("\n\n\n", start)], ns)
_as_text = ns["_as_text"]
for v, want in ((None, ""), (True, "true"), (2.0, "2"), (1.5, "1.5"), ("\u00e9", "\u00e9"), ({"a": 1}, '{"a": 1}')):
    check("_as_text(%r)" % (v,), _as_text(v), want)

for f in FAILS:
    print(f)
print("%d/%d passed" % (COUNT[0] - len(FAILS), COUNT[0]))
sys.exit(1 if FAILS else 0)
