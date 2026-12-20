"""Mise au propre d'une offre brute : champs, dates ISO, lieux harmonisés, clé unique."""

import hashlib
import re
import sys
from datetime import date, datetime

from .parse import ErreurParsing

# shortcut: les noms des champs JSON sont devinés (aucune offre publiée au 20/12/2026) ;
# à confirmer à la première vague, puis réduire chaque liste au vrai nom.
CHAMPS = {
    "code": ("code", "reference", "ref", "code_offre"),
    "poste": ("poste", "intitule", "intitule_poste", "titre", "title", "libelle", "name", "nom"),
    "diplome_brut": ("diplome", "diplome_requis", "niveau", "niveau_etude", "qualification"),
    "nb_postes": (
        "nombre_postes",
        "nb_postes",
        "nombre_de_postes",
        "nombre",
        "nbre_poste",
        "places",
        "quantite",
    ),
    "lieu": ("lieu", "localisation", "ville", "commune", "location", "lieu_affectation"),
    "date_cloture": (
        "date_cloture",
        "date_de_cloture",
        "date_limite",
        "date_fin",
        "deadline",
        "closing_date",
        "end_date",
    ),
}

LIEUX = {"abomey calavi": "Abomey-Calavi", "porto novo": "Porto-Novo"}


def texte(valeur) -> str | None:
    """Chaîne nettoyée ; un objet imbriqué ({"nom": …}) donne son libellé."""
    if isinstance(valeur, dict):
        valeur = next(
            (valeur[k] for k in ("nom", "name", "libelle", "intitule") if k in valeur), None
        )
    if valeur is None:
        return None
    propre = re.sub(r"\s+", " ", str(valeur)).strip()
    return propre or None


def champ(offre: dict, nom: str):
    return next((offre[k] for k in CHAMPS[nom] if offre.get(k) not in (None, "")), None)


def date_iso(valeur: str | None) -> str | None:
    """JJ/MM/AAAA ou AAAA-MM-JJ[…] vers AAAA-MM-JJ ; None si illisible."""
    if not valeur:
        return None
    try:
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", valeur):
            return datetime.strptime(valeur, "%d/%m/%Y").date().isoformat()
        return date.fromisoformat(valeur[:10]).isoformat()
    except ValueError:
        print(f"Avertissement : date de clôture illisible « {valeur} »", file=sys.stderr)
        return None


def lieu(valeur: str | None) -> str | None:
    if not valeur:
        return None
    cle = re.sub(r"[\s-]+", " ", valeur).strip().lower()
    return LIEUX.get(cle, valeur)


def entier(valeur: str | None) -> int | None:
    chiffres = re.search(r"\d+", valeur or "")
    return int(chiffres.group()) if chiffres else None


def normaliser(offre: dict) -> dict:
    poste = texte(champ(offre, "poste"))
    if not poste:
        raise ErreurParsing(f"intitulé du poste introuvable (clés : {sorted(offre)})")
    resultat = {
        "poste": poste,
        "diplome_brut": texte(champ(offre, "diplome_brut")),
        "nb_postes": entier(texte(champ(offre, "nb_postes"))),
        "lieu": lieu(texte(champ(offre, "lieu"))),
        "date_cloture": date_iso(texte(champ(offre, "date_cloture"))),
    }
    code = texte(champ(offre, "code"))
    if not code:  # repli : empreinte stable de (poste, lieu, date de clôture)
        cle = f"{poste}|{resultat['lieu']}|{resultat['date_cloture']}".lower()
        code = "h-" + hashlib.sha1(cle.encode("utf-8")).hexdigest()[:12]
    return {"code": code, **resultat}
