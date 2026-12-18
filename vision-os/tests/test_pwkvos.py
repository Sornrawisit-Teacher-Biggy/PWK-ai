"""Unit/integration tests for the read-only survey toolkit (stdlib only).

Run from vision-os/:  python -m unittest discover -s tests -v
All servers are local mocks on 127.0.0.1; no real device is contacted.
"""
from __future__ import annotations

import hashlib
import json
import socket
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from pwkvos import backup, bootlog, fwscan, http_survey, onvif_probe, ports, rtsp_probe  # noqa: E402
from pwkvos.common import (  # noqa: E402
    Evidence, SafetyError, check_target, dangerous_reason, redact, url_is_safe_to_fetch,
)

FIX = ROOT / "tests" / "fixtures"


class SafetyTests(unittest.TestCase):
    def test_public_targets_refused(self):
        for bad in ("8.8.8.8", "1.1.1.1", "example.com", "239.255.255.250"):
            with self.assertRaises(SafetyError):
                check_target(bad)

    def test_private_targets_allowed(self):
        for good in ("192.168.1.18", "10.0.0.5", "169.254.203.212", "127.0.0.1"):
            self.assertEqual(check_target(good), good)

    def test_url_policy(self):
        allowed = ["http://h/", "http://h/setting.htm", "http://h/js/address.js"]
        blocked = ["http://h/reboot.htm", "http://h/upgrade.cgi", "http://h/cgi-bin/param.cgi?cmd=getx",
                   "http://h/factory_reset.html"]
        for u in allowed:
            self.assertTrue(url_is_safe_to_fetch(u)[0], u)
        for u in blocked:
            self.assertFalse(url_is_safe_to_fetch(u)[0], u)

    def test_readonly_cgi_mode_only_get_commands(self):
        ok = url_is_safe_to_fetch("http://h/cgi-bin/hi3510/param.cgi?cmd=getserverinfo", allow_readonly_cgi=True)
        self.assertTrue(ok[0])
        for u in ("http://h/cgi-bin/hi3510/param.cgi?cmd=setnetattr",
                  "http://h/cgi-bin/hi3510/param.cgi?cmd=sysreboot",
                  "http://h/cgi-bin/hi3510/param.cgi?cmd=getx&cmd=sysreset",
                  "http://h/cgi-bin/upgrade.cgi?cmd=getstatus",
                  "http://h/cgi-bin/x.cgi"):
            self.assertFalse(url_is_safe_to_fetch(u, allow_readonly_cgi=True)[0], u)

    def test_dangerous_reason(self):
        self.assertEqual(dangerous_reason("cmd=setnetattr"), "set")
        self.assertIsNone(dangerous_reason("settings address delay"))
        self.assertEqual(dangerous_reason("temp_calibrate.cgi"), "calib")
        self.assertEqual(dangerous_reason("cmd=sysreset"), "reset")
        self.assertEqual(dangerous_reason("cmd=sysreboot"), "reboot")

    def test_redact(self):
        self.assertEqual(redact({"a": ["pw=secret1"]}, ["secret1"]), {"a": ["pw=***"]})


class _LoggingHandler(SimpleHTTPRequestHandler):
    requests = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        type(self).requests.append(("GET", self.path))
        if self.path.startswith("/cgi-bin/"):
            body = b'var name="SYNTHETIC";'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):  # must never happen
        type(self).requests.append(("POST", self.path))
        self.send_response(500)
        self.end_headers()

    def end_headers(self):
        self.send_header("Server", "Boa/0.94 (synthetic)")
        super().end_headers()


