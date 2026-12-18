"""Summarize evidence folders into evidence/SUMMARY.md (latest result per step)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from .common import DEFAULT_EVIDENCE_DIR, now_iso


def summarize(root: Path) -> str:
    latest = {}
    for d in sorted(root.glob("*_*")):
        if (d / "result.json").exists():
            latest[d.name.split("_", 1)[1].rstrip("_0123456789") or d.name] = d
    lines = [f"# Evidence summary", f"Generated: {now_iso()}  (auto-generated, verify against raw files)", ""]
    for step, d in sorted(latest.items()):
        res = json.loads((d / "result.json").read_text("utf-8"))
        lines.append(f"## {step} — `{d.name}`")
        if step == "ports":
            lines.append(f"- ping: {res.get('ping', {}).get('ok')}")
            for p in res.get("ports", []):
                if p["state"] == "open":
                    b = f" banner `{p.get('banner_text', '')[:60]}`" if p.get("banner_text") else ""
                    lines.append(f"- OPEN {p['port']} ({p['hint']}){b}")
        elif step == "http":
            lines.append(f"- server headers: {res.get('server_headers')}")
            lines.append(f"- pages fetched: {len(res.get('fetched', []))}, skipped by policy: {len(res.get('skipped_by_policy', {}))}")
            for f in res.get("forms", []):
                lines.append(f"- form {f['method']} `{f['action_abs']}` danger={f['danger']} (not submitted)")
            ro = [e["endpoint"] for e in res.get("endpoints", []) if e["classified_read_only"]]
            lines.append(f"- read-only-looking endpoints: {ro[:20]}")
        elif step == "rtsp":
            lines.append(f"- OPTIONS: {res.get('options')}")
            lines.append(f"- working paths: {res.get('working_paths')}")
            for p in res.get("paths", []):
                if p.get("sdp_parsed"):
                    lines.append(f"  - {p['path']}: {[m['type'] + ':' + ','.join(m['codecs']) for m in p['sdp_parsed']['media']]}")
        elif step == "onvif":
            lines.append(f"- device service: {res.get('device_service')}")
            for k, v in res.get("summary", {}).items():
                lines.append(f"- {k}: {v[:6]}")
        elif step == "bootlog":
            for k, v in res.get("facts", {}).items():
                lines.append(f"- {k}: `{v[0][:120]}`")
        elif step == "fwscan":
            lines.append(f"- source: {res.get('source')}")
            for h in res.get("signatures", [])[:25]:
                lines.append(f"- {h['hex']} {h['type']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Write evidence/SUMMARY.md")
    ap.add_argument("--evidence-dir", default=str(DEFAULT_EVIDENCE_DIR))
    args = ap.parse_args(argv)
    root = Path(args.evidence_dir)
    text = summarize(root)
    (root / "SUMMARY.md").write_text(text, "utf-8")
    print(text)
    return 0
