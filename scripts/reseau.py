"""Petit client HTTP sur la bibliothèque standard, pour se passer de `requests`.

Juste ce dont la collecte a besoin : une session qui garde ses cookies et ses en-têtes,
des GET (avec paramètres) et des POST de formulaire, réponses compressées comprises.
"""

from __future__ import annotations

import gzip
import http.client
import http.cookiejar
import json
import urllib.error
import urllib.parse
import urllib.request


class ErreurReseau(Exception):
    """Connexion impossible, délai dépassé ou réponse HTTP en erreur."""


class Reponse:
    def __init__(self, url: str, status: int, headers, content: bytes):
        self.url = url
        self.status_code = status
        self.headers = headers
        self.content = content

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.content)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise ErreurReseau(f"HTTP {self.status_code} pour {self.url}")


class Session:
    def __init__(self, headers: dict[str, str] | None = None):
        self.headers = {"Accept-Encoding": "gzip", **(headers or {})}
        cookies = urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        self._opener = urllib.request.build_opener(cookies)

    def get(self, url: str, params: dict | None = None, timeout: float = 60) -> Reponse:
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        return self._envoyer(urllib.request.Request(url, headers=self.headers), timeout)

    def post(self, url: str, data: dict | None = None, timeout: float = 60) -> Reponse:
        corps = urllib.parse.urlencode(data or {}).encode()
        req = urllib.request.Request(url, data=corps, headers=self.headers, method="POST")
        return self._envoyer(req, timeout)

    def _envoyer(self, req: urllib.request.Request, timeout: float) -> Reponse:
        try:
            with self._opener.open(req, timeout=timeout) as r:
                return Reponse(req.full_url, r.status, r.headers, _lire(r))
        except urllib.error.HTTPError as e:
            # Comme requests : une réponse en erreur reste une réponse (voir raise_for_status)
            return Reponse(req.full_url, e.code, e.headers, _lire(e))
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            raise ErreurReseau(f"{req.full_url} : {getattr(e, 'reason', e)}") from e


def _lire(r) -> bytes:
    contenu = r.read()
    if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
        contenu = gzip.decompress(contenu)
    return contenu
