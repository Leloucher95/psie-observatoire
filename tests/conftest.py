import html
import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def page_avec(offres) -> str:
    """Page minimale au format Inertia de psie.bj (synthétique en attendant une vraie vague)."""
    donnees = {"component": "Site/PosteOuvert", "props": {"offers": offres}}
    return f'<div id="app" data-page="{html.escape(json.dumps(donnees))}"></div>'


OFFRE = {
    "code": "PSIE-001",
    "poste": "Agent  commercial",
    "diplome": "BAC",
    "nombre_postes": "3",
    "lieu": "Abomey Calavi",
    "date_cloture": "26/12/2026",
}


@pytest.fixture
def page_vide() -> str:
    return (FIXTURES / "vide-2026-12-20.html").read_text("utf-8")
