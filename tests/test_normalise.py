import pytest
from conftest import OFFRE

from psie_observatoire.normalise import horodatage, lieu, normaliser
from psie_observatoire.parse import ErreurParsing, lire_offres


def test_offre_synthetique():
    assert normaliser(OFFRE) == {
        "code": "D100001/COM-01",
        "id_psie": 1,
        "poste": "Agent commercial",
        "diplome_brut": "BAC",
        "nb_postes": 3,
        "lieu": "Abomey-Calavi",
        "date_cloture": "2026-12-26T17:30+01:00",
        "publiee_le": "2026-12-22T09:00+01:00",
        "metier_code": "COM 01",
        "secteur": "Commerce et distribution",
        "famille": "commerce",
        "niveau_diplome": "BAC",
        "departement": "Atlantique",
    }


def test_vraie_offre(page_offres):
    assert normaliser(lire_offres(page_offres)[0]) == {
        "code": "D125081/GCTP-04",
        "id_psie": 25081,
        "poste": "Responsable systèmes d'information géographique",
        "diplome_brut": "Master (BAC+5) Système d’Information Géographique",
        "nb_postes": 1,
        "lieu": "Parakou, 1er arrondissement",
        "date_cloture": "2026-03-20T17:30+01:00",
        "publiee_le": "2026-03-16T01:09+01:00",
        "metier_code": "GCTP 04",
        "secteur": "Génie Civil et Travaux Publics",
        "famille": "BTP",
        "niveau_diplome": "BAC+5",
        "departement": "Borgou",
    }


def test_toutes_les_vraies_offres_sont_completes(page_offres):
    offres = [normaliser(o) for o in lire_offres(page_offres)]
    assert len({o["code"] for o in offres}) == 86
    champs = ("poste", "nb_postes", "lieu", "date_cloture", "publiee_le", "secteur", "famille")
    for champ in (*champs, "niveau_diplome"):
        assert all(o[champ] for o in offres), champ


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("2026-03-20T16:30:00.000000Z", "2026-03-20T17:30+01:00"),
        ("2026-03-20T23:30:00Z", "2026-03-21T00:30+01:00"),
        ("2026-03-16 01:09:39", "2026-03-16T01:09+01:00"),
        ("26/12/2026", "2026-12-26"),
        ("2026-12-26", "2026-12-26"),
        ("31/02/2026", None),
        ("bientôt", None),
        (None, None),
    ],
)
def test_horodatage(brut, attendu):
    assert horodatage(brut) == attendu


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("Abomey Calavi", "Abomey-Calavi"),
        ("ABOMEY-CALAVI", "Abomey-Calavi"),
        ("Cotonou, 12eme arrondissement", "Cotonou, 12eme arrondissement"),
    ],
)
def test_lieux(brut, attendu):
    assert lieu(brut) == attendu


def test_titre_prioritaire_sur_le_metier():
    assert normaliser({**OFFRE, "title": "Commercial terrain"})["poste"] == "Commercial terrain"


def test_code_absent_donne_une_empreinte_stable():
    sans_code = {**OFFRE, "offer_code": None}
    code = normaliser(sans_code)["code"]
    assert code.startswith("h-") and code == normaliser(dict(sans_code))["code"]
    assert code != normaliser({**sans_code, "location": {"display_name": "Cotonou"}})["code"]


def test_poste_absent():
    with pytest.raises(ErreurParsing, match="intitulé"):
        normaliser({"offer_code": "X", "work": None})
