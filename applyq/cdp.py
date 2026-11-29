#!/usr/bin/env python3
"""Talk to Chrome over the DevTools Protocol (CDP). Used by chrome.py on Windows (and Linux).

Chrome only listens for CDP when it was started with --remote-debugging-port, and since Chrome 136 it ignores
that flag on your normal profile. So the kit runs a separate "Job Apply" Chrome with its own profile folder:
`chrome.py launch` (or the "Chrome (Job Apply)" shortcut that install.ps1 makes) starts it. Sign in to Google
there once if you like; it keeps its own cookies, separate from your everyday Chrome.

The debugging port listens on 127.0.0.1 only (this computer), never on the network.

Python 3.9+, standard library only (this file includes a minimal WebSocket client).
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request

# 9339, not the usual 9222: other tools (including Hermes's own /browser connect) start debug browsers on 9222.
PORT = int(os.environ.get("JAK_CDP_PORT") or 9339)
HOST = "127.0.0.1"
IS_WIN = os.name == "nt"


class CDPError(Exception):
    pass


PY = "py" if IS_WIN else "python3"
NOT_RUNNING = ("the Job Apply Chrome is not running (nothing on 127.0.0.1:%d). Start it: %s applyq/chrome.py launch"
               "   (or open the \"Chrome (Job Apply)\" shortcut)" % (PORT, PY))


# ---------- HTTP endpoints ----------
# No proxies: a system/corporate proxy must never see (or break) requests to 127.0.0.1.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http(path, timeout=5):
    with _OPENER.open("http://%s:%d%s" % (HOST, PORT, path), timeout=timeout) as r:
        body = r.read().decode("utf-8")
    return json.loads(body) if body.strip() else None


def alive():
    """Chrome's /json/version dict when the debug port answers, else None."""
    try:
        return _http("/json/version", timeout=2)
    except Exception:
        return None


def _norm(path):
    return os.path.normcase(os.path.abspath(os.path.expanduser(path))).rstrip("\\/")


def _browser_id(v):
    return v.get("webSocketDebuggerUrl", "").rsplit("/", 1)[-1]


def owner_problem(v=None):
    """None when the browser on PORT is the Job Apply Chrome (its profile folder is profile_dir()), else a message.
    Checked once per Chrome run by reading chrome://version in a throwaway tab; the browser's per-run id is then
    remembered in the profile folder so later calls are instant."""
    v = v or alive()
    if not v:
        return NOT_RUNNING
    mark = os.path.join(profile_dir(), "jak_verified_browser")
    bid = _browser_id(v)
    try:
        with open(mark, encoding="utf-8") as f:
            if f.read().strip() == bid:
                return None
    except OSError:
        pass
    seen = ""
    try:
        tid = _browser_call("Target.createTarget", {"url": "chrome://version", "background": True})["targetId"]
        try:
            for _ in range(20):
                time.sleep(0.25)
                try:
                    seen = evaluate(tid, "(document.getElementById('profile_path')||{}).innerText||''", 10) or ""
                except CDPError:
                    seen = ""
                if seen:
                    break
        finally:
            _browser_call("Target.closeTarget", {"targetId": tid})
    except CDPError as e:
        return "could not check which browser is on port %d: %s" % (PORT, e)
    if seen and _norm(seen).startswith(_norm(profile_dir())):
        try:
            os.makedirs(profile_dir(), exist_ok=True)
            with open(mark, "w", encoding="utf-8") as f:
                f.write(bid)
        except OSError:
            pass
        return None
    return ("port %d is answered by a browser that is not the Job Apply Chrome (%s, profile %s). Close it, or set the "
            "environment variable JAK_CDP_PORT to another port (and re-run install.ps1 so the shortcut uses it)."
            % (PORT, v.get("Browser", "unknown"), seen.strip() or "unknown"))


def pages():
    """Open tabs: [{'id', 'url', 'title'}]."""
    return [{"id": t["id"], "url": t.get("url", ""), "title": t.get("title", "")}
            for t in (_http("/json/list") or []) if t.get("type") == "page"]


