"""Local HTTP access policy shared by the dashboard and Playground."""

import logging
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

LOOPBACK_HOSTS = {"localhost", "127.0.0.1"}
REJECTION_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
_log_lock = Lock()
_last_report: dict[str, float] = {}


def local_authority(request: Request, port: int | None) -> bool:
    authorities = request.headers.getlist("host")
    if len(authorities) != 1:
        return False
    hostname, separator, raw_port = authorities[0].lower().partition(":")
    if hostname not in LOOPBACK_HOSTS:
        return False
    if not separator:
        return port in (None, 80)
    if not raw_port.isascii() or not raw_port.isdecimal() or len(raw_port) > 5:
        return False
    actual = int(raw_port)
    return 1 <= actual <= 65535 and (port is None or actual == port)


def allowed_origin(request: Request, *, check_referer: bool = False) -> bool:
    origins = request.headers.getlist("origin")
    expected = f"{request.url.scheme}://{request.url.netloc}"
    if origins:
        return origins == [expected]
    referers = request.headers.getlist("referer")
    if not check_referer or not referers:
        return True
    try:
        parsed = urlsplit(referers[0])
        return len(referers) == 1 and f"{parsed.scheme}://{parsed.netloc}" == expected
    except ValueError:
        return False


def reject(request: Request, code: str, detail: str, *, document: bool = False):
    with _log_lock:
        now = monotonic()
        if now - _last_report.get(code, float("-inf")) >= 30:
            logging.getLogger(__name__).warning("Local access rejected (%s)", code)
            _last_report[code] = now
    accept = request.headers.get("accept", "")
    if (
        document
        and request.method in {"GET", "HEAD"}
        and any(item.strip().lower() == "text/html" for item in accept.split(","))
    ):
        return HTMLResponse(
            """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local access required | ML Workspace</title>
<style>
:root{color-scheme:light dark;font:16px system-ui}body{margin:0;padding:clamp(1rem,6vw,5rem)}
main{max-width:42rem;margin:8vh auto;padding:clamp(1.25rem,5vw,3rem);
border:1px solid GrayText;border-radius:1rem}
strong{display:inline-block;border-inline-start:.35rem solid #9b83ed;padding-inline-start:.75rem}
p{line-height:1.55}footer{margin-top:2rem;border-top:1px solid GrayText;padding-top:1rem}
</style><main><strong>ML Workspace</strong><h1>Local access required</h1>
<p>Open ML Workspace using the local address provided by your launcher.</p>
<footer>HTTP 403 · Access restricted</footer></main></html>""",
            status_code=403,
            headers=REJECTION_HEADERS
            | {
                "Vary": "Accept",
                "Content-Security-Policy": (
                    "default-src 'none'; style-src 'unsafe-inline'; "
                    "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
                ),
            },
        )
    headers = REJECTION_HEADERS | ({"Vary": "Accept"} if document else {})
    return JSONResponse({"detail": detail, "code": code}, status_code=403, headers=headers)
