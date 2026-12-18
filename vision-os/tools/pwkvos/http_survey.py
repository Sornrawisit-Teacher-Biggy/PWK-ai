"""Step 2 — read-only survey of the web management UI.

* GET only, same host only, bounded crawl.
* Saves HTML/JS/CSS so menus (Network, Video&Audio, Face Detection, Advanced)
  can be studied offline.
* Extracts <form> definitions and CGI endpoints mentioned in HTML/JS and flags
  the ones that look state-changing. Forms are NEVER submitted; dynamic
  endpoints are NEVER requested unless --try-readonly-cgi is given, and even then
  only endpoints whose cmd=/action= values all start with "get".
"""
from __future__ import annotations

import argparse
import re
import time
import urllib.error
import urllib.request
from collections import deque
from html.parser import HTMLParser
from typing import Dict, List, Optional, Set
from urllib.parse import urljoin, urlsplit, urlunsplit

from .common import Evidence, ask_password, check_target, dangerous_reason, url_is_safe_to_fetch

USER_AGENT = "PWK-VisionOS-Survey/0.1 (read-only)"

_ATTR_URL = re.compile(r"""(?:href|src|action|background)\s*=\s*["']([^"'#]+)""", re.I)
_JS_PATH = re.compile(r"""["']((?:/|\.\./|\./)?[A-Za-z0-9_\-./]+\.(?:cgi|asp|htm|html|js|css|xml|php|fcgi)(?:\?[^"'\s<>]*)?)["']""", re.I)
_JS_CGI_CMD = re.compile(r"""cmd\s*=\s*([A-Za-z_][A-Za-z0-9_]*)""", re.I)
_SERVER_SIGNATURES = ("boa", "goahead", "thttpd", "lighttpd", "mini_httpd", "uhttpd", "nginx", "hipcam", "webs")


