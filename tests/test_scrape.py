from datetime import UTC, datetime
from urllib.error import URLError

import pytest

from psie_observatoire import scrape


@pytest.mark.parametrize(
    ("status", "headers", "texte", "attendu"),
    [
        (403, {"cf-mitigated": "challenge"}, "", True),
        (503, {}, "<title>Just a moment...</title>", True),
        (403, {}, '<script src="/cdn-cgi/challenge-platform/h/b/cf-chl"></script>', True),
        (200, {"Server": "cloudflare"}, '<div id="app" data-page="{}">', False),
        (500, {}, "Erreur serveur", False),
    ],
)
def test_detection_challenge(status, headers, texte, attendu):
    assert scrape.est_challenge(status, headers, texte) is attendu


def test_trois_tentatives_puis_echec(monkeypatch):
    appels = []

    def injoignable(*_args, **_kwargs):
        appels.append(1)
        raise URLError("timeout")

    monkeypatch.setattr(scrape, "urlopen", injoignable)
    with pytest.raises(scrape.EchecReseau, match="3 tentatives"):
        scrape.telecharger(attendre=lambda _s: None)
    assert len(appels) == 3


def test_nom_du_fichier_brut(tmp_path):
    chemin = scrape.sauver_brut(
        b"<html>", tmp_path / "raw", datetime(2026, 12, 20, 8, 5, tzinfo=UTC)
    )
    assert chemin.name == "2026-12-20-0805.html" and chemin.read_bytes() == b"<html>"
