// Chargement des JSON du site (site/data/, écrits par « python -m psie_observatoire export »)
// et petits outils DOM communs aux pages.
import { dateLongue, heure } from "./format.js";

export const PSIE = "https://psie.bj/postes-ouverts";
export const TELEGRAM = "https://t.me/psie_offres";

/** Crée un élément ; les textes deviennent des nœuds texte (jamais de HTML injecté). */
export function el(nom, attributs = {}, ...enfants) {
  const noeud = document.createElement(nom);
  for (const [cle, valeur] of Object.entries(attributs)) {
    if (valeur !== null && valeur !== undefined && valeur !== false) {
      noeud.setAttribute(cle, valeur === true ? "" : valeur);
    }
  }
  noeud.append(...enfants.flat().filter((e) => e !== null && e !== undefined && e !== false));
  return noeud;
}

/** Message de secours à la place de « Chargement… » : jamais un écran blanc. */
export function secours() {
  for (const noeud of document.querySelectorAll("[data-releve]")) noeud.textContent = "indisponible";
  if (document.querySelector(".secours")) return;
  const message = el(
    "section",
    { class: "secours", role: "alert" },
    el("h2", {}, "Les données n'ont pas pu être chargées"),
    el("p", {}, "Réessayez dans un instant. Les offres restent consultables directement sur psie.bj."),
    el(
      "p",
      { class: "postuler" },
      el("a", { href: PSIE }, "Voir et postuler sur psie.bj →"),
      el("small", {}, "compte PSIE requis pour postuler"),
    ),
  );
  const chargement = document.getElementById("chargement");
  if (chargement) chargement.replaceWith(message);
  else document.querySelector("main").prepend(message);
}

/** Lit data/<nom>.json ; en cas d'erreur, affiche le message de secours et relance l'erreur. */
export async function charger(nom) {
  try {
    const reponse = await fetch(`/data/${nom}.json`);
    if (!reponse.ok) throw new Error(`${nom}.json : HTTP ${reponse.status}`);
    return await reponse.json();
  } catch (erreur) {
    secours();
    throw erreur;
  }
}

/** Date du dernier relevé dans les éléments [data-releve] (pied de page, À propos). */
export function marquerReleve(meta) {
  const texte = meta.dernier_releve
    ? `${dateLongue(meta.dernier_releve)} à ${heure(new Date(meta.dernier_releve))}`
    : "aucun pour l'instant";
  for (const noeud of document.querySelectorAll("[data-releve]")) noeud.textContent = texte;
}
