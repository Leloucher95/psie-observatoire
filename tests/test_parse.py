import pytest
from conftest import OFFRE, page_avec

from psie_observatoire.parse import ErreurParsing, lire_offres


def test_vraie_page_vide(page_vide):
    assert lire_offres(page_vide) == []


def test_plusieurs_offres():
    assert lire_offres(page_avec([OFFRE, {**OFFRE, "code": "PSIE-002"}]))[1]["code"] == "PSIE-002"


def test_forme_paginee_sur_une_page():
    assert lire_offres(page_avec({"data": [OFFRE], "next_page_url": None})) == [OFFRE]


def test_pagination_refusee():
    with pytest.raises(ErreurParsing, match="paginées"):
        lire_offres(page_avec({"data": [OFFRE], "next_page_url": "https://psie.bj/?page=2"}))


@pytest.mark.parametrize(
    "page",
    [
        "<html><title>Just a moment...</title></html>",
        '<div data-page="{pas du json"></div>',
        '<div data-page="{&quot;props&quot;: {}}"></div>',
        page_avec("texte"),
    ],
)
def test_page_inattendue(page):
    with pytest.raises(ErreurParsing):
        lire_offres(page)
