import pytest
from conftest import OFFRE

from psie_observatoire.normalise import date_iso, lieu, normaliser
from psie_observatoire.parse import ErreurParsing


def test_offre_complete():
    assert normaliser(OFFRE) == {
        "code": "PSIE-001",
        "poste": "Agent commercial",
        "diplome_brut": "BAC",
        "nb_postes": 3,
        "lieu": "Abomey-Calavi",
        "date_cloture": "2026-12-26",
    }


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("26/12/2026", "2026-12-26"),
        ("2/1/2027", "2027-01-02"),
        ("2026-12-26", "2026-12-26"),
        ("2026-12-26T23:59:00.000000Z", "2026-12-26"),
        ("31/02/2026", None),
        ("bientôt", None),
        (None, None),
    ],
)
def test_dates(brut, attendu):
    assert date_iso(brut) == attendu


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("Abomey Calavi", "Abomey-Calavi"),
        ("ABOMEY-CALAVI", "Abomey-Calavi"),
        ("Cotonou", "Cotonou"),
    ],
)
def test_lieux(brut, attendu):
    assert lieu(brut) == attendu


def test_objet_imbrique_et_autres_noms_de_champs():
    offre = {"intitule": "Infirmier", "ville": {"id": 4, "nom": "Parakou"}, "nombre": 2}
    resultat = normaliser(offre)
    assert (resultat["poste"], resultat["lieu"], resultat["nb_postes"]) == (
        "Infirmier",
        "Parakou",
        2,
    )


def test_code_absent_donne_une_empreinte_stable():
    sans_code = {k: v for k, v in OFFRE.items() if k != "code"}
    code = normaliser(sans_code)["code"]
    assert code.startswith("h-") and code == normaliser(dict(sans_code))["code"]
    assert code != normaliser({**sans_code, "lieu": "Cotonou"})["code"]


def test_poste_absent():
    with pytest.raises(ErreurParsing, match="intitulé"):
        normaliser({"code": "X"})
