"""Mise au propre d'une offre brute de psie.bj : champs, dates ISO, lieux, clé unique.

Champs utilisés (vérifiés sur 86 offres publiées le 16/03/2026) : offer_code, title (toujours
vide, repli sur work.name), number_of_position, location.display_name, expired_at,
published_at, work.code, work.degree, work.sector.name.
"""

import hashlib
import json
import re
import sys
from datetime import date, datetime

from . import BENIN
from .classe import departement_de, famille_de, niveau_diplome
from .parse import ErreurParsing

LIEUX = {"abomey calavi": "Abomey-Calavi", "porto novo": "Porto-Novo"}


def texte(valeur) -> str | None:
    if valeur is None:
        return None
    propre = re.sub(r"\s+", " ", str(valeur)).strip()
    return propre or None


def horodatage(valeur: str | None) -> str | None:
    """Date ou date-heure ISO en heure du Bénin ; None si absente ou illisible.

    « 2026-03-20T16:30:00.000000Z » donne « 2026-03-20T17:30+01:00 », « 26/12/2026 » donne
    « 2026-12-26 ». Une heure sans fuseau (published_at) est lue comme heure du Bénin.
    """
    if not valeur:
        return None
    try:
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", valeur):
            return datetime.strptime(valeur, "%d/%m/%Y").date().isoformat()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valeur):
            return date.fromisoformat(valeur).isoformat()
        moment = datetime.fromisoformat(valeur)
    except ValueError:
        print(f"Avertissement : date illisible « {valeur} »", file=sys.stderr)
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=BENIN)
    return moment.astimezone(BENIN).isoformat(timespec="minutes")


def lieu(valeur: str | None) -> str | None:
    if not valeur:
        return None
    cle = re.sub(r"[\s-]+", " ", valeur).strip().lower()
    return LIEUX.get(cle, valeur)


def entier(valeur: str | None) -> int | None:
    chiffres = re.search(r"\d+", valeur or "")
    return int(chiffres.group()) if chiffres else None


def objet(offre: dict, cle: str) -> dict:
    valeur = offre.get(cle)
    return valeur if isinstance(valeur, dict) else {}


def elements(valeur: str | None) -> list[str]:
    """Liste d'une fiche métier : éléments séparés par « ; », ou par ligne s'il n'y en a pas."""
    if not valeur:
        return []
    morceaux = valeur.split(";") if ";" in valeur else valeur.splitlines()
    return [propre for m in morceaux if (propre := texte(m))]


def fiche_metier(offre: dict) -> dict | None:
    """Fiche métier (work.*) embarquée dans une offre ; None si elle n'a pas d'identifiant."""
    metier = objet(offre, "work")
    nom = texte(metier.get("name"))
    if not isinstance(metier.get("id"), int) or not nom:
        return None
    return {
        "id": metier["id"],
        "code": texte(metier.get("code")),
        "nom": nom,
        "secteur_code": texte(objet(metier, "sector").get("code")),
        "occupation": texte(metier.get("occupation")),
        "resume": texte(metier.get("resume")),
        "activites": json.dumps(elements(metier.get("activities")), ensure_ascii=False),
        "qualifications": (metier.get("qualifications") or "").strip() or None,
        "capacites": json.dumps(elements(metier.get("capacities")), ensure_ascii=False),
        "diplome": texte(metier.get("degree")),
    }


def normaliser(offre: dict) -> dict:
    metier = objet(offre, "work")
    poste = texte(offre.get("title")) or texte(metier.get("name"))
    if not poste:
        raise ErreurParsing(f"intitulé du poste introuvable (clés : {sorted(offre)})")
    endroit = objet(offre, "location")
    demandes = entier(texte(offre.get("number_of_position")))
    approuves = entier(texte(offre.get("number_of_position_approved")))
    resultat = {
        "id_psie": offre.get("id"),
        "poste": poste,
        "diplome_brut": texte(offre.get("level")) or texte(metier.get("degree")),
        # Liste publique de psie.bj : nombre approuvé ; repli sur le nombre demandé s'il est vide.
        "nb_postes": demandes if approuves is None else approuves,
        "nb_postes_demandes": demandes,
        "lieu": lieu(texte(endroit.get("display_name")) or texte(endroit.get("name"))),
        "date_cloture": horodatage(texte(offre.get("expired_at"))),
        "publiee_le": horodatage(texte(offre.get("published_at"))),
        "metier_id": metier["id"] if isinstance(metier.get("id"), int) else None,
        "metier_code": texte(metier.get("code")),
        "secteur": texte(objet(metier, "sector").get("name")),
    }
    resultat["famille"] = famille_de(resultat["secteur"])
    resultat["niveau_diplome"] = niveau_diplome(resultat["diplome_brut"])
    resultat["departement"] = departement_de(resultat["lieu"])
    code = texte(offre.get("offer_code"))
    if not code:  # repli : empreinte stable de (poste, lieu, date de clôture)
        cle = f"{poste}|{resultat['lieu']}|{resultat['date_cloture']}".lower()
        code = "h-" + hashlib.sha1(cle.encode("utf-8")).hexdigest()[:12]
    return {"code": code, **resultat}