class FormParser(HTMLParser):
    """Collects forms, inputs and the page title."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: List[Dict[str, object]] = []
        self._current: Optional[Dict[str, object]] = None
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "form":
            self._current = {"action": a.get("action", ""), "method": (a.get("method") or "GET").upper(),
                             "name": a.get("name", "") or a.get("id", ""), "enctype": a.get("enctype", ""),
                             "inputs": []}
            self.forms.append(self._current)
        elif tag in ("input", "select", "textarea", "button") and self._current is not None:
            self._current["inputs"].append({"tag": tag, "type": a.get("type", ""),
                                            "name": a.get("name", "") or a.get("id", ""),
                                            "value": a.get("value", "")[:80]})
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "form":
            self._current = None
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data.strip()


def normalize(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))


def extract_links(base_url: str, text: str) -> Set[str]:
    found = set()
    for m in _ATTR_URL.finditer(text):
        found.add(m.group(1).strip())
    for m in _JS_PATH.finditer(text):
        found.add(m.group(1).strip())
    out = set()
    for raw in found:
        if raw.lower().startswith(("javascript:", "mailto:", "data:", "#")):
            continue
        out.add(normalize(urljoin(base_url, raw)))
    return out


def build_opener(base: str, user: Optional[str], password: Optional[str]):
    handlers = []
    if user:
        mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
        mgr.add_password(None, base, user, password or "")
        handlers += [urllib.request.HTTPBasicAuthHandler(mgr), urllib.request.HTTPDigestAuthHandler(mgr)]

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # same host only
            if urlsplit(newurl).netloc != urlsplit(base).netloc:
                return None
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    handlers.append(NoRedirect())
    return urllib.request.build_opener(*handlers)


def survey(base: str, ev: Evidence, *, user=None, password=None, max_pages=150,
           delay=0.2, allow_readonly_cgi=False, extra_paths=()) -> Dict[str, object]:
    opener = build_opener(base, user, password)
    host = urlsplit(base).netloc
    queue = deque([normalize(base)] + [normalize(urljoin(base, p)) for p in extra_paths])
    seen: Set[str] = set()
    fetched, skipped, errors, forms, endpoints = [], {}, [], [], {}
    server_headers: Set[str] = set()
    titles = {}
    auth_failed = False

    while queue and len(fetched) < max_pages and not auth_failed:
        url = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        if urlsplit(url).netloc != host:
            skipped[url] = "other host"
            continue
        ok, reason = url_is_safe_to_fetch(url, allow_readonly_cgi=allow_readonly_cgi)
        if not ok:
            skipped[url] = reason
            continue
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": USER_AGENT})
        try:
            with opener.open(req, timeout=8) as resp:
                body = resp.read(2_000_000)
                status = resp.status
                headers = dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            body, status, headers = exc.read()[:200_000], exc.code, dict(exc.headers.items())
            if status == 401 and user:
                ev.log("401 with operator credentials -> stopping crawl to avoid account lockout")
                errors.append({"url": url, "error": "authentication failed; crawl stopped"})
                auth_failed = True
        except (urllib.error.URLError, OSError) as exc:
            errors.append({"url": url, "error": str(exc)})
            continue
        finally:
            time.sleep(delay)
        server = headers.get("Server") or headers.get("server")
        if server:
            server_headers.add(server)
        path = urlsplit(url).path.strip("/") or "index"
        query = urlsplit(url).query
        name = (path + ("_" + query if query else "")).replace("/", "__")
        saved = ev.save_bytes(name if "." in name.split("__")[-1] else name + ".html", body)
        fetched.append({"url": url, "status": status, "bytes": len(body),
                        "content_type": headers.get("Content-Type", ""), "file": saved.name,
                        "auth_header": headers.get("WWW-Authenticate", "")})
        ev.log(f"GET {status} {url} ({len(body)} B)")
        text = body.decode("utf-8", "replace")
        ctype = headers.get("Content-Type", "").lower()
        if "html" in ctype or url.lower().endswith((".htm", ".html", ".asp", "/")) or text.lstrip().startswith("<"):
            fp = FormParser()
            try:
                fp.feed(text)
            except Exception:  # malformed HTML from embedded servers is common
                pass
            if fp.title:
                titles[url] = fp.title
            for form in fp.forms:
                action = normalize(urljoin(url, form["action"] or url))
                names = " ".join(i["name"] for i in form["inputs"]) + " " + " ".join(
                    i["value"] for i in form["inputs"] if i["type"].lower() == "hidden")
                form.update({"page": url, "action_abs": action,
                             "danger": dangerous_reason(action) or dangerous_reason(names) or
                             ("file-upload" if any(i["type"] == "file" for i in form["inputs"]) else None),
                             "submitted": False})
                forms.append(form)
        if "javascript" in ctype or url.lower().endswith(".js") or "<script" in text.lower():
            for cmd in set(_JS_CGI_CMD.findall(text)):
                endpoints.setdefault(f"cmd={cmd}", {"seen_in": set(), "kind": "cgi-cmd"})["seen_in"].add(url)
        for link in extract_links(url, text):
            if ".cgi" in link or ".fcgi" in link or "?" in link:
                endpoints.setdefault(link, {"seen_in": set(), "kind": "endpoint"})["seen_in"].add(url)
            if link not in seen:
                queue.append(link)

    endpoint_list = []
    for key, info in sorted(endpoints.items()):
        ok, reason = url_is_safe_to_fetch(key if key.startswith("http") else f"http://{host}/x.cgi?{key}",
                                          allow_readonly_cgi=True)
        endpoint_list.append({"endpoint": key, "kind": info["kind"], "seen_in": sorted(info["seen_in"]),
                              "classified_read_only": ok, "classification": reason,
                              "danger": dangerous_reason(key)})
    return {
        "base": base, "server_headers": sorted(server_headers), "titles": titles,
        "fetched": fetched, "skipped_by_policy": skipped, "errors": errors,
        "forms": forms, "endpoints": endpoint_list,
        "auth_failed": auth_failed,
        "server_guess": sorted({s for h in server_headers for s in _SERVER_SIGNATURES if s in h.lower()}),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only crawl of the device web UI (never submits forms)")
    ap.add_argument("--target", required=True)
    ap.add_argument("--port", type=int, default=80)
    ap.add_argument("--https", action="store_true")
    ap.add_argument("--user", help="web UI user (password asked interactively or PWKVOS_PASSWORD)")
    ap.add_argument("--max-pages", type=int, default=150)
    ap.add_argument("--delay", type=float, default=0.2, help="seconds between requests")
    ap.add_argument("--path", action="append", default=[], help="extra page to fetch, e.g. /setting.htm")
    ap.add_argument("--try-readonly-cgi", action="store_true",
                    help="also GET endpoints whose cmd=/action= values all start with 'get'")
    ap.add_argument("--evidence-dir")
    args = ap.parse_args(argv)

    host = check_target(args.target)
    password = ask_password(args.user)
    scheme = "https" if args.https else "http"
    base = f"{scheme}://{host}:{args.port}/"
    ev = Evidence("http", args.evidence_dir, secrets=[password or ""])
    ev.log(f"crawl {base} (GET only, forms never submitted)")
    result = survey(base, ev, user=args.user, password=password, max_pages=args.max_pages,
                    delay=args.delay, allow_readonly_cgi=args.try_readonly_cgi, extra_paths=args.path)
    ev.log(f"fetched={len(result['fetched'])} skipped={len(result['skipped_by_policy'])} "
           f"forms={len(result['forms'])} endpoints={len(result['endpoints'])}")
    for f in result["forms"]:
        if f["danger"]:
            ev.log(f"DANGEROUS FORM (not submitted): {f['method']} {f['action_abs']} [{f['danger']}]")
    ev.finish(result, {k: v for k, v in vars(args).items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
