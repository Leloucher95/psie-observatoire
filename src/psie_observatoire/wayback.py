"""Import des anciennes vagues depuis la Wayback Machine (archive.org), poliment.

- une requête à la fois, PAUSE secondes entre deux (10 par minute, sous la limite d'archive.org) ;
- 429/503 : on attend Retry-After (ou 1, 2, 4 min) ; après ESSAIS refus de suite, on arrête tout ;
- chaque copie téléchargée est gardée dans le cache : une reprise ne retélécharge rien ;
- seules les copies avec des offres lisibles sont écrites dans data/raw/, déjà expurgées.
"""

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .normalise import normaliser
from .parse import ErreurParsing, expurger, lire_offres
from .scrape import USER_AGENT

CDX = "https://web.archive.org/cdx/search/cdx"
PAUSE = 6
ESSAIS = 3


class Refus(Exception):
    """archive.org refuse ou ne répond plus : on s'arrête au lieu d'insister."""


class Client:
    def __init__(self, attendre=time.sleep, ouvrir=urlopen):
        self.attendre, self.ouvrir, self.premier = attendre, ouvrir, True

    def get(self, url: str) -> bytes:
        for essai in range(ESSAIS):
            if not self.premier:
                self.attendre(PAUSE)
            self.premier = False
            try:
                with self.ouvrir(
                    Request(url, headers={"User-Agent": USER_AGENT}), timeout=120
                ) as r:
                    return r.read()
            except HTTPError as e:
                if e.code not in (429, 503):
                    raise
                delai = e.headers.get("Retry-After", "")
                attente = int(delai) if delai.isdigit() else 60 * 2**essai
            except (URLError, TimeoutError):
                attente = 60 * 2**essai
            print(f"  archive.org occupé, nouvel essai dans {attente} s")
            self.attendre(attente)
        raise Refus(f"{url} : {ESSAIS} refus de suite, import arrêté (relancer plus tard)")


def lister(client: Client, url: str = "psie.bj/postes-ouverts") -> list[tuple[str, str]]:
    """(timestamp, url d'origine) des copies 200 au contenu distinct, des plus anciennes aux
    plus récentes."""
    requete = {
        "url": url,
        "matchType": "prefix",
        "output": "json",
        "fl": "timestamp,original",
        "filter": "statuscode:200",
        "collapse": "digest",
    }
    lignes = json.loads(client.get(f"{CDX}?{urlencode(requete)}") or b"[]")
    return [(ts, original) for ts, original in lignes[1:]]


def importer(dossier_brut: Path, cache: Path, client: Client | None = None) -> list[Path]:
    """Écrit dans data/raw/ les copies avec des offres ; renvoie les fichiers ajoutés."""
    client = client or Client()
    cache.mkdir(parents=True, exist_ok=True)
    dossier_brut.mkdir(parents=True, exist_ok=True)
    ajoutes = []
    copies = lister(client)
    print(f"{len(copies)} copie(s) distincte(s) sur archive.org")
    for ts, original in copies:
        moment = datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=UTC)
        cible = dossier_brut / f"{moment:%Y-%m-%d-%H%M}.html"
        en_cache = cache / f"{ts}.html"
        if cible.exists():
            continue
        if not en_cache.exists():
            # id_ : octets d'origine, sans la barre et les liens réécrits de la Wayback Machine
            try:
                corps = client.get(f"https://web.archive.org/web/{ts}id_/{original}")
            except HTTPError as e:
                print(f"  {ts} ignorée : HTTP {e.code}")
                continue
            en_cache.write_bytes(corps)
        page = expurger(en_cache.read_bytes().decode("utf-8", "replace"))
        try:
            offres = [normaliser(o) for o in lire_offres(page)]
        except ErreurParsing as e:
            print(f"  {ts} ignorée : {e}")
            continue
        if not offres:
            continue
        cible.write_text(page, "utf-8", newline="")
        ajoutes.append(cible)
        print(f"  {ts} : {len(offres)} offre(s) -> {cible.as_posix()}")
    return ajoutes
