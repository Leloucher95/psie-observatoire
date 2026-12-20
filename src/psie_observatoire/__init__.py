"""Archive quotidienne des offres d'emploi publiées sur psie.bj."""

from datetime import timedelta, timezone

# Bénin : UTC+1 toute l'année, sans heure d'été. Un décalage fixe évite tzdata sous Windows.
BENIN = timezone(timedelta(hours=1), "Africa/Porto-Novo")
