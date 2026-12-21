"""Contrôle avant publication : aucune coordonnée dans les fichiers destinés au dépôt public.

Vérifie chaque page HTML : offres lisibles, aucun e-mail ni téléphone dans leurs textes, aucun
champ d'entreprise hors de la liste blanche. Vérifie aussi chaque JSON du site : lisible, sans
e-mail ni téléphone. Les messages ne citent jamais la valeur trouvée (les journaux de GitHub
Actions sont publics).
"""

import json
from pathlib import Path

from .parse import (
    CHAMPS_NOM,
    EMAIL,
    ENTREPRISE_GARDEE,
    LONG_NUMERO,
    TELEPHONE,
    ErreurParsing,
    lire_offres,
)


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


def controler_page(page: str, nom: str) -> list[str]:
    try:
        offres = lire_offres(page)
    except ErreurParsing as e:
        return [f"{nom} : illisible ({e})"]
    problemes = []
    for i, offre in enumerate(offres):
        entreprise = offre.get("company")
        if isinstance(entreprise, dict) and set(entreprise) - ENTREPRISE_GARDEE:
            interdits = sorted(set(entreprise) - ENTREPRISE_GARDEE)
            problemes.append(f"{nom} : offre {i}, champs d'entreprise interdits {interdits}")
        if isinstance(entreprise, dict) and any(
            isinstance(entreprise.get(k), str) and LONG_NUMERO.search(entreprise[k])
            for k in CHAMPS_NOM
        ):
            problemes.append(f"{nom} : offre {i}, numéro dans le nom ou le sigle de l'entreprise")
        textes = list(_textes(offre))
        if any(EMAIL.search(t) for t in textes):
            problemes.append(f"{nom} : offre {i}, adresse e-mail")
        if any(TELEPHONE.search(t) for t in textes):
            problemes.append(f"{nom} : offre {i}, numéro de téléphone")
    return problemes


def controler_json(contenu: str, nom: str) -> list[str]:
    try:
        textes = list(_textes(json.loads(contenu)))
    except ValueError:
        return [f"{nom} : illisible (JSON invalide)"]
    problemes = []
    if any(EMAIL.search(t) for t in textes):
        problemes.append(f"{nom} : adresse e-mail")
    if any(TELEPHONE.search(t) for t in textes):
        problemes.append(f"{nom} : numéro de téléphone")
    return problemes


def controler(dossiers: list[Path]) -> list[str]:
    problemes = []
    for dossier in dossiers:
        for fichier in sorted(dossier.glob("*.html")):
            contenu = fichier.read_text("utf-8", "replace")
            problemes += controler_page(contenu, fichier.as_posix())
        for fichier in sorted(dossier.glob("*.json")):
            problemes += controler_json(fichier.read_text("utf-8", "replace"), fichier.as_posix())
    return problemes
