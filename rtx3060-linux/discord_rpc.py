#!/usr/bin/env python3
"""Zero-dependency Linux Discord Rich Presence (Unix IPC) client for Tuxlarp.

Connects directly to Discord's local Unix socket (`discord-ipc-0..9` across native,
Flatpak, Vesktop, and Snap paths) using standard library `socket`, `struct`, and `json`.
Completely silent and non-blocking if Discord is not running.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import socket
import struct
import threading
import time
import uuid
from typing import Any

OP_HANDSHAKE = 0
OP_FRAME = 1
OP_CLOSE = 2
OP_PING = 3
OP_PONG = 4

DEFAULT_DISCORD_CLIENT_ID = "1580092488734216374"
DEFAULT_DISCORD_URL = "https://github.com/Fuwia/tuxlarp"
DEFAULT_DISCORD_LARGE_IMAGE = "https://raw.githubusercontent.com/Fuwia/tuxlarp/rtx3060-linux/rtx3060-linux/assets/tuxlarp-discord-1024.png"
DEFAULT_DISCORD_BUTTONS = [{"label": "TuxLARP on GitHub", "url": DEFAULT_DISCORD_URL}]

TELEM_RE = re.compile(r"(\d+\.\d+)\s+fps,\s+(\d+\.\d+)\s+ms/frame.*?(\d+)\s+draws/frame")
COMPILING_RE = re.compile(r"pipelines:.*(?:making|translating|compiling)|shader_cache_misses", re.I)


def find_discord_sockets() -> list[pathlib.Path]:
    """Return existing Discord IPC Unix sockets on Linux (native, Flatpak, Vesktop, Snap, /tmp)."""
    xdg = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    base_dirs = [
        pathlib.Path(xdg),
        pathlib.Path(xdg) / "app" / "com.discordapp.Discord",
        pathlib.Path(xdg) / "app" / "com.discordapp.DiscordCanary",
        pathlib.Path(xdg) / "app" / "com.discordapp.DiscordPTB",
        pathlib.Path(xdg) / "app" / "dev.vencord.Vesktop",
        pathlib.Path(xdg) / "snap.discord",
        pathlib.Path("/tmp"),
    ]
    found: list[pathlib.Path] = []
    seen: set[str] = set()
    for d in base_dirs:
        if not d.is_dir():
            continue
        for i in range(10):
            p = d / f"discord-ipc-{i}"
            sp = str(p)
            if sp not in seen and p.exists():
                seen.add(sp)
                found.append(p)
    return found


def detect_live_play_status(play_log: pathlib.Path, show_fps: bool = True) -> tuple[str, str]:
    """Read tail of play.log and return (phase_label, fps_badge)."""
    if not play_log.is_file():
        return "Launching GTA VI…", ""
    try:
        size = play_log.stat().st_size
        with play_log.open("rb") as f:
            if size > 16384:
                f.seek(size - 16384)
            tail = f.read().decode("utf-8", errors="ignore")
    except OSError:
        return "Playing GTA VI", ""

    lines = tail.splitlines()
    last_fps: float | None = None
    last_draws: int | None = None
    for line in reversed(lines):
        m = TELEM_RE.search(line)
        if m:
            last_fps = float(m.group(1))
            last_draws = int(m.group(3))
            break

    if last_draws is None:
        if any(COMPILING_RE.search(l) for l in lines[-20:]):
            return "Compiling Shaders…", ""
        return "Loading Leonida…", ""

    if last_draws < 400:
        return "In Menu", ""

    fps_txt = f"{last_fps:.0f} FPS" if (show_fps and last_fps is not None) else ""
    return "Exploring Leonida", fps_txt


class DiscordIPCClient:
    """Minimal framed Discord IPC client."""

    def __init__(self, client_id: str, timeout: float = 2.5) -> None:
        self.client_id = client_id.strip()
        self.timeout = timeout
        self.sock: socket.socket | None = None
        self.sock_path: pathlib.Path | None = None

    def _send(self, opcode: int, payload: dict[str, Any]) -> None:
        if self.sock is None:
            raise RuntimeError("Not connected")
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.sock.sendall(struct.pack("<II", opcode, len(raw)) + raw)

    def _recv(self) -> tuple[int, dict[str, Any]]:
        if self.sock is None:
            raise RuntimeError("Not connected")
        hdr = b""
        while len(hdr) < 8:
            chunk = self.sock.recv(8 - len(hdr))
            if not chunk:
                raise ConnectionError("Discord IPC closed")
            hdr += chunk
        opcode, length = struct.unpack("<II", hdr)
        if length > 1024 * 1024:
            raise ValueError("Discord IPC packet too large")
        body = b""
        while len(body) < length:
            chunk = self.sock.recv(length - len(body))
            if not chunk:
                raise ConnectionError("Discord IPC closed mid-packet")
            body += chunk
        data = json.loads(body.decode("utf-8", errors="replace")) if body else {}
        return opcode, data

    def connect(self) -> tuple[bool, str]:
        if not self.client_id or not self.client_id.isdigit():
            return False, "Missing or invalid Discord Application Client ID"
        sockets = find_discord_sockets()
        if not sockets:
            return False, "No Discord IPC socket found (is Discord open?)"

        last_err = "Could not connect to Discord IPC"
        for sp in sockets:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(self.timeout)
            try:
                s.connect(str(sp))
                self.sock = s
                self.sock_path = sp
                self._send(OP_HANDSHAKE, {"v": 1, "client_id": self.client_id})
                op, resp = self._recv()
                if op == OP_CLOSE:
                    msg = resp.get("message") or resp.get("code") or "Handshake rejected"
                    self.close()
                    return False, f"Discord rejected Client ID: {msg}"
                if resp.get("evt") == "READY" or op == OP_FRAME:
                    user = resp.get("data", {}).get("user", {}).get("username", "")
                    who = f" (@{user})" if user else ""
                    return True, f"Connected via {sp.name}{who}"
                self.close()
                last_err = f"Unexpected Discord response on {sp.name}"
            except Exception as e:
                last_err = f"{sp.name}: {e}"
                try:
                    s.close()
                except Exception:
                    pass
                self.sock = None
                self.sock_path = None
        return False, last_err

    def set_activity(
        self,
        details: str,
        state: str,
        start_ts: int | None = None,
        large_image: str = "",
        large_text: str = "TuxLARP • github.com/Fuwia/tuxlarp",
        large_url: str = DEFAULT_DISCORD_URL,
        details_url: str = DEFAULT_DISCORD_URL,
        buttons: list[dict[str, str]] | None = None,
    ) -> tuple[bool, str]:
        if self.sock is None:
            ok, msg = self.connect()
            if not ok:
                return False, msg
        activity: dict[str, Any] = {
            "details": details[:128],
            "state": state[:128],
        }
        if details_url.strip():
            activity["details_url"] = details_url.strip()[:256]
        if start_ts is not None:
            activity["timestamps"] = {"start": int(start_ts)}
        if large_image.strip():
            assets: dict[str, str] = {
                "large_image": large_image.strip()[:256],
                "large_text": large_text[:128],
            }
            if large_url.strip():
                assets["large_url"] = large_url.strip()[:256]
            activity["assets"] = assets
        if buttons:
            activity["buttons"] = buttons[:2]
        payload = {
            "cmd": "SET_ACTIVITY",
            "args": {"pid": os.getpid(), "activity": activity},
            "nonce": str(uuid.uuid4()),
        }
        try:
            self._send(OP_FRAME, payload)
            op, resp = self._recv()
            if op == OP_PING:
                self._send(OP_PONG, resp)
            if resp.get("evt") == "ERROR":
                return False, str(resp.get("data", {}).get("message", "SET_ACTIVITY error"))
            return True, "Activity updated"
        except Exception as e:
            self.close()
            return False, str(e)

    def clear_activity(self) -> None:
        if self.sock is None:
            return
        try:
            payload = {
                "cmd": "SET_ACTIVITY",
                "args": {"pid": os.getpid(), "activity": None},
                "nonce": str(uuid.uuid4()),
            }
            self._send(OP_FRAME, payload)
        except Exception:
            pass

    def close(self) -> None:
        if self.sock is not None:
            try:
                self._send(OP_CLOSE, {})
            except Exception:
                pass
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None
        self.sock_path = None


class LiveRichPresenceSession:
    """Background daemon that keeps Discord Rich Presence updated while the game runs."""

    def __init__(
        self,
        client_id: str,
        play_log: pathlib.Path,
        dlss_mode: str,
        fg_mode: str,
        console_profile: str,
        fast_path: bool,
        show_fps: bool = True,
        large_image: str = "",
    ) -> None:
        self.client_id = client_id.strip()
        self.play_log = play_log
        self.dlss_mode = dlss_mode
        self.fg_mode = fg_mode
        self.console_profile = console_profile
        self.fast_path = fast_path
        self.show_fps = show_fps
        self.large_image = large_image.strip()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._start_ts = int(time.time())
        self.last_status: str = ""
        self.connected: bool = False

    def start(self) -> None:
        if not self.client_id or not self.client_id.isdigit():
            self.last_status = "No Discord Client ID configured"
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="tuxlarp-discord-rpc")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _format_presence(self) -> tuple[str, str]:
        phase, fps_txt = detect_live_play_status(self.play_log, show_fps=self.show_fps)
        parts = [phase]
        if fps_txt:
            parts.append(fps_txt)
        parts.append(f"DLSS {self.dlss_mode.title()}")
        if self.fg_mode and self.fg_mode != "off":
            parts.append(f"FG {self.fg_mode.upper()}")
        details = f"Grand Theft Auto VI ({self.console_profile.upper()} • Linux)"
        state = " • ".join(parts)
        return details, state

    def _run(self) -> None:
        client = DiscordIPCClient(self.client_id)
        try:
            while not self._stop.is_set():
                details, state = self._format_presence()
                ok, msg = client.set_activity(
                    details=details,
                    state=state,
                    start_ts=self._start_ts,
                    large_image=self.large_image,
                    large_text="TuxLARP • github.com/Fuwia/tuxlarp" + (" • Fast-Path" if self.fast_path else ""),
                    large_url=DEFAULT_DISCORD_URL,
                    details_url=DEFAULT_DISCORD_URL,
                    buttons=DEFAULT_DISCORD_BUTTONS,
                )
                self.connected = ok
                self.last_status = msg
                # Wait 15s (or exit immediately on stop)
                self._stop.wait(15.0)
        finally:
            try:
                client.clear_activity()
            finally:
                client.close()
                self.connected = False
