// Tests de la recherche, des filtres et du regroupement : node --test site/tests/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { filtrer, parJour, retraits, SANS_FILTRE } from "../js/selection.js";

const offre = (id, champs) => ({
  id,
  poste: "Chargé d’opérations administratives",
  lieu: "Kétou",
  departement: "Plateau",
  secteur: "Administration",
  metier: "ADRH 02",
  niveau: "BAC+3",
  cloture_le: "2026-12-22T17:30+01:00",
  ...champs,
});
const OFFRES = [
  offre(1),
  offre(2, { departement: "Zou", lieu: "Bohicon I", niveau: "BAC+2", diplome: null }),
  offre(3, { departement: "Littoral", lieu: null, niveau: "BAC+5", cloture_le: "2026-12-23T12:00+01:00" }),
];
const ids = (filtres) => filtrer(OFFRES, { ...SANS_FILTRE, ...filtres }).map((o) => o.id);

test("filtrer : tous les critères à la fois", () => {
  assert.deepEqual(ids({}), [1, 2, 3]);
  assert.deepEqual(ids({ secteur: "Administration", niveau: "BAC+2" }), [2]);
  assert.deepEqual(ids({ departement: "Zou", niveau: "BAC+5" }), []);
});

test("filtrer : recherche sans accents, ni casse, ni type d'apostrophe, dans n'importe quel ordre", () => {
  assert.deepEqual(ids({ q: " KETOU " }), [1]);
  assert.deepEqual(ids({ q: "charge d'operations" }), [1, 2, 3]);
  assert.deepEqual(ids({ q: "bohicon administratives" }), [2]);
  assert.deepEqual(ids({ q: "null" }), []);
});

test("retraits : seulement les critères dont l'abandon rend des offres", () => {
  const filtres = { ...SANS_FILTRE, departement: "Zou", niveau: "BAC+5" };
  assert.deepEqual(retraits(OFFRES, filtres), [
    { cle: "departement", n: 1 },
    { cle: "niveau", n: 1 },
  ]);
  assert.deepEqual(retraits(OFFRES, { ...filtres, q: "introuvable" }), []);
});

test("parJour : groupes par jour du Bénin, dans l'ordre reçu", () => {
  const groupes = parJour(OFFRES, new Date("2026-12-21T19:00Z"));
  assert.deepEqual(
    groupes.map(({ jours, offres }) => [jours, offres.map((o) => o.id)]),
    [
      [1, [1, 2]],
      [2, [3]],
    ],
  );
});
