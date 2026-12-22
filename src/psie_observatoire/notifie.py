"""Alertes Telegram des nouvelles offres ouvertes (v0.2).

Garantie « au moins une fois » : une offre n'est marquée notifiée (base et data/notifiees.txt)
qu'après l'envoi réussi du message qui la contient. Un doublon rare vaut mieux qu'une offre
manquée. Jamais appelé par reprocess ni backfill ; le nom de l'entreprise n'est jamais publié.
"""

import json
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from . import BENIN

NOTIFIEES = Path("data/notifiees.txt")
LIMITE = 4000  # Telegram coupe à 4096 caractères
LISTE = "https://psie.bj/postes-ouverts"
PIED = "Projet indépendant, non officiel."
TEST = "✅ Observatoire PSIE : canal relié"


class EchecTelegram(Exception):
    """Envoi impossible. Le message ne contient jamais le jeton ni l'URL de l'API."""

    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code  # statut HTTP, None si Telegram est injoignable


def notifiees(fichier: Path = NOTIFIEES) -> dict[str, str]:
    """Codes déjà notifiés (code -> date ISO), lus dans le fichier « code<TAB>date »."""
    if not fichier.exists():
        return {}
    lignes = fichier.read_text("utf-8").splitlines()
    return dict(ligne.split("\t", 1) for ligne in lignes if "\t" in ligne)


def _ouverte(date_cloture: str | None, maintenant: datetime) -> bool:
    if not date_cloture:  # sans date mais présente sur la page : considérée ouverte
        return True
    cloture = datetime.fromisoformat(date_cloture)
    if cloture.tzinfo is None:  # date seule : ouverte jusqu'à la fin du jour au Bénin
        cloture = cloture.replace(tzinfo=BENIN) + timedelta(days=1)
    return cloture > maintenant


def offres_a_notifier(
    conn: sqlite3.Connection, maintenant: datetime, fichier: Path = NOTIFIEES
) -> list[sqlite3.Row]:
    """Offres vues le jour du dernier relevé, jamais notifiées, et dont la clôture est à venir."""
    curseur = conn.cursor()
    curseur.row_factory = sqlite3.Row
    lignes = curseur.execute(
        """
        SELECT * FROM offre
        WHERE notifiee_le IS NULL
          AND derniere_vue = (SELECT date(MAX(effectue_le), '+1 hour') FROM releve)
        ORDER BY secteur, poste
        """
    ).fetchall()
    deja = notifiees(fichier)
    return [o for o in lignes if o["code"] not in deja and _ouverte(o["date_cloture"], maintenant)]


def _jour_benin(date_cloture: str) -> datetime:
    cloture = datetime.fromisoformat(date_cloture)
    return cloture.astimezone(BENIN) if cloture.tzinfo else cloture


def jours_restants(date_cloture: str, maintenant: datetime) -> int:
    """Jours calendaires (heure du Bénin) entre aujourd'hui et la clôture."""
    return (_jour_benin(date_cloture).date() - maintenant.astimezone(BENIN).date()).days


def _ligne(offre: sqlite3.Row, maintenant: datetime) -> str:
    morceaux = [offre["poste"]]
    if offre["nb_postes"]:
        morceaux.append(f"{offre['nb_postes']} poste{'s' if offre['nb_postes'] > 1 else ''}")
    diplome = offre["niveau_diplome"] or (offre["diplome_brut"] or "")[:60].rstrip()
    morceaux += [v for v in (offre["lieu"], diplome) if v]
    if offre["date_cloture"]:
        jour = _jour_benin(offre["date_cloture"]).strftime("%d/%m")
        morceaux.append(f"clôture {jour} (J-{jours_restants(offre['date_cloture'], maintenant)})")
    return "• " + " · ".join(morceaux)


def formater(
    offres: list[sqlite3.Row], maintenant: datetime, entete: str | None = None
) -> list[tuple[str, list[str]]]:
    """Messages en texte brut de LIMITE caractères au plus, coupés entre deux offres.

    Chaque message porte l'en-tête, le pied et les codes des offres qu'il contient.
    """
    n = len(offres)
    if not n:
        return []
    s = "s" if n > 1 else ""
    entete = entete or f"🆕 {n} nouvelle{s} offre{s} PSIE"
    pied = [LISTE, PIED]  # show-offer/{id} répond 500 aux visiteurs : lien vers la liste
    messages: list[tuple[str, list[str]]] = []
    corps: list[str] = []
    codes: list[str] = []
    secteur = None

    def message() -> str:
        titre = entete + (" (suite)" if messages else "")
        return "\n".join([titre, "", *corps, "", *pied])

    for offre in sorted(offres, key=lambda o: (o["secteur"] or "\uffff", o["poste"])):
        bloc = _ligne(offre, maintenant)
        titre = offre["secteur"] or "Autres secteurs"
        ajout = [bloc] if titre == secteur else ([""] if corps else []) + [titre, bloc]
        if codes and len(message()) + 1 + len("\n".join(ajout)) > LIMITE:
            messages.append((message(), codes))
            corps, codes, ajout = [], [], [titre, bloc]  # secteur rappelé en tête du suivant
        corps += ajout
        codes.append(offre["code"])
        secteur = titre
    messages.append((message(), codes))
    return messages


def _attente(erreur: HTTPError, maximum: int = 60) -> int:
    try:
        return min(int(json.loads(erreur.read())["parameters"]["retry_after"]), maximum)
    except Exception:
        return 5


def envoyer(texte: str, jeton: str, chat_id: str, ouvrir=urlopen) -> None:
    """POST sendMessage, aperçu des liens désactivé ; 3 essais sur 429 (retry_after) ou 5xx."""
    corps = {"chat_id": chat_id, "text": texte, "link_preview_options": {"is_disabled": True}}
    requete = Request(
        f"https://api.telegram.org/bot{jeton}/sendMessage",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    for essai in range(1, 4):
        try:
            with ouvrir(requete, timeout=30):
                return
        except HTTPError as e:
            code = e.code
            if essai < 3 and code == 429:
                time.sleep(_attente(e))
            elif essai < 3 and code >= 500:
                time.sleep(5 * essai)
            else:
                break
        except Exception:  # réseau, URL invalide : le message peut citer l'URL, donc le jeton
            raise EchecTelegram("Telegram injoignable.") from None
    raise EchecTelegram(f"Telegram a refusé le message (HTTP {code}).", code)


def marquer(
    conn: sqlite3.Connection, codes: list[str], moment: datetime, fichier: Path = NOTIFIEES
) -> None:
    """Marque les offres notifiées : base, puis une ligne par offre ajoutée au fichier."""
    quand = moment.isoformat(timespec="seconds")
    with conn:
        conn.executemany(
            "UPDATE offre SET notifiee_le = ? WHERE code = ?", [(quand, c) for c in codes]
        )
    with fichier.open("a", encoding="utf-8", newline="\n") as f:
        f.writelines(f"{c}\t{quand}\n" for c in codes)
