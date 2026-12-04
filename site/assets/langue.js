"use strict";
// Page d'accueil : redirige vers /fr/ ou /en/ selon le choix mémorisé, sinon selon la langue du navigateur.
(() => {
  let langue = null;
  try { langue = localStorage.getItem("ndaotech-mc-langue"); } catch (_) { /* stockage indisponible */ }
  if (langue !== "fr" && langue !== "en") {
    const premiere = (navigator.languages && navigator.languages[0]) || navigator.language || "fr";
    langue = String(premiere).toLowerCase().startsWith("en") ? "en" : "fr";
  }
  location.replace(`${langue}/`);
})();
