"use strict";
// Mode jour / nuit. Chargé dans <head> (sans defer) pour appliquer le thème avant l'affichage.
(() => {
  const CLE = "ndaotech-mc-theme";
  const racine = document.documentElement;
  const systemeSombre = () => window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  let choix = null;
  try { choix = localStorage.getItem(CLE); } catch (_) { /* stockage indisponible : on suit le système */ }
  const appliquer = (theme) => racine.setAttribute("data-theme", theme);
  appliquer(choix === "dark" || choix === "light" ? choix : (systemeSombre() ? "dark" : "light"));

  // Sans choix enregistré, on suit les changements du système.
  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (e) => {
      let enregistre = null;
      try { enregistre = localStorage.getItem(CLE); } catch (_) { /* rien */ }
      if (!enregistre) appliquer(e.matches ? "dark" : "light");
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const bouton = document.getElementById("bouton-theme");
    if (!bouton) return;
    const majEtat = () => bouton.setAttribute("aria-pressed", String(racine.getAttribute("data-theme") === "dark"));
    majEtat();
    bouton.addEventListener("click", () => {
      const nouveau = racine.getAttribute("data-theme") === "dark" ? "light" : "dark";
      appliquer(nouveau);
      try { localStorage.setItem(CLE, nouveau); } catch (_) { /* rien */ }
      majEtat();
    });
  });
})();
