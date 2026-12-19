"""Network probing with explicit semantics. Three outcomes only:
  PRESENT  some host returned 200 with >= min_bytes  (a 200 beats any 404 from another host)
  ABSENT   no host returned 200 and at least one answered 404  (single-source claim; calendar.py needs a 2nd source)
  UNKNOWN  everything else: 000/403/429/5xx/truncated. UNKNOWN is never retried into ABSENT and never read as 'holiday'.
Incidents: nsearchives.nseindia.com returned HTTP 000 / curl-92 INTERNAL_ERROR while archives.nseindia.com served the
same file (D-006); a 404 was previously read as 'holiday' (D-005)."""
from __future__ import annotations
import os, subprocess, time
from dataclasses import dataclass
from typing import Callable

Runner = Callable[[str, str | None, int], int]   # url, dst, timeout_s -> http status (0 = transport failure)


@dataclass(frozen=True)
class Probe:
    state: str      # PRESENT | ABSENT | UNKNOWN
    http: int       # status of the deciding answer (0 if none)
    host: str
    detail: str
    tries: int


def curl_runner(url: str, dst: str | None, timeout: int) -> int:
    try:
        r = subprocess.run(["curl", "-s", "-m", str(timeout), "-o", dst or os.devnull, "-w", "%{http_code}", url],
                           capture_output=True, text=True, timeout=timeout + 10)
        return int(r.stdout.strip() or 0)
    except Exception:
        return 0


def probe(path: str, hosts: list[str], *, timeout: int, retries: int, dst: str | None = None, min_bytes: int = 1,
          runner: Runner = curl_runner, sleep: Callable[[float], None] = time.sleep) -> Probe:
    tries, saw404, last = 0, "", (0, "")
    for host in hosts:
        url = f"https://{host}{path}"
        for attempt in range(1 if saw404 else max(1, retries)):   # once a host said 404, other hosts get ONE look (don't burn retries)
            tries += 1
            code = runner(url, dst, timeout)
            if code == 200:
                if dst and (not os.path.exists(dst) or os.path.getsize(dst) < min_bytes):
                    last = (200, host); sleep(0.5 * (attempt + 1)); continue     # truncated body: retry, don't trust
                return Probe("PRESENT", 200, host, "ok", tries)
            if code == 404:
                saw404 = host; break                                              # definitive for this host: no retry
            last = (code, host)
            sleep(min(2.0 * (attempt + 1), 10.0))
    if dst and os.path.exists(dst) and (not saw404):
        try: os.remove(dst)                                                       # never leave a partial file behind
        except OSError: pass
    if saw404:
        return Probe("ABSENT", 404, saw404, "404 from host; needs a second independent source before it means 'closed'", tries)
    return Probe("UNKNOWN", last[0], last[1], f"no usable answer (last http={last[0]})", tries)
