// Page « À propos » : seule la date du dernier relevé vient des données.
import { charger, marquerReleve } from "./donnees.js";

try {
  marquerReleve(await charger("meta"));
} catch (erreur) {
  console.error(erreur); // charger a déjà affiché le message de secours
}
