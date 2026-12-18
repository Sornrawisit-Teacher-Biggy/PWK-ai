"""Entry point: python -m pwkvos <step> [options]   (run from vision-os/tools)."""
from __future__ import annotations

import sys

from . import backup, bootlog, fwscan, http_survey, onvif_probe, ports, report, rtsp_probe
from .common import TOOL_VERSION, SafetyError

STEPS = {
    "ports": (ports.main, "Step 1  ping + TCP connect scan (no payload)"),
    "http": (http_survey.main, "Step 2  crawl web UI with GET only, extract forms/CGI (never submit)"),
    "rtsp": (rtsp_probe.main, "Step 3  RTSP OPTIONS/DESCRIBE, SDP codecs (no streaming)"),
    "onvif": (onvif_probe.main, "Step 4  WS-Discovery + ONVIF Get* operations only"),
    "bootlog": (bootlog.main, "Step 5  parse UART boot log / shell inventory (offline)"),
    "fwscan": (fwscan.main, "Step 7  offline scan of firmware file or flash dump"),
    "backup": (backup.main, "Phase B  PC-side receive / verify / manifest (needs owner approval)"),
    "report": (report.main, "Summarize all evidence folders into evidence/SUMMARY.md"),
}


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(f"PWK Vision OS survey toolkit {TOOL_VERSION} (read-only)\n")
        for name, (_, desc) in STEPS.items():
            print(f"  {name:<8} {desc}")
        print("\nExample: python -m pwkvos ports --target 192.168.1.18")
        return 0
    step = sys.argv[1]
    if step not in STEPS:
        print(f"unknown step {step!r}")
        return 2
    try:
        return STEPS[step][0](sys.argv[2:]) or 0
    except SafetyError as exc:
        print(f"SAFETY STOP: {exc}")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
