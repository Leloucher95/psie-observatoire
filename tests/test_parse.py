import pytest
from conftest import OFFRE, page_avec

from psie_observatoire.parse import ErreurParsing, expurger, lire_offres


def test_vraie_page_vide(page_vide):
    assert lire_offres(page_vide) == []


def test_vraie_page_avec_offres(page_offres):
    offres = lire_offres(page_offres)
    assert len(offres) == 86
    assert offres[0]["offer_code"] == "D125081/GCTP-04"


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


def test_expurger_retire_les_coordonnees_et_garde_le_reste():
    page = "<head></head>" + page_avec([OFFRE]) + "<footer></footer>"
    propre = expurger(page)
    assert "contact@exemple.bj" not in propre and "22900000000" not in propre
    assert propre.startswith("<head></head>") and propre.endswith("<footer></footer>")
    (offre,) = lire_offres(propre)
    assert offre["company"] == {"id": 9, "name": "Exemple SARL"}
    assert offre["work"] == OFFRE["work"]


def test_expurger_retire_un_email_saisi_ailleurs():
    offre = {
        **OFFRE,
        "company": {"id": 9, "sigle": "pdg.exemple@yahoo.fr"},
        "motivations": "Écrire à rh@exemple.co.bj ou passer au bureau",
    }
    (propre,) = lire_offres(expurger(page_avec([offre])))
    assert propre["company"]["sigle"] == "[e-mail retiré]"
    assert propre["motivations"] == "Écrire à [e-mail retiré] ou passer au bureau"


def test_expurger_laisse_une_page_illisible_intacte():
    assert expurger("<html>autre chose</html>") == "<html>autre chose</html>"


def test_fixture_sans_coordonnees(page_offres):
    assert "@" not in "".join(str(o["company"]) for o in lire_offres(page_offres))
    assert expurger(page_offres) == page_offres
