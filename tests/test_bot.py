"""Bot Telegram : faux Telegram, faux GitHub, faux dépôt de données et horloge simulée."""

import io
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError, URLError

import pytest

from psie_observatoire import bot as module
from psie_observatoire.bot import DOMAINES, Bot, lancer
from psie_observatoire.classe import FAMILLES

JETON = "123456:JETON-SECRET"
GITHUB = "ghp_SECRET"
ANNA, BILAL = 700000001, 700000002
ADMIN = "700000009"  # variable d'environnement, donc du texte
MIDI = datetime(2026, 12, 22, 12, tzinfo=UTC)


def offre(code, famille, poste="Poste", cloture="2026-12-26T17:30+01:00"):
    return {
        "code": code,
        "poste": poste,
        "famille": famille,
        "secteur": famille.capitalize(),
        "niveau": "BAC+3",
        "diplome": "BAC+3 en gestion",
        "postes": 2,
        "lieu": "Cotonou",
        "cloture_le": cloture,
    }


INFO = offre("D1/TICM-01", "informatique", "Développeur web")
COMPTA = offre("D2/CPTG-01", "comptabilité-gestion", "Comptable")
CLOSE = offre("D0/TICM-02", "informatique", "Poste clos", "2026-12-20T17:30+01:00")


class Faux:
    """Remplace urlopen. `echecs[(méthode, chat_id)]` : codes HTTP (ou None = réseau) à rendre."""

    def __init__(self):
        self.heure = MIDI
        self.releve = "2026-12-22T08:20:00+00:00"
        self.offres = [CLOSE, INFO, COMPTA]
        self.updates = []
        self.appels = []  # (méthode, paramètres)
        self.lancements = []  # heures des POST vers GitHub
        self.reponses_github = []
        self.echecs = {}
        self.retry_after = 7

    def pause(self, secondes):
        self.heure += timedelta(seconds=secondes)

    def _echec(self, url, code):
        if code is None:
            raise URLError(f"injoignable : {url}")
        corps = {"ok": False, "parameters": {"retry_after": self.retry_after}}
        raise HTTPError(url, code, "refus", {}, io.BytesIO(json.dumps(corps).encode()))

    def __call__(self, requete, timeout):
        url = requete.full_url
        if url.startswith("https://donnees.test/"):
            nom = url.rsplit("/", 1)[1]
            if echecs := self.echecs.get(nom):
                self._echec(url, echecs.pop(0))
            contenu = {
                "meta.json": {"dernier_releve": self.releve},
                "offres.json": {"offres": self.offres},
            }
            return io.BytesIO(json.dumps(contenu[nom]).encode())
        if url.startswith("https://api.github.com/"):
            assert url.endswith(
                "/repos/Leloucher95/psie-observatoire/actions/workflows/scrape.yml/dispatches"
            )
            assert requete.get_method() == "POST"
            assert requete.get_header("Authorization") == f"Bearer {GITHUB}"
            assert json.loads(requete.data) == {"ref": "main"}
            self.lancements.append(self.heure)
            code = self.reponses_github.pop(0) if self.reponses_github else 204
            if code not in (200, 204):
                self._echec(url, code)
            return io.BytesIO(b"" if code == 204 else b'{"workflow_run_id": 1}')
        debut = f"https://api.telegram.org/bot{JETON}/"
        assert url.startswith(debut)
        methode, parametres = url[len(debut) :], json.loads(requete.data)
        if echecs := self.echecs.get((methode, parametres.get("chat_id"))):
            self._echec(url, echecs.pop(0))
        self.appels.append((methode, parametres))
        resultat = True
        if methode == "getUpdates":
            if parametres["timeout"]:
                self.pause(parametres["timeout"])
            debut_maj = parametres["offset"]
            resultat = [u for u in self.updates if u["update_id"] >= debut_maj]
        return io.BytesIO(json.dumps({"ok": True, "result": resultat}).encode())

    # Ce que fait une personne

    def ecrit(self, chat_id, texte, type_="private"):
        message = {
            "chat": {"id": chat_id, "type": type_, "username": "pseudo_secret"},
            "from": {"id": chat_id, "first_name": "Prenom_secret"},
        } | ({"text": texte} if texte is not None else {"photo": []})
        self.updates.append({"update_id": len(self.updates) + 1, "message": message})

    def appuie(self, chat_id, donnee, type_="private"):
        rappel = {
            "id": f"r{len(self.updates)}",
            "data": donnee,
            "message": {"message_id": 55, "chat": {"id": chat_id, "type": type_}},
        }
        self.updates.append({"update_id": len(self.updates) + 1, "callback_query": rappel})

    # Ce que la personne reçoit

    def recus(self, chat_id):
        return [p["text"] for m, p in self.appels if m == "sendMessage" and p["chat_id"] == chat_id]

    def alertes(self, chat_id):
        return [t for t in self.recus(chat_id) if t.startswith("🆕")]

    def dernier(self, methode):
        return [p for m, p in self.appels if m == methode][-1]


