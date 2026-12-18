"""Step 4 — ONVIF discovery and read-only queries.

* WS-Discovery Probe (UDP multicast, LAN only) to find the device service URL.
* SOAP calls restricted to operations whose name starts with ``Get``
  (GetSystemDateAndTime, GetDeviceInformation, GetCapabilities, GetProfiles,
  GetStreamUri, GetSnapshotUri ...). Anything else is refused in code.
* WS-UsernameToken digest is used only with operator-supplied credentials.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import os
import re
import socket
import time
import urllib.error
import urllib.request
import uuid
from typing import Dict, List, Optional

from .common import Evidence, SafetyError, ask_password, check_target

NS = {
    "device": "http://www.onvif.org/ver10/device/wsdl",
    "media": "http://www.onvif.org/ver10/media/wsdl",
}
DISCOVERY_ADDR = ("239.255.255.250", 3702)
PROBE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing" xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
<e:Header><w:MessageID>uuid:{mid}</w:MessageID><w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To><w:Action e:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action></e:Header>
<e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body></e:Envelope>"""


def ws_discovery(timeout: float = 3.0) -> List[Dict[str, str]]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)  # never leaves the LAN segment
    sock.settimeout(0.5)
    sock.sendto(PROBE.format(mid=uuid.uuid4()).encode(), DISCOVERY_ADDR)
    found, end = [], time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            data, addr = sock.recvfrom(65535)
        except socket.timeout:
            continue
        text = data.decode("utf-8", "replace")
        xaddrs = re.findall(r"<[^>]*XAddrs>([^<]+)<", text)
        scopes = re.findall(r"<[^>]*Scopes>([^<]+)<", text)
        found.append({"from": addr[0], "xaddrs": " ".join(xaddrs), "scopes": " ".join(scopes)})
    sock.close()
    return found


def username_token(user: str, password: str) -> str:
    nonce = os.urandom(16)
    created = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = base64.b64encode(hashlib.sha1(nonce + created.encode() + password.encode()).digest()).decode()
    return (
        '<s:Header><Security s:mustUnderstand="1" xmlns="http://docs.oasis-open.org/wss/2004/01/'
        'oasis-200401-wss-wssecurity-secext-1.0.xsd"><UsernameToken>'
        f"<Username>{user}</Username>"
        '<Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">'
        f"{digest}</Password>"
        '<Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">'
        f"{base64.b64encode(nonce).decode()}</Nonce>"
        f'<Created xmlns="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">{created}</Created>'
        "</UsernameToken></Security></s:Header>"
    )


def soap_call(url: str, service: str, operation: str, inner: str = "", creds=None, timeout=6.0) -> Dict[str, object]:
    if not operation.startswith("Get"):
        raise SafetyError(f"ONVIF operation {operation} refused: only Get* operations are allowed")
    header = username_token(*creds) if creds else ""
    body = (f'<?xml version="1.0" encoding="UTF-8"?><s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
            f'{header}<s:Body><{operation} xmlns="{NS[service]}">{inner}</{operation}></s:Body></s:Envelope>')
    req = urllib.request.Request(url, data=body.encode(), method="POST",
                                 headers={"Content-Type": "application/soap+xml; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"status": resp.status, "body": resp.read(500_000).decode("utf-8", "replace")}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "body": exc.read(20_000).decode("utf-8", "replace")}
    except (urllib.error.URLError, OSError) as exc:
        return {"status": 0, "error": str(exc)}


def xml_values(body: str, tag: str) -> List[str]:
    return [v.strip() for v in re.findall(rf"<(?:\w+:)?{tag}>([^<]*)</(?:\w+:)?{tag}>", body)]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="ONVIF discovery + Get* queries only")
    ap.add_argument("--target", required=True)
    ap.add_argument("--port", type=int, action="append", help="ONVIF HTTP port(s) to try; default 80,8899,8080,8000")
    ap.add_argument("--user")
    ap.add_argument("--no-discovery", action="store_true")
    ap.add_argument("--evidence-dir")
    args = ap.parse_args(argv)

    host = check_target(args.target)
    password = ask_password(args.user)
    creds = (args.user, password or "") if args.user else None
    ev = Evidence("onvif", args.evidence_dir, secrets=[password or ""])
    result: Dict[str, object] = {"target": host}

    if not args.no_discovery:
        try:
            disc = ws_discovery()
        except OSError as exc:
            disc = [{"error": str(exc)}]
        result["discovery"] = disc
        ev.log(f"WS-Discovery replies: {len(disc)}")
    urls = []
    for d in result.get("discovery", []):
        if d.get("from") == host:
            urls += [u for u in d.get("xaddrs", "").split() if host in u]
    for port in args.port or [80, 8899, 8080, 8000]:
        urls.append(f"http://{host}:{port}/onvif/device_service")
    urls = list(dict.fromkeys(urls))

    calls = []
    device_url = None
    for url in urls:
        r = soap_call(url, "device", "GetSystemDateAndTime")
        ev.log(f"GetSystemDateAndTime {url} -> {r.get('status')}")
        calls.append({"url": url, "op": "GetSystemDateAndTime", **r})
        if r.get("status") == 200 and "Envelope" in r.get("body", ""):
            device_url = url
            break
    result["device_service"] = device_url

    if device_url:
        for op in ("GetDeviceInformation", "GetCapabilities", "GetScopes"):
            inner = "<Category>All</Category>" if op == "GetCapabilities" else ""
            r = soap_call(device_url, "device", op, inner, creds)
            ev.log(f"{op} -> {r.get('status')}")
            calls.append({"url": device_url, "op": op, **r})
            if r.get("status") in (400, 401) and creds:
                ev.log("auth rejected -> stop sending credentials (lockout safety)")
                creds = None
        caps = next((c.get("body", "") for c in calls if c["op"] == "GetCapabilities"), "")
        media_urls = [u for u in re.findall(r"<(?:\w+:)?XAddr>([^<]+media[^<]*)<", caps, re.I) if host in u]
        media_url = media_urls[0] if media_urls else device_url
        r = soap_call(media_url, "media", "GetProfiles", "", creds)
        calls.append({"url": media_url, "op": "GetProfiles", **r})
        tokens = re.findall(r'Profiles[^>]*token="([^"]+)"', r.get("body", ""))
        ev.log(f"GetProfiles -> {r.get('status')} profiles={tokens}")
        for token in tokens[:4]:
            inner = ('<StreamSetup><Stream xmlns="http://www.onvif.org/ver10/schema">RTP-Unicast</Stream>'
                     '<Transport xmlns="http://www.onvif.org/ver10/schema"><Protocol>RTSP</Protocol></Transport>'
                     f'</StreamSetup><ProfileToken>{token}</ProfileToken>')
            for op, body in (("GetStreamUri", inner), ("GetSnapshotUri", f"<ProfileToken>{token}</ProfileToken>")):
                r = soap_call(media_url, "media", op, body, creds)
                calls.append({"url": media_url, "op": op, "profile": token, **r})
                ev.log(f"{op}[{token}] -> {r.get('status')} {xml_values(r.get('body', ''), 'Uri')}")

    summary = {}
    for c in calls:
        body = c.get("body", "")
        for tag in ("Manufacturer", "Model", "FirmwareVersion", "HardwareId", "Uri", "Encoding", "Width", "Height"):
            vals = xml_values(body, tag)
            if vals:
                summary.setdefault(tag, [])
                summary[tag] += [v for v in vals if v not in summary[tag]]
    result["summary"] = summary
    result["calls"] = calls
    for key, vals in summary.items():
        ev.log(f"{key}: {vals}")
    ev.finish(result, vars(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
