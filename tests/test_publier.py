"""scripts/publier.sh face à un conflit de rebase, sur un faux dépôt distant (jamais le vrai)."""

import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import FIXTURES

from psie_observatoire.export import exporter

RACINE = Path(__file__).parents[1]
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash absent")
ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_CONFIG_COUNT": "1",  # fins de ligne gardées telles quelles, même sous Windows
    "GIT_CONFIG_KEY_0": "core.autocrlf",
    "GIT_CONFIG_VALUE_0": "false",
    # Sans uv dans le faux dépôt : même interpréteur que les tests.
    "PSIE_COMMANDE": f"{Path(sys.executable).as_posix()} -m psie_observatoire",
}


FAUX_PSIE = """
import os, runpy, sys
if sys.argv[1] == os.environ["ECHEC"]:
    open("site/data/meta.json", "w").write("abîmé")
    sys.exit(1)
runpy.run_module("psie_observatoire", run_name="__main__")
"""


def git(dossier: Path, *args: str) -> str:
    resultat = subprocess.run(
        ["git", *args],
        cwd=dossier,
        env=ENV,
        capture_output=True,
        text=True,
        check=True,
    )
    return resultat.stdout


def psie(dossier: Path, *args: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "psie_observatoire", *args], cwd=dossier, env=ENV, check=True
    )


def releve(clone: Path, page: str, nom: str, echec: str = "") -> subprocess.CompletedProcess:
    """Ajoute une page brute, reconstruit la base, réexporte, puis lance publier.sh.

    « echec » : la commande psie_observatoire qui échoue dans publier.sh (abîme un JSON avant).
    """
    shutil.copy(FIXTURES / page, clone / "data" / "raw" / nom)
    psie(clone, "reprocess")
    psie(clone, "export")
    env = ENV
    if echec:
        faux = clone.parent / "faux.py"
        faux.write_text(FAUX_PSIE, "utf-8")
        python = Path(sys.executable).as_posix()
        env = {**ENV, "ECHEC": echec, "PSIE_COMMANDE": f"{python} {faux.as_posix()}"}
    return subprocess.run(
        [BASH, "scripts/publier.sh"], cwd=clone, env=env, capture_output=True, text=True
    )