class HttpSurveyTests(unittest.TestCase):
    def _run(self, allow_cgi):
        _LoggingHandler.requests = []
        handler = partial(_LoggingHandler, directory=str(FIX / "webui"))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                ev = Evidence("http", Path(tmp))
                res = http_survey.survey(f"http://127.0.0.1:{srv.server_address[1]}/", ev, delay=0,
                                         allow_readonly_cgi=allow_cgi)
                ev.finish(res)
                self.assertTrue((ev.dir / "SHA256SUMS").exists())
        finally:
            srv.shutdown()
            srv.server_close()
        return res, list(_LoggingHandler.requests)

    def test_never_requests_dangerous_and_never_posts(self):
        res, reqs = self._run(allow_cgi=False)
        paths = [p for _, p in reqs]
        self.assertFalse(any(m == "POST" for m, _ in reqs))
        for bad in ("reboot", "upgrade", "sysreset", "setnetattr", "calibrate", "cgi-bin"):
            self.assertFalse(any(bad in p for p in paths), f"{bad} requested: {paths}")
        self.assertIn("/advanced.htm", paths)
        self.assertIn("/setting.htm", paths)
        dangers = {f["name"]: f["danger"] for f in res["forms"]}
        self.assertTrue(dangers["upg"])
        self.assertTrue(dangers["fac"])  # hidden cmd=sysreset
        self.assertTrue(dangers["net"])  # hidden cmd=setnetattr
        self.assertTrue(dangers["tmp"])
        self.assertTrue(all(f["submitted"] is False for f in res["forms"]))
        self.assertIn("Boa/0.94 (synthetic)", res["server_headers"])
        self.assertIn("boa", res["server_guess"])

    def test_readonly_cgi_mode(self):
        _, reqs = self._run(allow_cgi=True)
        paths = [p for _, p in reqs]
        self.assertIn("/cgi-bin/hi3510/param.cgi?cmd=getserverinfo", paths)
        self.assertFalse(any("sysreboot" in p or "setvencattr" in p for p in paths), paths)


def _serve_once(handler_fn):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)

    def loop():
        while True:
            try:
                conn, _ = srv.accept()
            except OSError:
                return
            with conn:
                data = b""
                while b"\r\n\r\n" not in data:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                conn.sendall(handler_fn(data.decode()))

    threading.Thread(target=loop, daemon=True).start()
    return srv


SDP = ("v=0\r\no=- 1 1 IN IP4 0.0.0.0\r\ns=SYNTHETIC\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 H265/90000\r\n"
       "a=control:trackID=0\r\na=framerate:25\r\nm=audio 0 RTP/AVP 8\r\na=rtpmap:8 PCMA/8000\r\na=control:trackID=1\r\n")


class RtspTests(unittest.TestCase):
    def test_digest_auth_and_sdp(self):
        seen = []

        def handler(req):
            seen.append(req)
            cseq = [l for l in req.split("\r\n") if l.startswith("CSeq")][0]
            if "/11 RTSP/1.0" not in req.split("\r\n")[0]:
                return f"RTSP/1.0 404 Not Found\r\n{cseq}\r\n\r\n".encode()
            if "Authorization: Digest" not in req:
                return (f'RTSP/1.0 401 Unauthorized\r\n{cseq}\r\n'
                        f'WWW-Authenticate: Digest realm="cam", nonce="abc"\r\n\r\n').encode()
            return (f"RTSP/1.0 200 OK\r\n{cseq}\r\nContent-Type: application/sdp\r\n"
                    f"Content-Length: {len(SDP)}\r\n\r\n{SDP}").encode()

        srv = _serve_once(handler)
        port = srv.getsockname()[1]
        try:
            state = {}
            entry = rtsp_probe.probe_path("127.0.0.1", port, "/11", 2, ("admin", "pw"), state)
        finally:
            srv.close()
        self.assertEqual(entry["status"], 401)
        self.assertEqual(entry["status_with_auth"], 200)
        codecs = [c for m in entry["sdp_parsed"]["media"] for c in m["codecs"]]
        self.assertEqual(codecs, ["H265/90000", "PCMA/8000"])
        expected_ha1 = hashlib.md5(b"admin:cam:pw").hexdigest()
        self.assertTrue(any("response=" in r for r in seen))
        self.assertTrue(expected_ha1)

    def test_lockout_safety(self):
        def handler(req):
            cseq = [l for l in req.split("\r\n") if l.startswith("CSeq")][0]
            return (f'RTSP/1.0 401 Unauthorized\r\n{cseq}\r\nWWW-Authenticate: Basic realm="x"\r\n\r\n').encode()

        srv = _serve_once(handler)
        port = srv.getsockname()[1]
        try:
            state = {}
            rtsp_probe.probe_path("127.0.0.1", port, "/a", 2, ("u", "wrong"), state)
            self.assertTrue(state["auth_failed"])
            entry = rtsp_probe.probe_path("127.0.0.1", port, "/b", 4, ("u", "wrong"), state)
            self.assertNotIn("status_with_auth", entry)  # no second credential attempt
        finally:
            srv.close()

    def test_only_read_methods(self):
        with self.assertRaises(ValueError):
            rtsp_probe.rtsp_request("127.0.0.1", 1, "SETUP", "rtsp://127.0.0.1/", 1)


