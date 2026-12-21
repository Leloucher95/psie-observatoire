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
    if re.search(r"\b(bts|dut|dts)\b", mots):
        return "BAC+2"
    if re.search(r"\blicence\b", mots):
        return "BAC+3"
    if re.search(r"\b(master|ingenieur|dscg)\b", mots):
        return "BAC+5"
    if re.search(r"\b(bac|baccalaureat)\b", mots):
        return "BAC"
    return None


DEPARTEMENTS = (
    "Alibori", "Atacora", "Atlantique", "Borgou", "Collines", "Couffo",
    "Donga", "Littoral", "Mono", "Ouémé", "Plateau", "Zou",
)  # fmt: skip

# Les 77 communes officielles, par département (avec les graphies courantes en plus).
_PAR_DEPARTEMENT = {
    "Alibori": "Banikoara Gogounou Kandi Karimama Malanville Segbana",
    "Atacora": "Boukoumbé Cobly Kérou Kouandé Matéri Natitingou Péhunco Tanguiéta Toucountouna",
    "Atlantique": "Abomey-Calavi Allada Kpomassè Ouidah Sô-Ava Toffo Tori-Bossito Zè",
    "Borgou": "Bembèrèkè Kalalé N'Dali Nikki Parakou Pèrèrè Sinendé Tchaourou",
    "Collines": "Bantè Dassa-Zoumè Dassa Glazoué Ouèssè Savalou Savè",
    "Couffo": "Aplahoué Djakotomey Djakotomè Dogbo Dogbo-Tota Klouékanmè Lalo Toviklin",
    "Donga": "Bassila Copargo Djougou Ouaké",
    "Littoral": "Cotonou",
    "Mono": "Athiémé Bopa Comè Grand-Popo Houéyogbé Lokossa",
    "Ouémé": "Adjarra Adjohoun Aguégués Akpro-Missérété Avrankou Bonou Dangbo Porto-Novo "
    "Sèmè-Kpodji Sèmè-Podji",
    "Plateau": "Adja-Ouèrè Ifangni Kétou Pobè Sakété",
    "Zou": "Abomey Agbangnizoun Bohicon Covè Djidja Ouinhi Zagnanado Za-Kpota Zogbodomey",
}
COMMUNES = {cle(c): d for d, communes in _PAR_DEPARTEMENT.items() for c in communes.split()}

# Arrondissements et localités vus dans les offres -> commune (département vérifié).
# Source : liste des arrondissements du Bénin (Wikipédia FR), vérifiée le 21/12/2026.
# Laissées sans département (doute) : AbomeyAkiza, Djègbè (Abomey ou Ouèssè), Avotrou Gbego,
# Plateau (arrondissement de Savè ou département ?).
LOCALITES = {
    "Godomey": "Abomey-Calavi",
    "Glo-Djigbé": "Abomey-Calavi",
    "Akassato": "Abomey-Calavi",
    "Hévié": "Abomey-Calavi",
    "Zinvié": "Abomey-Calavi",
    "Ouédo": "Abomey-Calavi",
    "Pahou": "Ouidah",
    "Gakpè": "Ouidah",
    "Sékou": "Allada",
    "Ségbeya": "Kpomassè",
    "Houégbo": "Toffo",
    "Tori-Cada": "Tori-Bossito",
    "Tori-Gare": "Tori-Bossito",
    "Agblangandan": "Sèmè-Kpodji",
    "Djrègbè": "Sèmè-Kpodji",
    "Katagon": "Akpro-Missérété",
    "Malanhoui": "Adjarra",
    "Azowlissè": "Adjohoun",
    "Ouanho": "Avrankou",
    "Ikpinlè": "Adja-Ouèrè",
    "Oko-Akarè": "Adja-Ouèrè",
    "Idigny": "Kétou",
    "Adido": "Savè",
    "Paouignan": "Dassa-Zoumè",
    "Savalou-Aga": "Savalou",
    "Savalou-Agbado": "Savalou",
    "Savalou-Attakè": "Savalou",
    "Azovè": "Aplahoué",
    "Adjaha": "Grand-Popo",
    "Tchatchou": "Tchaourou",
    "Agbokpa": "Abomey",
    "Hounli": "Abomey",
    "Vidolè": "Abomey",
    "Mougnon": "Djidja",
    "Agouna": "Djidja",
    "Dohouimè": "Djidja",
    "Allahé": "Za-Kpota",
    "Kinta": "Agbangnizoun",
    "Avogbana": "Bohicon",
    "Sodohomè": "Bohicon",
    "Lissèzoun": "Bohicon",
    "Cana": "Zogbodomey",
    "Togba": "Abomey-Calavi",
    "Azohouè-Aliho": "Tori-Bossito",
    "Ayou": "Allada",
    "Adogbé": "Covè",  # 2e source : gouv.bj (les huit arrondissements de Covè) et INSTAD
}
COMMUNES |= {cle(lieu): COMMUNES[cle(commune)] for lieu, commune in LOCALITES.items()}


def departement_de(lieu: str | None) -> str | None:
    """Département d'après la commune (avant la virgule) ; None si vide ou non répertoriée."""
    if not lieu:
        return None
    commune = cle(str(lieu).split(",")[0])
    commune = re.sub(r"\barrondissement\b|\s(i|ii|iii|iv)$", "", commune).strip()
    return COMMUNES.get(commune)
