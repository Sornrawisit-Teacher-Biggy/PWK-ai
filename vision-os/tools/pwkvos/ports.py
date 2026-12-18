"""Step 1 — reachability and TCP port survey (connect scan, no payloads).

Read-only: opens a TCP connection, optionally reads whatever banner the device
sends by itself on ftp/ssh/telnet-like ports, then closes. Nothing is sent.
"""
from __future__ import annotations

import argparse
import platform
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

from .common import Evidence, check_target

# Ports from handover §8.1, plus ports common on HiSilicon-based IP cameras.
HANDOVER_PORTS = [21, 22, 23, 80, 90, 443, 554, 8000, 8080, 8899, 34567]
EXTRA_PORTS = [81, 85, 88, 1935, 5000, 6789, 8001, 8081, 8443, 8554, 9000, 9527, 10554, 37777, 49152]
BANNER_PORTS = {21, 22, 23, 9527}
PORT_HINTS = {
    21: "FTP", 22: "SSH", 23: "Telnet", 80: "HTTP (web UI)", 81: "HTTP alt", 85: "HTTP alt",
    88: "HTTP alt", 90: "HTTP alt / media", 443: "HTTPS", 554: "RTSP", 1935: "RTMP",
    5000: "vendor/UPnP", 6789: "vendor debug", 8000: "vendor SDK (various OEMs)",
    8001: "vendor SDK", 8080: "HTTP alt", 8081: "HTTP alt", 8443: "HTTPS alt",
    8554: "RTSP alt", 8899: "ONVIF (common on HiSilicon OEM)", 9000: "vendor media",
    9527: "HiSilicon debug shell (some firmwares)", 10554: "RTSP alt",
    34567: "XMeye/NETSurveillance SDK", 37777: "Dahua-style SDK", 49152: "UPnP",
}


def ping(host: str, timeout_s: int = 2) -> Dict[str, object]:
    if platform.system().lower().startswith("win"):
        cmd = ["ping", "-n", "1", "-w", str(timeout_s * 1000), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout_s), host]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s + 3)
        return {"ok": proc.returncode == 0, "output": (proc.stdout or proc.stderr)[-600:]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "output": f"ping unavailable: {exc}"}


def probe_port(host: str, port: int, timeout: float, grab_banner: bool) -> Dict[str, object]:
    entry: Dict[str, object] = {"port": port, "hint": PORT_HINTS.get(port, ""), "state": "closed"}
    start = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            entry["state"] = "open"
            entry["connect_ms"] = round((time.monotonic() - start) * 1000, 1)
            if grab_banner and port in BANNER_PORTS:
                sock.settimeout(2.0)
                try:
                    data = sock.recv(512)
                except socket.timeout:
                    data = b""
                entry["banner_hex"] = data.hex()
                entry["banner_text"] = data.decode("latin-1", "replace").strip()
    except socket.timeout:
        entry["state"] = "filtered/timeout"
    except ConnectionRefusedError:
        entry["state"] = "closed"
    except OSError as exc:
        entry["state"] = f"error: {exc.__class__.__name__}"
    return entry


def scan(host: str, ports: List[int], timeout: float = 1.5, grab_banner: bool = True,
         workers: int = 8) -> List[Dict[str, object]]:
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda p: probe_port(host, p, timeout, grab_banner), ports))
    return sorted(results, key=lambda r: r["port"])


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only TCP port survey of the vision terminal")
    ap.add_argument("--target", required=True, help="device IP, e.g. 192.168.1.18")
    ap.add_argument("--ports", help="comma list; default = handover list + common camera ports")
    ap.add_argument("--handover-only", action="store_true", help="scan only the ports listed in the handover")
    ap.add_argument("--timeout", type=float, default=1.5)
    ap.add_argument("--no-banner", action="store_true", help="do not read service banners")
    ap.add_argument("--evidence-dir")
    args = ap.parse_args(argv)

    host = check_target(args.target)
    if args.ports:
        ports = sorted({int(p) for p in args.ports.split(",") if p.strip()})
    elif args.handover_only:
        ports = HANDOVER_PORTS
    else:
        ports = sorted(set(HANDOVER_PORTS + EXTRA_PORTS))

    ev = Evidence("ports", args.evidence_dir)
    ev.log(f"ping {host}")
    ping_result = ping(host)
    ev.log(f"ping ok={ping_result['ok']}")
    ev.log(f"connect-scan {len(ports)} ports (no payload sent)")
    results = scan(host, ports, args.timeout, not args.no_banner)
    open_ports = [r for r in results if r["state"] == "open"]
    for r in open_ports:
        banner = f" banner={r.get('banner_text')!r}" if r.get("banner_text") else ""
        ev.log(f"OPEN {r['port']:>5}  {r['hint']}{banner}")
    if not open_ports:
        ev.log("no open ports found (check cable / IP / firewall on this PC)")
    ev.finish({"target": host, "ping": ping_result, "ports": results,
               "open": [r["port"] for r in open_ports]}, vars(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
