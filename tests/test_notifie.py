from datetime import UTC, datetime

from psie_observatoire.notifie import _ligne, formater

MAINTENANT = datetime(2026, 12, 21, 12, tzinfo=UTC)
OFFRE = {
    "poste": "Agent commercial",
    "nb_postes": 3,
    "lieu": "Abomey-Calavi",
    "diplome_brut": "BAC +3 en Action commerciale et domaines connexes, avec une expérience",
    "niveau_diplome": "BAC+3",
    "date_cloture": "2026-12-26T17:30+01:00",
}


def test_ligne_avec_niveau():
    assert _ligne(OFFRE, MAINTENANT) == (
        "• Agent commercial · 3 postes · Abomey-Calavi · BAC+3 · clôture 26/12 (J-5)"
    )


def test_ligne_sans_niveau_coupe_le_diplome():
    ligne = _ligne({**OFFRE, "niveau_diplome": None, "nb_postes": 1}, MAINTENANT)
    assert " · 1 poste · " in ligne
    assert f" · {OFFRE['diplome_brut'][:60].rstrip()} · " in ligne
    assert OFFRE["diplome_brut"] not in ligne


def test_petite_vague_pointe_vers_la_liste_des_postes():
    # show-offer/{id} répond « 500 Server Error » aux visiteurs : jamais de lien vers lui.
    offre = {**OFFRE, "code": "D1/COM-01", "id_psie": 1, "secteur": "Commerce et distribution"}
    ((texte, codes),) = formater([offre], MAINTENANT)
    assert codes == ["D1/COM-01"]
    assert "show-offer" not in texte
    assert texte.endswith("https://psie.bj/postes-ouverts\nProjet indépendant, non officiel.")
