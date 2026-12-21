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
const JOUR_MOIS = format({ day: "numeric", month: "short" });
const JOUR_MOIS_AN = format({ day: "numeric", month: "short", year: "numeric" });
const MOIS_AN = format({ month: "long", year: "numeric" });

/** Jours calendaires au Bénin entre maintenant et la clôture : 0 le jour même, < 0 si passée. */
export function joursRestants(clotureIso, maintenant) {
  return jourBenin(new Date(clotureIso)) - jourBenin(maintenant);
}

/** « 17 h 30 », « 9 h 17 », « 8 h » à l'heure du Bénin. */
export function heure(instant) {
  const benin = auBenin(instant);
  const minutes = benin.getUTCMinutes();
  const h = `${benin.getUTCHours()} h`;
  return minutes ? `${h} ${String(minutes).padStart(2, "0")}` : h;
}

/** « 26 déc. » */
export const date = (iso) => JOUR_MOIS.format(auBenin(new Date(iso)));

/** « 5 sept. 2026 » */
export const dateLongue = (iso) => JOUR_MOIS_AN.format(auBenin(new Date(iso)));

/** « septembre 2025 » pour « 2025-09 » */
export const mois = (aaaaMm) => MOIS_AN.format(new Date(`${aaaaMm}-01T12:00Z`));

/** Libellé complet : « Clôture demain (23 déc.) », « Clôturée le 5 sept. 2026 »… */
export function libelleCloture(clotureIso, maintenant) {
  const cloture = new Date(clotureIso);
  if (cloture <= maintenant) return `Clôturée le ${dateLongue(clotureIso)}`;
  const jours = joursRestants(clotureIso, maintenant);
  if (jours === 0) return `Clôture aujourd'hui à ${heure(cloture)}`;
  if (jours === 1) return `Clôture demain (${date(clotureIso)})`;
  return `Clôture dans ${jours} jours (${date(clotureIso)})`;
}

/** Titre d'un groupe d'offres closes le même jour ; l'heure seulement si elle vaut pour toutes. */
export function titreGroupe(clotures, maintenant) {
  const jours = joursRestants(clotures[0], maintenant);
  if (jours === 1) return "Clôture demain";
  if (jours !== 0) return `Clôture le ${date(clotures[0])}`;
  const heures = new Set(clotures.map((iso) => heure(new Date(iso))));
  return heures.size > 1 ? "Clôture aujourd'hui" : `Clôture aujourd'hui à ${[...heures][0]}`;
}

/** Compte à rebours court d'une ligne d'offre : « aujourd'hui 17 h 30 », « demain », « dans 4 jours ». */
export function echeance(clotureIso, maintenant) {
  const cloture = new Date(clotureIso);
  if (cloture <= maintenant) return "close";
  const jours = joursRestants(clotureIso, maintenant);
  if (jours === 0) return `aujourd'hui ${heure(cloture)}`;
  return jours === 1 ? "demain" : `dans ${jours} jours`;
}

/** « aujourd'hui à 17 h 17 », « demain à 9 h 17 », « le 25 déc. à 8 h » */
export function moment(instant, maintenant) {
  const ecart = jourBenin(instant) - jourBenin(maintenant);
  const jour = { 0: "aujourd'hui", 1: "demain", [-1]: "hier" }[ecart];
  return `${jour ?? `le ${JOUR_MOIS.format(auBenin(instant))}`} à ${heure(instant)}`;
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
  return `${n.toLocaleString("fr-FR")} ${n > 1 ? plusieurs : un}`;
}
