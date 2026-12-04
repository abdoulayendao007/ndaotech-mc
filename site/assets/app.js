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
      dateLimitePassee: "Date limite dépassée",
      tousProduits: "Tous",
      nAnnonces: (n) => `${n} annonce${n > 1 ? "s" : ""}`,
      nEcheances: (n) => `${n} date${n > 1 ? "s" : ""} limite${n > 1 ? "s" : ""}`,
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
      dateLimitePassee: "Deadline passed",
      tousProduits: "All",
      nAnnonces: (n) => `${n} announcement${n > 1 ? "s" : ""}`,
      nEcheances: (n) => `${n} deadline${n > 1 ? "s" : ""}`,
    },
  }[LANGUE];

  const formatDate = new Intl.DateTimeFormat(LANGUE === "fr" ? "fr-CA" : "en-CA", {
    year: "numeric", month: "long", day: "numeric", timeZone: "UTC",
  });

  // Mémorise le choix de langue (stockage local optionnel : ignoré s'il est indisponible).
  document.querySelectorAll("[data-langue]").forEach((lien) => {
    lien.addEventListener("click", () => {
      try { localStorage.setItem("ndaotech-mc-langue", lien.dataset.langue); } catch (_) { /* rien */ }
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
  const parametres = new URLSearchParams(location.search);
  const etat = {
    annonces: [],
    produits: [],
    produit: parametres.get("produit") || "",
    vue: parametres.get("vue") === "date" ? "date" : "produit",
    ouverts: new Set(),
  };
  const nomProduit = (id) => {
    const p = etat.produits.find((x) => x.id === id);
    return p ? p[LANGUE] || p.fr : id;
  };

  // Garde le produit et la vue dans l'adresse, pour pouvoir partager un lien filtré.
  function memoriserAdresse() {
    const p = new URLSearchParams(location.search);
    if (etat.produit) p.set("produit", etat.produit); else p.delete("produit");
    if (etat.vue === "date") p.set("vue", "date"); else p.delete("vue");
    const q = p.toString();
    history.replaceState(null, "", q ? `?${q}` : location.pathname);
  }
  const $ = (id) => document.getElementById(id);

  const date = (iso) => (iso ? formatDate.format(new Date(iso)) : "");
  const joursAvant = (iso) => Math.ceil((new Date(iso) - new Date(new Date().toISOString().slice(0, 10))) / 864e5);

  // Titre dans la langue de la page : traduction française si elle existe, sinon l'original.
  function titre(a) {
    return LANGUE === "fr" && a.title_fr ? { texte: a.title_fr, lang: "fr" } : { texte: a.title || a.id, lang: "en" };
  }

  const passee = (iso) => iso.slice(0, 10) < new Date().toISOString().slice(0, 10);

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
        etat.vue === "date" && a.produit ? pastille(nomProduit(a.produit), "p-produit") : null,
        pastille(T.themes[a.theme] || a.theme, `p-${a.theme}`),
        ...(a.audience || []).map((p) => pastille(T.publics[p] || p, "p-public")),
      ),
      el("h3", { lang: titre(a).lang }, titre(a).texte),
      el("p", { class: "meta" },
        (a.services || []).join(" · "),
        a.category ? ` · ${T.categories[a.category] || a.category}` : "",
      ),
      el("p", { class: "dates" },
        echeance ? el("strong", { class: passee(echeance) ? "echeance passee" : "echeance" },
          `${passee(echeance) ? T.dateLimitePassee : T.dateLimite} : ${date(echeance)}`) : null,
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

  function afficherProduits(base) {
    const compte = {};
    base.forEach((a) => { compte[a.produit] = (compte[a.produit] || 0) + 1; });
    const ordre = etat.produits.filter((p) => compte[p.id]).sort((x, y) => compte[y.id] - compte[x.id]);
    const bouton = (id, libelle, n) => {
      const b = el("button", { type: "button", class: "puce", "aria-pressed": String(etat.produit === id) },
        libelle, el("span", { class: "nombre" }, String(n)));
      b.addEventListener("click", () => {
        etat.produit = etat.produit === id && id ? "" : id;
        memoriserAdresse();
        afficherAnnonces();
      });
      return b;
    };
    $("produits").replaceChildren(
      bouton("", T.tousProduits, base.length),
      ...ordre.map((p) => bouton(p.id, nomProduit(p.id), compte[p.id])));
  }

  function groupe(p, annonces, ouvrir) {
    const echeances = annonces.filter((a) => a.actionRequiredByDateTime).length;
    const details = el("details", { class: "groupe", "data-produit": p.id },
      el("summary", {},
        el("span", { class: "nom-groupe" }, nomProduit(p.id)),
        el("span", { class: "infos-groupe" },
          T.nAnnonces(annonces.length),
          echeances ? el("span", { class: "echeance" }, ` · ${T.nEcheances(echeances)}`) : null)),
      el("ul", { class: "liste-annonces" }, ...annonces.map(carte)));
    if (ouvrir || etat.ouverts.has(p.id)) details.open = true;
    details.addEventListener("toggle", () => {
      if (details.open) etat.ouverts.add(p.id); else etat.ouverts.delete(p.id);
    });
    return details;
  }

  function afficherAnnonces() {
    const texte = $("recherche").value.trim().toLowerCase();
    const theme = $("filtre-theme").value;
    const pub = $("filtre-public").value;
    const avecEcheance = $("filtre-echeance").checked;

    // Filtres hors produit : servent aussi à compter les annonces de chaque produit.
    const base = etat.annonces.filter((a) =>
      (!theme || a.theme === theme) &&
      (!pub || (a.audience || []).includes(pub)) &&
      (!avecEcheance || a.actionRequiredByDateTime) &&
      (!texte || `${a.id} ${a.title} ${a.title_fr || ""} ${nomProduit(a.produit)}`.toLowerCase().includes(texte)));
    if (etat.produit && !base.some((a) => a.produit === etat.produit)) etat.produit = "";
    const resultat = etat.produit ? base.filter((a) => a.produit === etat.produit) : base;

    afficherProduits(base);
    document.querySelectorAll(".vue button").forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.vue === etat.vue)));
    $("compteur").textContent = T.compteur(resultat.length, etat.annonces.length);

    const zone = $("liste-annonces");
    if (!resultat.length) {
      zone.replaceChildren(el("p", { class: "vide" }, T.aucune));
      return;
    }
    if (etat.vue === "date") {
      zone.replaceChildren(el("ul", { class: "liste-annonces" }, ...resultat.map(carte)));
      return;
    }
    const parProduit = {};
    resultat.forEach((a) => { (parProduit[a.produit] = parProduit[a.produit] || []).push(a); });
    const ordre = etat.produits.filter((p) => parProduit[p.id])
      .sort((x, y) => parProduit[y.id].length - parProduit[x.id].length);
    // Groupes ouverts d'office quand un produit est choisi ou qu'une recherche est en cours.
    const ouvrir = Boolean(etat.produit || texte || ordre.length === 1);
    zone.replaceChildren(...ordre.map((p) => groupe(p, parProduit[p.id], ouvrir)));
  }

  async function demarrer() {
    $("compteur").textContent = T.chargement;
    try {
      const [rep, repProduits] = await Promise.all([
        fetch(`${DONNEES}_index.json`, { cache: "no-cache" }),
        fetch("../data/produits.json", { cache: "no-cache" }),
      ]);
      if (!rep.ok || !repProduits.ok) throw new Error(rep.status);
      const donnees = await rep.json();
      etat.annonces = (Array.isArray(donnees) ? donnees : []).filter((a) => ID_VALIDE.test(a.id));
      const produits = await repProduits.json();
      etat.produits = (Array.isArray(produits) ? produits : []).filter((p) => p && typeof p.id === "string");
    } catch (_) {
      $("compteur").textContent = T.erreur;
      return;
    }
    afficherEcheances();
    afficherAnnonces();
    ["recherche", "filtre-theme", "filtre-public", "filtre-echeance"].forEach((id) =>
      $(id).addEventListener("input", afficherAnnonces));
    $("filtres").addEventListener("submit", (e) => e.preventDefault());
    document.querySelectorAll(".vue button").forEach((b) => b.addEventListener("click", () => {
      etat.vue = b.dataset.vue;
      memoriserAdresse();
      afficherAnnonces();
    }));
  }

  demarrer();
})();
