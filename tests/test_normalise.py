import pytest
from conftest import OFFRE

from psie_observatoire.normalise import elements, fiche_metier, horodatage, lieu, normaliser
from psie_observatoire.parse import ErreurParsing, lire_offres


def test_offre_synthetique():
    assert normaliser(OFFRE) == {
        "code": "D100001/COM-01",
        "id_psie": 1,
        "poste": "Agent commercial",
        "diplome_brut": "BAC",
        "nb_postes": 3,
        "nb_postes_demandes": 3,
        "lieu": "Abomey-Calavi",
        "date_cloture": "2026-12-26T17:30+01:00",
        "publiee_le": "2026-12-22T09:00+01:00",
        "metier_id": 7,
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
        "nb_postes_demandes": 1,
        "lieu": "Parakou, 1er arrondissement",
        "date_cloture": "2026-03-20T17:30+01:00",
        "publiee_le": "2026-03-16T01:09+01:00",
        "metier_id": 512,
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


def test_fiche_metier():
    assert fiche_metier(OFFRE) == {
        "id": 7,
        "code": "COM 01",
        "nom": "Agent commercial",
        "secteur_code": "ACOM",
        "occupation": "Métier Technicien en action commerciale",
        "resume": "Vend les produits de l'entreprise.",
        "activites": '["Prospecter des clients", "Présenter les produits"]',
        "qualifications": "Techniques de vente\n;Négociation",
        "capacites": '["Rigueur", "Sens du contact"]',
        "diplome": "BAC",
    }
    assert fiche_metier({**OFFRE, "work": None}) is None
    assert fiche_metier({**OFFRE, "work": {"name": "Sans identifiant"}}) is None


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        (
            "Rigueur ;Sens du travail en équipe;Flexible",
            ["Rigueur", "Sens du travail en équipe", "Flexible"],
        ),
        ("Planifier\n;Contrôler la\nréception\n;", ["Planifier", "Contrôler la réception"]),
        ("Rigueur\nMéthode\n", ["Rigueur", "Méthode"]),  # quelques fiches n'ont pas de « ; »
        ("Autonomie", ["Autonomie"]),
        (None, []),
    ],
)
def test_elements(texte, attendu):
    assert elements(texte) == attendu


def test_metiers_de_la_vraie_page_de_decembre(page_decembre):
    brutes = lire_offres(page_decembre)
    metiers = {m["id"]: m for o in brutes if (m := fiche_metier(o))}
    assert (len(brutes), len(metiers)) == (26, 18)
    assert all(m["nom"] and m["code"] and m["secteur_code"] for m in metiers.values())
    assert all(normaliser(o)["metier_id"] in metiers for o in brutes)


def test_nb_postes_est_le_nombre_approuve(page_decembre):
    """La liste publique de psie.bj affiche le nombre approuvé ; la fiche, le nombre demandé."""
    offres = {o["code"]: o for o in map(normaliser, lire_offres(page_decembre))}
    codes = (
        "D132846/IAGRO-01",
        "D131070/IAGRO-01",
        "D124768/IAGRO-02",
        "D134468/ACOM-01",
        "D134584/C-G-03",
    )
    assert [(offres[c]["nb_postes"], offres[c]["nb_postes_demandes"]) for c in codes] == [
        (1, 2)
    ] * 5
    differents = [c for c, o in offres.items() if o["nb_postes"] != o["nb_postes_demandes"]]
    assert sorted(differents) == sorted(codes)


@pytest.mark.parametrize("approuve", [None, "", "  "])
def test_nb_postes_repli_sur_le_nombre_demande(approuve):
    offre = normaliser({**OFFRE, "number_of_position_approved": approuve})
    assert (offre["nb_postes"], offre["nb_postes_demandes"]) == (3, 3)


def test_nb_postes_approuve_prioritaire():
    offre = normaliser({**OFFRE, "number_of_position_approved": "1"})
    assert (offre["nb_postes"], offre["nb_postes_demandes"]) == (1, 3)
