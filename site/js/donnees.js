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

export function chevron() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const trait = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("class", "chev");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  trait.setAttribute("d", "M5 9l7 7 7-7");
  svg.append(trait);
  return svg;
}

export const postuler = () =>
  el(
    "div",
    { class: "appel" },
    el("a", { class: "bouton", href: PSIE }, "Voir et postuler sur psie.bj"),
    el("p", { class: "gris" }, "Compte PSIE requis pour postuler"),
  );

/** Titre de la page (« 26 offres ouvertes, » puis « 6 ferment demain ») et ligne en dessous. */
export function titrer(debut, fin, sous, urgent = false) {
  document
    .querySelector("h1")
    .replaceChildren(`${debut} `, el("span", { class: urgent ? "urgent" : null }, fin));
  const ligne = document.querySelector(".sous");
  ligne.textContent = sous;
  ligne.hidden = !sous;
}

/** Retire l'habillage d'attente écrit dans le HTML. */
export function finAttente() {
  for (const noeud of document.querySelectorAll(".attente")) noeud.remove();
  document.querySelector("main").removeAttribute("aria-busy");
}

/** Message de secours à la place de l'attente : jamais un écran blanc. */
export function secours() {
  for (const noeud of document.querySelectorAll("[data-releve]")) noeud.textContent = "indisponible";
  if (document.querySelector(".secours")) return;
  if (document.querySelector(".attente")) titrer("Chargement", "impossible", "");
  finAttente();
  const reessayer = el("button", { type: "button", class: "bouton clair" }, "Réessayer");
  reessayer.addEventListener("click", () => location.reload());
  document.querySelector("main").prepend(
    el(
      "section",
      { class: "rubrique secours", role: "alert" },
      el("h2", {}, "Erreur de chargement"),
      el(
        "div",
        { class: "corps prose" },
        el(
          "p",
          {},
          el("strong", {}, "Les données n’ont pas pu être chargées."),
          " Réessayez dans un instant. Les offres restent consultables directement sur psie.bj.",
        ),
        el(
          "div",
          { class: "actions" },
          reessayer,
          el("a", { class: "bouton", href: PSIE }, "Voir et postuler sur psie.bj"),
        ),
        el("p", { class: "gris" }, "Compte PSIE requis pour postuler"),
      ),
    ),
  );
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
    : "aucun pour l’instant";
  for (const noeud of document.querySelectorAll("[data-releve]")) noeud.textContent = texte;
}
