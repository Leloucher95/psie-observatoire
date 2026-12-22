# Bot Telegram (docs/bot.md). Contexte = racine du dépôt :
#   docker build -f bot/Dockerfile -t psie-bot .
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# Un volume nommé vide reprend le propriétaire de ce dossier : le bot peut y écrire.
RUN useradd --system --user-group --no-create-home bot \
    && install -d -o bot -g bot -m 700 /donnees

# Bibliothèque standard seule : rien à installer.
COPY src/psie_observatoire psie_observatoire

USER bot
CMD ["python", "-m", "psie_observatoire", "bot"]
