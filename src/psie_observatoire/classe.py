"""Classement des offres par règles fixes (v0.3) : famille, niveau de diplôme, département.

Fonctions pures, sans réseau ni base, qui ne lèvent jamais d'exception : une valeur inconnue
donne « autre » (avec un avertissement) ou None. Aucun LLM.
"""

import re
import sys
import unicodedata

# Préfixe de cle(secteur) -> famille. Les 16 secteurs vus sur psie.bj de 2021 à 2026.
FAMILLES = {
    "commerce et distribution": "commerce",
    "tics multimedia": "informatique",
    "secretariat": "secrétariat",
    "comptabilite gestion": "comptabilité-gestion",
    "genie civil": "BTP",
    "administration droit": "administration",
    "agro industries": "agro-industrie",
    "economie statistiques": "économie-statistiques",
    "hotellerie restauration": "hôtellerie-tourisme",
    "procedes industriels": "industrie",
    "hygiene et assainissement": "hygiène-assainissement",
    "energie": "énergie",
    "transport et logistique": "logistique",
    "banques et finances": "banque-finance",
    "environnement sante": "environnement-santé",
    "entrepreneuriat": "entrepreneuriat",
}


def cle(texte: str) -> str:
    """Minuscules, sans accents, tout autre caractère qu'une lettre ou un chiffre devient espace."""
    sans_accents = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents.lower()).split())


def famille_de(secteur: str | None) -> str:
    cle_secteur = cle(secteur or "")
    for prefixe, famille in FAMILLES.items():
        if cle_secteur.startswith(prefixe):
            return famille
    print(f"Avertissement : secteur inconnu « {secteur} », famille « autre ».", file=sys.stderr)
    return "autre"


def niveau_diplome(texte: str | None) -> str | None:
    """BAC, BAC+2 … BAC+5 ou None. Une fourchette (« BAC+2/3 ») donne le niveau le plus bas."""
    if not texte:
        return None
    if chiffre := re.search(r"bac\s*\+\s*(\d)", str(texte).lower()):
        n = int(chiffre.group(1))
        return "BAC" if n < 2 else f"BAC+{min(n, 5)}"  # BAC+1 n'est pas un niveau retenu
    mots = cle(texte)
    if re.search(r"\blicence\b", mots):
        return "BAC+3"
    if re.search(r"\b(master|ingenieur|dscg)\b", mots):
        return "BAC+5"
    if re.search(r"\b(bac|baccalaureat)\b", mots):
        return "BAC"
    return None
