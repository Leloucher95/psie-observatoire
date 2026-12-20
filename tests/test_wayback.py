import io
import json
from email.message import Message
from urllib.error import HTTPError

import pytest
from conftest import OFFRE, page_avec

from psie_observatoire import wayback

CDX = [
    ["timestamp", "original"],
    ["20260316120000", "https://psie.bj/postes-ouverts"],
    ["20260401080000", "https://psie.bj/postes-ouverts?fbclid=x"],
    ["20260501080000", "https://psie.bj/postes-ouverts/"],
]
PAGES = {
    "20260316120000": page_avec([OFFRE]),
    "20260401080000": page_avec([]),
    "20260501080000": "<html>ancienne mise en page</html>",
}


def erreur(code, retry_after=None):
    entetes = Message()
    if retry_after:
        entetes["Retry-After"] = retry_after
    return HTTPError("https://web.archive.org", code, "occupé", entetes, io.BytesIO())


class FauxArchive:
    def __init__(self, refus=()):
        self.urls, self.refus, self.attentes = [], list(refus), []

    def ouvrir(self, requete, timeout):
        self.urls.append(requete.full_url)
        if self.refus:
            raise self.refus.pop(0)
        if "cdx" in requete.full_url:
            return io.BytesIO(json.dumps(CDX).encode())
        ts = requete.full_url.split("/web/")[1][:14]
        return io.BytesIO(PAGES[ts].encode())

    def client(self):
        return wayback.Client(attendre=self.attentes.append, ouvrir=self.ouvrir)


def test_import_garde_les_vagues_lisibles_et_expurgees(tmp_path):
    archive = FauxArchive()
    ajoutes = wayback.importer(tmp_path / "raw", tmp_path / "cache", archive.client())

    assert [f.name for f in ajoutes] == ["2026-03-16-1200.html"]
    assert "contact@exemple.bj" not in ajoutes[0].read_text("utf-8")
    assert len(list((tmp_path / "cache").iterdir())) == 3  # les copies vides restent en cache
    assert archive.attentes == [wayback.PAUSE] * 3  # une pause avant chaque requête sauf la 1re
    assert "id_/https://psie.bj/postes-ouverts" in archive.urls[1]


def test_reprise_sans_retelecharger(tmp_path):
    wayback.importer(tmp_path / "raw", tmp_path / "cache", FauxArchive().client())
    archive = FauxArchive()
    assert wayback.importer(tmp_path / "raw", tmp_path / "cache", archive.client()) == []
    assert len(archive.urls) == 1  # seule la liste CDX est redemandée


def test_retry_after_respecte():
    archive = FauxArchive(refus=[erreur(429, "7")])
    assert wayback.lister(archive.client())[0][0] == "20260316120000"
    assert archive.attentes == [7, wayback.PAUSE]


def test_arret_apres_trois_refus():
    archive = FauxArchive(refus=[erreur(503)] * 3)
    with pytest.raises(wayback.Refus):
        wayback.lister(archive.client())
    assert len(archive.urls) == 3
