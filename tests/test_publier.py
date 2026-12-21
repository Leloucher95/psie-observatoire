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


def releve(clone: Path, page: str, nom: str) -> subprocess.CompletedProcess:
    """Ajoute une page brute, reconstruit la base, réexporte, puis lance publier.sh."""
    shutil.copy(FIXTURES / page, clone / "data" / "raw" / nom)
    psie(clone, "reprocess")
    psie(clone, "export")
    return subprocess.run(
        [BASH, "scripts/publier.sh"], cwd=clone, env=ENV, capture_output=True, text=True
    )


def test_conflit_sur_la_base_et_les_json_reconstruit_et_reexporte(tmp_path):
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
