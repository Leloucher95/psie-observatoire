from datetime import UTC, datetime

from conftest import OFFRE as OFFRE_BRUTE

from psie_observatoire.db import MIGRATIONS, connecter, enregistrer
from psie_observatoire.normalise import normaliser

DERNIERE = max(int(f.name.split("_")[0]) for f in MIGRATIONS.iterdir() if f.name.endswith(".sql"))
OFFRE = normaliser(OFFRE_BRUTE)


def test_migrations_appliquees_une_seule_fois(tmp_path):
    base = tmp_path / "psie.sqlite"
    with connecter(base) as conn:
        enregistrer(conn, datetime(2026, 12, 20, 8, tzinfo=UTC), 200, "data/raw/x.html", [])
    conn.close()
    conn = connecter(base)  # rouvrir ne recrée rien et ne rejoue aucune migration
    assert conn.execute("PRAGMA user_version").fetchone()[0] == DERNIERE == 4
    assert conn.execute("SELECT nb_lignes, fichier_brut FROM releve").fetchall() == [
        (0, "data/raw/x.html")
    ]
    conn.close()


def test_premiere_vue_gardee_derniere_vue_avancee(tmp_path):
    conn = connecter(tmp_path / "psie.sqlite")
    # 23:30 UTC le 20 = 00:30 le 21 au Bénin
    enregistrer(conn, datetime(2026, 12, 20, 23, 30, tzinfo=UTC), 200, "a.html", [OFFRE])
    enregistrer(
        conn, datetime(2026, 12, 22, 8, tzinfo=UTC), 200, "b.html", [{**OFFRE, "nb_postes": 2}]
    )
    assert conn.execute(
        "SELECT premiere_vue, derniere_vue, nb_postes, nb_postes_demandes, secteur FROM offre"
    ).fetchall() == [("2026-12-21", "2026-12-22", 2, 3, "Commerce et distribution")]
    conn.close()
