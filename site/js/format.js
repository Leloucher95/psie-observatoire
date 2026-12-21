// Fonctions pures de mise en forme (aucun accès au DOM), testées par site/tests/format.test.mjs.
// Heure du Bénin : UTC+1 toute l'année (Africa/Porto-Novo), sans heure d'été. On décale d'une
// heure puis on lit la date en UTC : même calcul que le Python (BENIN, décalage fixe).

const HEURE = 3600 * 1000;
const JOUR = 24 * HEURE;
const RELEVES_UTC = [
  [8, 17],
  [16, 17],
]; // cron de .github/workflows/scrape.yml : « 17 8,16 * * * »

const auBenin = (instant) => new Date(instant.getTime() + HEURE);
const jourBenin = (instant) => Math.floor(auBenin(instant).getTime() / JOUR);
const format = (options) => new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", ...options });
const JOUR_MOIS_AN = format({ day: "numeric", month: "short", year: "numeric" });
const MOIS_AN = format({ month: "long", year: "numeric" });
const NOM_MOIS = format({ month: "long" });
const NOM_JOUR = format({ weekday: "long" });

export const majuscule = (texte) => texte.charAt(0).toUpperCase() + texte.slice(1);

/** Jours calendaires au Bénin entre maintenant et la clôture : 0 le jour même, < 0 si passée. */
export function joursRestants(clotureIso, maintenant) {
  return jourBenin(new Date(clotureIso)) - jourBenin(maintenant);
}

/** Prochain minuit au Bénin : « demain » devient « aujourd'hui ». */
export const minuitSuivant = (maintenant) => new Date((jourBenin(maintenant) + 1) * JOUR - HEURE);

/** « 17 h 30 », « 9 h 17 », « 8 h » à l'heure du Bénin (espaces insécables). */
export function heure(instant) {
  const benin = auBenin(instant);
  const minutes = benin.getUTCMinutes();
  const h = `${benin.getUTCHours()}\u00a0h`;
  return minutes ? `${h}\u00a0${String(minutes).padStart(2, "0")}` : h;
}

/** « 5 sept. 2026 » */
export const dateLongue = (iso) => JOUR_MOIS_AN.format(auBenin(new Date(iso)));

/** « septembre 2025 » pour « 2025-09 » */
export const mois = (aaaaMm) => MOIS_AN.format(new Date(`${aaaaMm}-01T12:00Z`));

/** Morceaux d'une date au Bénin : { numero: 22, mois: "décembre", jour: "mardi", annee: 2026 }. */
export function decouper(instant) {
  const benin = auBenin(instant);
  return {
    numero: benin.getUTCDate(),
    mois: NOM_MOIS.format(benin),
    jour: NOM_JOUR.format(benin),
    annee: benin.getUTCFullYear(),
  };
}

/** « mardi 22 décembre 2026 », « jeudi 1er janvier 2027 » */
export function dateComplete(instant) {
  const { jour, numero, mois: nom, annee } = decouper(instant);
  return `${jour} ${quantieme(numero)} ${nom} ${annee}`;
}

export const quantieme = (numero) => (numero === 1 ? "1er" : String(numero));

/** « aujourd'hui », « demain », « dans 4 jours » */
export const quand = (jours) =>
  jours === 0 ? "aujourd’hui" : jours === 1 ? "demain" : `dans ${jours} jours`;

/**
 * Titre de l'accueil, l'urgence la plus proche d'abord : « 26 offres ouvertes, » + « 6 ferment
 * demain ». Sans urgence, le premier jour de clôture : « 6 ferment vendredi ».
 */
export function titreOffres(clotures, maintenant) {
  const triees = [...clotures].sort((a, b) => new Date(a) - new Date(b));
  const jours = joursRestants(triees[0], maintenant);
  const total = triees.length;
  const n = triees.filter((iso) => joursRestants(iso, maintenant) === jours).length;
  const { jour, numero, mois: nom } = decouper(new Date(triees[0]));
  const date = jours <= 1 ? quand(jours) : jours < 7 ? jour : `le ${quantieme(numero)} ${nom}`;
  const sujet =
    total === 1 ? "elle ferme" : n === total ? "toutes ferment" : n === 1 ? "1 ferme" : `${n} ferment`;
  return {
    debut: pluriel(total, "offre ouverte,", "offres ouvertes,"),
    fin: `${sujet} ${date}`,
    urgent: jours <= 1,
  };
}

/** Heure de clôture commune (« 17 h 30 »), ou null si les offres du jour ont des heures différentes. */
export function heureCommune(clotures) {
  const heures = new Set(clotures.map((iso) => heure(new Date(iso))));
  return heures.size === 1 ? [...heures][0] : null;
}

/** Le prochain relevé planifié (8 h 17 ou 16 h 17 UTC) strictement après maintenant. */
export function prochainReleve(maintenant) {
  const minuit = Date.UTC(
    maintenant.getUTCFullYear(),
    maintenant.getUTCMonth(),
    maintenant.getUTCDate(),
  );
  for (const jour of [minuit, minuit + JOUR]) {
    for (const [h, m] of RELEVES_UTC) {
      const releve = new Date(jour + h * HEURE + m * 60 * 1000);
      if (releve > maintenant) return releve;
    }
  }
}

/** « 1 poste », « 2 postes », « 1 465 offres » (singulier jusqu'à 1, comme en français). */
export function pluriel(n, un, plusieurs) {
  const nombre = n.toLocaleString("fr-FR").replace(/\s/g, "\u00a0"); // l'espace fine manque aux polices
  return `${nombre} ${n > 1 ? plusieurs : un}`;
}
