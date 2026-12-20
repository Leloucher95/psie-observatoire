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

# Seuls ces champs de l'entreprise sont archivés : le reste (e-mail, téléphone, adresse, numéros
# fiscal, RCCM et social) peut désigner une personne et ne doit pas finir dans un dépôt public.
ENTREPRISE_GARDEE = {"id", "code", "name", "sigle", "legal_form", "nature", "sector_id", "state"}
# Des entreprises saisissent leurs coordonnées ailleurs (e-mail vu dans « sigle », 09/2025) :
# e-mails et téléphones sont donc masqués dans tous les textes des offres.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TELEPHONE = re.compile(
    r"(?<![\w+])(?:"
    r"(?:\+|00)?229[ .-]?(?:01[ .-]?)?\d{2}(?:[ .-]?\d{2}){3}"  # 229XXXXXXXX, +229 01 XX XX XX XX
    r"|01[ .-]?\d{2}(?:[ .-]?\d{2}){3}"  # 01XXXXXXXX, 01 XX XX XX XX
    r"|\d{2}([ .-])\d{2}\1\d{2}\1\d{2}"  # XX XX XX XX, même séparateur partout (pas une date)
    r")(?!\w)"
)
# Dans le nom et le sigle de l'entreprise seulement : toute suite d'au moins 8 chiffres
# (séparateurs espace, point ou tiret, préfixe + permis) est un numéro, pas un nom.
CHAMPS_NOM = ("name", "sigle")
LONG_NUMERO = re.compile(r"(?<!\w)\+?\d(?:[ .-]?\d){7,}(?!\w)")


def masquer_nom(entreprise: dict) -> dict:
    return {
        k: LONG_NUMERO.sub("[téléphone retiré]", v) if k in CHAMPS_NOM and isinstance(v, str) else v
        for k, v in entreprise.items()
    }


def masquer(x):
    """Remplace e-mails et téléphones dans toutes les chaînes ; nombres et clés intacts."""
    if isinstance(x, str):
        return TELEPHONE.sub("[téléphone retiré]", EMAIL.sub("[e-mail retiré]", x))
    if isinstance(x, list):
        return [masquer(v) for v in x]
    if isinstance(x, dict):
        return {k: masquer(v) for k, v in x.items()}
    return x


def _donnees(page: str) -> tuple[re.Match, dict]:
    m = DATA_PAGE.search(page)
    if not m:
        raise ErreurParsing("attribut data-page introuvable")
    try:
        return m, json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError as e:
        raise ErreurParsing(f"JSON de data-page illisible : {e}") from e


def _liste(offres):
    return offres.get("data") if isinstance(offres, dict) else offres


def lire_offres(page: str) -> list[dict]:
    """Renvoie les offres brutes de la page ; une liste vide est un résultat normal."""
    _, donnees = _donnees(page)
    props = donnees.get("props") or {}
    if "offers" not in props:
        raise ErreurParsing(f"props.offers absent (clés : {sorted(props)})")
    offres = props["offers"]
    if isinstance(offres, dict) and offres.get("next_page_url"):
        raise ErreurParsing("offres paginées : la page suivante n'est pas encore relevée")
    offres = _liste(offres)  # forme paginée de Laravel sur une seule page : {"data": [...]}
    if not isinstance(offres, list) or not all(isinstance(o, dict) for o in offres):
        raise ErreurParsing(f"props.offers de forme inattendue : {type(offres).__name__}")
    return offres


def expurger(page: str) -> str:
    """Retire les coordonnées des entreprises du JSON ; renvoie la page inchangée si illisible."""
    try:
        m, donnees = _donnees(page)
    except ErreurParsing:
        return page  # le parsing échouera aussi ; le brut est gardé pour corriger le parseur
    offres = _liste((donnees.get("props") or {}).get("offers"))
    if not isinstance(offres, list):
        return page
    for offre in offres:
        if isinstance(offre, dict) and isinstance(offre.get("company"), dict):
            offre["company"] = masquer_nom(
                {k: v for k, v in offre["company"].items() if k in ENTREPRISE_GARDEE}
            )
    donnees["props"]["offers"] = masquer(donnees["props"]["offers"])
    attribut = html.escape(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")))
    return page[: m.start(1)] + attribut + page[m.end(1) :]
