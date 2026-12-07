"""Site reachability tester matching Windows NetUnblock's Test sites check."""
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, List, Optional, Tuple

from .modes import TEST_URLS


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def test_sites(callback: Optional[Callable[[str], None]] = None) -> List[Tuple[str, str, int]]:
    """Test reachability of TEST_URLS without following redirects."""
    opener = urllib.request.build_opener(_NoRedirect())
    results: List[Tuple[str, str, int]] = []
    for url in TEST_URLS:
        host = urllib.parse.urlparse(url).hostname or url
        t0 = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 NetUnblock"})
        try:
            with opener.open(req, timeout=8) as resp:
                status = f"OK ({resp.status})"
        except urllib.error.HTTPError as ex:
            status = f"OK ({ex.code})"
        except Exception as ex:
            reason = getattr(ex, "reason", ex)
            status = f"BLOCKED ({reason})"
        ms = int((time.monotonic() - t0) * 1000)
        results.append((host, status, ms))
        if callback:
            callback(f"{host:<28} {status}  {ms} ms")
    return results
