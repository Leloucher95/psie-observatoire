// Page « Offres ouvertes » : titre, recherche, filtres, offres groupées par jour de clôture.
// « Ouverte » est recalculé ici avec l'heure réelle : une offre clôturée depuis le dernier
// relevé disparaît sans attendre le prochain export.
import {
  charger,
  chevron,
  el,
  finAttente,
  marquerReleve,
  postuler,
  secours,
  TELEGRAM,
  titrer,
} from "./donnees.js";
import {
  dateComplete,
  decouper,
  heure,
  heureCommune,
  joursRestants,
  majuscule,
  minuitSuivant,
  pluriel,
  prochainReleve,
  quand,
  quantieme,
  titreOffres,
} from "./format.js";
import { CLES, filtrer, parJour, retraits, SANS_FILTRE } from "./selection.js";

const NON_PRECISE = "Non précisé";
const LARGE = window.matchMedia("(min-width: 45em)"); // dates à gauche, tous les jours ouverts
const JOUR_CHARGE = 12; // au-delà, seules les premières offres du jour sont montrées
const MONTREES = 10;
const DERNIERES = 10; // offres closes montrées quand rien n'est ouvert
const TOUS = {
  secteur: "Tous les secteurs",
  metier: "Tous les métiers",
  departement: "Tous",
  niveau: "Tous les niveaux",
};

const $ = (id) => document.getElementById(id);
const trier = (a, b) => a.localeCompare(b, "fr", { numeric: true });
const total = (offres) => offres.reduce((somme, o) => somme + (o.postes ?? 0), 0);

const ouvertureLe = Date.now();
let maintenant = new Date();
let toutes = [];
let ouvertes = [];
let metiers = {};
let meta = {};
let filtres = { ...SANS_FILTRE };
const jourOuvert = new Map(); // choix de la personne sur téléphone : date → ouvert ou replié
const depliees = new Set(); // codes des offres dépliées, gardées si la page se redessine (rotation)
const jourEntier = new Set(); // jours chargés dont toutes les offres ont été demandées

/** Offre dont les champs filtrés sont toujours remplis ; `metier` est le code du métier. */
const completer = (o) => ({
  ...o,
  secteur: o.secteur ?? NON_PRECISE,
  metier: o.metier_code ?? NON_PRECISE,
  departement: o.departement ?? NON_PRECISE,
  niveau: o.niveau ?? NON_PRECISE,
});

/** Coupure de ligne permise après « ) » et « / » : « Technicien(ne)supérieur » tient à 320 px. */
const intitule = (poste) =>
  poste
    .replace(/([)/])(?=[^\s)/])/g, "$1\n")
    .split("\n")
    .flatMap((morceau, i) => (i ? [el("wbr"), morceau] : [morceau]));

const lieu = (o) =>
  (o.lieu ?? "Lieu non précisé") + (o.departement === NON_PRECISE ? "" : ` (${o.departement})`);

/** Colonnes d'une offre, communes aux offres ouvertes et closes. */
const colonnes = (o, horaire) => [
  el("span", { class: "niveau" }, o.niveau),
  " ",
  el("span", { class: "poste" }, ...intitule(o.poste)),
  " ",
  el("span", { class: "lieu" }, lieu(o), horaire && [" ", el("span", { class: "horaire" }, horaire)]),
  " ",
  o.postes > 1 ? el("span", { class: "postes" }, `${o.postes} postes`) : null,
];

function fiche(o) {
  const metier = metiers[o.metier_id];
  const cloture = new Date(o.cloture_le);
  const faits = [
    ["Diplôme requis", o.diplome],
    [
      "Clôture",
      `${dateComplete(cloture)} à ${heure(cloture)}, ${quand(joursRestants(o.cloture_le, maintenant))}`,
    ],
    ["Secteur", o.secteur],
  ].filter(([, texte]) => texte);
  return el(
    "div",
    { class: "fiche" },
    el(
      "div",
      { class: "texte" },
      metier?.resume ? el("p", {}, metier.resume) : null,
      metier?.capacites?.length
        ? el("div", {}, el("h4", {}, "Compétences"), el("p", {}, metier.capacites.join(", ")))
        : null,
      metier?.activites?.length
        ? el(
            "div",
            {},
            el("h4", {}, "Activités principales"),
            el("ul", {}, ...metier.activites.map((a) => el("li", {}, a))),
          )
        : null,
    ),
    el(
      "div",
      { class: "faits" },
      el("dl", {}, ...faits.map(([t, d]) => el("div", {}, el("dt", {}, t), el("dd", {}, d)))),
      postuler(),
    ),
  );
}

