-- Fiches métier de psie.bj : champs work.* embarqués dans chaque offre (v0.4 en préparation).
CREATE TABLE metier (
  id              INTEGER PRIMARY KEY,  -- work.id de psie.bj
  code            TEXT,                 -- work.code, ex. « GCTP 04 »
  nom             TEXT NOT NULL,        -- work.name
  secteur_code    TEXT,                 -- work.sector.code, ex. « GCTP »
  occupation      TEXT,                 -- métier ou emploi générique
  resume          TEXT,
  activites       TEXT,                 -- tableau JSON de textes
  qualifications  TEXT,                 -- texte complet tel que publié
  capacites       TEXT,                 -- tableau JSON de textes
  diplome         TEXT                  -- work.degree
);

ALTER TABLE offre ADD COLUMN metier_id INTEGER;   -- metier.id
