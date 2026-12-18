"""Step 7 — offline structure scan of a firmware image or flash dump.

Pure Python (no binwalk needed). Finds well-known magic signatures, decodes
U-Boot legacy image headers, measures entropy per block and pulls interesting
strings. Use it on:
  * a vendor upgrade file (e.g. *.ifu / *.bin) BEFORE anyone considers flashing
  * a flash/mtd backup to confirm it is complete and matches /proc/mtd
It never executes, extracts into place, or sends the file anywhere.
"""
from __future__ import annotations

import argparse
import math
import re
import struct
import zlib
from pathlib import Path
from typing import Dict, List, Optional

from .common import Evidence, sha256_file

SIGNATURES = [
    (b"\x27\x05\x19\x56", "uImage (U-Boot legacy header)"),
    (b"hsqs", "SquashFS (little endian)"),
    (b"sqsh", "SquashFS (big endian)"),
    (b"\x85\x19", "JFFS2 node (LE)"),
    (b"UBI#", "UBI erase-counter header"),
    (b"\x45\x3d\xcd\x28", "CramFS"),
    (b"\x1f\x8b\x08", "gzip"),
    (b"\xfd7zXZ\x00", "xz"),
    (b"\x5d\x00\x00\x80\x00", "LZMA (common props)"),
    (b"\x89LZO", "lzop"),
    (b"\x02\x21\x4c\x18", "lz4 legacy"),
    (b"\x04\x22\x4d\x18", "lz4 frame"),
    (b"\x7fELF", "ELF"),
    (b"070701", "cpio (newc)"),
    (b"PK\x03\x04", "zip"),
    (b"\xd0\x0d\xfe\xed", "Flattened device tree (DTB/FIT)"),
    (b"ANDROID!", "Android boot image"),
    (b"\x53\xef", "ext2/3/4 superblock magic (check offset 0x438)"),
]
NOISY = {b"\x85\x19", b"\x53\xef", b"\x1f\x8b\x08"}  # short magics: validate before reporting
STRING_PATTERNS = [
    rb"U-Boot \d{4}\.\d{2}[ -~]{0,60}", rb"Linux version [ -~]{5,120}", rb"mtdparts=[ -~]{5,200}",
    rb"bootargs=[ -~]{5,200}", rb"hi35\d{2}[a-z]{0,2}v\d{3}[ -~]{0,40}", rb"IPA-[A-Z0-9]{4,}[ -~]{0,30}",
    rb"V\d\.\d{2}\.\d{2}-\d{6}", rb"console=ttyAMA\d[ -~]{0,40}", rb"(?:imx|sc|gc|ov|os)\d{3,4}[ -~]{0,20}",
    rb"/(?:mnt|app|opt|userdata)/[\w./-]{3,80}",
]
UIMAGE_OS = {5: "Linux", 17: "U-Boot", 22: "ARM Trusted Firmware"}
UIMAGE_TYPE = {2: "kernel", 3: "ramdisk", 4: "multi", 5: "firmware", 6: "script", 7: "filesystem", 8: "flat_dt"}
UIMAGE_COMP = {0: "none", 1: "gzip", 2: "bzip2", 3: "lzma", 4: "lzo", 5: "lz4", 6: "zstd"}


def parse_uimage(data: bytes, off: int) -> Optional[Dict[str, object]]:
    if off + 64 > len(data):
        return None
    hdr = data[off:off + 64]
    magic, hcrc, ts, size, load, ep, dcrc, os_, arch, typ, comp = struct.unpack(">IIIIIIIBBBB", hdr[:32])
    check = bytearray(hdr)
    check[4:8] = b"\0\0\0\0"
    if zlib.crc32(bytes(check)) & 0xFFFFFFFF != hcrc:
        return None
    name = hdr[32:64].split(b"\0")[0].decode("latin-1")
    info = {"name": name, "data_size": size, "load": hex(load), "entry": hex(ep), "timestamp": ts,
            "os": UIMAGE_OS.get(os_, os_), "arch": arch, "type": UIMAGE_TYPE.get(typ, typ),
            "compression": UIMAGE_COMP.get(comp, comp), "header_crc_ok": True}
    payload = data[off + 64: off + 64 + size]
    info["data_crc_ok"] = len(payload) == size and (zlib.crc32(payload) & 0xFFFFFFFF) == dcrc
    return info