function ligne(o, horaire) {
  const offre = el(
    "details",
    { class: "offre", open: depliees.has(o.code) },
    el("summary", {}, ...colonnes(o, horaire), chevron()),
    fiche(o),
  );
  offre.addEventListener("toggle", () => {
    if (offre.open) depliees.add(o.code);
    else depliees.delete(o.code);
  });
  return offre;
}

/** Grand chiffre du jour et ses mots : « 22 », « décembre », « Ferme demain », « Mardi à 17 h 30 ». */
const date = (instant, ...mots) => {
  const { numero, mois } = decouper(instant);
  return [
    el("span", { class: "numero" }, String(numero)),
    " ",
    el(
      "span",
      { class: "mots" },
      el("span", { class: "mois" }, mois),
      ...mots.filter(([, texte]) => texte).flatMap(([classe, texte]) => [" ", el("span", { class: classe }, texte)]),
    ),
  ];
};

function apercu(offres) {
  const familles = new Map();
  for (const { famille } of offres) {
    familles.set(famille ?? "autre", (familles.get(famille ?? "autre") ?? 0) + 1);
  }
  return [...familles]
    .sort(([, a], [, b]) => b - a)
    .map(([famille, n]) => (famille === "autre" ? pluriel(n, "autre", "autres") : `${n} en ${famille}`))
    .join(", ");
}

function jour({ jours, offres }, premier, peuDeResultats) {
  const cloture = new Date(offres[0].cloture_le);
  const cle = dateComplete(cloture);
  const commune = heureCommune(offres.map((o) => o.cloture_le));
  const postes = total(offres);
  const { jour: nom, numero, mois } = decouper(cloture);
  const mots = date(
    cloture,
    ["reste", majuscule(jours <= 1 ? `ferme ${quand(jours)}` : quand(jours))],
    [null, majuscule(nom) + (commune ? ` à ${commune}` : "")],
    [
      "gris",
      pluriel(offres.length, "offre", "offres") + (postes > offres.length ? `, ${postes} postes` : ""),
    ],
  );
  const horaire = (o) => (commune ? null : `Ferme à ${heure(new Date(o.cloture_le))}`);
  const lignes = (liste) => liste.map((o) => ligne(o, horaire(o)));

  const entier = offres.length <= JOUR_CHARGE || jourEntier.has(cle);
  const liste = el("div", { class: "liste" }, ...lignes(entier ? offres : offres.slice(0, MONTREES)));
  if (!entier) {
    const reste = offres.slice(MONTREES);
    const plus = el(
      "button",
      { type: "button", class: "bouton clair large" },
      `Afficher les ${reste.length} autres offres du ${quantieme(numero)} ${mois}`,
    );
    const suite = el("p", { class: "suite" }, plus);
    plus.addEventListener("click", () => {
      jourEntier.add(cle);
      const nouvelles = lignes(reste);
      suite.replaceWith(...nouvelles);
      nouvelles[0].querySelector("summary").focus();
    });
    liste.append(suite);
  }

  let tete;
  if (LARGE.matches) {
    tete = el("h3", { class: "tete" }, ...mots);
  } else {
    const ouvert = jourOuvert.get(cle) ?? (premier || peuDeResultats);
    const bouton = el(
      "button",
      { type: "button", class: "tete", "aria-expanded": String(ouvert) },
      ...mots,
      chevron(),
      " ",
      el("span", { class: "apercu" }, apercu(offres)),
    );
    liste.hidden = !ouvert;
    bouton.addEventListener("click", () => {
      liste.hidden = !liste.hidden;
      bouton.setAttribute("aria-expanded", String(!liste.hidden));
      jourOuvert.set(cle, !liste.hidden);
    });
    tete = el("h3", {}, bouton);
  }
  const rang = jours > 4 ? "" : ` r${Math.min(jours, 3)}`;
  return el("section", { class: `jour${rang}${jours <= 1 ? " urgence" : ""}` }, tete, liste);
}

/** Nom affiché d'un critère choisi : « BAC+3 », le nom du métier, « « Kétou » ». */
const nommer = (cle) => {
  if (cle === "q") return `«\u00a0${filtres.q.trim()}\u00a0»`;
  return cle === "metier" ? $("metier").selectedOptions[0].textContent : filtres[cle];
};

