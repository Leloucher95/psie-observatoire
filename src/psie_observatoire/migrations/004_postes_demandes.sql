-- nb_postes devient le nombre approuvé (number_of_position_approved), celui que psie.bj affiche
-- dans la liste publique ; le nombre demandé par l'entreprise est gardé ici.
ALTER TABLE offre ADD COLUMN nb_postes_demandes INTEGER;   -- number_of_position
