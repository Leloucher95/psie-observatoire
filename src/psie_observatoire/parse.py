"""Lecture des offres dans la page psie.bj.

La page est une application Inertia.js : les offres ne sont pas dans un tableau HTML mais dans
le JSON de l'attribut data-page (props.offers) du HTML initial.
"""

import html
import json
import re


class ErreurParsing(Exception):
    """La page ou une offre n'a pas la forme attendue (le site a peut-être changé)."""


DATA_PAGE = re.compile(r'data-page="([^"]*)"')


def lire_offres(page: str) -> list[dict]:
    """Renvoie les offres brutes de la page ; une liste vide est un résultat normal."""
    m = DATA_PAGE.search(page)
    if not m:
        raise ErreurParsing("attribut data-page introuvable")
    try:
        donnees = json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError as e:
        raise ErreurParsing(f"JSON de data-page illisible : {e}") from e

    props = donnees.get("props") or {}
    if "offers" not in props:
        raise ErreurParsing(f"props.offers absent (clés : {sorted(props)})")
    offres = props["offers"]
    if isinstance(offres, dict):  # forme paginée de Laravel : {"data": [...], "next_page_url": …}
        if offres.get("next_page_url"):
            raise ErreurParsing("offres paginées : la page suivante n'est pas encore relevée")
        offres = offres.get("data")
    if not isinstance(offres, list) or not all(isinstance(o, dict) for o in offres):
        raise ErreurParsing(f"props.offers de forme inattendue : {type(offres).__name__}")
    return offres
