# Bot Telegram

[@psie_observatoire_bot](https://t.me/psie_observatoire_bot) écrit à chaque personne les offres
ouvertes de ses domaines, et déclenche les relevés à 08:17 et 16:17 UTC (9 h 17 et 17 h 17 au
Bénin). C'est un service séparé, toujours allumé : `python -m psie_observatoire bot`
(`src/psie_observatoire/bot.py`), bibliothèque standard seule, aucun port ouvert. Le relevé, le
site et le canal public restent dans GitHub Actions ; le bot ne lit que les JSON publics du dépôt.

## Variables

| Variable | Rôle |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Obligatoire. Jeton donné par @BotFather. |
| `GITHUB_TOKEN` | Déclenche les relevés. Absent : avertissement, et seul le `schedule` de secours relève. |
| `ADMIN_CHAT_ID` | Facultatif. Reçoit un message quand un relevé n'a pas pu être lancé. Le connaître : `/id`. Écrire d'abord `/start` au bot, sinon Telegram refuse le message. |
| `BASE_ABONNES` | Base SQLite des abonnés, `/donnees/abonnes.sqlite` par défaut. |
| `DONNEES_URL` | Dossier des JSON, `site/data` de la branche `main` sur GitHub par défaut. |

`GITHUB_TOKEN` : jeton « fine-grained » limité au dépôt `psie-observatoire`, avec la seule
permission **Actions : Read and write**. Il expire : renouveler avant la date choisie, sinon
`ADMIN_CHAT_ID` reçoit « GitHub refuse GITHUB_TOKEN ».

Ces valeurs se règlent dans Dokploy, jamais dans le dépôt, qui est public.

## Déploiement avec Dokploy

1. Application depuis ce dépôt, branche `main`, build « Dockerfile » : fichier `bot/Dockerfile`,
   contexte `.` (la racine).
2. Variables ci-dessus dans l'onglet Environment. Aucun domaine, aucun port.
3. **Volume** (« Volume Mount », pas « Bind Mount ») monté sur `/donnees`. Sans lui, les abonnés
   sont perdus à chaque redéploiement. Un dossier de l'hôte (bind) appartient à root et le bot
   ne peut pas y écrire.
4. Une seule instance (replicas : 1).
5. Limiter les redéploiements automatiques aux chemins `src/**` et `bot/**` (Watch Paths) :
   chaque relevé pousse un commit sur `main`.

Au démarrage, le journal affiche « Bot démarré, N abonné(s). ». Pendant un redéploiement, l'ancien
et le nouveau bot se croisent : Telegram répond 409 à l'un des deux, qui réessaie toutes les 5 s.

En local :

```bash
docker build -f bot/Dockerfile -t psie-bot .
docker run --rm --env-file .env -v psie-abonnes:/donnees psie-bot
```

Ne pas le lancer en local avec le jeton de production : il prendrait les messages du vrai bot.

## Commandes

| Commande | Effet |
|---|---|
| `/start` | Accueil et cases à cocher des 16 domaines, de « Tous les domaines » et « Terminé ». |
| `/start informatique` | Abonne à ce domaine sans effacer les autres. Lien : `https://t.me/psie_observatoire_bot?start=informatique`. |
| `/domaines` | Revoir ses domaines. |
| `/offres` | Offres ouvertes de ses domaines. |
| `/stop` | Efface tout ce qui concerne la personne. |
| `/confidentialite`, `/aide`, `/id` | Ce qui est gardé, liste des commandes, identifiant Telegram. |

Le bot ne répond qu'en conversation privée. Mots acceptés dans le lien direct : `commerce`,
`informatique`, `comptabilite-gestion`, `secretariat`, `btp`, `administration`, `agro-industrie`,
`economie-statistiques`, `hotellerie-tourisme`, `industrie`, `hygiene-assainissement`, `energie`,
`logistique`, `banque-finance`, `entrepreneuriat`, `environnement-sante` et `tous`.

## Alertes

- Toutes les 5 minutes, le bot lit `meta.json`, relit `offres.json` si le relevé a changé, puis
  envoie à chaque abonné les offres encore ouvertes de ses domaines qu'il n'a jamais reçues.
  Rien de nouveau : aucun message. Le cache de GitHub peut ajouter 5 à 10 minutes.
- Rien ne part dans les 2 minutes qui suivent un changement de domaine, sauf avec « Terminé ».
- Une offre n'est marquée qu'après l'envoi réussi. Un doublon reste possible si Telegram reçoit le
  message mais que sa réponse se perd.
- 25 envois par seconde au plus ; `retry_after` respecté ; 403 (bot bloqué) efface l'abonné ;
  toute autre erreur passe à la personne suivante et se réessaie 5 minutes plus tard.

## Relevés

- À 08:17 et 16:17 UTC, le bot lance `scrape.yml` une seule fois par créneau, même s'il redémarre.
  S'il démarre moins de 2 h après un créneau manqué, il le rattrape, sauf si un relevé a déjà eu
  lieu depuis.
- 20 minutes plus tard, si `meta.json` n'a pas changé, il réessaie une fois. Encore 20 minutes
  sans relevé, ou un refus 401/403 de GitHub : un message à `ADMIN_CHAT_ID`.
- Secours : le `schedule` de `scrape.yml` (`47 8,16 * * *`) relève si le dernier relevé a plus de 3 h.

## Données gardées

`abonne` (identifiant Telegram, date du dernier choix), `choix` (domaines), `envoi` (codes des
offres envoyées, purgés quand l'offre est close et sortie de `offres.json`). La table `creneau` ne
concerne que les relevés. Ni nom, ni pseudo, ni texte reçu, et les journaux ne donnent que des nombres.

## Sauvegarde

Copie cohérente pendant que le bot tourne, à lancer sur le serveur (`<conteneur>` : voir `docker ps`) :

```bash
docker exec <conteneur> python -c "import sqlite3; sqlite3.connect('/donnees/abonnes.sqlite').backup(sqlite3.connect('/donnees/copie.sqlite'))"
docker cp <conteneur>:/donnees/copie.sqlite ./abonnes-$(date +%F).sqlite
docker exec <conteneur> rm /donnees/copie.sqlite
```

Restaurer : arrêter le bot, remettre le fichier sous le nom `abonnes.sqlite` dans le volume (il doit
appartenir à l'utilisateur `bot`), redémarrer. Une copie contient encore les personnes qui ont fait
`/stop` depuis : n'en garder qu'une ou deux, jamais dans le dépôt.
