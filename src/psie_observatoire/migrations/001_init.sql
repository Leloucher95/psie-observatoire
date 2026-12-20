CREATE TABLE releve (               -- une ligne par exécution du scraper
  id            INTEGER PRIMARY KEY,
  effectue_le   TEXT NOT NULL,      -- horodatage ISO, UTC
  statut_http   INTEGER,
  nb_lignes     INTEGER NOT NULL,   -- 0 est une valeur normale
  fichier_brut  TEXT                -- data/raw/AAAA-MM-JJ-HHMM.html
);

CREATE TABLE offre (
  id              INTEGER PRIMARY KEY,
  code            TEXT UNIQUE NOT NULL,
  poste           TEXT NOT NULL,
  diplome_brut    TEXT,
  niveau_diplome  TEXT,             -- règles (v0.3)
  nb_postes       INTEGER,
  lieu            TEXT,
  departement     TEXT,             -- règles (v0.3)
  date_cloture    TEXT,             -- date ISO
  premiere_vue    TEXT NOT NULL,    -- date de détection, heure du Bénin
  derniere_vue    TEXT NOT NULL,
  famille         TEXT,             -- LLM (v0.3), peut être NULL
  notifiee_le     TEXT              -- Telegram (v0.2)
);

CREATE TABLE classification (      -- cache du LLM (v0.3)
  intitule_norm   TEXT PRIMARY KEY,
  famille         TEXT NOT NULL,
  modele          TEXT NOT NULL,
  classe_le       TEXT NOT NULL
);
