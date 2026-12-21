"""Export pour le site public : offres, fiches métier, statistiques et méta en JSON.

Le site ne publie que des extraits des fiches (les textes complets restent en base) et aucun
nom ni coordonnée d'entreprise : la table offre n'en contient pas. Le navigateur recalcule
« ouverte » avec l'heure réelle ; les offres closes exportées servent quand il n'y en a plus.
"""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path

from . import BENIN
from .db import connecter

DEBUT_RELEVES_DIRECTS = "2026-12-20"  # avant : vagues retrouvées sur la Wayback Machine, partielles
NB_CLOSES = 15
NB_PREMIERS = 15  # communes et métiers
RESUME_MAX = 400
NB_ACTIVITES = 5
NON_PRECISE = "Non précisé"

OFFRE = """SELECT code, poste, metier_id, metier_code, famille, secteur,
    niveau_diplome AS niveau, diplome_brut AS diplome, nb_postes AS postes, lieu, departement,
    publiee_le, date_cloture AS cloture_le
    FROM offre WHERE date_cloture IS NOT NULL"""


def cloture(valeur: str) -> datetime:
    """Une date seule (sans heure) vaut jusqu'à 23 h 59 au Bénin, comme dans notifie."""
    moment = datetime.fromisoformat(valeur)
    return moment if moment.tzinfo else moment.replace(hour=23, minute=59, tzinfo=BENIN)


def ecrire(dossier: Path, nom: str, donnees) -> None:
    texte = json.dumps(donnees, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    (dossier / f"{nom}.json").write_text(texte, "utf-8", newline="\n")


def extrait(resume: str | None) -> str | None:
    """Au plus RESUME_MAX caractères, coupé entre deux mots et terminé par « … »."""
    if resume is None or len(resume) <= RESUME_MAX:
        return resume
    coupe = resume[:RESUME_MAX].rsplit(None, 1)[0][: RESUME_MAX - 1]
    return coupe.rstrip(" ,;:.-–") + "…"


def fiche(ligne) -> dict:
    return {
        "nom": ligne["nom"],
        "code": ligne["code"],
        "secteur_code": ligne["secteur_code"],
        "occupation": ligne["occupation"],
        "diplome": ligne["diplome"],
        "resume": extrait(ligne["resume"]),
        "capacites": json.loads(ligne["capacites"] or "[]"),
        "activites": json.loads(ligne["activites"] or "[]")[:NB_ACTIVITES],
    }


def repartition(offres: list[dict], cle, limite: int | None = None, nom=lambda v: v) -> list:
    """Offres et postes par valeur de cle(offre), valeur absente → « Non précisé »."""
    groupes: dict = {}
    for o in offres:
        compte = groupes.setdefault(cle(o) or None, [0, 0])
        compte[0] += 1
        compte[1] += o["nb_postes"] or 0
    liste = [
        {"nom": nom(v) if v else NON_PRECISE, "offres": n, "postes": p}
        for v, (n, p) in groupes.items()
    ]
    return sorted(liste, key=lambda g: (-g["offres"], g["nom"]))[:limite]


def statistiques(conn) -> dict:
    toutes = [
        dict(r)
        for r in conn.execute(
            "SELECT poste, famille, niveau_diplome, departement, lieu, metier_code, publiee_le,"
            " nb_postes FROM offre ORDER BY code"
        )
    ]
    postes_du_code: dict[str, Counter] = {}
    for o in toutes:
        postes_du_code.setdefault(o["metier_code"], Counter())[o["poste"]] += 1

    def poste_frequent(code: str) -> str:
        return min(postes_du_code[code].items(), key=lambda kv: (-kv[1], kv[0]))[0]

    mois: dict[str, list[int]] = {}
    for o in toutes:
        if o["publiee_le"]:
            compte = mois.setdefault(o["publiee_le"][:7], [0, 0])
            compte[0] += 1
            compte[1] += o["nb_postes"] or 0
    return {
        "total": {"offres": len(toutes), "postes": sum(o["nb_postes"] or 0 for o in toutes)},
        "par_mois": [
            {"mois": m, "offres": n, "postes": p, "fiable": m >= DEBUT_RELEVES_DIRECTS[:7]}
            for m, (n, p) in sorted(mois.items())
        ],
        "par_famille": repartition(toutes, lambda o: o["famille"]),
        "par_niveau": repartition(toutes, lambda o: o["niveau_diplome"]),
        "par_departement": repartition(toutes, lambda o: o["departement"]),
        "par_commune": repartition(
            toutes, lambda o: (o["lieu"] or "").split(",")[0].strip(), NB_PREMIERS
        ),
        "par_metier": repartition(toutes, lambda o: o["metier_code"], NB_PREMIERS, poste_frequent),
    }


def exporter(base: Path, sortie: Path, maintenant: datetime) -> dict[str, int]:
    """Écrit offres.json, metiers.json, stats.json et meta.json dans sortie."""
    with closing(connecter(base)) as conn:
        conn.row_factory = sqlite3.Row
        offres = [dict(r) for r in conn.execute(OFFRE)]
        for o in offres:  # heure toujours explicite : le navigateur la lit sans ambiguïté
            o["cloture_le"] = cloture(o["cloture_le"]).isoformat(timespec="minutes")
        offres.sort(key=lambda o: (cloture(o["cloture_le"]), o["code"]))
        ouvertes = [o for o in offres if cloture(o["cloture_le"]) > maintenant]
        closes = [o for o in offres if cloture(o["cloture_le"]) <= maintenant]
        exportees = closes[-NB_CLOSES:] + ouvertes
        metiers = {}
        for i in sorted({o["metier_id"] for o in exportees if o["metier_id"] is not None}):
            ligne = conn.execute("SELECT * FROM metier WHERE id = ?", (i,)).fetchone()
            if ligne:
                metiers[str(i)] = fiche(ligne)
        meta = {
            "dernier_releve": conn.execute("SELECT MAX(effectue_le) FROM releve").fetchone()[0],
            "derniere_publication": conn.execute("SELECT MAX(publiee_le) FROM offre").fetchone()[0],
            "debut_releves_directs": DEBUT_RELEVES_DIRECTS,
            "nb_ouvertes": len(ouvertes),
            "postes_ouverts": sum(o["postes"] or 0 for o in ouvertes),
        }
        stats = statistiques(conn)

    sortie.mkdir(parents=True, exist_ok=True)
    ecrire(sortie, "offres", {"offres": exportees})
    ecrire(sortie, "metiers", metiers)
    ecrire(sortie, "stats", stats)
    ecrire(sortie, "meta", meta)
    return {"offres": len(exportees), "ouvertes": len(ouvertes), "metiers": len(metiers)}
