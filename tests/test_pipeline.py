import sqlite3

import pytest
from conftest import OFFRE, page_avec

from psie_observatoire import pipeline
from psie_observatoire.parse import ErreurParsing
from psie_observatoire.pipeline import executer, reconstruire


@pytest.fixture
def brut(tmp_path):
    dossier = tmp_path / "raw"
    dossier.mkdir()
    (dossier / "2026-12-20-0800.html").write_text(page_avec([]), "utf-8")
    (dossier / "2026-12-21-0800.html").write_text(page_avec([OFFRE]), "utf-8")
    return dossier


def test_run_archive_une_page_expurgee(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "telecharger", lambda: (200, page_avec([OFFRE]).encode()))
    assert executer(tmp_path / "psie.sqlite", tmp_path / "raw") == 1
    (fichier,) = (tmp_path / "raw").glob("*.html")
    assert "contact@exemple.bj" not in fichier.read_text("utf-8")


def test_page_illisible_en_quarantaine(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "telecharger", lambda: (200, b"<html>autre site</html>"))
    with pytest.raises(ErreurParsing, match="quarantaine"):
        executer(tmp_path / "psie.sqlite", tmp_path / "raw")
    assert not (tmp_path / "raw").exists() or not list((tmp_path / "raw").iterdir())
    assert len(list((tmp_path / "quarantaine").glob("*.html"))) == 1
    assert not (tmp_path / "psie.sqlite").exists()


def test_reconstruction_garde_les_notifications(tmp_path, brut):
    base = tmp_path / "psie.sqlite"
    reconstruire(base, brut)
    with sqlite3.connect(base) as conn:
        conn.execute("UPDATE offre SET notifiee_le = '2026-12-21'")
    conn.close()

    assert reconstruire(base, brut) == 2
    conn = sqlite3.connect(base)
    assert conn.execute("SELECT count(*), sum(nb_lignes) FROM releve").fetchone() == (2, 1)
    assert conn.execute("SELECT code, notifiee_le FROM offre").fetchall() == [
        ("D100001/COM-01", "2026-12-21")
    ]
    conn.close()
    assert not (tmp_path / "psie.sqlite.tmp").exists()


def test_reconstruction_calcule_le_classement_et_garde_notifiee_le(tmp_path, brut):
    base = tmp_path / "psie.sqlite"
    reconstruire(base, brut)
    with sqlite3.connect(base) as conn:
        conn.execute("UPDATE offre SET notifiee_le = '2026-12-21', famille = NULL")
    conn.close()

    reconstruire(base, brut)
    conn = sqlite3.connect(base)
    assert conn.execute(
        "SELECT famille, niveau_diplome, departement, notifiee_le FROM offre"
    ).fetchall() == [("commerce", "BAC", "Atlantique", "2026-12-21")]
    conn.close()


def test_echec_laisse_la_base_intacte(tmp_path, brut):
    base = tmp_path / "psie.sqlite"
    reconstruire(base, brut)
    avant = base.read_bytes()
    (brut / "2026-12-22-0800.html").write_text("<html>page cassée</html>", "utf-8")

    with pytest.raises(ErreurParsing):
        reconstruire(base, brut)
    assert base.read_bytes() == avant
    assert not (tmp_path / "psie.sqlite.tmp").exists()


def test_dossier_vide_refuse(tmp_path):
    with pytest.raises(FileNotFoundError):
        reconstruire(tmp_path / "psie.sqlite", tmp_path)
