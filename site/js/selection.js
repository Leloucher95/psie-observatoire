// Recherche, filtres et regroupement par jour (fonctions pures, sans DOM), testées par
// site/tests/selection.test.mjs. Une offre est déjà complétée : aucun champ filtré n'est vide.
import { joursRestants } from "./format.js";

export const CLES = ["secteur", "metier", "departement", "niveau"];
export const SANS_FILTRE = { q: "", secteur: "", metier: "", departement: "", niveau: "" };

const plat = (texte) =>
  texte
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/’/g, "'")
    .toLowerCase();

/** Offres qui ont tous les filtres choisis et tous les mots cherchés (sans accents ni casse). */
export function filtrer(offres, filtres) {
  const mots = plat(filtres.q).split(/\s+/).filter(Boolean);
  return offres.filter((o) => {
    if (!CLES.every((cle) => !filtres[cle] || o[cle] === filtres[cle])) return false;
    const texte = plat([o.poste, o.lieu, o.departement, o.secteur, o.diplome].join(" "));
    return mots.every((mot) => texte.includes(mot));
  });
}

/** Critères à retirer pour retrouver des offres : [{ cle, n }], seulement ceux qui en rendent. */
export const retraits = (offres, filtres) =>
  [...CLES, "q"]
    .filter((cle) => filtres[cle].trim())
    .map((cle) => ({ cle, n: filtrer(offres, { ...filtres, [cle]: "" }).length }))
    .filter(({ n }) => n);

/** Offres groupées par jour de clôture au Bénin : [{ jours, offres }], dans l'ordre reçu. */
export function parJour(offres, maintenant) {
  const groupes = new Map();
  for (const offre of offres) {
    const jours = joursRestants(offre.cloture_le, maintenant);
    groupes.set(jours, [...(groupes.get(jours) ?? []), offre]);
  }
  return [...groupes].map(([jours, liste]) => ({ jours, offres: liste }));
}
