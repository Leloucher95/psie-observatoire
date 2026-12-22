"""Bot Telegram d'abonnement par domaine, et déclenchement des relevés à l'heure (v0.5).

Un service séparé, toujours allumé, qui lit seulement les JSON publics du dépôt. Il ne garde que
l'identifiant Telegram, les domaines et les offres déjà envoyées. Les journaux ne donnent que des
nombres : jamais un identifiant, un texte reçu, un jeton ou une URL de l'API (elle le contient).
"""

import json
import os
import signal
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from datetime import time as heure_du_jour
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from . import BENIN
from .classe import cle
from .notifie import PIED, EchecTelegram, _attente, _ouverte, formater
from .scrape import USER_AGENT

DONNEES = "https://raw.githubusercontent.com/Leloucher95/psie-observatoire/main/site/data"
RELEVE = (
    "https://api.github.com/repos/Leloucher95/psie-observatoire"
    "/actions/workflows/scrape.yml/dispatches"
)
CRENEAUX = (heure_du_jour(8, 17, tzinfo=UTC), heure_du_jour(16, 17, tzinfo=UTC))
RATTRAPAGE = timedelta(hours=2)
VERIFICATION = timedelta(minutes=20)
LECTURE = timedelta(minutes=5)
CACHE = timedelta(minutes=10)  # GitHub sert un fichier brut en cache pendant 5 min
REPOS = timedelta(minutes=2)  # après le dernier choix, avant toute alerte
ECOUTE = 5  # s ; court pour s'arrêter dans les 10 s que Docker laisse après SIGTERM
ATTENTE_MAX = 60  # s ; au-delà, on rend la main au lieu d'attendre sur place
PANNE = 5  # abonnés de suite injoignables : Telegram est en panne, on reprend plus tard

# slug ASCII -> (famille de classe.py, libellé), des plus fréquentes aux plus rares.
DOMAINES = {
    cle(famille).replace(" ", "-"): (famille, libelle)
    for famille, libelle in (
        ("commerce", "Commerce et distribution"),
        ("informatique", "Informatique et multimédia"),
        ("comptabilité-gestion", "Comptabilité et gestion"),
        ("secrétariat", "Secrétariat"),
        ("BTP", "BTP et génie civil"),
        ("administration", "Administration, droit et RH"),
        ("agro-industrie", "Agro-industrie"),
        ("économie-statistiques", "Économie et statistiques"),
        ("hôtellerie-tourisme", "Hôtellerie et tourisme"),
        ("industrie", "Industrie"),
        ("hygiène-assainissement", "Hygiène et assainissement"),
        ("énergie", "Énergie"),
        ("logistique", "Transport et logistique"),
        ("banque-finance", "Banque et finance"),
        ("entrepreneuriat", "Entrepreneuriat"),
        ("environnement-santé", "Environnement et santé"),
    )
}
TOUS = "tous"  # inclut aussi la famille « autre »

COMMANDES = {
    "domaines": "Choisir mes domaines",
    "offres": "Offres ouvertes de mes domaines",
    "stop": "Tout arrêter et tout effacer",
    "confidentialite": "Ce que le bot garde",
    "aide": "Liste des commandes",
    "id": "Mon identifiant Telegram",
}
ACCUEIL = (
    "Bonjour ! Je t'écris dès qu'une offre d'emploi du PSIE s'ouvre dans tes domaines.\n"
    f"{PIED}\n\nCoche tes domaines, puis appuie sur « Terminé »."
)
CHOISIR = "Coche tes domaines, puis appuie sur « Terminé »."
AUCUN_DOMAINE = "Choisis au moins un domaine : /domaines"
AUCUNE_OFFRE = "Aucune offre ouverte pour l'instant, je t'écris dès qu'il y en a."
INDISPONIBLE = "Je n'arrive pas à lire la liste des offres pour l'instant, réessaie dans 5 minutes."
EFFACE = (
    "C'est effacé : ton identifiant, tes domaines et la liste des offres envoyées. "
    "Tu ne recevras plus rien. Pour revenir : /start"
)
CONFIDENTIALITE = (
    "Le bot ne garde que ton identifiant Telegram, tes domaines (avec la date de ton dernier "
    "choix) et la liste des offres déjà envoyées. Ni ton nom, ni ton pseudo, ni tes messages. "
    "/stop efface tout."
)
AIDE = "\n".join(f"/{nom} : {texte}" for nom, texte in COMMANDES.items()) + (
    f"\n\nPour postuler, passe par https://psie.bj/postes-ouverts\n{PIED}"
)
INCOMPRIS = "Je ne comprends que les commandes. La liste est dans /aide"