/** Aucun résultat : quel critère retirer, et combien d'offres reviennent. */
function sansResultat(choisis) {
  const boutons = retraits(ouvertes, filtres).map(({ cle, n }) => {
    const nom = cle === "q" ? nommer(cle) : `«\u00a0${nommer(cle)}\u00a0»`;
    const bouton = el(
      "button",
      { type: "button", class: "bouton clair large" },
      `Retirer ${nom}\u00a0: ${pluriel(n, "offre", "offres")}`,
    );
    bouton.addEventListener("click", () => choisir({ [cle]: "" }, true));
    return bouton;
  });
  const effacer = el(
    "button",
    { type: "button", class: "bouton large" },
    "Effacer et revoir toutes les offres",
  );
  effacer.addEventListener("click", () => choisir(SANS_FILTRE, true));
  return el(
    "section",
    { class: "rubrique" },
    el("h2", {}, "Aucune offre pour ces filtres"),
    el(
      "div",
      { class: "corps prose" },
      el("p", {}, `Aucune des offres ouvertes ne réunit\u00a0: ${choisis}.`),
      el("div", { class: "actions" }, ...boutons, effacer),
      el(
        "p",
        {},
        "De nouvelles offres arrivent par vagues. ",
        el("a", { href: TELEGRAM }, "Le canal Telegram @psie_offres"),
        " prévient à chaque nouvelle offre.",
      ),
    ),
  );
}

function options(cle, paires) {
  const select = $(cle);
  select.replaceChildren(
    el("option", { value: "" }, TOUS[cle]),
    ...paires.map(([valeur, nom]) => el("option", { value: valeur }, nom)),
  );
  // Un choix disparu de la liste (secteur changé, offre close) ne filtre plus.
  if (!paires.some(([valeur]) => valeur === filtres[cle])) filtres[cle] = "";
  select.value = filtres[cle];
  select.classList.toggle("actif", filtres[cle] !== "");
}

function remplirFiltres() {
  for (const cle of ["secteur", "departement", "niveau"]) {
    options(cle, [...new Set(ouvertes.map((o) => o[cle]))].sort(trier).map((v) => [v, v]));
  }
  const noms = new Map(); // un code métier = un choix ; seulement les métiers du secteur choisi
  for (const o of ouvertes) {
    if (filtres.secteur && o.secteur !== filtres.secteur) continue;
    noms.set(o.metier, metiers[o.metier_id]?.nom ?? o.poste);
  }
  options("metier", [...noms].sort(([, a], [, b]) => trier(a, b)));
}

function afficherListe() {
  const choisies = filtrer(ouvertes, filtres);
  const actifs = CLES.filter((cle) => filtres[cle]);
  const criteres = [...actifs, ...(filtres.q.trim() ? ["q"] : [])];
  const choisis = criteres.map(nommer).join(", ");

  $("nb").textContent = actifs.length;
  $("nb").hidden = !actifs.length;
  $("filtrer").setAttribute(
    "aria-label",
    actifs.length ? `Filtrer, ${pluriel(actifs.length, "filtre actif", "filtres actifs")}` : "Filtrer",
  );
  $("actions").hidden = !criteres.length;
  $("voir").textContent =
    choisies.length > 1 ? `Voir les ${choisies.length} offres` : choisies.length ? "Voir l’offre" : "Aucune offre";

  $("bilan").classList.toggle("cache", !criteres.length || !choisies.length);
  $("tout").hidden = !criteres.length || !choisies.length;
  $("resultat").textContent = criteres.length
    ? `${pluriel(choisies.length, "offre", "offres")} sur ${ouvertes.length}\u00a0: ${choisis}`
    : "";

  if (!choisies.length) {
    $("liste").replaceChildren(sansResultat(choisis));
    return;
  }
  const peu = criteres.length > 0 && choisies.length <= JOUR_CHARGE;
  $("liste").replaceChildren(
    el("h2", { class: "intro" }, choisies.length > 1 ? "Elles ferment le" : "Elle ferme le"),
    ...parJour(choisies, maintenant).map((groupe, i) => jour(groupe, i === 0, peu)),
  );
}

/** Change un ou plusieurs critères ; `focus` quand le bouton utilisé vient de disparaître. */
function choisir(changement, focus = false) {
  filtres = { ...filtres, ...changement };
  $("q").value = filtres.q;
  remplirFiltres();
  afficherListe();
  if (focus) $("contenu").focus({ preventScroll: true });
}

function ouvrirPanneau(ouvert) {
  $("choix").classList.toggle("ouvert", ouvert);
  $("filtrer").setAttribute("aria-expanded", String(ouvert));
}

