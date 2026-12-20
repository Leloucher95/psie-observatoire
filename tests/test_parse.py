import pytest
from conftest import OFFRE, page_avec

from psie_observatoire.parse import ErreurParsing, expurger, lire_offres, masquer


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


@pytest.mark.parametrize(
    "numero",
    [
        "22966692200",
        "+229 97 12 34 56",
        "+229 01 97 12 34 56",
        "00229 97123456",
        "229-01-97-12-34-56",
        "0197123456",
        "01 97 12 34 56",
        "97 12 34 56",
        "97.12.34.56",
        "97-12-34-56",
    ],
)
def test_telephones_masques(numero):
    assert masquer(f"Appeler le {numero}, merci") == "Appeler le [téléphone retiré], merci"


@pytest.mark.parametrize(
    "texte",
    [
        "2026-03-16 01:09:39",
        "2026-03-20T16:30:00.000000Z",
        "16/03/2026",
        "16-03-2026",
        "10 octobre 2025 18:33",
        "01:09:39",
        "D125081/GCTP-04",
        "GCTP 04",
        "25081",
        "112099659",
        "BAC+2/3",
        "1 000 000 FCFA",
        "8h00-12h30",
        "bf8a2c0009038409d2546d18049c9cc4",
    ],
)
def test_faux_positifs_intacts(texte):
    assert masquer(texte) == texte


def test_nombres_et_cles_intacts():
    assert masquer({"company_id": 22966692200, "97 12 34 56": 1}) == {
        "company_id": 22966692200,
        "97 12 34 56": 1,
    }


def test_expurger_masque_un_telephone_dans_une_offre():
    offre = {**OFFRE, "motivations": "Contact : +229 01 97 12 34 56"}
    (propre,) = lire_offres(expurger(page_avec([offre])))
    assert propre["motivations"] == "Contact : [téléphone retiré]"
    assert propre["published_at"] == OFFRE["published_at"]


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("SIGLE 97123456", "SIGLE [téléphone retiré]"),
        ("ETS +229 01 97 12 34 56", "ETS [téléphone retiré]"),
        ("SOGEC 97-12-34-56-78", "SOGEC [téléphone retiré]"),
        ("SOGEC.COM", "SOGEC.COM"),
        ("E124447", "E124447"),
        ("GEOTECH IT 2021", "GEOTECH IT 2021"),
    ],
)
def test_numeros_longs_masques_dans_nom_et_sigle(brut, attendu):
    entreprise = {"id": 1, "code": "E124447", "name": brut, "sigle": brut}
    offre = {**OFFRE, "company": entreprise, "motivations": "Réf. 12345678"}
    (propre,) = lire_offres(expurger(page_avec([offre])))
    assert propre["company"] == {"id": 1, "code": "E124447", "name": attendu, "sigle": attendu}
    assert propre["motivations"] == "Réf. 12345678"  # les autres champs ne sont pas touchés


def test_expurger_laisse_une_page_illisible_intacte():
    assert expurger("<html>autre chose</html>") == "<html>autre chose</html>"


def test_fixture_sans_coordonnees(page_offres):
    assert "@" not in "".join(str(o["company"]) for o in lire_offres(page_offres))
    assert expurger(page_offres) == page_offres