# ---------- minimal WebSocket client (RFC 6455, client side) ----------
def _xor(data, mask):
    n = len(data)
    if not n:
        return data
    m = (mask * (n // 4 + 1))[:n]
    return (int.from_bytes(data, "big") ^ int.from_bytes(m, "big")).to_bytes(n, "big")


class WS(object):
    def __init__(self, url, timeout=45):
        rest = url.split("://", 1)[1]
        hostport, _, path = rest.partition("/")
        host, _, port = hostport.rpartition(":")
        self.s = socket.create_connection((host, int(port)), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        # No Origin header: Chrome only checks --remote-allow-origins when a request carries one.
        self.s.sendall(("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, hostport, key)).encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            c = self.s.recv(4096)
            if not c:
                raise CDPError("websocket handshake: Chrome closed the connection")
            buf += c
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        status = head.split(b"\r\n", 1)[0].decode("latin-1")
        if " 101 " not in status + " ":
            raise CDPError("websocket handshake refused: " + status)
        self.n = 0

    def _recvn(self, n):
        while len(self.buf) < n:
            c = self.s.recv(max(65536, n - len(self.buf)))
            if not c:
                raise CDPError("Chrome closed the connection")
            self.buf += c
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, payload, opcode=1):
        data = payload.encode("utf-8") if isinstance(payload, str) else payload
        n = len(data)
        hdr = bytearray([0x80 | opcode])
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr += struct.pack("!H", n)
        else:
            hdr.append(0x80 | 127)
            hdr += struct.pack("!Q", n)
        mask = os.urandom(4)
        self.s.sendall(bytes(hdr) + mask + _xor(data, mask))

    def recv(self):
        msg = b""
        while True:
            b1, b2 = self._recvn(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._recvn(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._recvn(8))[0]
            mask = self._recvn(4) if b2 & 0x80 else None
            data = self._recvn(n)
            if mask:
                data = _xor(data, mask)
            if op == 8:
                raise CDPError("Chrome closed the connection")
            if op == 9:       # ping -> pong
                self.send(data, 10)
                continue
            if op == 10:
                continue
            msg += data
            if b1 & 0x80:
                return msg.decode("utf-8")

    def call(self, method, params=None, timeout=45):
        self.n += 1
        mid = self.n
        self.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while True:
            left = deadline - time.time()
            if left <= 0:
                raise CDPError("TIMEOUT")
            self.s.settimeout(left)
            try:
                m = json.loads(self.recv())
            except socket.timeout:
                raise CDPError("TIMEOUT")
            if m.get("id") == mid:
                if "error" in m:
                    raise CDPError(m["error"].get("message", "CDP error"))
                return m.get("result", {})

    def close(self):
        try:
            self.send(b"", 8)
            self.s.close()
        except Exception:
            pass


def _browser_ws(timeout=15):
    v = alive()
    if not v:
        raise CDPError(NOT_RUNNING)
    return WS(v["webSocketDebuggerUrl"], timeout)


def _browser_call(method, params=None, timeout=15):
    ws = _browser_ws(timeout)
    try:
        return ws.call(method, params, timeout)
    finally:
        ws.close()


# ---------- tabs ----------
def new_tab(url):
    """Open `url` in a new tab of the Job Apply Chrome (it becomes the active tab). Returns the target id."""
    bad = owner_problem()
    if bad:
        raise CDPError(bad)
    return _browser_call("Target.createTarget", {"url": url})["targetId"]


def find_tab(needle):
    for t in pages():
        if needle in t["url"]:
            return t["id"]
    return None


def tab_exists(tid):
    return any(t["id"] == tid for t in pages())


def close_tab(tid):
    if not tab_exists(tid):
        return False
    _browser_call("Target.closeTarget", {"targetId": tid})
    return True


def activate(tid):
    _browser_call("Target.activateTarget", {"targetId": tid})


def evaluate(tid, expression, timeout=45):
    """Run JS in the tab's page context and return its value (JSON-able values only).
    No Runtime.enable: the page never sees a DevTools console attached."""
    if not alive():
        raise CDPError(NOT_RUNNING)
    ws = WS("ws://%s:%d/devtools/page/%s" % (HOST, PORT, tid), timeout)
    try:
        r = ws.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": False,
                                         "userGesture": True}, timeout)
    finally:
        ws.close()
    if "exceptionDetails" in r:
        d = r["exceptionDetails"]
        msg = (d.get("exception") or {}).get("description") or d.get("text") or "JS exception"
        raise CDPError(msg.splitlines()[0])
    return (r.get("result") or {}).get("value")


# ---------- launching the Job Apply Chrome ----------
def browser_path():
    """Chrome (or, failing that, Edge) executable. Override with JAK_CHROME_PATH."""
    env = os.environ.get("JAK_CHROME_PATH")
    if env:
        return env if os.path.exists(env) else None
    cands = []
    if IS_WIN:
        # ProgramW6432 = the 64-bit Program Files even when this Python is 32-bit
        for base in (os.environ.get("PROGRAMW6432"), os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                cands.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
        for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
            if base:
                cands.append(os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"))
    elif sys.platform == "darwin":
        cands.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    else:
        for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            w = shutil.which(n)
            if w:
                cands.append(w)
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def profile_dir():
    env = os.environ.get("JAK_CHROME_PROFILE")
    if env:
        return os.path.expanduser(env)
    if IS_WIN and os.environ.get("LOCALAPPDATA"):
        return os.path.join(os.environ["LOCALAPPDATA"], "job-apply-kit", "chrome-profile")
    return os.path.expanduser("~/.job-apply-kit/chrome-profile")


def launch_args(exe=None):
    exe = exe or browser_path()
    args = [exe, "--remote-debugging-port=%d" % PORT, "--user-data-dir=" + profile_dir(),
            "--no-first-run", "--no-default-browser-check"]
    extra = os.environ.get("JAK_CHROME_ARGS")   # e.g. "--headless=new --no-sandbox" for tests
    if extra:
        args += extra.split()
    return args


def launch(url=None, wait=20):
    v = alive()
    if v:
        bad = owner_problem(v)
        if bad:
            raise CDPError(bad)
        return "already running: %s on 127.0.0.1:%d" % (v.get("Browser", "?"), PORT)
    exe = browser_path()
    if not exe:
        raise CDPError("Google Chrome not found. Install it from https://www.google.com/chrome/ "
                       "(or set JAK_CHROME_PATH to chrome.exe / msedge.exe)")
    os.makedirs(profile_dir(), exist_ok=True)
    args = launch_args(exe) + ([url] if url else [])
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    if IS_WIN:
        # Detach so Chrome keeps running after this command (and the agent's shell) exits.
        base = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        try:
            subprocess.Popen(args, creationflags=base | 0x01000000, **kw)   # + CREATE_BREAKAWAY_FROM_JOB
        except OSError:
            subprocess.Popen(args, creationflags=base, **kw)
    else:
        subprocess.Popen(args, start_new_session=True, **kw)
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(0.5)
        v = alive()
        if v:
            return "started: %s on 127.0.0.1:%d, profile %s" % (v.get("Browser", "?"), PORT, profile_dir())
    raise CDPError("started %s but port %d never answered. Close every Job Apply Chrome window and run launch again. "
                   "If it still fails, open chrome://policy in that window: a work/school policy "
                   "(RemoteDebuggingAllowed) can block this, and then the kit can't drive Chrome on this PC." % (exe, PORT))