function afficherAucune() {
  const releve = prochainReleve(maintenant);
  // Au plus DERNIERES : juste après une vague, l'export en contient encore toutes les offres.
  const closes = toutes
    .filter((o) => new Date(o.cloture_le) <= maintenant)
    .sort((a, b) => new Date(b.cloture_le) - new Date(a.cloture_le))
    .slice(0, DERNIERES);
  titrer(
    "Aucune offre ouverte",
    "en ce moment",
    "Les offres arrivent par vagues et ferment vite. Le canal Telegram prévient à chaque nouvelle offre.",
  );
  $("suivre").hidden = false;
  $("outils").hidden = true;
  $("bilan").hidden = true;

  const faits = [];
  if (meta.derniere_publication) {
    faits.push(["Publiée", dateComplete(new Date(meta.derniere_publication))]);
  }
  if (closes.length) {
    const fin = new Date(closes[0].cloture_le);
    faits.push(["Dernière clôture", `${dateComplete(fin)} à ${heure(fin)}`]);
  }
  const vague = el(
    "div",
    { class: "vague" },
    el("h3", {}, faits.length ? "La dernière vague est fermée" : "Aucune vague relevée pour l’instant"),
    el(
      "dl",
      { class: "faits-page" },
      ...faits.map(([t, d]) => el("div", {}, el("dt", {}, t), el("dd", {}, d))),
    ),
    el(
      "p",
      {},
      "Ce site relit la page de psie.bj deux fois par jour, vers 9\u00a0h\u00a017 et 17\u00a0h\u00a017. ",
      el("a", { href: "/tendances.html" }, "Voir ce qui revient le plus souvent"),
    ),
  );
  const quandReleve = majuscule(quand(joursRestants(releve.toISOString(), maintenant)));
  $("liste").replaceChildren(
    el("h2", { class: "intro" }, "Prochain relevé le"),
    el(
      "section",
      { class: "jour r0" },
      el(
        "div",
        { class: "tete" },
        ...date(releve, ["reste", `${quandReleve} à ${heure(releve)}`], ["gris", "heure du Bénin"]),
      ),
      vague,
    ),
    ...(closes.length ? [el("h2", { class: "intro" }, "Les dernières offres closes")] : []),
    ...parJour(closes, maintenant).map(({ offres }) => {
      const cloture = new Date(offres[0].cloture_le);
      const commune = heureCommune(offres.map((o) => o.cloture_le));
      return el(
        "section",
        { class: "jour closes" },
        el(
          "h3",
          { class: "tete" },
          ...date(
            cloture,
            ["reste", pluriel(offres.length, "offre close", "offres closes")],
            ["gris", majuscule(decouper(cloture).jour) + (commune ? ` à ${commune}` : "")],
          ),
        ),
        el(
          "div",
          { class: "liste" },
          ...offres.map((o) =>
            el(
              "div",
              { class: "ligne" },
              ...colonnes(o, commune ? null : `Fermée à ${heure(new Date(o.cloture_le))}`),
            ),
          ),
        ),
      );
    }),
  );
}

/** Recalcule tout à l'heure présente, puis se reprogramme à la prochaine clôture ou à minuit. */
function actualiser() {
  maintenant = new Date();
  ouvertes = toutes.filter((o) => new Date(o.cloture_le) > maintenant);
  const echeances = [minuitSuivant(maintenant), ...ouvertes.map((o) => new Date(o.cloture_le))];
  setTimeout(actualiser, Math.min(...echeances) - maintenant + 500);
  if (!ouvertes.length) {
    afficherAucune();
    return;
  }
  const { debut, fin, urgent } = titreOffres(ouvertes.map((o) => o.cloture_le), maintenant);
  const postes = total(ouvertes);
  titrer(debut, fin, postes ? `pour ${pluriel(postes, "poste", "postes")}` : "", urgent);
  $("outils").hidden = false;
  remplirFiltres();
  afficherListe();
}

function brancher() {
  $("q").addEventListener("input", (e) => choisir({ q: e.target.value }));
  for (const cle of CLES) $(cle).addEventListener("change", (e) => choisir({ [cle]: e.target.value }));
  $("filtrer").addEventListener("click", () =>
    ouvrirPanneau($("filtrer").getAttribute("aria-expanded") !== "true"),
  );
  $("voir").addEventListener("click", () => {
    ouvrirPanneau(false);
    $("filtrer").focus();
  });
  $("effacer").addEventListener("click", () => {
    choisir(SANS_FILTRE);
    $("q").focus();
  });
  $("tout").addEventListener("click", () => choisir(SANS_FILTRE, true));
  LARGE.addEventListener("change", () => ouvertes.length && afficherListe());
}

// Onglet retrouvé plus de 5 min après le chargement (téléphone) : on recharge, pour reprendre le
// dernier relevé et retirer les offres clôturées entre-temps.
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && Date.now() - ouvertureLe > 5 * 60 * 1000) location.reload();
});

try {
  const [export_, fiches, infos] = await Promise.all([
    charger("offres"),
    charger("metiers"),
    charger("meta"),
  ]);
  metiers = fiches;
  meta = infos;
  toutes = export_.offres
    .map(completer)
    .sort((a, b) => new Date(a.cloture_le) - new Date(b.cloture_le));
  marquerReleve(meta);
  finAttente();
  brancher();
  actualiser();
} catch (erreur) {
  secours();
  console.error(erreur);
}
