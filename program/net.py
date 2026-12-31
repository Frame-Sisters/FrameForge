"""The program's own HTTPS requests (urllib), so that a stale Windows certificate list does not stop a download.

Python checks a server's certificate against the certificates Windows holds. On some PCs that list has an expired copy of
a certificate, or lacks a root Windows has not fetched yet, and a healthy server is refused ("certificate has expired",
"unable to get local issuer certificate"). pip and huggingface_hub do not meet this: they bring a list of their own.

So a request that fails the check is asked once more against certifi's list, the one huggingface_hub and yt-dlp use and
which is in the program's environment anyway. The certificate is always checked; a server that passes neither list is
refused with Untrusted, whose text tells the person what to look at.

FrameSearch/net.py is the same file: change both.
"""
from __future__ import annotations

import ssl
import threading
import urllib.error
import urllib.parse
import urllib.request

# {0} the site, {1} what the check said. In studio/words.py (OUTSIDE), the words files and installer/setup.py (CHILD_LINES).
MESSAGE = ("{0}의 보안 연결(인증서)을 확인하지 못해 받지 않았습니다. PC의 날짜와 시간이 맞는지 확인하고, Windows 업데이트를 한 뒤 다시 해 주세요. "
           "백신이나 회사 보안 프로그램이 인터넷 연결을 검사하고 있으면 그 기능이 원인일 수 있습니다. ({1})")


class Untrusted(OSError):
    """No list of certificates vouches for the server. Never raised for a lost connection."""

    def __init__(self, host, reason):
        super().__init__(MESSAGE.format(host, reason))
        self.host, self.reason = host, reason


def windows_list():
    return ssl.create_default_context()


def bundled_list():
    import certifi
    return ssl.create_default_context(cafile=certifi.where())   # with cafile given, the list of Windows is not read


LISTS = [windows_list, bundled_list]
made, good, lock = {}, [0], threading.Lock()


def context(number):
    with lock:
        if number not in made:
            try:
                made[number] = LISTS[number]()
            except (ImportError, OSError, ssl.SSLError):
                made[number] = None   # no certifi here: only the list of Windows counts
        return made[number]


def refusal(problem):
    """The failed certificate check behind an error of urllib, or None if it failed for another reason."""
    reason = getattr(problem, "reason", problem)
    return reason if isinstance(reason, ssl.SSLCertVerificationError) else None


def urlopen(request, timeout=None):
    """urllib.request.urlopen, checked against the list that worked last, then against the others."""
    address = request.full_url if isinstance(request, urllib.request.Request) else request
    how = {} if timeout is None else {"timeout": timeout}
    first, failed = good[0], None
    for number in [first, *(n for n in range(len(LISTS)) if n != first)]:
        checked = context(number)
        if checked is None:
            continue
        try:
            reply = urllib.request.urlopen(request, context=checked, **how)
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, ssl.SSLCertVerificationError) as problem:
            failed = failed or refusal(problem)
            if refusal(problem) is None:
                raise
            continue
        good[0] = number
        return reply
    raise Untrusted(urllib.parse.urlsplit(address).hostname or address, getattr(failed, "verify_message", None) or str(failed))
