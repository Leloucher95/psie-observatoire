"""Base SQLite : migrations numérotées et enregistrement d'un relevé."""

import sqlite3
from datetime import datetime
from importlib.resources import files
from pathlib import Path

from . import BENIN

MIGRATIONS = files("psie_observatoire") / "migrations"


def connecter(chemin: Path) -> sqlite3.Connection:
    """Ouvre la base (la crée si absente) et applique les migrations manquantes."""
    conn = sqlite3.connect(chemin)
    migrer(conn)
    return conn


def migrer(conn: sqlite3.Connection) -> None:
    """Applique dans l'ordre les migrations NNN_*.sql plus récentes que PRAGMA user_version."""
    actuelle = conn.execute("PRAGMA user_version").fetchone()[0]
    scripts = sorted(
        (f for f in MIGRATIONS.iterdir() if f.name.endswith(".sql")), key=lambda f: f.name
    )
    for script in scripts:
        numero = int(script.name.split("_")[0])
        if numero <= actuelle:
            continue
        try:
            # user_version est dans la transaction : migration appliquée en entier ou pas du tout.
            conn.executescript(
                f"BEGIN;\n{script.read_text('utf-8')}\nPRAGMA user_version = {numero};\nCOMMIT;"
            )
        except Exception:
            conn.rollback()
            raise


def enregistrer(
    conn: sqlite3.Connection,
    moment: datetime,
    statut_http: int | None,
    fichier_brut: str,
    offres: list[dict],
    metiers: list[dict] = (),
) -> None:
    """Ajoute un relevé (même vide), met à jour les offres vues et leurs fiches métier.

    Une seule transaction ; la dernière fiche vue d'un métier remplace la précédente.
    """
    jour = moment.astimezone(BENIN).date().isoformat()
    with conn:
        conn.execute(
            "INSERT INTO releve (effectue_le, statut_http, nb_lignes, fichier_brut)"
            " VALUES (?, ?, ?, ?)",
            (moment.isoformat(timespec="seconds"), statut_http, len(offres), fichier_brut),
        )
        conn.executemany(
            "INSERT OR REPLACE INTO metier (id, code, nom, secteur_code, occupation, resume,"
            " activites, qualifications, capacites, diplome) VALUES (:id, :code, :nom,"
            " :secteur_code, :occupation, :resume, :activites, :qualifications, :capacites,"
            " :diplome)",
            metiers,
        )
        conn.executemany(
            """
            INSERT INTO offre (code, id_psie, poste, diplome_brut, nb_postes, nb_postes_demandes,
                               lieu, date_cloture,
                               publiee_le, metier_code, metier_id, secteur, famille,
                               niveau_diplome, departement, premiere_vue, derniere_vue)
            VALUES (:code, :id_psie, :poste, :diplome_brut, :nb_postes, :nb_postes_demandes,
                    :lieu, :date_cloture,
                    :publiee_le, :metier_code, :metier_id, :secteur, :famille,
                    :niveau_diplome, :departement, :jour, :jour)
            ON CONFLICT (code) DO UPDATE SET
              id_psie = excluded.id_psie,
              poste = excluded.poste,
              diplome_brut = excluded.diplome_brut,
              nb_postes = excluded.nb_postes,
              nb_postes_demandes = excluded.nb_postes_demandes,
              lieu = excluded.lieu,
              date_cloture = excluded.date_cloture,
              publiee_le = excluded.publiee_le,
              metier_code = excluded.metier_code,
              metier_id = excluded.metier_id,
              secteur = excluded.secteur,
              famille = excluded.famille,
              niveau_diplome = excluded.niveau_diplome,
              departement = excluded.departement,
              derniere_vue = excluded.derniere_vue
            """,
            [{**o, "jour": jour} for o in offres],
        )
