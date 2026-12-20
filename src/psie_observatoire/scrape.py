"""Téléchargement de la page psie.bj et sauvegarde du HTML brut."""

import os
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "https://psie.bj/postes-ouverts"
USER_AGENT = os.environ.get(
    "PSIE_USER_AGENT",
    "psie-observatoire/0.1 (+https://github.com/Leloucher95/psie-observatoire)",
)
DELAIS = (0, 30, 120)  # secondes d'attente avant chacune des 3 tentatives


class Bloque(Exception):
    """Cloudflare renvoie un challenge : on s'arrête, aucun contournement."""


class EchecReseau(Exception):
    """Le site n'a pas répondu correctement après toutes les tentatives."""


def est_challenge(status: int, headers, texte: str) -> bool:
    if (headers.get("cf-mitigated") or "").lower() == "challenge":
        return True
    return "<title>Just a moment" in texte or (status in (403, 503) and "cf-chl" in texte)


def telecharger(url: str = URL, delais=DELAIS, attendre=time.sleep) -> tuple[int, bytes]:
    """Renvoie (statut HTTP, corps) d'une réponse 200, sinon lève Bloque ou EchecReseau."""
    erreur = "aucune tentative"
    for attente in delais:
        attendre(attente)
        try:
            with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=30) as r:
                status, headers, corps = r.status, r.headers, r.read()
        except HTTPError as e:
            status, headers, corps = e.code, e.headers, e.read()
        except (URLError, TimeoutError) as e:
            erreur = f"erreur réseau : {e}"
            continue
        if est_challenge(status, headers, corps.decode("utf-8", "replace")):
            raise Bloque(f"HTTP {status}, challenge Cloudflare reçu")
        if status == 200:
            return status, corps
        erreur = f"HTTP {status}"
    raise EchecReseau(f"{url} : échec après {len(delais)} tentatives ({erreur})")


def sauver_brut(corps: bytes, dossier: Path, moment: datetime) -> Path:
    """Écrit data/raw/AAAA-MM-JJ-HHMM.html (heure UTC) et renvoie son chemin."""
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"{moment:%Y-%m-%d-%H%M}.html"
    chemin.write_bytes(corps)
    return chemin
