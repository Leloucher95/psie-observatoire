import sqlite3
from pathlib import Path

import pytest

from psie_observatoire.classe import (
    COMMUNES,
    DEPARTEMENTS,
    cle,
    departement_de,
    famille_de,
    niveau_diplome,
)

BASE = Path(__file__).parent.parent / "data" / "psie.sqlite"


def test_cle():
    assert cle("  Hôtellerie – Restauration-Tourisme ") == "hotellerie restauration tourisme"
    assert cle("N'Dali") == "n dali"


@pytest.mark.parametrize(
    ("secteur", "famille"),
    [
        ("Commerce et distribution", "commerce"),
        ("TICs, Multimédia et Services informatiques", "informatique"),
        ("Hôtellerie – Restauration-Tourisme", "hôtellerie-tourisme"),
        ("Hygiène et Assainissement, Nettoyage et services d’entretien", "hygiène-assainissement"),
        (None, "autre"),
        ("Secteur inventé", "autre"),
    ],
)
def test_famille(secteur, famille):
    assert famille_de(secteur) == famille


def test_secteur_inconnu_avertit(capsys):
    assert famille_de("Secteur inventé") == "autre"
    assert "Secteur inventé" in capsys.readouterr().err


def test_tous_les_secteurs_reels_ont_une_famille():
    with sqlite3.connect(BASE) as conn:
        secteurs = [s for (s,) in conn.execute("SELECT DISTINCT secteur FROM offre")]
    assert len(secteurs) >= 16
    assert [s for s in secteurs if famille_de(s) == "autre"] == []


@pytest.mark.parametrize(
    ("texte", "niveau"),
    [
        ("BAC +3 en Action commerciale et domaines connexes", "BAC+3"),
        ("BAC+2/3 en génie informatique ou domaine connexe", "BAC+2"),
        ("BAC+4/5 en ingénierie informatique ou domaine connexe", "BAC+4"),
        ("BAC + 3 au moins en community management, en communication digitale", "BAC+3"),
        ("BAC professionnel en Hôtellerie-restauration, tourisme ou domaines connexes", "BAC"),
        ("BACCALAUREAT toutes séries confondues", "BAC"),
        ("Licence Professionnelle en HSE ou tous domaines connexes", "BAC+3"),
        (
            "Master pro, diplôme d'école de commerce, Diplôme Supérieur de Comptabilité et de "
            "Gestion -DSCG-, ...) en économie, finance, contrôle de gestion, audit",
            "BAC+5",
        ),
        ("Ingénieur (BAC +4/5) en génie énergétique ou domaines connexes", "BAC+4"),
        # Libellé réel de D124768/IAGRO-02 et de D134639/IAGRO-02 (vague du 21/12/2026).
        ("BTS/DUT en industrie alimentaire ou domaine connexe", "BAC+2"),
        ("bts en industrie alimentaire", "BAC+2"),
        ("DTS en génie industriel", "BAC+2"),
        ("Diplôme en produits et débouchés industriels", None),
        ("Formation en tabac et bactériologie", None),
        (None, None),
    ],
)
def test_niveau_diplome(texte, niveau):
    assert niveau_diplome(texte) == niveau


@pytest.mark.parametrize(
    ("lieu", "departement"),
    [
        ("Cotonou, 12eme arrondissement", "Littoral"),
        ("Abomey-Calavi", "Atlantique"),
        ("Godomey", "Atlantique"),
        ("Glo-Djigbé", "Atlantique"),
        ("Parakou, 3eme arrondissement", "Borgou"),
        ("Bohicon II", "Zou"),
        ("Porto-Novo, 5eme arrondissement", "Ouémé"),
        ("Sèmè-Kpodji", "Ouémé"),
        ("Natitingou III", "Atacora"),
        ("Djougou I", "Donga"),
        ("Grand-Popo", "Mono"),
        ("Togba", "Atlantique"),
        ("Azohouè-Aliho", "Atlantique"),
        ("Ayou", "Atlantique"),
        (None, None),
        ("", None),
        ("Village inconnu", None),
    ],
)
def test_departement(lieu, departement):
    assert departement_de(lieu) == departement


def test_table_des_communes():
    assert len(DEPARTEMENTS) == 12
    assert set(COMMUNES.values()) == set(DEPARTEMENTS)
