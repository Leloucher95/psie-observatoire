import json
import re
import shutil
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from conftest import FIXTURES, OFFRE

from psie_observatoire.db import connecter, enregistrer
from psie_observatoire.export import exporter
from psie_observatoire.normalise import fiche_metier, normaliser
from psie_observatoire.parse import EMAIL, LONG_NUMERO, TELEPHONE, lire_offres

RACINE = Path(__file__).parents[1]
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")  # « 2026-12-20 » a 8 chiffres sans être un numéro
MAINTENANT = datetime(2026, 12, 21, 18, tzinfo=UTC)  # 19 h au Bénin
METIER = fiche_metier(OFFRE)
CLES_OFFRE = {
    "code",
    "poste",
    "metier_id",
    "metier_code",
    "famille",
    "secteur",
    "niveau",
    "diplome",
    "postes",
    "lieu",
    "departement",
    "publiee_le",
    "cloture_le",
}


def offre(code: str, cloture: str | None = "2026-12-26T17:30+01:00", **champs) -> dict:
    return {**normaliser(OFFRE), "code": code, "date_cloture": cloture, **champs}


def base_avec(tmp_path: Path, offres: list[dict], metiers=(METIER,)) -> Path:
    base = tmp_path / "psie.sqlite"
    with closing(connecter(base)) as conn:
        enregistrer(conn, MAINTENANT, 200, "data/raw/x.html", offres, list(metiers))
    return base


def exporte(tmp_path: Path, base: Path) -> tuple[Path, dict]:
    sortie = tmp_path / "site" / "data"
    return sortie, exporter(base, sortie, MAINTENANT)


def lire(sortie: Path, nom: str):
    return json.loads((sortie / f"{nom}.json").read_text("utf-8"))


def copie_vraie_base(tmp_path: Path) -> Path:
    return Path(shutil.copy(RACINE / "data" / "psie.sqlite", tmp_path / "psie.sqlite"))


def test_offres_ouvertes_et_dernieres_closes(tmp_path):
    anciennes = [offre(f"V{j:02}", f"2026-05-{j:02}T17:30+01:00") for j in range(1, 18)]
    base = base_avec(
        tmp_path,
        [
            offre("B", "2026-12-26T17:30+01:00"),
            offre("A", "2026-12-23T17:30+01:00"),
            offre("A2", "2026-12-23T17:30+01:00"),
            offre("C", "2026-12-21T17:30+01:00"),  # ce jour à 16 h 30 UTC : close à 18 h UTC
            offre("SANS-DATE", None),
            *anciennes,
        ],
    )
    sortie, compte = exporte(tmp_path, base)
    codes = [o["code"] for o in lire(sortie, "offres")["offres"]]
    assert codes == [f"V{j:02}" for j in range(4, 18)] + ["C", "A", "A2", "B"]
    assert compte == {"offres": 18, "ouvertes": 3, "metiers": 1}
    meta = lire(sortie, "meta")
    assert meta["nb_ouvertes"] == 3
    assert meta["postes_ouverts"] == 9


def test_postes_est_le_nombre_approuve(tmp_path):
    approuvee = normaliser({**OFFRE, "number_of_position_approved": "1"})
    base = base_avec(tmp_path, [{**approuvee, "code": "A"}])
    sortie, _ = exporte(tmp_path, base)
    [exportee] = lire(sortie, "offres")["offres"]
    assert set(exportee) == CLES_OFFRE  # ni nb_postes_demandes, ni lien par offre
    assert exportee["postes"] == 1
    assert lire(sortie, "meta")["postes_ouverts"] == 1
    assert lire(sortie, "stats")["total"] == {"offres": 1, "postes": 1}


def test_metiers_seulement_ceux_des_offres_exportees(tmp_path):
    autre = {**METIER, "id": 8, "code": "COM 02", "nom": "Caissier"}
    base = base_avec(tmp_path, [offre("A")], metiers=(METIER, autre))
    sortie, _ = exporte(tmp_path, base)
    assert lire(sortie, "metiers") == {
        "7": {
            "nom": "Agent commercial",
            "code": "COM 01",
            "secteur_code": "ACOM",
            "occupation": "Métier Technicien en action commerciale",
            "diplome": "BAC",
            "resume": "Vend les produits de l'entreprise.",
            "capacites": ["Rigueur", "Sens du contact"],
            "activites": ["Prospecter des clients", "Présenter les produits"],
        }
    }


def test_resume_tronque_et_cinq_activites(tmp_path):
    long = "Le technicien " + "contrôle les installations, " * 20
    activites = json.dumps([f"Activité {i}" for i in range(1, 9)], ensure_ascii=False)
    base = base_avec(
        tmp_path, [offre("A")], metiers=({**METIER, "resume": long, "activites": activites},)
    )
    sortie, _ = exporte(tmp_path, base)
    fiche = lire(sortie, "metiers")["7"]
    resume = fiche["resume"]
    assert len(long) > 400 and len(resume) <= 400
    coupe = resume[:-1]
    assert resume.endswith("…") and long.startswith(coupe)
    assert long[len(coupe)] in " ,"  # coupé entre deux mots
    assert fiche["activites"] == [f"Activité {i}" for i in range(1, 6)]


