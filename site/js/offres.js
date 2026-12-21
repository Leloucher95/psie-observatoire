// Page « Offres ouvertes » : chiffres, filtres, liste groupée par date de clôture.
// « Ouverte » est recalculé ici avec l'heure réelle : une offre clôturée depuis le dernier
// relevé disparaît sans attendre le prochain export.
import { charger, el, marquerReleve, PSIE, secours, TELEGRAM } from "./donnees.js";
import {
  date,
  dateLongue,
  echeance,
  heure,
  joursRestants,
  libelleCloture,
  moment,
  pluriel,
  prochainReleve,
} from "./format.js";

const NON_PRECISE = "Non précisé";
const URGENCE = 3; // jours : compte à rebours en accent
const maintenant = new Date();
const $ = (id) => document.getElementById(id);
const valeur = (offre, cle) => offre[cle] ?? NON_PRECISE;
const trier = (a, b) => a.localeCompare(b, "fr", { numeric: true });

function infos(offre) {
  return [
    offre.lieu ?? "Lieu non précisé",
    offre.niveau,
    offre.postes ? pluriel(offre.postes, "poste", "postes") : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function titreGroupe(jours, clotureIso) {
  if (jours === 0) return libelleCloture(clotureIso, maintenant);
  return jours === 1 ? "Clôture demain" : `Clôture le ${date(clotureIso)}`;
}

function fiche(offre, metier) {
  const details = [
    ["Diplôme requis", offre.diplome],
    ["Secteur", offre.secteur],
    ["Code métier", offre.metier_code],
    ["Clôture", `${dateLongue(offre.cloture_le)} à ${heure(new Date(offre.cloture_le))}`],
  ].filter(([, texte]) => texte);
  return el(
    "div",
    { class: "fiche" },
    metier?.resume ? el("p", { class: "resume" }, metier.resume) : null,
    metier?.capacites?.length
      ? [el("h3", {}, "Compétences"), el("p", {}, metier.capacites.join(" · "))]
      : null,
    metier?.activites?.length
      ? [
          el("h3", {}, "Activités principales"),
          el("ul", {}, ...metier.activites.map((a) => el("li", {}, a))),
        ]
      : null,
    el(
      "dl",
      { class: "details" },
      ...details.map(([terme, texte]) => el("div", {}, el("dt", {}, terme), el("dd", {}, texte))),
    ),
    el(
      "p",
      { class: "postuler" },
      el("a", { href: PSIE }, "Voir et postuler sur psie.bj →"),
      el("small", {}, "compte PSIE requis pour postuler"),
    ),
  );
}

function ligne(offre, metier) {
  const jours = joursRestants(offre.cloture_le, maintenant);
  return el(
    "details",
    { class: "offre" },
    el(
      "summary",
      {},
      el("span", { class: "poste" }, offre.poste),
      el(
        "span",
        { class: "infos" },
        `${infos(offre)} · `,
        el(
          "span",
          { class: jours <= URGENCE ? "echeance proche" : "echeance" },
          echeance(offre.cloture_le, maintenant),
        ),
      ),
    ),
    fiche(offre, metier),
  );
}

function liste(offres, metiers) {
  if (!offres.length) {
    $("liste").replaceChildren(
      el("p", { class: "aucune" }, "Aucune offre ne correspond à ces filtres."),
    );
    return;
  }
  const groupes = new Map();
  for (const offre of offres) {
    const jours = joursRestants(offre.cloture_le, maintenant);
    groupes.set(jours, [...(groupes.get(jours) ?? []), offre]);
  }
  $("liste").replaceChildren(
    ...[...groupes].map(([jours, groupe]) =>
      el(
        "section",
        { class: "groupe" },
        el(
          "h2",
          {},
          el("span", {}, titreGroupe(jours, groupe[0].cloture_le)),
          el("span", { class: "compte" }, pluriel(groupe.length, "offre", "offres")),
        ),
        ...groupe.map((offre) => ligne(offre, metiers[offre.metier_id])),
      ),
    ),
  );
}

function options(select, paires, tous) {
  const choisi = select.value;
  select.replaceChildren(
    el("option", { value: "" }, tous),
    ...paires.map(([v, libelle]) => el("option", { value: v }, libelle)),
  );
  select.value = paires.some(([v]) => v === choisi) ? choisi : "";
}

const uniques = (offres, cle) =>
  [...new Set(offres.map((o) => valeur(o, cle)))].sort(trier).map((v) => [v, v]);

function afficherOuvertes(ouvertes, metiers) {
  const postes = ouvertes.reduce((total, o) => total + (o.postes ?? 0), 0);
  const premiere = ouvertes[0].cloture_le;
  const jours = joursRestants(premiere, maintenant);
  const chiffres = [
    [ouvertes.length > 1 ? "offres ouvertes" : "offre ouverte", ouvertes.length.toLocaleString("fr-FR")],
    [postes > 1 ? "postes ouverts" : "poste ouvert", postes.toLocaleString("fr-FR")],
    ["prochaine clôture", jours === 0 ? "aujourd'hui" : jours === 1 ? "demain" : date(premiere)],
  ];
  $("chiffres").replaceChildren(
    ...chiffres.map(([terme, nombre]) => el("div", {}, el("dt", {}, terme), el("dd", {}, nombre))),
  );
  $("chiffres").hidden = false;

  const champs = ["secteur", "metier", "departement", "niveau"].map($);
  const [secteur, metier, departement, niveau] = champs;
  options(secteur, uniques(ouvertes, "secteur"), "Tous les secteurs");
  options(departement, uniques(ouvertes, "departement"), "Tous les départements");
  options(niveau, uniques(ouvertes, "niveau"), "Tous les niveaux");

  const metiersDuSecteur = () => {
    const vus = new Map();
    for (const o of ouvertes) {
      if (secteur.value && valeur(o, "secteur") !== secteur.value) continue;
      vus.set(valeur(o, "metier_code"), metiers[o.metier_id]?.nom ?? o.poste);
    }
    return [...vus].sort(([, a], [, b]) => trier(a, b));
  };
  const filtrer = () => {
    const choisies = ouvertes.filter(
      (o) =>
        (!secteur.value || valeur(o, "secteur") === secteur.value) &&
        (!metier.value || valeur(o, "metier_code") === metier.value) &&
        (!departement.value || valeur(o, "departement") === departement.value) &&
        (!niveau.value || valeur(o, "niveau") === niveau.value),
    );
    $("resultat").textContent =
      choisies.length === ouvertes.length
        ? `${pluriel(ouvertes.length, "offre affichée", "offres affichées")}`
        : `${pluriel(choisies.length, "offre", "offres")} sur ${ouvertes.length}`;
    liste(choisies, metiers);
  };
  options(metier, metiersDuSecteur(), "Tous les métiers");
  secteur.addEventListener("change", () => {
    options(metier, metiersDuSecteur(), "Tous les métiers");
    filtrer();
  });
  for (const champ of [metier, departement, niveau]) champ.addEventListener("change", filtrer);

  const filtres = $("filtres");
  filtres.hidden = false;
  filtres.open = window.matchMedia("(min-width: 48rem)").matches; // replié sur téléphone
  filtrer();
}

function afficherAucune(offres, meta) {
  const closes = offres.filter((o) => new Date(o.cloture_le) <= maintenant).reverse();
  const vague = meta.derniere_publication
    ? `La dernière vague a été publiée le ${dateLongue(meta.derniere_publication)}.`
    : "Aucune vague n'a encore été relevée.";
  $("liste").replaceChildren(
    el(
      "section",
      { class: "vide" },
      el("h2", {}, "Aucune offre ouverte en ce moment"),
      el(
        "p",
        {},
        `${vague} Prochain relevé prévu ${moment(prochainReleve(maintenant), maintenant)} `,
        "(heure du Bénin).",
      ),
      el("p", {}, "Pour être prévenu de la prochaine vague :"),
      el("p", { class: "postuler" }, el("a", { href: TELEGRAM }, "Suivre le canal Telegram @psie_offres →")),
    ),
    closes.length
      ? el(
          "section",
          { class: "closes" },
          el("h2", {}, "Dernières offres closes"),
          el(
            "ul",
            {},
            ...closes.map((o) =>
              el(
                "li",
                {},
                el("span", { class: "poste" }, o.poste),
                el("span", { class: "infos" }, `${infos(o)} · ${libelleCloture(o.cloture_le, maintenant)}`),
              ),
            ),
          ),
        )
      : null,
  );
}

// Onglet retrouvé plus de 5 min après le chargement (téléphone) : on recharge, pour que les offres
// clôturées entre-temps disparaissent.
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && Date.now() - maintenant > 5 * 60 * 1000) location.reload();
});

try {
  const [{ offres }, metiers, meta] = await Promise.all([
    charger("offres"),
    charger("metiers"),
    charger("meta"),
  ]);
  marquerReleve(meta);
  const ouvertes = offres.filter((o) => new Date(o.cloture_le) > maintenant);
  $("chargement").remove();
  if (ouvertes.length) afficherOuvertes(ouvertes, metiers);
  else afficherAucune(offres, meta);
} catch (erreur) {
  secours();
  console.error(erreur);
}
