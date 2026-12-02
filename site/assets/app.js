"use strict";
(() => {
  const LANGUE = document.documentElement.lang === "en" ? "en" : "fr";
  const DONNEES = "../data/message-center/";
  const ID_VALIDE = /^MC\d{1,10}$/;

  const T = {
    fr: {
      chargement: "Chargement des annonces…",
      erreur: "Impossible de charger les annonces. Réessayez plus tard.",
      compteur: (n, total) => `${n} annonce${n > 1 ? "s" : ""} sur ${total}`,
      aucune: "Aucune annonce ne correspond à ces filtres.",
      aucuneEcheance: "Aucune date limite à venir.",
      dateLimite: "Date limite",
      misAJour: "Mis à jour le",
      voirDetail: "Voir le texte complet",
      masquerDetail: "Masquer le texte",
      original: "Texte original de Microsoft (anglais)",
      traduction: "Traduction automatique (Azure AI Translator). En cas de doute, l'original fait foi.",
      voirOriginal: "Voir l'original en anglais",
      voirTraduction: "Voir la traduction",
      dans: (j) => (j === 0 ? "aujourd'hui" : j === 1 ? "demain" : `dans ${j} jours`),
      categories: {
        planForChange: "Planifier un changement",
        preventOrFixIssue: "Prévenir ou corriger un problème",
        stayInformed: "Pour information",
      },
      themes: { securite: "Sécurité", general: "Général" },
      publics: { admins: "Admins", utilisateurs: "Utilisateurs" },
      ficheBientot: "Fiche d'action à venir",
    },
    en: {
      chargement: "Loading announcements…",
      erreur: "Could not load announcements. Please try again later.",
      compteur: (n, total) => `${n} of ${total} announcement${total > 1 ? "s" : ""}`,
      aucune: "No announcement matches these filters.",
      aucuneEcheance: "No upcoming deadline.",
      dateLimite: "Deadline",
      misAJour: "Updated",
      voirDetail: "Show Microsoft's text",
      masquerDetail: "Hide text",
      original: "Original text from Microsoft",
      traduction: "",
      voirOriginal: "",
      voirTraduction: "",
      dans: (j) => (j === 0 ? "today" : j === 1 ? "tomorrow" : `in ${j} days`),
      categories: {
        planForChange: "Plan for change",
        preventOrFixIssue: "Prevent or fix issue",
        stayInformed: "Stay informed",
      },
      themes: { securite: "Security", general: "General" },
      publics: { admins: "Admins", utilisateurs: "Users" },
      ficheBientot: "Action sheet coming soon",
    },
  }[LANGUE];

  const formatDate = new Intl.DateTimeFormat(LANGUE === "fr" ? "fr-CA" : "en-CA", {
    year: "numeric", month: "long", day: "numeric", timeZone: "UTC",
  });

  // Mémorise le choix de langue (stockage local optionnel : ignoré s'il est indisponible).
  document.querySelectorAll("[data-langue]").forEach((lien) => {
    lien.addEventListener("click", () => {
      try { localStorage.setItem("radar365-langue", lien.dataset.langue); } catch (_) { /* rien */ }
    });
  });

  // ---------- Création d'éléments sans innerHTML ----------
  function el(balise, attributs = {}, ...enfants) {
    const noeud = document.createElement(balise);
    for (const [cle, valeur] of Object.entries(attributs)) {
      if (cle === "class") noeud.className = valeur;
      else noeud.setAttribute(cle, valeur);
    }
    for (const enfant of enfants) {
      if (enfant == null) continue;
      noeud.append(enfant instanceof Node ? enfant : document.createTextNode(String(enfant)));
    }
    return noeud;
  }

  // ---------- Assainissement du HTML de Microsoft ----------
  // Le texte est analysé dans un <template> (contenu inerte : rien ne se charge ni ne s'exécute),
  // puis reconstruit élément par élément avec une liste blanche. La CSP bloque le reste en dernier recours.
  const BALISES_PERMISES = new Set([
    "p", "br", "ul", "ol", "li", "strong", "b", "em", "i", "u", "a", "h1", "h2", "h3", "h4",
    "code", "pre", "blockquote", "table", "thead", "tbody", "tr", "th", "td",
  ]);
  const BALISES_SUPPRIMEES = new Set([
    "script", "style", "iframe", "object", "embed", "img", "svg", "math", "video", "audio",
    "form", "input", "button", "textarea", "select", "link", "meta", "template", "noscript",
  ]);

  function assainir(html) {
    const modele = document.createElement("template");
    modele.innerHTML = String(html);
    const source = modele.content;
    const sortie = document.createDocumentFragment();
    (function copier(de, vers) {
      for (const noeud of de.childNodes) {
        if (noeud.nodeType === Node.TEXT_NODE) {
          vers.append(document.createTextNode(noeud.nodeValue));
          continue;
        }
        if (noeud.nodeType !== Node.ELEMENT_NODE) continue;
        const nom = noeud.nodeName.toLowerCase();
        if (BALISES_SUPPRIMEES.has(nom)) continue;
        if (!BALISES_PERMISES.has(nom)) { copier(noeud, vers); continue; } // garde le texte seulement
        const copie = document.createElement(nom === "h1" || nom === "h2" ? "h4" : nom);
        if (nom === "a") {
          const href = noeud.getAttribute("href") || "";
          if (/^https:\/\//i.test(href)) {
            copie.setAttribute("href", href);
            copie.setAttribute("rel", "noopener noreferrer nofollow");
            copie.setAttribute("target", "_blank");
          }
        }
        copier(noeud, copie);
        vers.append(copie);
      }
    })(source, sortie);
    return sortie;
  }

  // ---------- Affichage ----------
  const etat = { annonces: [] };
  const $ = (id) => document.getElementById(id);

  const date = (iso) => (iso ? formatDate.format(new Date(iso)) : "");
  const joursAvant = (iso) => Math.ceil((new Date(iso) - new Date(new Date().toISOString().slice(0, 10))) / 864e5);

  // Titre dans la langue de la page : traduction française si elle existe, sinon l'original.
  function titre(a) {
    return LANGUE === "fr" && a.title_fr ? { texte: a.title_fr, lang: "fr" } : { texte: a.title || a.id, lang: "en" };
  }

  function pastille(texte, classe) {
    return el("span", { class: `pastille ${classe}` }, texte);
  }

  function carte(a) {
    const echeance = a.actionRequiredByDateTime;
    const detail = el("div", { class: "detail", hidden: "" });
    const bouton = el("button", { type: "button", class: "lien-bouton", "aria-expanded": "false" }, T.voirDetail);
    bouton.addEventListener("click", () => basculerDetail(a, bouton, detail));

    return el("li", { class: `carte theme-${a.theme}` },
      el("div", { class: "carte-tete" },
        el("span", { class: "identifiant" }, a.id),
        pastille(T.themes[a.theme] || a.theme, `p-${a.theme}`),
        ...(a.audience || []).map((p) => pastille(T.publics[p] || p, "p-public")),
        a.fiche_action ? pastille(T.ficheBientot, "p-fiche") : null,
      ),
      el("h3", { lang: titre(a).lang }, titre(a).texte),
      el("p", { class: "meta" },
        (a.services || []).join(" · "),
        a.category ? ` · ${T.categories[a.category] || a.category}` : "",
      ),
      el("p", { class: "dates" },
        echeance ? el("strong", { class: "echeance" }, `${T.dateLimite} : ${date(echeance)}`) : null,
        echeance ? " · " : null,
        `${T.misAJour} ${date(a.lastModifiedDateTime)}`,
      ),
      bouton,
      detail,
    );
  }

  async function basculerDetail(a, bouton, zone) {
    const id = a.id;
    const ouvert = bouton.getAttribute("aria-expanded") === "true";
    bouton.setAttribute("aria-expanded", String(!ouvert));
    bouton.textContent = ouvert ? T.voirDetail : T.masquerDetail;
    zone.hidden = ouvert;
    if (ouvert || zone.dataset.charge || !ID_VALIDE.test(id)) return;
    zone.dataset.charge = "1";
    zone.append(el("p", { class: "compteur" }, T.chargement));
    try {
      const rep = await fetch(`${DONNEES}${id}.json`, { cache: "no-cache" });
      if (!rep.ok) throw new Error(rep.status);
      const message = await rep.json();
      const original = [
        el("p", { class: "etiquette-original" }, T.original),
        el("div", { class: "texte-microsoft", lang: "en" }, assainir(message.body || "")),
      ];
      const fr = message.fr;
      if (LANGUE !== "fr" || !a.title_fr || !fr || !fr.body) {
        zone.replaceChildren(...original);
        return;
      }
      const traduction = [
        el("p", { class: "etiquette-original" }, T.traduction),
        el("div", { class: "texte-microsoft", lang: "fr" }, assainir(fr.body)),
      ];
      const contenu = el("div", {}, ...traduction);
      const bascule = el("button", { type: "button", class: "lien-bouton" }, T.voirOriginal);
      bascule.addEventListener("click", () => {
        const versOriginal = bascule.textContent === T.voirOriginal;
        contenu.replaceChildren(...(versOriginal ? original : traduction));
        bascule.textContent = versOriginal ? T.voirTraduction : T.voirOriginal;
      });
      zone.replaceChildren(contenu, bascule);
    } catch (_) {
      zone.replaceChildren(el("p", { class: "erreur" }, T.erreur));
      delete zone.dataset.charge;
    }
  }

  function afficherEcheances() {
    const liste = $("liste-echeances");
    const aujourdHui = new Date().toISOString().slice(0, 10);
    const prochaines = etat.annonces
      .filter((a) => a.actionRequiredByDateTime && a.actionRequiredByDateTime.slice(0, 10) >= aujourdHui)
      .sort((x, y) => x.actionRequiredByDateTime.localeCompare(y.actionRequiredByDateTime))
      .slice(0, 6);
    if (!prochaines.length) {
      liste.replaceChildren(el("li", { class: "vide" }, T.aucuneEcheance));
      return;
    }
    liste.replaceChildren(...prochaines.map((a) => {
      const j = joursAvant(a.actionRequiredByDateTime);
      return el("li", { class: j <= 30 ? "proche" : "" },
        el("time", { datetime: a.actionRequiredByDateTime.slice(0, 10) }, date(a.actionRequiredByDateTime)),
        el("span", { class: "dans" }, T.dans(j)),
        el("span", { class: "titre-echeance", lang: titre(a).lang }, titre(a).texte),
        el("span", { class: "identifiant" }, a.id),
      );
    }));
  }

  function afficherAnnonces() {
    const texte = $("recherche").value.trim().toLowerCase();
    const theme = $("filtre-theme").value;
    const pub = $("filtre-public").value;
    const avecEcheance = $("filtre-echeance").checked;

    const resultat = etat.annonces.filter((a) =>
      (!theme || a.theme === theme) &&
      (!pub || (a.audience || []).includes(pub)) &&
      (!avecEcheance || a.actionRequiredByDateTime) &&
      (!texte || `${a.id} ${a.title} ${a.title_fr || ""} ${(a.services || []).join(" ")}`.toLowerCase().includes(texte)));

    $("compteur").textContent = T.compteur(resultat.length, etat.annonces.length);
    $("liste-annonces").replaceChildren(
      ...(resultat.length ? resultat.map(carte) : [el("li", { class: "vide" }, T.aucune)]));
  }

  async function demarrer() {
    $("compteur").textContent = T.chargement;
    try {
      const rep = await fetch(`${DONNEES}_index.json`, { cache: "no-cache" });
      if (!rep.ok) throw new Error(rep.status);
      const donnees = await rep.json();
      etat.annonces = (Array.isArray(donnees) ? donnees : []).filter((a) => ID_VALIDE.test(a.id));
    } catch (_) {
      $("compteur").textContent = T.erreur;
      return;
    }
    afficherEcheances();
    afficherAnnonces();
    ["recherche", "filtre-theme", "filtre-public", "filtre-echeance"].forEach((id) =>
      $(id).addEventListener("input", afficherAnnonces));
    $("filtres").addEventListener("submit", (e) => e.preventDefault());
  }

  demarrer();
})();
