// Tests des fonctions pures de js/format.js : node --test site/tests/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  echeance,
  joursRestants,
  libelleCloture,
  moment,
  pluriel,
  prochainReleve,
  titreGroupe,
} from "../js/format.js";

const CLOTURE = "2026-12-22T17:30+01:00"; // 16 h 30 UTC
const d = (iso) => new Date(iso);

test("le jour même : 0 jour, « aujourd'hui à 17 h 30 », jamais « J-0 »", () => {
  const maintenant = d("2026-12-22T09:00Z");
  assert.equal(joursRestants(CLOTURE, maintenant), 0);
  assert.equal(libelleCloture(CLOTURE, maintenant), "Clôture aujourd'hui à 17 h 30");
  assert.equal(echeance(CLOTURE, maintenant), "aujourd'hui 17 h 30");
});

test("la veille : demain, avec la date", () => {
  const maintenant = d("2026-12-21T19:00Z");
  assert.equal(joursRestants(CLOTURE, maintenant), 1);
  assert.equal(libelleCloture(CLOTURE, maintenant), "Clôture demain (22 déc.)");
  assert.equal(echeance(CLOTURE, maintenant), "demain");
});

test("plusieurs jours : « dans 4 jours (26 déc.) »", () => {
  const maintenant = d("2026-12-22T09:00Z");
  assert.equal(joursRestants("2026-12-26T17:30+01:00", maintenant), 4);
  assert.equal(
    libelleCloture("2026-12-26T17:30+01:00", maintenant),
    "Clôture dans 4 jours (26 déc.)",
  );
  assert.equal(echeance("2026-12-26T17:30+01:00", maintenant), "dans 4 jours");
});

test("date passée : nombre négatif et « Clôturée le … », jamais « J--3 »", () => {
  const maintenant = d("2026-09-08T09:00Z");
  assert.equal(joursRestants("2026-09-05T17:30+01:00", maintenant), -3);
  assert.equal(libelleCloture("2026-09-05T17:30+01:00", maintenant), "Clôturée le 5 sept. 2026");
  assert.equal(echeance("2026-09-05T17:30+01:00", maintenant), "close");
});

test("clôture dépassée le jour même : close, pas « aujourd'hui »", () => {
  const maintenant = d("2026-12-22T17:00Z"); // 18 h au Bénin
  assert.equal(joursRestants(CLOTURE, maintenant), 0);
  assert.equal(libelleCloture(CLOTURE, maintenant), "Clôturée le 22 déc. 2026");
});

test("23 h 30 UTC = 0 h 30 le lendemain au Bénin", () => {
  const maintenant = d("2026-12-21T23:30Z");
  assert.equal(joursRestants(CLOTURE, maintenant), 0);
  assert.equal(libelleCloture(CLOTURE, maintenant), "Clôture aujourd'hui à 17 h 30");
  assert.equal(joursRestants("2026-12-21T23:59+01:00", d("2026-12-21T22:30Z")), 0);
});

test("titreGroupe : l'heure du jour seulement si toutes les offres ont la même", () => {
  const maintenant = d("2026-12-22T09:00Z");
  const midi = "2026-12-22T12:00+01:00";
  assert.equal(titreGroupe([CLOTURE], maintenant), "Clôture aujourd'hui à 17 h 30");
  assert.equal(titreGroupe([CLOTURE, CLOTURE], maintenant), "Clôture aujourd'hui à 17 h 30");
  assert.equal(titreGroupe([midi, CLOTURE], maintenant), "Clôture aujourd'hui");
  assert.equal(titreGroupe([midi, CLOTURE], d("2026-12-21T09:00Z")), "Clôture demain");
  assert.equal(titreGroupe([CLOTURE], d("2026-12-18T09:00Z")), "Clôture le 22 déc.");
});

test("prochainReleve : 8 h 17 ou 16 h 17 UTC", () => {
  assert.deepEqual(prochainReleve(d("2026-12-21T07:00Z")), d("2026-12-21T08:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-21T08:17Z")), d("2026-12-21T16:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-21T12:00Z")), d("2026-12-21T16:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-21T17:00Z")), d("2026-12-22T08:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-31T20:00Z")), d("2027-01-01T08:17Z"));
});

test("moment : jour relatif et heure du Bénin", () => {
  const soir = d("2026-12-21T20:00Z");
  assert.equal(moment(d("2026-12-22T08:17Z"), soir), "demain à 9 h 17");
  assert.equal(moment(d("2026-12-21T16:17Z"), d("2026-12-21T09:00Z")), "aujourd'hui à 17 h 17");
  assert.equal(moment(d("2026-12-25T07:00Z"), soir), "le 25 déc. à 8 h");
});

test("pluriel : singulier jusqu'à 1, espace des milliers", () => {
  assert.equal(pluriel(1, "poste", "postes"), "1 poste");
  assert.equal(pluriel(2, "poste", "postes"), "2 postes");
  assert.equal(pluriel(0, "offre", "offres"), "0 offre");
  assert.equal(pluriel(1465, "offre", "offres"), "1\u202f465 offres");
});
