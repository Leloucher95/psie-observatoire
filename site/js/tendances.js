// Page « Tendances » : chiffres clés, barres mensuelles, répartitions. Graphiques en CSS : les
// hauteurs et largeurs passent par des propriétés personnalisées (aucun style inline en HTML).
import { charger, el, marquerReleve, secours } from "./donnees.js";
import { dateLongue, mois, pluriel } from "./format.js";

const $ = (id) => document.getElementById(id);
const nombre = (n) => n.toLocaleString("fr-FR");
const majuscule = (texte) => texte.charAt(0).toUpperCase() + texte.slice(1);
const REPARTITIONS = [
  ["par_famille", "Familles de métiers", majuscule],
  ["par_metier", "Métiers les plus fréquents", (t) => t],
  ["par_niveau", "Niveaux de diplôme", (t) => t],
  ["par_departement", "Départements", (t) => t],
  ["par_commune", "Communes les plus fréquentes", (t) => t],
];

function moisSuivant(aaaaMm) {
  const [annee, m] = aaaaMm.split("-").map(Number);
  return m === 12 ? `${annee + 1}-01` : `${annee}-${String(m + 1).padStart(2, "0")}`;
}

function barresMensuelles(parMois, debutDirect) {
  const connus = new Map(parMois.map((m) => [m.mois, m]));
  const tous = [];
  for (let m = parMois[0].mois; m <= parMois.at(-1).mois; m = moisSuivant(m)) tous.push(m);
  const max = Math.max(...parMois.map((m) => m.offres));
  const pic = parMois.find((m) => m.offres === max);

  const barres = el("ol", { class: "barres", "aria-label": "Offres publiées par mois" });
  barres.style.setProperty("--n", tous.length);
  const annees = el("div", { class: "annees", "aria-hidden": "true" });
  annees.style.setProperty("--n", tous.length);
  tous.forEach((m, i) => {
    const donnee = connus.get(m);
    const texte = donnee
      ? `${mois(m)} : ${pluriel(donnee.offres, "offre", "offres")}, ` +
        `${pluriel(donnee.postes, "poste", "postes")}` +
        (donnee.fiable ? " (relevé direct)" : " (archive partielle)")
      : `${mois(m)} : aucune vague retrouvée`;
    const classe = donnee ? (donnee.fiable ? "fiable" : "partielle") : "manquant";
    const barre = el("li", { class: classe, title: texte }, el("span", { class: "cache" }, texte));
    if (donnee) {
      const valeur = el("span", { class: "valeur", "aria-hidden": "true" });
      valeur.style.setProperty("--h", donnee.offres / max);
      barre.append(valeur);
    }
    barres.append(barre);
    // Année sous janvier, et sous le premier mois s'il reste au moins six mois avant janvier.
    if (m.endsWith("-01") || (i === 0 && Number(m.slice(5)) <= 7)) {
      const annee = el("span", {}, m.slice(0, 4));
      annee.style.setProperty("--col", i + 1);
      annees.append(annee);
    }
  });

  return el(
    "figure",
    { class: "mensuel" },
    barres,
    annees,
    el(
      "figcaption",
      {},
      el(
        "ul",
        { class: "legende" },
        el("li", {}, el("span", { class: "echantillon fiable" }), "Relevé direct, deux fois par jour"),
        el("li", {}, el("span", { class: "echantillon partielle" }), "Archives partielles (Wayback)"),
        el("li", {}, el("span", { class: "echantillon manquant" }), "Aucune vague retrouvée"),
      ),
      el(
        "p",
        {},
        `Hauteur : offres publiées dans le mois (au plus ${nombre(max)}, en ${mois(pic.mois)}). `,
        `Relevé direct depuis le ${dateLongue(`${debutDirect}T12:00+01:00`)}.`,
      ),
    ),
  );
}

function repartition(titre, lignes, nommer) {
  const max = Math.max(...lignes.map((l) => l.offres));
  return el(
    "section",
    { class: "repartition" },
    el("h2", {}, titre),
    el(
      "ol",
      {},
      ...lignes.map((l) => {
        const trait = el("span", { class: "trait", "aria-hidden": "true" });
        trait.style.setProperty("--w", l.offres / max);
        return el(
          "li",
          {},
          el("span", { class: "nom" }, nommer(l.nom)),
          el(
            "span",
            { class: "nombre" },
            `${pluriel(l.offres, "offre", "offres")} · ${pluriel(l.postes, "poste", "postes")}`,
          ),
          trait,
        );
      }),
    ),
  );
}

function afficher(stats, meta) {
  if (!stats.total.offres) {
    $("tendances").replaceChildren(el("p", {}, "Aucune offre archivée pour l'instant."));
    return;
  }
  const debut = mois(stats.par_mois[0].mois);
  $("tendances").replaceChildren(
    el(
      "dl",
      { class: "chiffres" },
      el("div", {}, el("dt", {}, `offres archivées depuis ${debut}`), el("dd", {}, nombre(stats.total.offres))),
      el("div", {}, el("dt", {}, "postes proposés"), el("dd", {}, nombre(stats.total.postes))),
    ),
    el(
      "p",
      { class: "note" },
      "Avant le 20 décembre 2026, les vagues viennent d'archives partielles de la Wayback Machine : ",
      "des vagues entières peuvent manquer. Ces chiffres sont des minimums, pas un recensement.",
    ),
    el("h2", {}, "Offres publiées par mois"),
    barresMensuelles(stats.par_mois, meta.debut_releves_directs),
    ...REPARTITIONS.filter(([cle]) => stats[cle].length).map(([cle, titre, nommer]) =>
      repartition(titre, stats[cle], nommer),
    ),
  );
}

try {
  const [stats, meta] = await Promise.all([charger("stats"), charger("meta")]);
  marquerReleve(meta);
  $("chargement").remove();
  afficher(stats, meta);
} catch (erreur) {
  secours();
  console.error(erreur);
}
