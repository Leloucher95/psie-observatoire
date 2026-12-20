-- Champs fournis par psie.bj pour chaque offre (vus sur la vague du 16/03/2026).
ALTER TABLE offre ADD COLUMN id_psie INTEGER;     -- page détail : https://psie.bj/show-offer/{id}
ALTER TABLE offre ADD COLUMN publiee_le TEXT;     -- published_at, heure du Bénin
ALTER TABLE offre ADD COLUMN metier_code TEXT;    -- work.code, ex. « GCTP 04 »
ALTER TABLE offre ADD COLUMN secteur TEXT;        -- work.sector.name, 13 secteurs officiels
