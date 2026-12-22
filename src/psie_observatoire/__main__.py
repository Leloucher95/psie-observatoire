"""Point d'entrée : python -m psie_observatoire run | reprocess | backfill | controle | notifie |
export | bot."""

import argparse
import os
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from .bot import lancer
from .controle import controler
from .db import connecter
from .export import exporter
from .notifie import TEST, EchecTelegram, envoyer, formater, marquer, offres_a_notifier
from .parse import ErreurParsing
from .pipeline import executer, reconstruire
from .scrape import Bloque, EchecReseau
from .wayback import Refus, importer

BASE = Path("data/psie.sqlite")
BRUT = Path("data/raw")
SITE_DATA = Path("site/data")
CACHE_WAYBACK = Path(".cache/wayback")  # dans le dépôt (ignoré par git), donc sur le même disque
A_CONTROLER = [BRUT, Path("tests/fixtures"), SITE_DATA]  # tout ce qui part dans le dépôt public


def erreur(message: str) -> None:
    # Dans GitHub Actions, le préfixe ::error:: affiche le message en rouge sur le résumé du run.
    prefixe = "::error::" if os.environ.get("GITHUB_ACTIONS") else "Erreur : "
    print(prefixe + message, file=sys.stderr)


def avertir(message: str) -> None:
    prefixe = "::warning::" if os.environ.get("GITHUB_ACTIONS") else "Avertissement : "
    print(prefixe + message, file=sys.stderr)


def notifier(dry_run: bool, test: bool) -> int:
    """Publie les nouvelles offres sur Telegram. Ne fait jamais échouer le relevé : code 0."""
    jeton = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not dry_run and not (jeton and chat_id):
        avertir("TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID absent : aucune notification envoyée.")
        return 0
    maintenant = datetime.now(UTC)
    with closing(connecter(BASE)) as conn:
        if test:
            messages = [(TEST, [])]
        else:
            messages = formater(offres_a_notifier(conn, maintenant), maintenant)
        if not messages:
            print("Aucune nouvelle offre à notifier.")
        for numero, (texte, codes) in enumerate(messages, 1):
            if dry_run:
                print(
                    f"--- message {numero}/{len(messages)} ({len(texte)} caractères) ---\n{texte}"
                )
                continue
            try:
                envoyer(texte, jeton, chat_id)
            except EchecTelegram as e:
                avertir(
                    f"{e} {numero - 1}/{len(messages)} message(s) envoyé(s) ; "
                    "les offres restantes repartiront au relevé suivant."
                )
                return 0
            if codes:  # seulement après l'envoi réussi ; --test ne marque rien
                marquer(conn, codes, datetime.now(UTC))
            print(f"Message {numero}/{len(messages)} envoyé ({len(codes)} offre(s)).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="psie_observatoire")
    commande = parser.add_subparsers(dest="commande", required=True)
    commande.add_parser("run", help="relève psie.bj et met à jour la base")
    commande.add_parser("reprocess", help="reconstruit la base depuis data/raw/")
    commande.add_parser("backfill", help="importe les anciennes vagues de la Wayback Machine")
    commande.add_parser("controle", help="vérifie qu'aucune coordonnée n'est publiée")
    commande.add_parser("export", help="écrit les JSON du site dans site/data/")
    notifie = commande.add_parser("notifie", help="publie les nouvelles offres sur Telegram")
    notifie.add_argument("--dry-run", action="store_true", help="affiche sans envoyer ni marquer")
    notifie.add_argument("--test", action="store_true", help="envoie un message de contrôle")
    commande.add_parser("bot", help="lance le bot Telegram d'abonnement (service permanent)")
    args = parser.parse_args()

    if args.commande == "bot":
        return lancer()

    if args.commande == "notifie":
        return notifier(args.dry_run, args.test)

    if args.commande == "export":
        compte = exporter(BASE, SITE_DATA, datetime.now(UTC))
        print(
            f"{compte['offres']} offre(s) exportée(s) dont {compte['ouvertes']} ouverte(s), "
            f"{compte['metiers']} fiche(s) métier, dans {SITE_DATA.as_posix()}/."
        )
        return 0

    if args.commande == "controle":
        problemes = controler(A_CONTROLER)
        for probleme in problemes:
            erreur(probleme)
        if problemes:
            erreur(f"{len(problemes)} problème(s) : rien ne doit être commité.")
            return 1
        print("Contrôle réussi : aucune coordonnée dans les pages ni dans les JSON du site.")
        return 0

    try:
        if args.commande == "run":
            print(f"{executer(BASE, BRUT)} offre(s) ouverte(s) relevée(s).")
        elif args.commande == "backfill":
            ajoutes = importer(BRUT, CACHE_WAYBACK)
            print(f"{len(ajoutes)} vague(s) ajoutée(s) à {BRUT.as_posix()}.")
            if ajoutes:
                print(f"Base reconstruite depuis {reconstruire(BASE, BRUT)} fichier(s) brut(s).")
        else:
            print(f"Base reconstruite depuis {reconstruire(BASE, BRUT)} fichier(s) brut(s).")
    except Bloque as e:
        erreur(
            f"psie.bj est bloqué par Cloudflare depuis cette machine ({e}). Aucun contournement "
            "n'est tenté et aucune donnée n'a été modifiée. Repli possible : "
            "docs/decisions/repli-vps.md."
        )
        return 2
    except (EchecReseau, FileNotFoundError, Refus) as e:
        erreur(f"{e}. Aucune donnée n'a été modifiée.")
        return 1
    except ErreurParsing as e:
        erreur(
            f"lecture de la page impossible : {e}. Rien n'a été ajouté à data/raw/ ni commité ; "
            "corriger le parseur (puis « python -m psie_observatoire reprocess »)."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
