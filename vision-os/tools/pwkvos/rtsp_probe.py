"""Step 3 — RTSP stream discovery (OPTIONS / DESCRIBE only).

DESCRIBE returns the SDP (codecs, resolution hints, audio track) without
starting a stream. Candidate paths are *hypotheses* gathered from common
HiSilicon OEM firmwares; none is confirmed for this device.

Credentials: used only when the operator supplies them. After the first
authentication failure the tool stops sending credentials (lockout safety).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import shutil
import socket
import subprocess
import time
from typing import Dict, List, Optional, Tuple

from .common import Evidence, ask_password, check_target

CANDIDATE_PATHS = [
    "/", "/11", "/12", "/live/ch00_0", "/live/ch00_1", "/ch0_0.h264", "/ch0_1.h264",
    "/live/main", "/live/sub", "/stream1", "/stream2", "/h264/ch1/main/av_stream",
    "/live.sdp", "/0", "/1", "/onvif1", "/media/video1",
]
USER_AGENT = "PWK-VisionOS-Survey/0.1 (read-only)"


def _parse_response(raw: bytes) -> Dict[str, object]:
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.decode("latin-1", "replace").split("\r\n")
    status_line = lines[0] if lines else ""
    m = re.match(r"RTSP/\d\.\d\s+(\d{3})\s*(.*)", status_line)
    headers: Dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return {"status": int(m.group(1)) if m else 0, "reason": m.group(2) if m else status_line,
            "headers": headers, "body": body.decode("utf-8", "replace")}


def rtsp_request(host: str, port: int, method: str, url: str, cseq: int,
                 extra: Optional[Dict[str, str]] = None, timeout: float = 4.0) -> Dict[str, object]:
    if method not in ("OPTIONS", "DESCRIBE"):
        raise ValueError("only OPTIONS/DESCRIBE are allowed (read-only)")
    lines = [f"{method} {url} RTSP/1.0", f"CSeq: {cseq}", f"User-Agent: {USER_AGENT}"]
    if method == "DESCRIBE":
        lines.append("Accept: application/sdp")
    for k, v in (extra or {}).items():
        lines.append(f"{k}: {v}")
    payload = ("\r\n".join(lines) + "\r\n\r\n").encode()
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(payload)
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
        resp = _parse_response(data)
        length = int(resp["headers"].get("content-length", "0") or 0)
        body = resp["body"].encode("utf-8")
        while len(body) < length:
            chunk = sock.recv(4096)
            if not chunk:
                break
            body += chunk
        resp["body"] = body.decode("utf-8", "replace")
    return resp


def parse_auth_challenge(header: str) -> Tuple[str, Dict[str, str]]:
    scheme, _, rest = header.partition(" ")
    params = dict(re.findall(r'(\w+)="?([^",]*)"?', rest))
    return scheme.lower(), params


def auth_header(challenge: str, method: str, uri: str, user: str, password: str) -> str:
    scheme, params = parse_auth_challenge(challenge)
    if scheme == "basic":
        return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
    realm, nonce = params.get("realm", ""), params.get("nonce", "")
    ha1 = hashlib.md5(f"{user}:{realm}:{password}".encode()).hexdigest()
    ha2 = hashlib.md5(f"{method}:{uri}".encode()).hexdigest()
    response = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode()).hexdigest()
    return (f'Digest username="{user}", realm="{realm}", nonce="{nonce}", '
            f'uri="{uri}", response="{response}"')


def parse_sdp(sdp: str) -> Dict[str, object]:
    media: List[Dict[str, object]] = []
    current: Optional[Dict[str, object]] = None
    for line in sdp.splitlines():
        line = line.strip()
        if line.startswith("m="):
            kind = line[2:].split(" ")[0]
            current = {"type": kind, "codecs": [], "control": None, "fmtp": [], "attrs": []}
            media.append(current)
        elif current is not None and line.startswith("a="):
            attr = line[2:]
            if attr.startswith("rtpmap:"):
                current["codecs"].append(attr.split(" ", 1)[1] if " " in attr else attr)
            elif attr.startswith("control:"):
                current["control"] = attr[len("control:"):]
            elif attr.startswith("fmtp:"):
                current["fmtp"].append(attr[:200])
            elif attr.startswith(("framerate", "x-dimensions", "x-framerate", "cliprect")):
                current["attrs"].append(attr)
    return {"media": media}


def probe_path(host, port, path, cseq, creds, state) -> Dict[str, object]:
    url = f"rtsp://{host}:{port}{path}"
    entry: Dict[str, object] = {"path": path}
    resp = rtsp_request(host, port, "DESCRIBE", url, cseq)
    entry["status"] = resp["status"]
    if resp["status"] == 401:
        challenge = resp["headers"].get("www-authenticate", "")
        entry["auth"] = parse_auth_challenge(challenge)[0] if challenge else "unknown"
        if creds and not state.get("auth_failed"):
            hdr = auth_header(challenge, "DESCRIBE", url, creds[0], creds[1])
            resp = rtsp_request(host, port, "DESCRIBE", url, cseq + 1, {"Authorization": hdr})
            entry["status_with_auth"] = resp["status"]
            if resp["status"] == 401:
                state["auth_failed"] = True
    if resp["status"] == 200:
        entry["sdp"] = resp["body"]
        entry["sdp_parsed"] = parse_sdp(resp["body"])
        entry["server"] = resp["headers"].get("server", "")
    return entry


def ffprobe(url: str, timeout: int = 20) -> Dict[str, object]:
    exe = shutil.which("ffprobe")
    if not exe:
        return {"available": False}
    cmd = [exe, "-v", "error", "-rtsp_transport", "tcp", "-show_streams", "-show_format",
           "-of", "json", "-i", url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        data = json.loads(proc.stdout or "{}")
        return {"available": True, "returncode": proc.returncode, "streams": data.get("streams", []),
                "stderr": proc.stderr[-500:]}
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return {"available": True, "error": str(exc)}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="RTSP OPTIONS/DESCRIBE discovery (no streaming, no brute force)")
    ap.add_argument("--target", required=True)
    ap.add_argument("--port", type=int, default=554)
    ap.add_argument("--user", help="RTSP/web user (password asked interactively or PWKVOS_PASSWORD)")
    ap.add_argument("--path", action="append", default=[], help="additional path to try")
    ap.add_argument("--only-paths", action="store_true", help="try only --path values")
    ap.add_argument("--delay", type=float, default=0.5)
    ap.add_argument("--ffprobe", action="store_true", help="run ffprobe (metadata only) on the first working path")
    ap.add_argument("--evidence-dir")
    args = ap.parse_args(argv)

    host = check_target(args.target)
    password = ask_password(args.user)
    creds = (args.user, password or "") if args.user else None
    ev = Evidence("rtsp", args.evidence_dir, secrets=[password or ""])
    paths = list(dict.fromkeys(args.path + ([] if args.only_paths else CANDIDATE_PATHS)))

    result: Dict[str, object] = {"target": host, "port": args.port, "paths": []}
    try:
        opts = rtsp_request(host, args.port, "OPTIONS", f"rtsp://{host}:{args.port}/", 1)
        result["options"] = {"status": opts["status"], "public": opts["headers"].get("public", ""),
                             "server": opts["headers"].get("server", "")}
        ev.log(f"OPTIONS -> {opts['status']} server={opts['headers'].get('server', '')!r}")
    except OSError as exc:
        ev.log(f"RTSP port {args.port} not reachable: {exc}")
        result["error"] = str(exc)
        ev.finish(result, vars(args))
        return 1

    state: Dict[str, bool] = {}
    cseq = 2
    for path in paths:
        try:
            entry = probe_path(host, args.port, path, cseq, creds, state)
        except OSError as exc:
            entry = {"path": path, "error": str(exc)}
        cseq += 2
        result["paths"].append(entry)
        status = entry.get("status_with_auth", entry.get("status"))
        codecs = [c for m in entry.get("sdp_parsed", {}).get("media", []) for c in m["codecs"]]
        ev.log(f"DESCRIBE {path:<28} -> {status} {codecs if codecs else ''}")
        if state.get("auth_failed"):
            ev.log("authentication failed once -> no more credential attempts (lockout safety)")
        time.sleep(args.delay)

    working = [p for p in result["paths"] if p.get("sdp")]
    result["working_paths"] = [p["path"] for p in working]
    result["auth_failed"] = bool(state.get("auth_failed"))
    if args.ffprobe and working:
        path = working[0]["path"]
        cred = f"{args.user}:{password}@" if creds else ""
        ev.log(f"ffprobe metadata for {path}")
        result["ffprobe"] = ffprobe(f"rtsp://{cred}{host}:{args.port}{path}")
    ev.finish(result, vars(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
