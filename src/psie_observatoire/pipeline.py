"""Enchaînement des étapes : relevé du jour (run) et reconstruction depuis data/raw (reprocess)."""

import os
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from .db import connecter, enregistrer
from .normalise import fiche_metier, normaliser
from .notifie import notifiees
from .parse import ErreurParsing, expurger, lire_offres
from .scrape import sauver_brut, telecharger


def offres_de(html: str) -> tuple[list[dict], list[dict]]:
    """Offres normalisées et fiches métier (une par offre qui en porte une) d'une page."""
    brutes = lire_offres(html)
    return [normaliser(o) for o in brutes], [m for o in brutes if (m := fiche_metier(o))]


def executer(base: Path, dossier_brut: Path, quarantaine: Path | None = None) -> int:
    """Télécharge, lit, garde le HTML brut expurgé, puis enregistre le relevé.

    Une page illisible ou de forme inattendue n'entre pas dans data/raw/ (donc jamais commitée) :
    elle va dans data/quarantaine/ (ignoré par git) et le run échoue.
    """
    moment = datetime.now(UTC)
    statut, corps = telecharger()
    page = expurger(corps.decode("utf-8", "replace"))
    try:
        offres, metiers = offres_de(page)
    except ErreurParsing as e:
        dossier = quarantaine or dossier_brut.parent / "quarantaine"
        chemin = sauver_brut(page.encode("utf-8"), dossier, moment)
        raise ErreurParsing(f"{e} ; page mise en quarantaine : {chemin.as_posix()}") from e
    fichier = sauver_brut(page.encode("utf-8"), dossier_brut, moment)
    print(f"HTML brut : {fichier.as_posix()}")
    with closing(connecter(base)) as conn:
        enregistrer(conn, moment, statut, fichier.as_posix(), offres, metiers)
    return len(offres)


def reconstruire(base: Path, dossier_brut: Path) -> int:
    """Reconstruit la base depuis tous les fichiers bruts, dans une base temporaire.

    N'envoie jamais de notification. data/psie.sqlite n'est remplacée que si tout a réussi ;
    notifiee_le et le cache classification, qui ne viennent pas du HTML, sont repris de
    l'ancienne base pour ne pas renotifier ; famille, niveau_diplome et departement sont
    recalculés par les règles de classe.py. notifiee_le est aussi repris de
    notifiees.txt (à côté de la base), qui survit à un conflit sur la base.
    """
    temporaire = base.with_name(base.name + ".tmp")
    temporaire.unlink(missing_ok=True)
    fichiers = sorted(dossier_brut.glob("*.html"))
    if not fichiers:  # sinon une base vide remplacerait l'archive
        raise FileNotFoundError(f"aucun fichier brut dans {dossier_brut.as_posix()}")
    try:
        with closing(connecter(temporaire)) as conn:
            for fichier in fichiers:
                moment = datetime.strptime(fichier.stem, "%Y-%m-%d-%H%M").replace(tzinfo=UTC)
                html = fichier.read_text("utf-8", "replace")
                # Seules les réponses 200 sont gardées en brut.
                enregistrer(conn, moment, 200, fichier.as_posix(), *offres_de(html))
            if base.exists():
                connecter(base).close()  # met l'ancienne base au même schéma
                conn.execute("ATTACH DATABASE ? AS ancienne", (str(base),))
                with conn:
                    conn.execute(
                        "INSERT OR IGNORE INTO classification SELECT * FROM ancienne.classification"
                    )
                    conn.execute(
                        """
                        UPDATE offre SET
                          notifiee_le = (SELECT a.notifiee_le FROM ancienne.offre a
                                         WHERE a.code = offre.code)
                        """
                    )
                conn.execute("DETACH DATABASE ancienne")
            with conn:
                conn.executemany(
                    "UPDATE offre SET notifiee_le = COALESCE(notifiee_le, ?) WHERE code = ?",
                    [(q, c) for c, q in notifiees(base.with_name("notifiees.txt")).items()],
                )
        os.replace(temporaire, base)
    except BaseException:
        temporaire.unlink(missing_ok=True)
        raise
    return len(fichiers)
