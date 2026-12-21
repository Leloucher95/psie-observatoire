// Tests des fonctions pures de js/format.js : node --test site/tests/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  dateComplete,
  decouper,
  heure,
  heureCommune,
  joursRestants,
  minuitSuivant,
  pluriel,
  prochainReleve,
  quand,
  titreOffres,
} from "../js/format.js";

const CLOTURE = "2026-12-22T17:30+01:00"; // 16 h 30 UTC
const d = (iso) => new Date(iso);
const titre = (maintenant, ...clotures) => {
  const { debut, fin, urgent } = titreOffres(clotures, d(maintenant));
  return `${debut} ${fin}${urgent ? " !" : ""}`;
};

test("joursRestants : le jour même, la veille, plus tard, passée", () => {
  assert.equal(joursRestants(CLOTURE, d("2026-12-22T09:00Z")), 0);
  assert.equal(joursRestants(CLOTURE, d("2026-12-21T19:00Z")), 1);
  assert.equal(joursRestants("2026-12-26T17:30+01:00", d("2026-12-22T09:00Z")), 4);
  assert.equal(joursRestants("2026-09-05T17:30+01:00", d("2026-09-08T09:00Z")), -3);
});

test("23 h 30 UTC = 0 h 30 le lendemain au Bénin", () => {
  assert.equal(joursRestants(CLOTURE, d("2026-12-21T22:59Z")), 1);
  assert.equal(joursRestants(CLOTURE, d("2026-12-21T23:30Z")), 0);
  assert.equal(joursRestants("2026-12-21T23:59+01:00", d("2026-12-21T22:30Z")), 0);
  assert.equal(titre("2026-12-21T22:59Z", CLOTURE), "1 offre ouverte, elle ferme demain !");
  assert.equal(titre("2026-12-21T23:00Z", CLOTURE), "1 offre ouverte, elle ferme aujourd’hui !");
});

test("minuitSuivant : 23 h UTC, soit minuit au Bénin", () => {
  assert.deepEqual(minuitSuivant(d("2026-12-21T19:00Z")), d("2026-12-21T23:00Z"));
  assert.deepEqual(minuitSuivant(d("2026-12-21T23:00Z")), d("2026-12-22T23:00Z"));
});

test("heure et date au Bénin, « 1er » compris", () => {
  assert.equal(heure(d(CLOTURE)), "17\u00a0h\u00a030");
  assert.equal(heure(d("2026-12-25T07:00Z")), "8\u00a0h");
  assert.equal(dateComplete(d(CLOTURE)), "mardi 22 décembre 2026");
  assert.equal(dateComplete(d("2026-12-31T23:30Z")), "vendredi 1er janvier 2027");
  assert.deepEqual(decouper(d(CLOTURE)), { numero: 22, mois: "décembre", jour: "mardi", annee: 2026 });
});

test("quand : jamais « dans 1 jours »", () => {
  assert.deepEqual([0, 1, 4].map(quand), ["aujourd’hui", "demain", "dans 4 jours"]);
});

test("titreOffres : l'urgence la plus proche d'abord", () => {
  const [mardi, mercredi] = [CLOTURE, "2026-12-23T17:30+01:00"];
  assert.equal(
    titre("2026-12-22T09:00Z", mercredi, mardi, mardi),
    "3 offres ouvertes, 2 ferment aujourd’hui !",
  );
  assert.equal(titre("2026-12-21T09:00Z", mardi, mercredi), "2 offres ouvertes, 1 ferme demain !");
  assert.equal(titre("2026-12-21T09:00Z", mardi, mardi), "2 offres ouvertes, toutes ferment demain !");
});

test("titreOffres : sans urgence, le premier jour de clôture", () => {
  const [mardi, vendredi] = [CLOTURE, "2026-12-25T17:30+01:00"];
  assert.equal(titre("2026-12-20T09:00Z", vendredi, mardi, mardi), "3 offres ouvertes, 2 ferment mardi");
  assert.equal(titre("2026-12-15T09:00Z", vendredi, mardi), "2 offres ouvertes, 1 ferme le 22 décembre");
  assert.equal(
    titre("2026-12-20T09:00Z", "2027-01-01T17:30+01:00"),
    "1 offre ouverte, elle ferme le 1er janvier",
  );
});

test("heureCommune : null si les offres du jour ne ferment pas à la même heure", () => {
  assert.equal(heureCommune([CLOTURE, CLOTURE]), "17\u00a0h\u00a030");
  assert.equal(heureCommune(["2026-12-22T12:00+01:00", CLOTURE]), null);
});

test("prochainReleve : 8 h 17 ou 16 h 17 UTC", () => {
  assert.deepEqual(prochainReleve(d("2026-12-21T07:00Z")), d("2026-12-21T08:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-21T08:17Z")), d("2026-12-21T16:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-21T12:00Z")), d("2026-12-21T16:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-21T17:00Z")), d("2026-12-22T08:17Z"));
  assert.deepEqual(prochainReleve(d("2026-12-31T20:00Z")), d("2027-01-01T08:17Z"));
});

test("pluriel : singulier jusqu'à 1, espace des milliers", () => {
  assert.equal(pluriel(1, "poste", "postes"), "1 poste");
  assert.equal(pluriel(2, "poste", "postes"), "2 postes");
  assert.equal(pluriel(0, "offre", "offres"), "0 offre");
  assert.equal(pluriel(1465, "offre", "offres"), "1\u00a0465 offres");
});