@pytest.fixture
def faux():
    return Faux()


@pytest.fixture
def base(tmp_path):
    return tmp_path / "abonnes.sqlite"


@pytest.fixture
def creer(faux, base):
    ouverts = []

    def _creer(**options):
        reglages = {"github": "", "admin": "", "donnees": "https://donnees.test"} | options
        ouverts.append(
            Bot(
                JETON,
                base,
                **reglages,
                ouvrir=faux,
                maintenant=lambda: faux.heure,
                pause=faux.pause,
            )
        )
        return ouverts[-1]

    yield _creer
    for ouvert in ouverts:
        ouvert.conn.close()


def tourner(bot, faux, minutes=0):
    """Au moins un tour, puis jusqu'à `minutes` plus tard."""
    fin = faux.heure + timedelta(minutes=minutes)
    bot.tour()
    while faux.heure < fin:
        bot.tour()


def abonner(bot, faux, chat_id, *domaines):
    for domaine in domaines:
        faux.appuie(chat_id, f"+{domaine}")
    tourner(bot, faux)


def cases(clavier):
    return {b["callback_data"]: b["text"] for rangee in clavier["inline_keyboard"] for b in rangee}


# Parcours


def test_les_16_familles_ont_un_domaine_en_ascii():
    assert {famille for famille, _ in DOMAINES.values()} == set(FAMILLES.values())
    assert list(DOMAINES)[:2] == ["commerce", "informatique"]
    assert set(list(DOMAINES)[-2:]) == {"entrepreneuriat", "environnement-sante"}
    for slug in DOMAINES:
        assert slug.isascii() and len(f"+{slug}") <= 64


def test_start_accueille_avec_les_cases(faux, creer):
    faux.ecrit(ANNA, "/start")
    tourner(creer(), faux)
    message = faux.dernier("sendMessage")
    assert "Projet indépendant, non officiel" in message["text"]
    boutons = cases(message["reply_markup"])
    assert boutons["+informatique"] == "☐ Informatique et multimédia"
    assert boutons["+tous"] == "☐ Tous les domaines"
    assert boutons["ok"] == "Terminé"
    assert len(boutons) == 18


def test_cocher_puis_decocher_modifie_le_meme_message(faux, creer):
    bot = creer()
    faux.appuie(ANNA, "+informatique")
    tourner(bot, faux)
    modif = faux.dernier("editMessageReplyMarkup")
    assert (modif["chat_id"], modif["message_id"]) == (ANNA, 55)
    assert cases(modif["reply_markup"])["-informatique"].startswith("☑")
    assert bot.choix(ANNA) == {"informatique"}

    faux.appuie(ANNA, "-informatique")
    tourner(bot, faux)
    assert "+informatique" in cases(faux.dernier("editMessageReplyMarkup")["reply_markup"])
    assert bot.choix(ANNA) == set()
    assert faux.recus(ANNA) == []
    assert sum(m == "answerCallbackQuery" for m, _ in faux.appels) == 2


def test_tous_les_domaines_puis_en_retirer_un(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "tous")
    assert bot.choix(ANNA) == {"tous"}
    textes = cases(faux.dernier("editMessageReplyMarkup")["reply_markup"])
    assert sum(t.startswith("☑") for t in textes.values()) == 17

    faux.appuie(ANNA, "-btp")
    tourner(bot, faux)
    assert bot.choix(ANNA) == set(DOMAINES) - {"btp"}


def test_rappel_inconnu_ou_impossible_a_acquitter(faux, creer):
    bot = creer()
    faux.echecs["answerCallbackQuery", None] = [400]
    faux.appuie(ANNA, "+informatique")  # rappel trop vieux : le choix compte quand même
    faux.appuie(ANNA, "+inconnu")
    faux.appuie(ANNA, "")
    tourner(bot, faux)
    assert bot.choix(ANNA) == {"informatique"}


