"""Point d'entrée : python -m psie_observatoire run | reprocess."""

import argparse
import os
import sys
from pathlib import Path

from .parse import ErreurParsing
from .pipeline import executer, reconstruire
from .scrape import Bloque, EchecReseau
from .wayback import Refus, importer

BASE = Path("data/psie.sqlite")
BRUT = Path("data/raw")
CACHE_WAYBACK = Path(".cache/wayback")  # dans le dépôt (ignoré par git), donc sur le même disque


def erreur(message: str) -> None:
    # Dans GitHub Actions, le préfixe ::error:: affiche le message en rouge sur le résumé du run.
    prefixe = "::error::" if os.environ.get("GITHUB_ACTIONS") else "Erreur : "
    print(prefixe + message, file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(prog="psie_observatoire")
    commande = parser.add_subparsers(dest="commande", required=True)
    commande.add_parser("run", help="relève psie.bj et met à jour la base")
    commande.add_parser("reprocess", help="reconstruit la base depuis data/raw/")
    commande.add_parser("backfill", help="importe les anciennes vagues de la Wayback Machine")
    args = parser.parse_args()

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
            f"lecture de la page impossible : {e}. Le HTML brut est conservé ; corriger le "
            "parseur puis lancer « python -m psie_observatoire reprocess »."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