class OnvifTests(unittest.TestCase):
    def test_non_get_operation_refused(self):
        for op in ("SystemReboot", "SetSystemFactoryDefault", "UpgradeSystemFirmware", "SetNetworkInterfaces"):
            with self.assertRaises(SafetyError):
                onvif_probe.soap_call("http://127.0.0.1:1/onvif/device_service", "device", op)

    def test_xml_values(self):
        body = "<tds:Manufacturer>SYNTH</tds:Manufacturer><tds:Model>X1</tds:Model>"
        self.assertEqual(onvif_probe.xml_values(body, "Manufacturer"), ["SYNTH"])


class PortTests(unittest.TestCase):
    def test_open_and_closed(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        open_port = srv.getsockname()[1]
        tmp = socket.socket()
        tmp.bind(("127.0.0.1", 0))
        closed_port = tmp.getsockname()[1]
        tmp.close()
        try:
            res = {r["port"]: r["state"] for r in ports.scan("127.0.0.1", [open_port, closed_port], 1.0, False)}
        finally:
            srv.close()
        self.assertEqual(res[open_port], "open")
        self.assertNotEqual(res[closed_port], "open")


class BootlogTests(unittest.TestCase):
    def test_synthetic_log(self):
        res = bootlog.analyze((FIX / "bootlog_synthetic.txt").read_text())
        self.assertEqual(res["soc_normalized"], ["hi3516dv300"])
        self.assertIn("U-Boot 2016.11", res["facts"]["uboot_version"][0])
        self.assertTrue(res["facts"]["linux_version"][0].startswith("Linux version 4.9.37"))
        names = [p["name"] for p in res["partitions_from_cmdline"]]
        self.assertEqual(names, ["boot", "kernel", "rootfs", "app"])
        self.assertEqual(res["partitions_from_cmdline"][2]["offset"], 5 * 1024 * 1024)
        self.assertEqual(res["flash_total_bytes_from_proc_mtd"], 16 * 1024 * 1024)
        self.assertIn("boot_interrupt", res["facts"])

    def test_usb_hotplug_detection(self):
        log = ("### PWKVOS-MARK USB_INSERTED t=95.2s ###\n"
               "usb 1-1: new high-speed USB device number 2 using xhci-hcd\n"
               "usb-storage 1-1:1.0: USB Mass Storage device detected\n"
               "scsi0 : usb-storage 1-1:1.0\n sda: sda1\n"
               "### PWKVOS-MARK USB_REMOVED t=160.0s ###\nusb 1-1: USB disconnect, device number 2\n")
        res = bootlog.analyze(log)
        self.assertTrue(res["usb_role_hint"].startswith("host: device enumerated"))
        self.assertEqual(len(res["facts"]["pwkvos_marks"]), 2)
        self.assertEqual(bootlog.analyze("### PWKVOS-MARK USB_INSERTED t=1s ###")["usb_role_hint"][:13],
                         "no USB enumer")

    def test_printable_ratio(self):
        self.assertEqual(bootlog.printable_ratio(b"U-Boot 2016.11\r\n"), 1.0)
        self.assertLess(bootlog.printable_ratio(bytes(range(128, 256))), 0.1)
        self.assertEqual(bootlog.printable_ratio(b""), 0.0)

    def test_mtdparts_variants(self):
        parts = bootlog.parse_mtdparts("mtdparts=hi_sfc:512K(boot)ro,64K@0x80000(env),-(rest)")
        self.assertTrue(parts[0]["read_only"])
        self.assertEqual(parts[1]["offset"], 0x80000)
        self.assertIsNone(parts[2]["size"])


def _uimage(payload: bytes, name: bytes = b"SYNTHETIC-kernel") -> bytes:
    hdr = struct.pack(">IIIIIIIBBBB", 0x27051956, 0, 0, len(payload), 0x80008000, 0x80008000,
                      zlib.crc32(payload) & 0xFFFFFFFF, 5, 2, 2, 0) + name.ljust(32, b"\0")
    crc = zlib.crc32(hdr) & 0xFFFFFFFF
    return hdr[:4] + struct.pack(">I", crc) + hdr[8:] + payload


def _squashfs() -> bytes:
    sb = b"hsqs" + struct.pack("<IIIIHHHHHH", 10, 0, 131072, 0, 4, 17, 0, 1, 4, 0)
    sb += b"\0" * 8 + struct.pack("<Q", 4096)
    return sb.ljust(96, b"\0")


class FwscanTests(unittest.TestCase):
    def test_signatures(self):
        img = b"\xff" * 65536 + _uimage(b"Linux version 4.9.37 SYNTHETIC" * 10) + b"\0" * 100
        sq_off = len(img)
        img += _squashfs() + b"mtdparts=hi_sfc:1M(boot),4M(kernel) " + b"\xff" * 1000
        res = fwscan.scan(img)
        types = {h["type"]: h for h in res["signatures"]}
        self.assertTrue(types["uImage (U-Boot legacy header)"]["uimage"]["data_crc_ok"])
        self.assertEqual(types["uImage (U-Boot legacy header)"]["offset"], 65536)
        self.assertEqual(types["SquashFS (little endian)"]["offset"], sq_off)
        self.assertEqual(types["SquashFS (little endian)"]["squashfs"]["compression"], "xz")
        self.assertGreaterEqual(res["erased_blocks_0xFF"], 1)

    def test_corrupt_uimage_ignored(self):
        img = bytearray(_uimage(b"x" * 100))
        img[10] ^= 0xFF
        self.assertFalse(any("uImage" in h["type"] for h in fwscan.scan(bytes(img))["signatures"]))


class BackupTests(unittest.TestCase):
    def test_receive_and_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data = b"\xa5" * 65536
            probe = socket.socket()
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
            probe.close()
            out = tmp / "mtd0_boot.bin"
            t = threading.Thread(target=backup.receive, args=("127.0.0.1", port, out, "127.0.0.1", 10))
            t.start()
            for _ in range(50):
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1) as s:
                        s.sendall(data)
                    break
                except ConnectionRefusedError:
                    threading.Event().wait(0.05)
            t.join(10)
            info = json.loads((tmp / "mtd0_boot.bin.json").read_text())
            self.assertEqual(info["bytes"], 65536)
            (tmp / "hashes.txt").write_text(f"{hashlib.md5(data).hexdigest()}  /dev/mtd0\n")
            (tmp / "proc_mtd.txt").write_text('mtd0: 00010000 00010000 "boot"\n')
            res = backup.verify(tmp, tmp / "hashes.txt", tmp / "proc_mtd.txt")
            row = [r for r in res["files"] if r["file"] == "mtd0_boot.bin"][0]
            self.assertTrue(row["size_ok"])
            self.assertTrue(row["hash_ok"])
            with self.assertRaises(FileExistsError):
                backup.receive("127.0.0.1", port, out, None, 1)


if __name__ == "__main__":
    unittest.main()