def test_termine_resume_et_envoie_les_offres_ouvertes(faux, creer):
    bot = creer()
    faux.appuie(ANNA, "+informatique")
    faux.appuie(ANNA, "ok")
    tourner(bot, faux)
    resume = faux.dernier("editMessageText")
    assert "Informatique et multimédia" in resume["text"]
    assert "reply_markup" not in resume
    (texte,) = faux.recus(ANNA)
    assert "1 offre ouverte" in texte and "Développeur web" in texte
    assert "Comptable" not in texte and "Poste clos" not in texte
    assert "https://psie.bj/postes-ouverts" in texte

    tourner(bot, faux, 10)
    assert faux.alertes(ANNA) == []  # déjà envoyées par « Terminé »


def test_termine_sans_offre_ou_sans_domaine(faux, creer):
    bot = creer()
    faux.appuie(ANNA, "ok")
    tourner(bot, faux)
    assert "au moins un domaine" in faux.recus(ANNA)[-1]
    faux.appuie(ANNA, "+energie")
    faux.appuie(ANNA, "ok")
    tourner(bot, faux)
    assert faux.recus(ANNA)[-1] == (
        "Aucune offre ouverte pour l'instant, je t'écris dès qu'il y en a."
    )


def test_lien_direct_abonne_sans_effacer_les_autres(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "btp")
    faux.ecrit(ANNA, "/start informatique")
    tourner(bot, faux)
    assert bot.choix(ANNA) == {"btp", "informatique"}
    texte = faux.recus(ANNA)[-1]
    assert "BTP" in texte and "Informatique" in texte
    assert "Projet indépendant, non officiel" in texte

    faux.ecrit(BILAL, "/start nimporte")
    tourner(bot, faux)
    assert bot.choix(BILAL) == set()
    assert "reply_markup" in faux.dernier("sendMessage")


def test_stop_efface_tout(faux, creer, base):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    abonner(bot, faux, BILAL, "informatique")
    faux.ecrit(ANNA, "/offres")
    faux.ecrit(BILAL, "/offres")
    tourner(bot, faux)
    faux.ecrit(ANNA, "/stop")
    tourner(bot, faux)
    assert "effacé" in faux.recus(ANNA)[-1]
    for table in ("abonne", "choix", "envoi"):
        assert bot.conn.execute(f"SELECT DISTINCT chat_id FROM {table}").fetchall() == [(BILAL,)]
    avant = len(faux.recus(ANNA))
    faux.offres.append(offre("D3/TICM-01", "informatique"))
    faux.releve = "2026-12-22T12:05:00+00:00"
    tourner(bot, faux, 15)
    assert len(faux.recus(ANNA)) == avant and len(faux.alertes(BILAL)) == 1


def test_commandes_d_information(faux, creer):
    bot = creer()
    for texte in ("/confidentialite", "/aide", "/id", "/domaines", "bonjour", None, "/inconnue"):
        faux.ecrit(ANNA, texte)
    tourner(bot, faux)
    confidentialite, aide, identifiant, domaines, *autres = faux.recus(ANNA)
    assert "/stop efface tout" in confidentialite
    assert "/domaines" in aide and "/confidentialite" in aide
    assert str(ANNA) in identifiant
    assert "domaines" in domaines
    assert len(autres) == 3 and all("/aide" in t for t in autres)


def test_groupes_et_canaux_ignores(faux, creer):
    bot = creer()
    faux.ecrit(-100, "/start informatique", "supergroup")
    faux.appuie(-100, "+informatique", "group")
    tourner(bot, faux)
    assert {m for m, _ in faux.appels} == {"getUpdates", "answerCallbackQuery"}
    assert bot.conn.execute("SELECT count(*) FROM abonne").fetchone() == (0,)


def test_la_base_ne_contient_que_le_necessaire(faux, creer, base):
    bot = creer()
    faux.ecrit(ANNA, "/start informatique")
    faux.ecrit(ANNA, "texte_secret")
    tourner(bot, faux, 10)
    contenu = "\n".join(bot.conn.iterdump())
    assert str(ANNA) in contenu
    for secret in ("pseudo_secret", "Prenom_secret", "texte_secret", JETON):
        assert secret not in contenu


# Alertes


