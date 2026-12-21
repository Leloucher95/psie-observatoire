// Page « Tendances » : offres par mois (une rangée de douze mois par année) et répartitions.
// Graphiques en CSS : hauteurs et largeurs passent par la propriété --v (aucun style dans le HTML).
import { charger, el, finAttente, marquerReleve, secours, titrer } from "./donnees.js";
import { decouper, majuscule, mois, pluriel, quantieme } from "./format.js";

const $ = (id) => document.getElementById(id);
const PREMIERS = 10;
const NON_PRECISE = "Non précisé";
const parNiveau = (a, b) => a.nom.localeCompare(b.nom, "fr", { numeric: true });
const nonPreciseEnDernier = (a, b) => (a.nom === NON_PRECISE) - (b.nom === NON_PRECISE);
const REPARTITIONS = [
  ["Familles de métiers", (s) => s.par_famille],
  ["Métiers les plus fréquents", (s) => s.par_metier.slice(0, PREMIERS), "longs"],
  ["Niveaux de diplôme", (s) => [...s.par_niveau].sort(parNiveau).sort(nonPreciseEnDernier)],
  ["Départements", (s) => [...s.par_departement].sort(nonPreciseEnDernier)],
  ["Communes les plus fréquentes", (s) => s.par_commune.slice(0, PREMIERS)],
];

function mesure(classe, valeur) {
  const noeud = el("span", { class: classe });
  noeud.style.setProperty("--v", valeur.toFixed(3));
  return noeud;
}

const rubrique = (titre, ...corps) =>
  el("section", { class: "rubrique" }, el("h2", {}, titre), el("div", { class: "corps" }, ...corps));

function annee(aaaa, connus, { max, premier, dernier, debutDirect }) {
  const titre = el("h3", {}, aaaa);
  if (![...connus.keys()].some((m) => m.startsWith(aaaa))) {
    return el(
      "div",
      { class: "annee" },
      titre,
      el("p", { class: "gris" }, "Aucune vague retrouvée dans les archives."),
    );
  }
  const cases = Array.from({ length: 12 }, (_, i) => {
    const cle = `${aaaa}-${String(i + 1).padStart(2, "0")}`;
    const nom = mois(cle);
    const donnee = connus.get(cle);
    let texte = null; // avant la première archive ou après le dernier relevé : rien à dire
    if (donnee) {
      texte =
        `${nom} : ${pluriel(donnee.offres, "offre", "offres")}, ` +
        `${pluriel(donnee.postes, "poste", "postes")}, ` +
        (donnee.fiable ? "relevé direct" : "archive partielle");
    } else if (cle > premier && cle < dernier) {
      texte = `${nom} : ${cle > debutDirect ? "aucune offre publiée" : "aucune vague retrouvée"}`;
    }
    const pile = donnee
      ? [
          el("b", { class: donnee.offres > 99 ? "long" : null }, String(donnee.offres)),
          mesure(`barre ${donnee.fiable ? "direct" : "archive"}`, donnee.offres / max),
        ]
      : [texte ? el("span", { class: "manquant" }) : null];
    return el(
      "li",
      { title: texte },
      el("span", { class: "pile", "aria-hidden": "true" }, ...pile),
      el("span", { "aria-hidden": "true" }, nom.charAt(0).toUpperCase()),
      texte ? el("span", { class: "cache" }, texte) : null,
    );
  });
  return el("div", { class: "annee" }, titre, el("ol", { class: "douze" }, ...cases));
}

function parMois(liste, debutDirect) {
  const reperes = {
    max: Math.max(...liste.map((m) => m.offres)),
    premier: liste[0].mois,
    dernier: liste.at(-1).mois,
    debutDirect: debutDirect.slice(0, 7),
  };
  const connus = new Map(liste.map((m) => [m.mois, m]));
  const debut = decouper(new Date(`${debutDirect}T12:00+01:00`));
  const annees = [];
  for (let a = Number(reperes.dernier.slice(0, 4)); a >= Number(reperes.premier.slice(0, 4)); a--) {
    annees.push(annee(String(a), connus, reperes));
  }
  const legende = [
    ["direct", "Relevé direct, deux fois par jour"],
    ["archive", "Archives partielles"],
    ["manquant", "Aucune vague retrouvée"],
  ];
  return rubrique(
    "Offres par mois",
    el(
      "ul",
      { class: "legende" },
      ...legende.map(([classe, texte]) => el("li", {}, el("i", { class: classe }), texte)),
    ),
    el("div", { class: "annees" }, ...annees),
    el(
      "p",
      { class: "note" },
      `Le relevé direct a commencé le ${quantieme(debut.numero)} ${debut.mois} ${debut.annee}\u00a0: `,
      "ce mois-là n’est pas complet.",
    ),
  );
}

function repartition(titre, lignes, classe = "") {
  const max = Math.max(...lignes.map((l) => l.offres));
  return rubrique(
    titre,
    el(
      "ol",
      { class: `barres ${classe}`.trim() },
      ...lignes.map((l) =>
        el(
          "li",
          { class: l.nom === NON_PRECISE ? "apart" : null },
          el("span", { class: "nom" }, majuscule(l.nom)),
          " ",
          el(
            "span",
            { class: "total" },
            `${pluriel(l.offres, "offre", "offres")}, ${pluriel(l.postes, "poste", "postes")}`,
          ),
          el("span", { class: "rail", "aria-hidden": "true" }, mesure(null, l.offres / max)),
        ),
      ),
    ),
  );
}

function afficher(stats, meta) {
  if (!stats.total.offres) {
    titrer("Aucune offre archivée", "pour l’instant", "");
    return;
  }
  titrer(
    pluriel(stats.total.offres, "offre archivée", "offres archivées"),
    `depuis ${mois(stats.par_mois[0].mois)}`,
    `pour ${pluriel(stats.total.postes, "poste", "postes")}. C’est un minimum\u00a0: avant le ` +
      "20 décembre 2026, des vagues entières peuvent manquer.",
  );
  $("tendances").replaceChildren(
    parMois(stats.par_mois, meta.debut_releves_directs),
    ...REPARTITIONS.map(([titre, choisir, classe]) => [titre, choisir(stats), classe])
      .filter(([, lignes]) => lignes.length)
      .map(([titre, lignes, classe]) => repartition(titre, lignes, classe)),
  );
}

try {
  const [stats, meta] = await Promise.all([charger("stats"), charger("meta")]);
  marquerReleve(meta);
  finAttente();
  afficher(stats, meta);
} catch (erreur) {
  secours();
  console.error(erreur);
}