SCHEMA = """
CREATE TABLE IF NOT EXISTS abonne (
  chat_id   INTEGER PRIMARY KEY,
  date      TEXT NOT NULL            -- dernière modification des choix, ISO, UTC
);
CREATE TABLE IF NOT EXISTS choix (
  chat_id   INTEGER NOT NULL REFERENCES abonne ON DELETE CASCADE,
  domaine   TEXT NOT NULL,           -- slug de DOMAINES, ou « tous »
  PRIMARY KEY (chat_id, domaine)
);
CREATE TABLE IF NOT EXISTS envoi (
  chat_id   INTEGER NOT NULL REFERENCES abonne ON DELETE CASCADE,
  code      TEXT NOT NULL,           -- code de l'offre déjà envoyée
  PRIMARY KEY (chat_id, code)
);
CREATE TABLE IF NOT EXISTS creneau ( -- dernier relevé déclenché ; rien sur les abonnés
  debut       TEXT PRIMARY KEY,      -- 08:17 ou 16:17 du jour, ISO, UTC
  essais      INTEGER NOT NULL,
  verifier_le TEXT                   -- NULL : créneau terminé
);
"""


def journal(message: str) -> None:
    print(message, flush=True)


def ouvrir_base(chemin) -> sqlite3.Connection:
    conn = sqlite3.connect(chemin, timeout=30)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA secure_delete = ON")  # /stop : les données effacées quittent le fichier
    conn.executescript(SCHEMA)
    return conn


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _offre(o: dict) -> dict:
    """Une offre de offres.json sous les noms de colonnes qu'attend notifie.formater."""
    return {
        "code": o["code"],
        "poste": o["poste"],
        "domaine": cle(o["famille"] or "autre").replace(" ", "-"),
        "secteur": o["secteur"],
        "nb_postes": o["postes"],
        "niveau_diplome": o["niveau"],
        "diplome_brut": o["diplome"],
        "lieu": o["lieu"],
        "date_cloture": o["cloture_le"],
    }


def clavier(choix: set[str]) -> dict:
    """Un bouton par ligne. callback_data dit l'état voulu : rejoué, il ne change rien."""

    def case(slug: str, libelle: str) -> list[dict]:
        coche = slug in choix or TOUS in choix
        donnee = f"{'-' if coche else '+'}{slug}"
        return [{"text": f"{'☑' if coche else '☐'} {libelle}", "callback_data": donnee}]

    rangees = [case(slug, libelle) for slug, (_, libelle) in DOMAINES.items()]
    rangees.append(case(TOUS, "Tous les domaines"))
    rangees.append([{"text": "Terminé", "callback_data": "ok"}])
    return {"inline_keyboard": rangees}


def resume(choix: set[str]) -> str:
    libelles = [libelle for slug, (_, libelle) in DOMAINES.items() if slug in choix]
    liste = "tous" if TOUS in choix else " ; ".join(libelles)
    return f"✅ Tes domaines : {liste}.\nChanger : /domaines · Tout arrêter : /stop"


