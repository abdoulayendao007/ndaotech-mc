"use strict";
// Statistiques de visite anonymes et sans cookies (GoatCounter).
// Seulement sur le site public mc.ndaotech.com, jamais sur l'aperçu /apercu/.
(() => {
  if (location.hostname !== "mc.ndaotech.com" || location.pathname.startsWith("/apercu/")) return;
  const s = document.createElement("script");
  s.async = true;
  s.src = "https://gc.zgo.at/count.js";
  s.setAttribute("data-goatcounter", "https://ndaotech-mc.goatcounter.com/count");
  document.head.appendChild(s);
})();