def parse_squashfs(data: bytes, off: int) -> Optional[Dict[str, object]]:
    if off + 96 > len(data):
        return None
    inodes, mtime, block_size, frags, comp, block_log, flags, ids, major, minor = struct.unpack(
        "<IIIIHHHHHH", data[off + 4: off + 32])
    bytes_used = struct.unpack("<Q", data[off + 40: off + 48])[0]
    if major != 4 or block_size == 0 or (1 << block_log) != block_size:
        return None
    comps = {1: "gzip", 2: "lzma", 3: "lzo", 4: "xz", 5: "lz4", 6: "zstd"}
    return {"version": f"{major}.{minor}", "inodes": inodes, "block_size": block_size,
            "compression": comps.get(comp, comp), "bytes_used": bytes_used, "mtime": mtime}


def entropy(block: bytes) -> float:
    if not block:
        return 0.0
    counts = [0] * 256
    for b in block:
        counts[b] += 1
    n = len(block)
    return -sum(c / n * math.log2(c / n) for c in counts if c)


def scan(data: bytes, block: int = 64 * 1024, max_hits: int = 400) -> Dict[str, object]:
    hits: List[Dict[str, object]] = []
    for magic, label in SIGNATURES:
        start = 0
        while len(hits) < max_hits:
            off = data.find(magic, start)
            if off < 0:
                break
            start = off + 1
            entry: Dict[str, object] = {"offset": off, "hex": hex(off), "type": label}
            if magic == b"\x27\x05\x19\x56":
                info = parse_uimage(data, off)
                if not info:
                    continue
                entry["uimage"] = info
            elif magic == b"hsqs":
                info = parse_squashfs(data, off)
                if not info:
                    continue
                entry["squashfs"] = info
            elif magic in NOISY:
                if magic == b"\x53\xef" and (off < 0x438 or (off - 0x438) % 512):
                    continue
                if magic == b"\x1f\x8b\x08" and off % 4:
                    continue
                if magic == b"\x85\x19" and off % 4:
                    continue
            elif magic == b"\x7fELF" and data[off + 4:off + 5] not in (b"\x01", b"\x02"):
                continue
            hits.append(entry)
    hits.sort(key=lambda h: h["offset"])
    ent = [round(entropy(data[i:i + block]), 3) for i in range(0, len(data), block)]
    strings: Dict[str, List[str]] = {}
    for pat in STRING_PATTERNS:
        vals = []
        for m in re.finditer(pat, data):
            s = m.group(0).decode("latin-1").strip()
            if s not in vals:
                vals.append(s)
            if len(vals) >= 15:
                break
        if vals:
            strings[pat.decode("latin-1")[:24]] = vals
    erased = sum(1 for i in range(0, len(data), block) if data[i:i + block].count(0xFF) == len(data[i:i + block]))
    return {"size": len(data), "signatures": hits, "entropy_block": block, "entropy": ent,
            "erased_blocks_0xFF": erased, "strings": strings}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline signature scan of a firmware file or flash dump")
    ap.add_argument("image")
    ap.add_argument("--evidence-dir")
    args = ap.parse_args(argv)
    path = Path(args.image)
    data = path.read_bytes()
    ev = Evidence("fwscan", args.evidence_dir)
    result = scan(data)
    result["source"] = {"file": path.name, "sha256": sha256_file(path)}
    ev.log(f"{path.name}: {len(data)} bytes, sha256={result['source']['sha256']}")
    for h in result["signatures"][:80]:
        extra = h.get("uimage") or h.get("squashfs") or ""
        ev.log(f"{h['hex']:>10}  {h['type']}  {extra}")
    for key, vals in result["strings"].items():
        ev.log(f"strings[{key}]: {vals[:3]}")
    ev.finish(result, vars(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