class Bot:
    """Une seule boucle, un seul fil : lire les données, tenir les créneaux, écouter, alerter."""

    # shortcut: une connexion HTTPS par envoi, donc une tournée de 1 000 abonnés fait attendre les
    # réponses quelques minutes ; passer les alertes dans un fil à part si cela se remarque.

    def __init__(
        self,
        jeton: str,
        base,
        github: str = "",
        admin: str = "",
        donnees: str = DONNEES,
        ouvrir=urlopen,
        maintenant=lambda: datetime.now(UTC),
        pause=time.sleep,
    ):
        self.jeton, self.github, self.admin, self.donnees = jeton, github, admin, donnees
        self.ouvrir, self.maintenant, self.pause = ouvrir, maintenant, pause
        self.conn = ouvrir_base(base)
        self.arret = False
        self.suite = 0  # update_id attendu
        self.a_l_ecoute = True
        self.reprise = maintenant()  # fin de l'attente demandée par Telegram (429)
        self.prochaine_lecture = maintenant()
        self.alertes_dues = False
        self.releve = None  # dernier_releve de meta.json
        self.offres = None  # None : jamais lues
        self.stable_le = None  # tant que défini, offres.json est relu à chaque lecture

    # Telegram

    def attendre(self, secondes: float) -> None:
        while secondes > 0 and not self.arret:
            self.pause(min(secondes, 1))
            secondes -= 1

    def appeler(self, methode: str, **parametres):
        """Un appel à l'API. EchecTelegram ne cite jamais le jeton, l'URL ni l'identifiant."""
        requete = Request(
            f"https://api.telegram.org/bot{self.jeton}/{methode}",
            data=json.dumps(parametres).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        for _ in range(3):
            reste = (self.reprise - self.maintenant()).total_seconds()
            if reste > ATTENTE_MAX:
                break
            self.attendre(reste)
            self.pause(1 / 25)  # 25 envois par seconde au plus
            try:
                with self.ouvrir(requete, timeout=15) as reponse:
                    return json.load(reponse)["result"]
            except HTTPError as e:
                if e.code != 429:
                    raise EchecTelegram(f"HTTP {e.code}", e.code) from None
                self.reprise = self.maintenant() + timedelta(seconds=_attente(e, 86400))
            except Exception:  # réseau, URL invalide : le message peut citer l'URL, donc le jeton
                raise EchecTelegram("injoignable") from None
        raise EchecTelegram("HTTP 429", 429)

    def envoyer(self, chat_id, texte: str, **options) -> None:
        apercu = {"is_disabled": True}
        self.appeler(
            "sendMessage", chat_id=chat_id, text=texte, link_preview_options=apercu, **options
        )

    def ecouter(self) -> None:
        """Attend les messages et les traite. Un échec (409, réseau) se réessaie au tour suivant."""
        try:
            recus = self.appeler(
                "getUpdates",
                offset=self.suite,
                timeout=0 if self.arret else ECOUTE,
                allowed_updates=["message", "callback_query"],
            )
        except EchecTelegram as e:
            if self.a_l_ecoute:
                journal(f"Écoute de Telegram interrompue ({e}), nouvel essai toutes les 5 s.")
            self.a_l_ecoute = False
            self.attendre(5)
            return
        if not self.a_l_ecoute:
            journal("Écoute de Telegram rétablie.")
        self.a_l_ecoute = True
        if self.arret:  # appel de confirmation : ce qui arrive ici sera traité au redémarrage
            return
        for maj in recus:
            self.suite = maj["update_id"] + 1
            try:
                self.traiter(maj)
            except Exception as e:  # une mise à jour ne bloque jamais les suivantes
                journal(f"Une demande n'a pas abouti ({type(e).__name__}).")
            if self.arret:
                break

    # Parcours

    def traiter(self, maj: dict) -> None:
        rappel = maj.get("callback_query")
        if rappel:
            try:
                self.appeler("answerCallbackQuery", callback_query_id=rappel["id"])
            except EchecTelegram:
                pass  # rappel trop vieux : le choix compte quand même
        message = (rappel or maj).get("message") or {}
        if message.get("chat", {}).get("type") != "private":
            return
        chat_id = message["chat"]["id"]
        try:
            if rappel:
                self.appui(chat_id, message["message_id"], rappel.get("data", ""))
            else:
                self.commande(chat_id, message.get("text", ""))
        except EchecTelegram as e:
            if e.code != 403:
                raise
            self.oublier(chat_id)  # bot bloqué par la personne

    def commande(self, chat_id: int, texte: str) -> None:
        nom, _, argument = texte.partition(" ")
        nom = nom.split("@")[0].lower()
        argument = argument.strip().lower()
        if nom == "/start" and (argument in DOMAINES or argument == TOUS):
            self.choisir(chat_id, argument, True)
            suite = "Les offres déjà ouvertes arrivent dans quelques minutes."
            self.envoyer(chat_id, f"{resume(self.choix(chat_id))}\n\n{suite}\n{PIED}")
        elif nom in ("/start", "/domaines"):
            texte = ACCUEIL if nom == "/start" else CHOISIR
            self.envoyer(chat_id, texte, reply_markup=clavier(self.choix(chat_id)))
        elif nom == "/offres":
            self.envoyer_ouvertes(chat_id)
        elif nom == "/stop":
            self.oublier(chat_id)
            self.envoyer(chat_id, EFFACE)
        elif nom == "/id":
            self.envoyer(chat_id, f"Ton identifiant Telegram : {chat_id}")
        else:
            reponses = {"/confidentialite": CONFIDENTIALITE, "/aide": AIDE}
            self.envoyer(chat_id, reponses.get(nom, INCOMPRIS))

    def appui(self, chat_id: int, message_id: int, donnee: str) -> None:
        slug = donnee[1:]
        if donnee == "ok":
            choix = self.choix(chat_id)
            if not choix:
                self.envoyer(chat_id, AUCUN_DOMAINE)
                return
            self.appeler(
                "editMessageText", chat_id=chat_id, message_id=message_id, text=resume(choix)
            )
            self.envoyer_ouvertes(chat_id)
        elif slug in DOMAINES or slug == TOUS:
            self.choisir(chat_id, slug, donnee[0] == "+")
            self.appeler(
                "editMessageReplyMarkup",
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=clavier(self.choix(chat_id)),
            )

    def choix(self, chat_id: int) -> set[str]:
        lignes = self.conn.execute("SELECT domaine FROM choix WHERE chat_id = ?", (chat_id,))
        return {domaine for (domaine,) in lignes}

    def choisir(self, chat_id: int, slug: str, coche: bool) -> None:
        avant = self.choix(chat_id)
        if slug == TOUS:
            apres = {TOUS} if coche else set()
        elif coche:
            apres = avant if TOUS in avant else avant | {slug}
        else:
            apres = (set(DOMAINES) if TOUS in avant else avant) - {slug}
        if apres == avant:
            return
        with self.conn:
            self.conn.execute(
                "INSERT INTO abonne VALUES (?, ?)"
                " ON CONFLICT (chat_id) DO UPDATE SET date = excluded.date",
                (chat_id, _iso(self.maintenant())),
            )
            self.conn.execute("DELETE FROM choix WHERE chat_id = ?", (chat_id,))
            self.conn.executemany("INSERT INTO choix VALUES (?, ?)", [(chat_id, s) for s in apres])

    def oublier(self, chat_id: int) -> None:
        with self.conn:  # choix et envois partent avec (ON DELETE CASCADE)
            self.conn.execute("DELETE FROM abonne WHERE chat_id = ?", (chat_id,))

    # Offres

    def ouvertes(self, chat_id: int) -> list[dict]:
        """Offres de ses domaines encore ouvertes à cet instant."""
        choix, maintenant = self.choix(chat_id), self.maintenant()
        return [
            o
            for o in self.offres
            if (TOUS in choix or o["domaine"] in choix) and _ouverte(o["date_cloture"], maintenant)
        ]

    def envoyer_offres(self, chat_id: int, offres: list[dict], entete: str | None = None) -> int:
        """Envoie les offres et les marque ; renvoie le nombre de messages."""
        messages = formater(offres, self.maintenant(), entete)
        for texte, codes in messages:
            # Validé seulement si l'envoi réussit. Écrire d'abord : sur une base en panne, rien ne
            # part, au lieu de renvoyer les mêmes offres toutes les 5 minutes.
            with self.conn:
                self.conn.executemany(
                    "INSERT OR IGNORE INTO envoi VALUES (?, ?)", [(chat_id, c) for c in codes]
                )
                self.envoyer(chat_id, texte)
        return len(messages)

    def envoyer_ouvertes(self, chat_id: int) -> None:
        if not self.choix(chat_id):
            self.envoyer(chat_id, AUCUN_DOMAINE)
        elif self.offres is None:
            self.envoyer(chat_id, INDISPONIBLE)
        elif offres := self.ouvertes(chat_id):
            s = "s" if len(offres) > 1 else ""
            self.envoyer_offres(chat_id, offres, f"📋 {len(offres)} offre{s} ouverte{s}")
        else:
            self.envoyer(chat_id, AUCUNE_OFFRE)

    def alerter(self) -> None:
        """Envoie à chaque abonné les offres ouvertes de ses domaines qu'il n'a jamais reçues."""
        limite = _iso(self.maintenant() - REPOS)
        abonnes = self.conn.execute(
            "SELECT chat_id FROM abonne WHERE date <= ?", (limite,)
        ).fetchall()
        messages = echecs = retires = pannes = 0
        for (chat_id,) in abonnes:
            if self.arret:
                break
            lignes = self.conn.execute("SELECT code FROM envoi WHERE chat_id = ?", (chat_id,))
            deja = {code for (code,) in lignes}
            try:
                nouvelles = [o for o in self.ouvertes(chat_id) if o["code"] not in deja]
                messages += self.envoyer_offres(chat_id, nouvelles)
                if nouvelles:
                    pannes = 0
            except EchecTelegram as e:
                if e.code == 403:
                    self.oublier(chat_id)
                    retires += 1
                    continue
                echecs += 1
                if e.code == 429:
                    self.alertes_dues = True  # reprend dès la fin de l'attente demandée
                    break
                pannes = pannes + 1 if e.code is None or e.code >= 500 else 0
                if pannes == PANNE:
                    break
        if messages or echecs or retires:
            journal(
                f"Alertes : {messages} message(s) envoyé(s), {echecs} échec(s), "
                f"{retires} abonné(s) retiré(s)."
            )

    # Données publiques

    def lire(self, nom: str):
        requete = Request(f"{self.donnees}/{nom}", headers={"User-Agent": USER_AGENT})
        with self.ouvrir(requete, timeout=15) as reponse:
            return json.load(reponse)

    def relever(self) -> None:
        """Relit meta.json, et offres.json si le relevé a changé."""
        maintenant = self.maintenant()
        try:
            releve = _iso(datetime.fromisoformat(self.lire("meta.json")["dernier_releve"]))
            if releve != self.releve:
                self.releve, self.stable_le = releve, maintenant + CACHE
            if self.stable_le is None:
                return
            # Le cache peut servir l'ancien offres.json : relu jusqu'à ce qu'il ait expiré.
            self.offres = [_offre(o) for o in self.lire("offres.json")["offres"]]
            if maintenant >= self.stable_le:
                self.stable_le = None
                self.purger()
        except Exception as e:
            journal(f"Données du dépôt illisibles ({type(e).__name__}), nouvel essai dans 5 min.")

    def purger(self) -> None:
        """Oublie les envois des offres closes et sorties de offres.json."""
        if not self.offres:  # fichier vide, anormal : ne pas tout renvoyer ensuite
            return
        presentes = {o["code"] for o in self.offres}
        codes = self.conn.execute("SELECT DISTINCT code FROM envoi").fetchall()
        with self.conn:
            self.conn.executemany(
                "DELETE FROM envoi WHERE code = ?", [c for c in codes if c[0] not in presentes]
            )

    # Relevés à l'heure

    def tenir_creneau(self) -> None:
        """Déclenche le relevé du créneau une fois, vérifie 20 min après, réessaie puis prévient."""
        if not self.github:
            return
        maintenant = self.maintenant()
        jours = (maintenant.date() - timedelta(days=1), maintenant.date())
        passes = [datetime.combine(j, c) for j in jours for c in CRENEAUX]
        debut = max(d for d in passes if d <= maintenant)
        fait = self.releve is not None and datetime.fromisoformat(self.releve) >= debut
        ligne = self.conn.execute(
            "SELECT essais, verifier_le FROM creneau WHERE debut = ?", (_iso(debut),)
        ).fetchone()
        if ligne is None:
            if not fait and maintenant - debut < RATTRAPAGE:
                # Noté avant l'appel, et par un seul bot même pendant un redéploiement.
                with self.conn:
                    self.conn.execute("DELETE FROM creneau WHERE debut < ?", (_iso(debut),))
                    pris = self.conn.execute(
                        "INSERT OR IGNORE INTO creneau VALUES (?, 1, ?)",
                        (_iso(debut), _iso(maintenant + VERIFICATION)),
                    ).rowcount
                if pris:
                    self.declencher(debut)
            return
        essais, verifier_le = ligne
        if verifier_le is None or maintenant < datetime.fromisoformat(verifier_le):
            return
        if fait:
            self.clore()
        elif essais == 1:
            with self.conn:
                pris = self.conn.execute(
                    "UPDATE creneau SET essais = 2, verifier_le = ? WHERE essais = 1",
                    (_iso(maintenant + VERIFICATION),),
                ).rowcount
            if pris:
                self.declencher(debut)
        else:
            self.clore()
            self.prevenir(debut, "toujours pas fait après deux tentatives.")

    def clore(self) -> None:
        with self.conn:
            self.conn.execute("UPDATE creneau SET verifier_le = NULL")

    def declencher(self, debut: datetime) -> None:
        requete = Request(
            RELEVE,
            data=json.dumps({"ref": "main"}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.github}",
                "Accept": "application/vnd.github+json",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with self.ouvrir(requete, timeout=15):  # 200 ou 204 selon la version de l'API
                journal(f"Créneau de {debut:%H:%M} UTC : relevé demandé à GitHub.")
        except HTTPError as e:
            journal(f"Créneau de {debut:%H:%M} UTC : refus de GitHub (HTTP {e.code}).")
            if e.code in (401, 403):
                self.clore()
                self.prevenir(debut, f"GitHub refuse GITHUB_TOKEN (HTTP {e.code}).")
        except Exception:
            journal(f"Créneau de {debut:%H:%M} UTC : GitHub injoignable.")

    def prevenir(self, debut: datetime, raison: str) -> None:
        journal(f"Créneau de {debut:%H:%M} UTC : {raison}")
        if not self.admin:
            return
        heure = f"{debut.astimezone(BENIN):%H h %M}".lstrip("0")
        try:
            self.envoyer(self.admin, f"⚠️ Relevé de {heure} (heure du Bénin) : {raison}")
        except EchecTelegram as e:
            journal(f"Message à ADMIN_CHAT_ID non envoyé ({e}).")

    # Boucle

    def tour(self) -> None:
        if self.maintenant() >= self.prochaine_lecture:
            self.prochaine_lecture = self.maintenant() + LECTURE
            self.relever()
            self.alertes_dues = True
        self.tenir_creneau()
        self.ecouter()
        # Si l'écoute échoue (409), un autre bot tourne peut-être encore : il alerte, pas nous.
        if self.alertes_dues and self.a_l_ecoute and self.offres is not None:
            self.alertes_dues = False
            self.alerter()


def lancer(env=os.environ) -> int:
    def variable(nom: str, defaut: str = "") -> str:
        return env.get(nom, "").strip() or defaut

    jeton = variable("TELEGRAM_BOT_TOKEN")
    if not jeton:
        journal("TELEGRAM_BOT_TOKEN absent : le bot ne peut pas démarrer.")
        return 1
    try:
        bot = Bot(
            jeton,
            variable("BASE_ABONNES", "/donnees/abonnes.sqlite"),
            github=variable("GITHUB_TOKEN"),
            admin=variable("ADMIN_CHAT_ID"),
            donnees=variable("DONNEES_URL", DONNEES).rstrip("/"),
            ouvrir=urlopen,
        )
    except sqlite3.Error:
        journal("BASE_ABONNES inaccessible : le dossier doit exister et être accessible au bot.")
        return 1

    def arreter(*_) -> None:
        bot.arret = True

    signal.signal(signal.SIGTERM, arreter)
    signal.signal(signal.SIGINT, arreter)
    try:
        try:
            bot.appeler(
                "setMyCommands",
                commands=[{"command": c, "description": d} for c, d in COMMANDES.items()],
                scope={"type": "all_private_chats"},
            )
        except EchecTelegram as e:
            if e.code in (401, 404):
                journal(f"TELEGRAM_BOT_TOKEN refusé par Telegram ({e}).")
                return 1
            journal(f"Menu des commandes non déclaré ({e}).")
        if not bot.github:
            journal("GITHUB_TOKEN absent : le bot ne déclenchera aucun relevé.")
        (abonnes,) = bot.conn.execute("SELECT count(*) FROM abonne").fetchone()
        journal(f"Bot démarré, {abonnes} abonné(s).")
        while not bot.arret:
            try:
                bot.tour()
            except Exception as e:  # base verrouillée ou pleine : on garde le service debout
                journal(f"Tour interrompu ({type(e).__name__}).")
                bot.attendre(5)
        bot.ecouter()  # confirme les messages déjà traités, sinon ils seraient rejoués
        journal("Bot arrêté.")
        return 0
    finally:
        bot.conn.close()
