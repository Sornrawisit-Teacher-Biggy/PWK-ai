"""Backup helpers that run ONLY on the operator PC.

``receive``: listen on a LAN port and store one incoming TCP stream to a file
             (used with ``cat /dev/mtdN | nc <pc-ip> <port>`` on the device,
             which is a READ of flash — see docs/BACKUP_RECOVERY_PLAN.md and
             run it only after the owner approves Phase B).
``verify``:  compare received files against a hash list produced on the device
             (md5sum / sha256sum output) and against /proc/mtd sizes.
``manifest``: write SHA256SUMS for a backup folder (to store with off-site copies).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import socket
import time
from pathlib import Path
from typing import Dict, List, Optional

from .bootlog import parse_proc_mtd
from .common import check_target, now_iso, sha256_file


def receive(bind_ip: str, port: int, out: Path, expect_from: Optional[str], timeout: float = 600) -> Dict[str, object]:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(f"{out} exists; refusing to overwrite a backup")
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((bind_ip, port))
    srv.listen(1)
    srv.settimeout(timeout)
    print(f"waiting for one connection on {bind_ip}:{port} -> {out}")
    conn, addr = srv.accept()
    srv.close()
    if expect_from and addr[0] != expect_from:
        conn.close()
        raise ConnectionError(f"unexpected sender {addr[0]} (expected {expect_from})")
    md5, sha = hashlib.md5(), hashlib.sha256()
    total, start = 0, time.monotonic()
    with conn, open(out, "wb") as fh:
        conn.settimeout(60)
        while True:
            chunk = conn.recv(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
            md5.update(chunk)
            sha.update(chunk)
            total += len(chunk)
    info = {"file": out.name, "bytes": total, "md5": md5.hexdigest(), "sha256": sha.hexdigest(),
            "from": addr[0], "received": now_iso(), "seconds": round(time.monotonic() - start, 1)}
    out.with_suffix(out.suffix + ".json").write_text(json.dumps(info, indent=2), "utf-8")
    print(json.dumps(info, indent=2))
    return info


def parse_hash_list(text: str) -> Dict[str, str]:
    """Parse ``<hex>  <path>`` lines (busybox md5sum/sha256sum) -> {basename: hex}."""
    out = {}
    for m in re.finditer(r"^([0-9a-fA-F]{32,64})\s+\*?(\S+)", text, re.M):
        out[Path(m.group(2)).name] = m.group(1).lower()
    return out


def verify(folder: Path, device_hashes: Optional[Path], proc_mtd: Optional[Path]) -> Dict[str, object]:
    files = {p.name: p for p in folder.iterdir() if p.is_file() and not p.name.endswith((".json", "SHA256SUMS"))}
    expected = parse_hash_list(device_hashes.read_text("utf-8", "replace")) if device_hashes else {}
    sizes = {r["dev"]: r for r in parse_proc_mtd(proc_mtd.read_text("utf-8", "replace"))} if proc_mtd else {}
    report: List[Dict[str, object]] = []
    for name, path in sorted(files.items()):
        data_len = path.stat().st_size
        row: Dict[str, object] = {"file": name, "bytes": data_len}
        dev = re.match(r"(mtd\d+)", name)
        if dev and dev.group(1) in sizes:
            row["expected_bytes"] = sizes[dev.group(1)]["size"]
            row["size_ok"] = data_len == sizes[dev.group(1)]["size"]
            row["partition"] = sizes[dev.group(1)]["name"]
        devname = dev.group(1) if dev else None
        key = next((k for k in expected if k == name or (devname and (
            k == devname or k.startswith((devname + "_", devname + "."))))), None)
        if key:
            want = expected[key]
            have = hashlib.md5(path.read_bytes()).hexdigest() if len(want) == 32 else sha256_file(path)
            row["hash_ok"] = have == want
        report.append(row)
    ok = all(r.get("size_ok", True) and r.get("hash_ok", True) for r in report)
    missing = sorted(set(sizes) - {re.match(r"(mtd\d+)", n).group(1) for n in files if re.match(r"mtd\d+", n)})
    return {"folder": str(folder), "all_ok": ok and not missing, "missing_partitions": missing, "files": report}


def manifest(folder: Path) -> Path:
    lines = [f"{sha256_file(p)}  {p.name}" for p in sorted(folder.iterdir()) if p.is_file() and p.name != "SHA256SUMS"]
    out = folder / "SHA256SUMS"
    out.write_text("\n".join(lines) + "\n", "utf-8")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="PC-side backup receive / verify / manifest")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("receive")
    r.add_argument("--bind", default="0.0.0.0")
    r.add_argument("--port", type=int, default=9100)
    r.add_argument("--out", required=True)
    r.add_argument("--expect-from", help="device IP; other senders are rejected")
    v = sub.add_parser("verify")
    v.add_argument("folder")
    v.add_argument("--device-hashes", help="md5sum/sha256sum output captured on the device")
    v.add_argument("--proc-mtd", help="/proc/mtd captured on the device")
    m = sub.add_parser("manifest")
    m.add_argument("folder")
    args = ap.parse_args(argv)
    if args.cmd == "receive":
        if args.expect_from:
            check_target(args.expect_from)
        receive(args.bind, args.port, Path(args.out), args.expect_from)
    elif args.cmd == "verify":
        res = verify(Path(args.folder), Path(args.device_hashes) if args.device_hashes else None,
                     Path(args.proc_mtd) if args.proc_mtd else None)
        print(json.dumps(res, indent=2))
        return 0 if res["all_ok"] else 2
    else:
        print(manifest(Path(args.folder)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
