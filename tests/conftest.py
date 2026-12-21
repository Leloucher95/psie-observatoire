import html
import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def page_avec(offres) -> str:
    """Page minimale au format Inertia de psie.bj."""
    donnees = {"component": "Site/PosteOuvert", "props": {"offers": offres}}
    return f'<div id="app" data-page="{html.escape(json.dumps(donnees))}"></div>'


# Même forme que les vraies offres (voir fixtures/offres-2026-03-17.html), valeurs inventées.
OFFRE = {
    "id": 1,
    "offer_code": "D100001/COM-01",
    "title": None,
    "level": None,
    "number_of_position": "3",
    "published_at": "2026-12-22 09:00:00",
    "expired_at": "2026-12-26T16:30:00.000000Z",
    "location": {"display_name": "Abomey Calavi ", "name": "abomey-calavi"},
    "work": {
        "id": 7,
        "code": "COM 01",
        "name": "Agent  commercial",
        "occupation": "Métier Technicien en action commerciale",
        "resume": "Vend les produits de l'entreprise.",
        "qualifications": "Techniques de vente\n;Négociation",
        "activities": "Prospecter des clients\n;Présenter les produits\n;",
        "capacities": "Rigueur ;Sens du contact",
        "degree": "BAC",
        "sector": {"code": "ACOM", "name": "Commerce et distribution"},
    },
    "company": {
        "id": 9,
        "name": "Exemple SARL",
        "email": "contact@exemple.bj",
        "mobile_phone": "22900000000",
    },
}


@pytest.fixture
def page_vide() -> str:
    return (FIXTURES / "vide-2026-12-20.html").read_text("utf-8")


@pytest.fixture
def page_offres() -> str:
    """Vraie page du 17/03/2026 (Wayback Machine), 86 offres, coordonnées des entreprises ôtées."""
    return (FIXTURES / "offres-2026-03-17.html").read_text("utf-8")


@pytest.fixture
def page_decembre() -> str:
    """Vraie page du 21/12/2026 (relevé de 16:32 UTC), 26 offres pour 18 métiers, expurgée."""
    return (FIXTURES / "offres-2026-12-21.html").read_text("utf-8")
