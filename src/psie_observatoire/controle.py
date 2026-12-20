"""Contrôle avant publication : aucune coordonnée dans les pages destinées au dépôt public.

Vérifie chaque page HTML : offres lisibles, aucun e-mail ni téléphone dans leurs textes, aucun
champ d'entreprise hors de la liste blanche. Les messages ne citent jamais la valeur trouvée
(les journaux de GitHub Actions sont publics).
"""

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
        for v in x.values():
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


def controler(dossiers: list[Path]) -> list[str]:
    return [
        probleme
        for dossier in dossiers
        for fichier in sorted(dossier.glob("*.html"))
        for probleme in controler_page(fichier.read_text("utf-8", "replace"), fichier.as_posix())
    ]