def deux_clones(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Faux dépôt distant avec un premier relevé, et deux clones à jour."""
    distant = tmp_path / "distant.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(distant))
    a = tmp_path / "a"
    git(tmp_path, "clone", "-q", str(distant), str(a))
    git(a, "symbolic-ref", "HEAD", "refs/heads/main")  # dépôt vide : branche par défaut variable
    (a / "scripts").mkdir()
    shutil.copy(RACINE / "scripts" / "publier.sh", a / "scripts")
    shutil.copy(RACINE / ".gitattributes", a)
    (a / "data" / "raw").mkdir(parents=True)
    shutil.copy(FIXTURES / "vide-2026-12-20.html", a / "data" / "raw" / "2026-12-20-0817.html")
    psie(a, "reprocess")
    psie(a, "export")
    git(a, "add", ".")
    git(a, "commit", "-q", "-m", "départ")
    git(a, "push", "-q", "-u", "origin", "main")
    b = tmp_path / "b"
    git(tmp_path, "clone", "-q", str(distant), str(b))
    return distant, a, b


def test_conflit_sur_la_base_et_les_json_reconstruit_et_reexporte(tmp_path):
    distant, a, b = deux_clones(tmp_path)
    premier = releve(a, "offres-2026-12-21.html", "2026-12-21-1632.html")
    assert premier.returncode == 0, premier.stdout + premier.stderr
    second = releve(b, "offres-2026-03-17.html", "2026-12-22-0817.html")  # b est en retard
    assert second.returncode == 0, second.stdout + second.stderr
    assert "reconstruction" in second.stdout

    c = tmp_path / "c"
    git(tmp_path, "clone", "-q", str(distant), str(c))
    assert sorted(p.name for p in (c / "data" / "raw").iterdir()) == [
        "2026-12-20-0817.html",
        "2026-12-21-1632.html",
        "2026-12-22-0817.html",
    ]
    controle = tmp_path / "controle"
    exporter(c / "data" / "psie.sqlite", controle, datetime.now(UTC))
    for nom in ("offres", "metiers", "stats", "meta"):
        publie = json.loads((c / "site" / "data" / f"{nom}.json").read_text("utf-8"))
        assert publie == json.loads((controle / f"{nom}.json").read_text("utf-8")), nom
    assert (
        json.loads((c / "site" / "data" / "stats.json").read_text("utf-8"))["total"]["offres"]
        == 26 + 86
    )


def test_export_en_echec_pendant_le_rebase_garde_les_json_distants(tmp_path):
    distant, a, b = deux_clones(tmp_path)
    assert releve(a, "offres-2026-12-21.html", "2026-12-21-1632.html").returncode == 0
    json_distants = git(a, "rev-parse", "HEAD:site/data")
    second = releve(b, "offres-2026-03-17.html", "2026-12-22-0817.html", echec="export")
    assert second.returncode == 0, second.stdout + second.stderr
    assert "::warning::Export" in second.stdout

    assert git(distant, "rev-parse", "main:site/data") == json_distants
    bruts = git(distant, "ls-tree", "--name-only", "main:data/raw").split()
    assert "2026-12-22-0817.html" in bruts and "2026-12-21-1632.html" in bruts
    assert git(b, "status", "--porcelain") == ""


@pytest.mark.parametrize("echec", ["reprocess", "controle"])
def test_reprocess_ou_controle_en_echec_abandonne_le_rebase(tmp_path, echec):
    distant, a, b = deux_clones(tmp_path)
    assert releve(a, "offres-2026-12-21.html", "2026-12-21-1632.html").returncode == 0
    avant = git(distant, "rev-parse", "main")
    second = releve(b, "offres-2026-03-17.html", "2026-12-22-0817.html", echec=echec)
    assert second.returncode == 1, second.stdout + second.stderr
    assert "::error::" in second.stdout and "relevé non poussé" in second.stdout

    assert git(distant, "rev-parse", "main") == avant  # rien n'est poussé
    assert not (b / ".git" / "rebase-merge").exists()
    assert (b / "data" / "raw" / "2026-12-22-0817.html").exists()  # le commit local reste
    assert git(b, "status", "--porcelain") == ""


def test_autre_conflit_abandonne_le_rebase(tmp_path):
    distant = tmp_path / "distant.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(distant))
    a = tmp_path / "a"
    git(tmp_path, "clone", "-q", str(distant), str(a))
    git(a, "symbolic-ref", "HEAD", "refs/heads/main")  # dépôt vide : branche par défaut variable
    (a / "scripts").mkdir()
    shutil.copy(RACINE / "scripts" / "publier.sh", a / "scripts")
    (a / "data").mkdir()
    (a / "site" / "data").mkdir(parents=True)
    (a / "site" / "data" / "meta.json").write_text("{}\n", "utf-8")
    (a / "data" / "note.txt").write_text("départ\n", "utf-8")
    git(a, "add", ".")
    git(a, "commit", "-q", "-m", "départ")
    git(a, "push", "-q", "-u", "origin", "main")
    b = tmp_path / "b"
    git(tmp_path, "clone", "-q", str(distant), str(b))
    (a / "data" / "note.txt").write_text("a\n", "utf-8")
    assert subprocess.run([BASH, "scripts/publier.sh"], cwd=a, env=ENV).returncode == 0
    (b / "data" / "note.txt").write_text("b\n", "utf-8")
    refus = subprocess.run(
        [BASH, "scripts/publier.sh"], cwd=b, env=ENV, capture_output=True, text=True
    )
    assert refus.returncode == 1
    assert "Conflit inattendu" in refus.stdout
    assert not (b / ".git" / "rebase-merge").exists()  # rebase abandonné