def test_stats_regroupements_et_non_precise(tmp_path):
    base = base_avec(
        tmp_path,
        [
            offre("A", lieu="Cotonou, 5eme arrondissement", poste="Agent commercial"),
            offre("B", lieu="Cotonou, 12eme arrondissement", poste="Agent commercial"),
            offre("C", lieu=None, departement=None, niveau_diplome=None, poste="Vendeur"),
            offre("D", metier_code=None, nb_postes=None),
            *(offre(f"V{i}", lieu=f"Ville {i:02}") for i in range(1, 18)),
        ],
    )
    sortie, _ = exporte(tmp_path, base)
    stats = lire(sortie, "stats")
    assert stats["total"] == {"offres": 21, "postes": 60}
    assert stats["par_commune"][:3] == [
        {"nom": "Cotonou", "offres": 2, "postes": 6},
        {"nom": "Abomey-Calavi", "offres": 1, "postes": 0},
        {"nom": "Non précisé", "offres": 1, "postes": 3},
    ]
    assert len(stats["par_commune"]) == 15
    assert stats["par_metier"] == [
        {"nom": "Agent commercial", "offres": 20, "postes": 60},
        {"nom": "Non précisé", "offres": 1, "postes": 0},
    ]
    assert stats["par_departement"] == [
        {"nom": "Atlantique", "offres": 20, "postes": 57},
        {"nom": "Non précisé", "offres": 1, "postes": 3},
    ]
    assert stats["par_niveau"][-1] == {"nom": "Non précisé", "offres": 1, "postes": 3}
    assert stats["par_famille"] == [{"nom": "commerce", "offres": 21, "postes": 60}]


def test_par_mois_fiable(tmp_path):
    base = base_avec(
        tmp_path,
        [
            offre("A", publiee_le="2025-09-02T10:00+01:00"),
            offre("B", publiee_le="2026-03-17T10:00+01:00"),
            offre("C", publiee_le="2026-03-20T10:00+01:00"),
            offre("D", publiee_le="2026-12-21T15:49+01:00"),
        ],
    )
    sortie, _ = exporte(tmp_path, base)
    assert lire(sortie, "stats")["par_mois"] == [  # aucun mois vide entre deux vagues
        {"mois": "2025-09", "offres": 1, "postes": 3, "fiable": False},
        {"mois": "2026-03", "offres": 2, "postes": 6, "fiable": False},
        {"mois": "2026-12", "offres": 1, "postes": 3, "fiable": True},
    ]
    assert lire(sortie, "meta") == {
        "dernier_releve": "2026-12-21T18:00:00+00:00",
        "derniere_publication": "2026-12-21T15:49+01:00",
        "debut_releves_directs": "2026-12-20",
        "nb_ouvertes": 4,
        "postes_ouverts": 12,
    }


def test_export_deterministe(tmp_path):
    base = copie_vraie_base(tmp_path)
    premier = exporter(base, tmp_path / "un", MAINTENANT)
    second = exporter(base, tmp_path / "deux", MAINTENANT)
    assert premier == second
    for nom in ("offres", "metiers", "stats", "meta"):
        octets = (tmp_path / "un" / f"{nom}.json").read_bytes()
        assert octets == (tmp_path / "deux" / f"{nom}.json").read_bytes()
        assert octets.endswith(b"}\n") and b"\r" not in octets
        assert "é".encode() in octets or nom == "meta"  # UTF-8, pas de \u00e9


def _textes(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for v in x:
            yield from _textes(v)
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _textes(v)


def test_aucune_coordonnee_ni_entreprise(tmp_path):
    sortie, compte = exporte(tmp_path, copie_vraie_base(tmp_path))
    assert compte["offres"] > 0
    entreprises = {
        o["company"][k].strip().lower()
        for page in ("offres-2026-12-21.html", "offres-2026-03-17.html")
        for o in lire_offres((FIXTURES / page).read_text("utf-8"))
        for k in ("name", "sigle")
        if len((o.get("company") or {}).get(k) or "") >= 6
    }
    for nom in ("offres", "metiers", "stats", "meta"):
        textes = list(_textes(lire(sortie, nom)))
        assert not any(EMAIL.search(t) for t in textes), nom
        assert not any(TELEPHONE.search(t) for t in textes), nom
        assert not any(LONG_NUMERO.search(t) for t in textes if not DATE.match(t)), nom
        assert not any("company" in t.lower() for t in textes), nom
        assert not any(e in t.lower() for t in textes for e in entreprises), nom


def test_base_vide(tmp_path):
    sortie, compte = exporte(tmp_path, tmp_path / "vide.sqlite")
    assert compte == {"offres": 0, "ouvertes": 0, "metiers": 0}
    assert lire(sortie, "offres") == {"offres": []}
    assert lire(sortie, "metiers") == {}
    stats = lire(sortie, "stats")
    assert stats["total"] == {"offres": 0, "postes": 0}
    assert all(stats[k] == [] for k in stats if k.startswith("par_"))
    assert lire(sortie, "meta") == {
        "dernier_releve": None,
        "derniere_publication": None,
        "debut_releves_directs": "2026-12-20",
        "nb_ouvertes": 0,
        "postes_ouverts": 0,
    }


def test_cloture_sans_heure_ouverte_jusqu_au_soir(tmp_path):
    base = base_avec(tmp_path, [offre("AUJOURDHUI", "2026-12-21"), offre("HIER", "2026-12-20")])
    sortie, compte = exporte(tmp_path, base)  # 19 h au Bénin le 21
    assert compte["ouvertes"] == 1
    assert [(o["code"], o["cloture_le"]) for o in lire(sortie, "offres")["offres"]] == [
        ("HIER", "2026-12-20T23:59+01:00"),
        ("AUJOURDHUI", "2026-12-21T23:59+01:00"),  # heure explicite : le navigateur lit bien
    ]
