"""Step 5 — parse a captured UART boot log or device shell inventory (offline).

Input: a text file captured by a serial terminal (PuTTY / Tera Term log) or the
output of tools/device/inventory.sh. Nothing touches the device.
Output: identified facts (SoC, U-Boot, kernel, flash, partitions, memory ...)
with the exact matching line as evidence, so each fact can be moved from
"hypothesis" to "confirmed" in docs/FACTS_REGISTER.md.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional

from .common import Evidence, sha256_file

PATTERNS = {
    "soc": [r"\b(hi35\d{2}[a-z]{0,2}v\d{3})\b", r"\b(gk72\d{2}v\d{3})\b", r"\b(ss\d{3}v\d{3})\b"],
    "uboot_version": [r"(U-Boot \d{4}\.\d{2}[^\r\n]*)"],
    "linux_version": [r"(Linux version [^\r\n]+)"],
    "machine": [r"Machine(?: model)?:\s*([^\r\n]+)"],
    "cpu": [r"(CPU: [^\r\n]*ARM[^\r\n]*)", r"(ARMv7 Processor[^\r\n]*)", r"model name\s*:\s*([^\r\n]+)"],
    "cmdline": [r"Kernel command line:\s*([^\r\n]+)", r"^(mem=[^\r\n]+)$"],
    "mtdparts": [r"(mtdparts=[^\s]+)"],
    "blkdevparts": [r"(blkdevparts=[^\s]+)"],
    "rootfs": [r"(root=[^\s]+)", r"(rootfstype=[^\s]+)"],
    "spi_flash": [r"((?:Spi|SPI)[^\r\n]*(?:ID|Nor|NOR|Nand|NAND)[^\r\n]*)", r"(SF: Detected[^\r\n]+)",
                  r"(spi[-_]nor[^\r\n]+)", r"(hisi-sfc[^\r\n]+)", r"(fmc[^\r\n]*(?:nor|nand)[^\r\n]*)"],
    "nand": [r"(NAND device:[^\r\n]+)", r"(Nand ID:[^\r\n]+)"],
    "emmc": [r"(mmcblk\d[^\r\n]*\d+\s*(?:MiB|GiB)[^\r\n]*)", r"(mmc\d: new [^\r\n]+)"],
    "dram": [r"(DRAM:\s*[^\r\n]+)", r"(Memory:\s*\d+[KM][^\r\n]*)", r"MemTotal:\s*([^\r\n]+)"],
    "ethernet": [r"(higmac[^\r\n]+)", r"(eth\d: [^\r\n]*(?:link|PHY)[^\r\n]*)", r"(hieth[^\r\n]+)"],
    "usb_storage": [r"(usb-storage[^\r\n]+)", r"(scsi\d+ ?:[^\r\n]+)", r"(\bsd[a-z]: [^\r\n]+)",
                    r"(FAT-fs[^\r\n]+)", r"(\[sd[a-z]\][^\r\n]+)"],
    "usb_hotplug": [r"(usb \d-[\d.]+: (?:new|USB disconnect)[^\r\n]*)", r"(hub \d-[\d.]+:[^\r\n]+)"],
    "pwkvos_marks": [r"(### PWKVOS-MARK [^#]+###)"],
    "usb": [r"(usb \d-\d[^\r\n]+)", r"(xhci[^\r\n]+)", r"(ehci[^\r\n]+)", r"(udc[^\r\n]+)", r"(gadget[^\r\n]+)"],
    "display": [r"(hifb[^\r\n]+)", r"(/dev/fb\d[^\r\n]*)", r"(mipi_tx[^\r\n]+)", r"(lcd[^\r\n]+)", r"(virtual_size[^\r\n]*)"],
    "sensor": [r"(sensor[^\r\n]*(?:imx|sc\d|gc\d|ov\d|os\d)[^\r\n]*)", r"\b((?:imx|sc|gc|ov|os)\d{3,4}[a-z]?)\b"],
    "hisi_modules": [r"\b(hi\d{4}_[a-z_]+|hi_[a-z_]+|sys_config)\.ko\b", r"^(hi\d{4}_[a-z_]+|hi_[a-z_]+)\s+\d+"],
    "mpp_umap": [r"(\[(?:VI|VO|AI|AO|VENC|NNIE|IVE|VPSS)[^\]]*\][^\r\n]*)"],
    "filesystems": [r"(squashfs[^\r\n]+)", r"(jffs2[^\r\n]+)", r"(ubifs[^\r\n]+)", r"(cramfs[^\r\n]+)",
                    r"(ext4[^\r\n]*mounted[^\r\n]*)"],
    "login_prompt": [r"([\w-]+ login:)", r"(Password:)", r"^(#|/ #|~ #)\s*$"],
    "uart_baud": [r"(baudrate[=:]\s*\d+)", r"(console=ttyAMA\d,\d+)"],
    "watchdog": [r"(watchdog[^\r\n]+)", r"(wdt[^\r\n]+)"],
    "app_hints": [r"(/(?:mnt|app|opt|userdata|usr/app)/[\w./-]+)"],
    "boot_interrupt": [r"(Hit any key to stop autoboot[^\r\n]*)", r"(Press Ctrl\+C[^\r\n]*)"],
}


def parse_mtdparts(value: str) -> List[Dict[str, object]]:
    """Parse ``mtdparts=hi_sfc:1M(boot),3M(kernel),...`` into a partition list."""
    parts = []
    body = value.split(":", 1)[1] if ":" in value else value
    offset = 0
    for item in body.split(","):
        m = re.match(r"(-|0x[0-9a-fA-F]+|\d+[KMG]?)(?:@(0x[0-9a-fA-F]+|\d+[KMG]?))?\(([^)]+)\)(ro)?", item.strip())
        if not m:
            continue
        size_s, at, name, ro = m.groups()
        if at:
            offset = _size(at)
        size = None if size_s == "-" else _size(size_s)
        parts.append({"name": name, "offset": offset, "size": size, "read_only": bool(ro)})
        if size is not None:
            offset += size
    return parts


def _size(text: str) -> int:
    mult = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}
    text = text.strip()
    if text[-1] in mult:
        return int(text[:-1]) * mult[text[-1]]
    return int(text, 0)


def parse_proc_mtd(text: str) -> List[Dict[str, object]]:
    rows = []
    for m in re.finditer(r"^(mtd\d+):\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+\"([^\"]+)\"", text, re.M):
        rows.append({"dev": m.group(1), "size": int(m.group(2), 16), "erasesize": int(m.group(3), 16),
                     "name": m.group(4)})
    return rows


def analyze(text: str) -> Dict[str, object]:
    facts: Dict[str, List[str]] = {}
    for key, pats in PATTERNS.items():
        hits: List[str] = []
        for pat in pats:
            for m in re.finditer(pat, text, re.I | re.M):
                val = m.group(1).strip()
                if val not in hits:
                    hits.append(val)
        if hits:
            facts[key] = hits[:30]
    result: Dict[str, object] = {"facts": facts}
    if "mtdparts" in facts:
        result["partitions_from_cmdline"] = parse_mtdparts(facts["mtdparts"][0])
    mtd = parse_proc_mtd(text)
    if mtd:
        result["proc_mtd"] = mtd
        result["flash_total_bytes_from_proc_mtd"] = sum(r["size"] for r in mtd)
    result["usb_role_hint"] = usb_role_hint(facts)
    result["soc_normalized"] = sorted({s.lower() for s in facts.get("soc", [])})
    return result


def usb_role_hint(facts: Dict[str, List[str]]) -> str:
    """Summarize what the log says about the external USB port (evidence-based hint only)."""
    hot = " ".join(facts.get("usb_hotplug", []))
    sto = " ".join(facts.get("usb_storage", []))
    if "new" in hot and ("sd" in sto or "usb-storage" in sto):
        return "host: device enumerated USB stick and usb-storage/sd driver responded"
    if "new" in hot:
        return "host: USB device enumerated, no storage driver message seen"
    if any("udc" in u or "gadget" in u for u in facts.get("usb", [])):
        return "device/gadget controller messages present"
    if facts.get("pwkvos_marks"):
        return "no USB enumeration seen after marks: port may be device-only, unpowered, or driver missing"
    return "unknown"


def printable_ratio(data: bytes) -> float:
    """Share of bytes that are printable ASCII or tab/CR/LF. Low values mean a wrong baud rate."""
    if not data:
        return 0.0
    ok = sum(1 for b in data if 32 <= b <= 126 or b in (9, 10, 13))
    return round(ok / len(data), 3)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Parse a UART boot log / shell inventory capture (offline)")
    ap.add_argument("logfile")
    ap.add_argument("--evidence-dir")
    args = ap.parse_args(argv)
    path = Path(args.logfile)
    data = path.read_bytes()
    text = data.decode("utf-8", "replace")
    ev = Evidence("bootlog", args.evidence_dir)
    result = analyze(text)
    result["source"] = {"file": path.name, "sha256": sha256_file(path), "bytes": len(data)}
    result["printable_ratio"] = printable_ratio(data)
    if result["printable_ratio"] < 0.85:
        result["warning"] = "text looks garbled: capture again with another baud rate"
        ev.log(f"WARNING printable ratio {result['printable_ratio']} -> baud rate probably wrong")
    for key, vals in result["facts"].items():
        ev.log(f"{key:<16} {vals[0]}" + (f"  (+{len(vals) - 1} more)" if len(vals) > 1 else ""))
    ev.log(f"usb role hint: {result['usb_role_hint']}")
    for p in result.get("partitions_from_cmdline", []):
        ev.log(f"partition {p['name']:<12} offset=0x{p['offset']:08x} size={p['size']}")
    ev.finish(result, vars(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
