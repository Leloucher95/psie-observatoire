import json
from pathlib import Path

from conftest import OFFRE, page_avec

from psie_observatoire.controle import controler, controler_page
from psie_observatoire.parse import expurger

RACINE = Path(__file__).parents[1]


def test_donnees_publiees_sans_coordonnees():
    """Garde-fou : tout ce qui est versionné (data/raw, fixtures, site/data) passe le contrôle."""
    dossiers = [RACINE / "data" / "raw", RACINE / "tests" / "fixtures", RACINE / "site" / "data"]
    assert controler(dossiers) == []


def test_page_non_expurgee_refusee_sans_citer_les_valeurs():
    offre = {**OFFRE, "motivations": "Joindre le 97 12 34 56"}
    problemes = controler_page(page_avec([offre]), "x.html")
    assert problemes == [
        "x.html : offre 0, champs d'entreprise interdits ['email', 'mobile_phone']",
        "x.html : offre 0, adresse e-mail",
        "x.html : offre 0, numéro de téléphone",
    ]
    assert not any("exemple.bj" in p or "97 12" in p for p in problemes)


def test_coordonnees_dans_la_fiche_metier_refusees_sans_les_citer():
    metier = {**OFFRE["work"], "activities": "Écrire à rh@exemple.bj\n;Appeler le 97 12 34 56"}
    offre = {**OFFRE, "work": metier, "company": {"id": 9, "name": "Exemple SARL"}}
    problemes = controler_page(page_avec([offre]), "x.html")
    assert problemes == [
        "x.html : offre 0, adresse e-mail",
        "x.html : offre 0, numéro de téléphone",
    ]
    assert not any("exemple.bj" in p or "97 12" in p for p in problemes)
    assert controler_page(expurger(page_avec([offre])), "x.html") == []


def test_numero_dans_le_sigle_refuse():
    offre = {**OFFRE, "company": {"id": 1, "code": "E124447", "sigle": "SIGLE 97123456"}}
    assert controler_page(page_avec([offre]), "x.html") == [
        "x.html : offre 0, numéro dans le nom ou le sigle de l'entreprise"
    ]
    sain = {**OFFRE, "company": {"id": 1, "code": "E124447", "sigle": "SOGEC.COM"}}
    assert controler_page(page_avec([sain]), "x.html") == []


def test_page_expurgee_acceptee():
    offre = {**OFFRE, "motivations": "Joindre le 97 12 34 56"}
    assert controler_page(expurger(page_avec([offre])), "x.html") == []


def test_page_illisible_refusee(tmp_path):
    (tmp_path / "a.html").write_text("<html>rien</html>", "utf-8")
    assert controler([tmp_path]) == [
        f"{(tmp_path / 'a.html').as_posix()} : illisible (attribut data-page introuvable)"
    ]


def test_json_du_site_avec_coordonnees_refuse_sans_les_citer(tmp_path):
    offres = {"offres": [{"poste": "Écrire à rh@exemple.bj"}, {"lieu": "Appeler le 97 12 34 56"}]}
    (tmp_path / "offres.json").write_text(json.dumps(offres, ensure_ascii=False), "utf-8")
    (tmp_path / "meta.json").write_text("{pas du json", "utf-8")
    (tmp_path / "stats.json").write_text('{"total": {"offres": 26, "postes": 27}}', "utf-8")
    problemes = controler([tmp_path])
    assert problemes == [
        f"{(tmp_path / 'meta.json').as_posix()} : illisible (JSON invalide)",
        f"{(tmp_path / 'offres.json').as_posix()} : adresse e-mail",
        f"{(tmp_path / 'offres.json').as_posix()} : numéro de téléphone",
    ]
    assert not any("exemple.bj" in p or "97 12" in p for p in problemes)