def test_alerte_filtree_par_domaine(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    abonner(bot, faux, BILAL, "tous")
    faux.offres.append(offre("D9/X-01", "autre", "Métier rare"))
    faux.releve = "2026-12-22T12:01:00+00:00"
    tourner(bot, faux, 15)
    (anna,), (bilal,) = faux.alertes(ANNA), faux.alertes(BILAL)
    assert "1 nouvelle offre" in anna and "Développeur web" in anna and "Comptable" not in anna
    assert "3 nouvelles offres" in bilal and "Métier rare" in bilal


def test_offre_close_jamais_envoyee(faux, creer):
    bot = creer()
    faux.offres = [CLOSE, offre("D4/TICM-01", "informatique", cloture="2026-12-22T13:01+01:00")]
    abonner(bot, faux, ANNA, "informatique")  # ouverte au relevé, close (12:01 UTC) à l'envoi
    tourner(bot, faux, 15)
    assert faux.recus(ANNA) == []


def test_attend_deux_minutes_apres_le_dernier_choix(faux, creer):
    bot = creer()
    tourner(bot, faux, 4)
    abonner(bot, faux, ANNA, "informatique")
    choisi = faux.heure
    while not faux.alertes(ANNA):
        bot.tour()
    assert faux.heure - choisi >= timedelta(minutes=2)


def test_pas_de_doublon_apres_redemarrage(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    tourner(bot, faux, 10)
    assert len(faux.alertes(ANNA)) == 1
    faux.updates.clear()
    tourner(creer(), faux, 15)
    assert len(faux.alertes(ANNA)) == 1


def test_offres_json_en_retard_sur_meta_json(faux, creer):
    """Le cache de GitHub peut servir l'ancien offres.json après le nouveau meta.json."""
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    tourner(bot, faux, 15)
    faux.releve = "2026-12-22T12:16:00+00:00"
    tourner(bot, faux, 6)  # ancien offres.json
    faux.offres = [*faux.offres, offre("D5/TICM-01", "informatique", "Arrivée tard")]
    tourner(bot, faux, 6)
    assert "Arrivée tard" in faux.alertes(ANNA)[-1]


def test_offres_json_illisible_relu_plus_tard(faux, creer):
    bot = creer()
    faux.echecs["offres.json"] = [500, None, 500, 500]
    abonner(bot, faux, ANNA, "informatique")
    faux.ecrit(ANNA, "/offres")
    tourner(bot, faux)
    assert "réessaie" in faux.recus(ANNA)[-1]
    tourner(bot, faux, 30)
    assert len(faux.alertes(ANNA)) == 1


def test_purge_les_envois_des_offres_sorties_des_json(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "tous")
    tourner(bot, faux, 15)
    faux.offres = [INFO]
    faux.releve = "2026-12-22T12:16:00+00:00"
    tourner(bot, faux, 20)
    assert bot.conn.execute("SELECT code FROM envoi").fetchall() == [(INFO["code"],)]


def test_grosse_vague_decoupee_et_marquee_message_par_message(faux, creer):
    bot = creer()
    faux.offres = [offre(f"D{i}/TICM-01", "informatique", f"Poste {i} " * 8) for i in range(80)]
    abonner(bot, faux, ANNA, "informatique")
    faux.heure += timedelta(minutes=3)
    envoyer = bot.envoyer

    def coupe_au_deuxieme(*args, **options):
        envoyer(*args, **options)
        faux.echecs["sendMessage", ANNA] = [500]

    bot.envoyer = coupe_au_deuxieme
    tourner(bot, faux, 5)
    bot.envoyer = envoyer
    marquees = bot.conn.execute("SELECT count(*) FROM envoi").fetchone()[0]
    assert len(faux.alertes(ANNA)) == 1 and 0 < marquees < 80
    faux.echecs.clear()
    tourner(bot, faux, 6)
    assert bot.conn.execute("SELECT count(*) FROM envoi").fetchone() == (80,)
    assert all(len(t) <= 4000 for t in faux.recus(ANNA))


def test_403_supprime_l_abonne_et_les_autres_recoivent(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    abonner(bot, faux, BILAL, "informatique")
    faux.echecs["sendMessage", ANNA] = [403]
    tourner(bot, faux, 10)
    assert bot.conn.execute("SELECT chat_id FROM abonne").fetchall() == [(BILAL,)]
    assert len(faux.alertes(BILAL)) == 1


@pytest.mark.parametrize("code", [400, 500, None])
def test_autre_erreur_ne_bloque_personne_et_se_reessaie(faux, creer, code):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    abonner(bot, faux, BILAL, "informatique")
    faux.echecs["sendMessage", ANNA] = [code]
    tourner(bot, faux, 6)
    assert (len(faux.alertes(ANNA)), len(faux.alertes(BILAL))) == (0, 1)
    tourner(bot, faux, 6)
    assert (len(faux.alertes(ANNA)), len(faux.alertes(BILAL))) == (1, 1)


@pytest.mark.parametrize("attente", [7, 200])
def test_429_attend_retry_after(faux, creer, attente):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    abonner(bot, faux, BILAL, "informatique")
    faux.retry_after = attente
    faux.echecs["sendMessage", ANNA] = [429]
    refus = []
    origine = faux._echec

    def noter(url, code):
        refus.append(faux.heure)
        origine(url, code)

    faux._echec = noter
    while not faux.alertes(ANNA):
        bot.tour()
    assert faux.heure - refus[0] >= timedelta(seconds=attente)
    tourner(bot, faux, 6)
    assert len(faux.alertes(ANNA)) == len(faux.alertes(BILAL)) == 1


def test_25_envois_par_seconde_au_plus(faux, creer):
    bot = creer()
    for i in range(50):
        faux.ecrit(800000000 + i, "/aide")
    heures = []
    envoyer = bot.envoyer
    bot.envoyer = lambda *a, **k: (envoyer(*a, **k), heures.append(faux.heure))
    tourner(bot, faux)
    assert heures[49] - heures[0] >= timedelta(seconds=49 / 25)


def test_409_se_reessaie_sans_planter_ni_alerter(faux, creer):
    bot = creer()
    abonner(bot, faux, ANNA, "informatique")
    faux.echecs["getUpdates", None] = [409] * 200
    tourner(bot, faux, 10)
    assert faux.alertes(ANNA) == []  # l'autre bot s'en charge
    faux.echecs.clear()
    tourner(bot, faux, 6)
    assert len(faux.alertes(ANNA)) == 1


def test_une_mise_a_jour_malformee_ne_bloque_pas_les_suivantes(faux, creer):
    faux.updates.append({"update_id": 1, "message": {"chat": None}})
    faux.ecrit(ANNA, "/aide")
    tourner(creer(), faux)
    assert len(faux.recus(ANNA)) == 1


# Relevés à l'heure


def test_creneau_lance_une_seule_fois_meme_apres_redemarrage(faux, creer):
    faux.heure = datetime(2026, 12, 22, 16, 10, tzinfo=UTC)
    bot = creer(github=GITHUB)
    tourner(bot, faux, 9)
    assert len(faux.lancements) == 1
    assert faux.lancements[0].strftime("%H:%M") == "16:17"
    tourner(creer(github=GITHUB), faux, 5)
    faux.releve = "2026-12-22T16:18:00+00:00"
    tourner(creer(github=GITHUB), faux, 120)
    assert len(faux.lancements) == 1


@pytest.mark.parametrize(
    "heure, releve, lancements",
    [
        (datetime(2026, 12, 22, 9, 50, tzinfo=UTC), "2026-12-21T20:40:00+00:00", 1),
        (datetime(2026, 12, 22, 10, 30, tzinfo=UTC), "2026-12-21T20:40:00+00:00", 0),
        # Le secours de GitHub Actions est déjà passé.
        (datetime(2026, 12, 22, 9, 50, tzinfo=UTC), "2026-12-22T08:50:00+00:00", 0),
    ],
)
def test_rattrapage_moins_de_deux_heures_apres(faux, creer, heure, releve, lancements):
    faux.heure, faux.releve = heure, releve
    tourner(creer(github=GITHUB), faux, 1)
    assert len(faux.lancements) == lancements


@pytest.mark.parametrize("premier", [200, 204, 500])
def test_une_seule_nouvelle_tentative_puis_un_message(faux, creer, premier):
    faux.heure = datetime(2026, 12, 22, 16, 17, tzinfo=UTC)
    faux.reponses_github = [premier]
    bot = creer(github=GITHUB, admin=ADMIN)
    tourner(bot, faux, 19)
    assert len(faux.lancements) == 1
    tourner(bot, faux, 2)
    assert len(faux.lancements) == 2 and faux.recus(ADMIN) == []
    tourner(creer(github=GITHUB, admin=ADMIN), faux, 120)
    assert len(faux.lancements) == 2
    (message,) = faux.recus(ADMIN)
    assert "17 h 17" in message


@pytest.mark.parametrize("code", [401, 403])
def test_jeton_github_refuse_previent_tout_de_suite(faux, creer, code):
    faux.heure = datetime(2026, 12, 22, 16, 17, tzinfo=UTC)
    faux.reponses_github = [code]
    bot = creer(github=GITHUB, admin=ADMIN)
    tourner(bot, faux)
    assert str(code) in faux.recus(ADMIN)[0]
    tourner(bot, faux, 120)
    assert len(faux.lancements) == 1 and len(faux.recus(ADMIN)) == 1


def test_sans_jeton_github_aucun_lancement(faux, creer):
    faux.heure = datetime(2026, 12, 22, 16, 17, tzinfo=UTC)
    tourner(creer(), faux, 60)
    assert faux.lancements == []


# Démarrage, arrêt, journaux


def test_aucun_jeton_ni_identifiant_dans_les_journaux(faux, creer, capfd):
    faux.heure = datetime(2026, 12, 22, 16, 0, tzinfo=UTC)
    faux.reponses_github = [500, 403]
    faux.echecs = {
        ("getUpdates", None): [409, None, 502],
        ("sendMessage", ANNA): [None, 500, 400, 429, 403],
        ("sendMessage", ADMIN): [400],
        "meta.json": [404, None],
    }
    bot = creer(github=GITHUB, admin=ADMIN)
    faux.updates.append({"update_id": 1, "message": {"chat": None}})
    abonner(bot, faux, ANNA, "informatique")
    abonner(bot, faux, BILAL, "tous")
    tourner(bot, faux, 60)
    sortie = "".join(capfd.readouterr())
    assert sortie.count("\n") > 5
    for secret in (JETON, "SECRET", str(ANNA), str(BILAL), ADMIN, "secret", "api.telegram"):
        assert secret not in sortie


@pytest.fixture
def lancement(faux, base, monkeypatch):
    monkeypatch.setattr(module, "urlopen", faux)
    monkeypatch.setattr(module.signal, "signal", lambda *a: None)
    return {
        "TELEGRAM_BOT_TOKEN": JETON,
        "BASE_ABONNES": str(base),
        "DONNEES_URL": "https://donnees.test/",
    }


def test_lancer_sans_jeton_ou_avec_un_jeton_refuse(faux, lancement, capfd):
    assert lancer({}) == 1
    faux.echecs["setMyCommands", None] = [401]
    assert lancer(lancement) == 1
    assert "TELEGRAM_BOT_TOKEN" in "".join(capfd.readouterr())


def test_lancer_declare_les_commandes_et_s_arrete_proprement(faux, lancement, monkeypatch, capfd):
    gestionnaires = {}
    monkeypatch.setattr(module.signal, "signal", gestionnaires.__setitem__)
    faux.ecrit(ANNA, "/aide")
    origine = Bot.ecouter

    def ecouter_puis_sigterm(self):
        origine(self)
        gestionnaires[module.signal.SIGTERM](module.signal.SIGTERM, None)

    monkeypatch.setattr(Bot, "ecouter", ecouter_puis_sigterm)
    assert lancer(lancement) == 0
    commandes = {c["command"] for c in faux.dernier("setMyCommands")["commands"]}
    assert commandes == {"domaines", "offres", "stop", "confidentialite", "aide", "id"}
    # Le dernier appel confirme les mises à jour traitées : rien n'est rejoué au redémarrage.
    assert faux.dernier("getUpdates") == {
        "offset": 2,
        "timeout": 0,
        "allowed_updates": ["message", "callback_query"],
    }
    assert "GITHUB_TOKEN" in "".join(capfd.readouterr())


def test_base_inaccessible_message_clair(lancement, tmp_path, capfd):
    assert lancer(lancement | {"BASE_ABONNES": str(tmp_path / "absent" / "a.sqlite")}) == 1
    assert "BASE_ABONNES" in "".join(capfd.readouterr())


def test_les_donnees_effacees_sont_ecrasees_dans_le_fichier(creer):
    assert creer().conn.execute("PRAGMA secure_delete").fetchone() == (1,)


def test_sqlite_refuse_un_choix_sans_abonne(creer):
    with pytest.raises(sqlite3.IntegrityError):
        creer().conn.execute("INSERT INTO choix VALUES (1, 'btp')")
