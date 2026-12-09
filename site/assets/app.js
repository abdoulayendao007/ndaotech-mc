"use strict";
(() => {
  const LANGUE = document.documentElement.lang === "en" ? "en" : "fr";
  // Chemin vers la racine du site : "../" sur /fr/, "../../" sur /fr/MCxxxx/.
  const PRINCIPAL = document.querySelector("main");
  const RACINE = PRINCIPAL && PRINCIPAL.dataset.racine === "../../" ? "../../" : "../";
  const DONNEES = `${RACINE}data/message-center/`;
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
      traduction: "Traduction automatique. L'original fait foi.",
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
      sections: { action: "Quoi faire", quand: "Quand", impact: "Impact sur votre organisation", quoi: "Quoi et pourquoi", conformite: "Conformité" },
      fiche: "Fiche d'action",
      ficheVerifier: "Vérifier son tenant",
      ficheConseil: "Conseil terrain",
      ficheAuteur: "Fiche rédigée par Abdoulaye Ndao. Testez toujours une commande avant de l'utiliser en production.",
      copier: "Copier",
      copie: "Copié",
      tousProduits: "Tous",
      nAnnonces: (n) => `${n} annonce${n > 1 ? "s" : ""}`,
      nEcheances: (n) => `${n} date${n > 1 ? "s" : ""} limite${n > 1 ? "s" : ""}`,
      colId: "Numéro", colTitre: "Annonce", colProduit: "Produit", colMaj: "Mise à jour",
      archive: "Archivée",
      calTout: "Toutes les dates limites", calTelecharger: "Télécharger", calAbonner: "S'abonner",
      calCopier: "Copier l'adresse", calCopie: "Adresse copiée", ajoutCalendrier: "Ajouter à mon calendrier",
      archiveAide: "Microsoft a retiré cette annonce du Centre de messages. Elle reste ici pour référence.",
      absente: (id) => `${id} n'a pas été publiée pour notre tenant (elle vise peut-être un autre type de tenant, comme Éducation ou Gouvernement). Vous pouvez la consulter dans votre propre centre d'administration :`,
      ouvrirAdmin: "Ouvrir dans le centre d'administration Microsoft 365",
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
      sections: { action: "What to do", quand: "When", impact: "Impact on your organization", quoi: "What and why", conformite: "Compliance" },
      fiche: "Action sheet",
      ficheVerifier: "Check your tenant",
      ficheConseil: "Field tip",
      ficheAuteur: "Sheet written by Abdoulaye Ndao. Always test a command before using it in production.",
      copier: "Copy",
      copie: "Copied",
      tousProduits: "All",
      nAnnonces: (n) => `${n} announcement${n > 1 ? "s" : ""}`,
      nEcheances: (n) => `${n} deadline${n > 1 ? "s" : ""}`,
      colId: "ID", colTitre: "Announcement", colProduit: "Product", colMaj: "Updated",
      archive: "Archived",
      calTout: "All deadlines", calTelecharger: "Download", calAbonner: "Subscribe",
      calCopier: "Copy address", calCopie: "Address copied", ajoutCalendrier: "Add to my calendar",
      archiveAide: "Microsoft removed this announcement from the Message Center. It stays here for reference.",
      absente: (id) => `${id} was not published to our tenant (it may target another tenant type, such as Education or Government). You can look it up in your own admin center:`,
      ouvrirAdmin: "Open in the Microsoft 365 admin center",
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
    // Les attributs style et on* ne sont jamais recopiés ; on les retire avant l'analyse
    // pour éviter les alertes CSP du navigateur (elles bloquent déjà tout, mais encombrent la console).
    modele.innerHTML = String(html).replace(/\s(?:style|on[a-z]+)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, "");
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

  // ---------- Découpage du texte de Microsoft en sections ----------
  // Microsoft structure ses messages avec des en-têtes entre crochets : [What and why], [Rollout schedule]...
  // La traduction les conserve. On les reconnaît pour afficher « Quoi faire » en premier.
  const SECTIONS = [
    ["action", /action required|recommendation|what you need to do|what you can do|action requise|recommandation|ce que (vous|tu) (devez|dois|pouvez|peux) faire/i],
    ["quand", /rollout|when this will happen|timeline|calendrier|quand/i],
    ["impact", /impact|how this (will )?affects?|comment cela (affecte|affectera)/i],
    ["conformite", /compliance|conformit/i],
    ["quoi", /what and why|introduction|quoi et pourquoi|pourquoi/i],
  ];
  const ORDRE = ["action", "quand", "impact", "quoi", "conformite"];
  const EN_TETE = /^\s*\[([^\]]{2,80}?)\s*:?\s*\]\s*:?\s*/;

  function retirerEnTete(element) {
    // Supprime le texte « [En-tête] » au début de l'élément, en gardant la suite.
    const parcours = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    let reste = (element.textContent.match(EN_TETE) || [""])[0].length;
    while (reste > 0 && parcours.nextNode()) {
      const noeud = parcours.currentNode;
      const n = Math.min(reste, noeud.nodeValue.length);
      noeud.nodeValue = noeud.nodeValue.slice(n);
      reste -= n;
    }
    return element.textContent.trim().length > 0;
  }

  function structurer(fragment, lang) {
    const blocs = [];
    let courant = { cle: null, titre: null, contenu: [] };
    for (const noeud of Array.from(fragment.childNodes)) {
      const texte = (noeud.textContent || "").trim();
      const trouve = texte.match(EN_TETE);
      if (trouve) {
        if (courant.contenu.length || courant.titre) blocs.push(courant);
        const titre = trouve[1].trim();
        const cle = (SECTIONS.find(([, motif]) => motif.test(titre)) || [null])[0];
        courant = { cle, titre, contenu: [] };
        if (noeud.nodeType === Node.ELEMENT_NODE && retirerEnTete(noeud)) courant.contenu.push(noeud);
      } else if (texte || noeud.nodeType === Node.ELEMENT_NODE) {
        courant.contenu.push(noeud);
      }
    }
    blocs.push(courant);
    const reconnus = blocs.filter((b) => b.cle);
    if (reconnus.length < 2) return el("div", { class: "texte-microsoft", lang }, fragment); // pas de structure fiable
    const rang = (b) => (b.cle ? ORDRE.indexOf(b.cle) : ORDRE.length);
    blocs.sort((x, y) => rang(x) - rang(y));
    return el("div", { class: "texte-microsoft sections", lang },
      ...blocs.filter((b) => b.contenu.length).map((b) =>
        el("section", { class: `section-mc ${b.cle ? "s-" + b.cle : ""}` },
          el("h4", { lang: b.cle ? LANGUE : lang }, b.cle ? T.sections[b.cle] : b.titre),
          ...b.contenu)));
  }

  // ---------- Fiche d'action rédigée à la main (fiches/MCxxxx.json) ----------
  function blocFiche(fiche) {
    const textes = fiche[LANGUE] || fiche.fr || {};
    const parties = [el("h4", {}, T.fiche)];
    if (textes.resume) parties.push(el("p", {}, textes.resume));
    if (fiche.commande) {
      const code = el("code", {}, fiche.commande);
      const copier = el("button", { type: "button", class: "lien-bouton copier" }, T.copier);
      copier.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(fiche.commande); copier.textContent = T.copie; } catch (_) { /* rien */ }
      });
      parties.push(el("h5", {}, T.ficheVerifier));
      if (textes.verifier) parties.push(el("p", {}, textes.verifier));
      parties.push(el("div", { class: "commande" }, el("pre", {}, code), copier));
    }
    if (textes.conseil) parties.push(el("h5", {}, T.ficheConseil), el("p", {}, textes.conseil));
    parties.push(el("p", { class: "auteur-fiche" }, T.ficheAuteur));
    return el("div", { class: "fiche" }, ...parties);
  }

  // ---------- Affichage ----------
  const parametres = new URLSearchParams(location.search);
  const etat = {
    annonces: [],
    produits: [],
    produit: parametres.get("produit") || "",
    // Vue par défaut : la liste compacte.
    vue: ["produit", "date"].includes(parametres.get("vue")) ? parametres.get("vue") : "liste",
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
    if (etat.vue !== "liste") p.set("vue", etat.vue); else p.delete("vue");
    const q = p.toString();
    history.replaceState(null, "", q ? `?${q}` : location.pathname);
  }
  const $ = (id) => document.getElementById(id);

  // En français, le premier du mois s'écrit « 1er ».
  const date = (iso) => (iso ? formatDate.format(new Date(iso)).replace(/^1 /, LANGUE === "fr" ? "1er " : "1 ") : "");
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
        el("a", { class: "identifiant", href: `${a.id}/` }, a.id),
        etat.vue === "date" && a.produit ? pastille(nomProduit(a.produit), "p-produit") : null,
        a.fiche ? pastille(T.fiche, "p-fiche") : null,
        a.archive ? pastille(T.archive, "p-archive") : null,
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
    await chargerDetail(a, zone);
  }

  // Texte complet d'une annonce (et sa fiche d'action) dans la zone donnée.
  async function chargerDetail(a, zone) {
    const id = a.id;
    zone.dataset.charge = "1";
    zone.append(el("p", { class: "compteur" }, T.chargement));
    try {
      const rep = await fetch(`${DONNEES}${id}.json`, { cache: "no-cache" });
      if (!rep.ok) throw new Error(rep.status);
      const message = await rep.json();
      let fiche = null;
      if (a.fiche) {
        try {
          const repFiche = await fetch(`${RACINE}data/fiches/${id}.json`, { cache: "no-cache" });
          if (repFiche.ok) fiche = await repFiche.json();
        } catch (_) { /* la fiche est un plus : on affiche le reste sans elle */ }
      }
      const original = [
        el("p", { class: "etiquette-original" }, T.original),
        structurer(assainir(message.body || ""), "en"),
      ];
      const fr = message.fr;
      const avecTraduction = LANGUE === "fr" && a.title_fr && fr && fr.body;
      const traduction = avecTraduction ? [
        el("p", { class: "etiquette-original" }, T.traduction),
        structurer(assainir(fr.body), "fr"),
      ] : original;
      const contenu = el("div", {}, ...traduction);
      const elements = [];
      if (fiche) elements.push(blocFiche(fiche));
      elements.push(contenu);
      if (avecTraduction) {
        const bascule = el("button", { type: "button", class: "lien-bouton" }, T.voirOriginal);
        bascule.addEventListener("click", () => {
          const versOriginal = bascule.textContent === T.voirOriginal;
          contenu.replaceChildren(...(versOriginal ? original : traduction));
          bascule.textContent = versOriginal ? T.voirTraduction : T.voirOriginal;
        });
        elements.push(bascule);
      }
      zone.replaceChildren(...elements);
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
      // Toute la carte mène à la page de l'annonce.
      return el("li", { class: j <= 30 ? "proche" : "" },
        el("a", { class: "lien-echeance", href: `${a.id}/` },
          el("time", { datetime: a.actionRequiredByDateTime.slice(0, 10) }, date(a.actionRequiredByDateTime)),
          el("span", { class: "dans" }, T.dans(j)),
          el("span", { class: "titre-echeance", lang: titre(a).lang }, titre(a).texte),
          el("span", { class: "identifiant" }, a.id),
        ),
        el("a", { class: "ajout-calendrier", href: `${a.id}/echeance.ics`, download: "" }, T.ajoutCalendrier),
      );
    }));
  }

  // Menu « Ajouter à mon calendrier » : le calendrier complet et un par produit.
  // Chaque ligne : télécharger, s'abonner (webcal) ou copier l'adresse pour Outlook sur le web.
  function afficherCalendriers() {
    const liste = $("calendriers");
    if (!liste) return;
    const compte = {};
    etat.annonces.forEach((a) => {
      if (a.actionRequiredByDateTime) compte[a.produit] = (compte[a.produit] || 0) + 1;
    });
    const lignes = [{ nom: T.calTout, fichier: `calendrier-${LANGUE}.ics` }].concat(
      etat.produits.filter((p) => compte[p.id])
        .sort((x, y) => compte[y.id] - compte[x.id])
        .map((p) => ({ nom: `${nomProduit(p.id)} (${compte[p.id]})`, fichier: `calendrier-${LANGUE}-${p.id}.ics` })));
    liste.replaceChildren(...lignes.map(({ nom, fichier }) => {
      const adresse = `https://mc.ndaotech.com/${fichier}`;
      const copier = el("button", { type: "button", class: "lien-bouton" }, T.calCopier);
      copier.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(adresse);
          copier.textContent = T.calCopie;
        } catch (_) {
          window.prompt(T.calCopier, adresse);
        }
      });
      return el("li", {},
        el("span", { class: "nom-calendrier" }, nom),
        el("span", { class: "actions-calendrier" },
          el("a", { href: `../${fichier}`, download: "" }, T.calTelecharger),
          el("a", { href: `webcal://mc.ndaotech.com/${fichier}` }, T.calAbonner),
          copier));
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

  // Vue liste : une ligne par annonce, les plus récemment mises à jour d'abord.
  function tableau(annonces) {
    const tries = [...annonces].sort((x, y) =>
      (y.lastModifiedDateTime || "").localeCompare(x.lastModifiedDateTime || ""));
    const ligne = (a) => {
      const echeance = a.actionRequiredByDateTime;
      return el("tr", { class: `theme-${a.theme}` },
        el("td", { class: "col-id" }, el("a", { class: "identifiant", href: `${a.id}/` }, a.id)),
        el("td", { class: "col-titre" },
          el("a", { class: "titre-ligne", href: `${a.id}/`, lang: titre(a).lang }, titre(a).texte),
          el("span", { class: "pastilles-ligne" },
            a.fiche ? pastille(T.fiche, "p-fiche") : null,
            a.theme === "securite" ? pastille(T.themes.securite, "p-securite") : null,
            a.archive ? pastille(T.archive, "p-archive") : null)),
        el("td", { class: "col-produit" }, a.produit ? nomProduit(a.produit) : ""),
        el("td", { class: "col-echeance" }, echeance
          ? el("span", {},
            el("span", { class: "etiquette-mobile" }, `${passee(echeance) ? T.dateLimitePassee : T.dateLimite} : `),
            el("span", { class: passee(echeance) ? "echeance passee" : "echeance" }, date(echeance)))
          : el("span", { class: "sans" }, "·")),
        el("td", { class: "col-maj" }, date(a.lastModifiedDateTime)),
      );
    };
    return el("div", { class: "tableau-conteneur" },
      el("table", { class: "tableau-annonces" },
        el("thead", {}, el("tr", {},
          ...[T.colId, T.colTitre, T.colProduit, T.dateLimite, T.colMaj].map((c, i) =>
            el("th", { scope: "col", class: ["col-id", "col-titre", "col-produit", "col-echeance", "col-maj"][i] }, c)))),
        el("tbody", {}, ...tries.map(ligne))));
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
      // Recherche d'un numéro MC absent : on explique pourquoi et on renvoie vers le centre d'administration.
      const numero = $("recherche").value.trim().toUpperCase();
      if (ID_VALIDE.test(numero) && !etat.annonces.some((a) => a.id === numero)) {
        zone.replaceChildren(el("div", { class: "note absente" },
          el("p", {}, T.absente(numero)),
          el("p", {}, el("a", {
            href: `https://admin.microsoft.com/Adminportal/Home#/MessageCenter/:/messages/${numero}`,
            rel: "noopener",
          }, T.ouvrirAdmin))));
        return;
      }
      zone.replaceChildren(el("p", { class: "vide" }, T.aucune));
      return;
    }
    if (etat.vue === "liste") {
      zone.replaceChildren(tableau(resultat));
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

  // Page d'une annonce (/fr/MCxxxx/) : l'en-tête est déjà dans la page, on charge le texte.
  async function demarrerAnnonce(id) {
    const zone = $("detail-annonce");
    let a = { id };
    try {
      const rep = await fetch(`${DONNEES}_index.json`, { cache: "no-cache" });
      if (rep.ok) {
        const donnees = await rep.json();
        a = (Array.isArray(donnees) ? donnees : []).find((x) => x && x.id === id) || a;
      }
    } catch (_) { /* on tente quand même le texte de l'annonce */ }
    await chargerDetail(a, zone);
  }

  async function demarrer() {
    const annonce = PRINCIPAL && PRINCIPAL.dataset.annonce;
    if (annonce) {
      if (ID_VALIDE.test(annonce)) demarrerAnnonce(annonce);
      return;
    }
    $("compteur").textContent = T.chargement;
    try {
      const [rep, repProduits] = await Promise.all([
        fetch(`${DONNEES}_index.json`, { cache: "no-cache" }),
        fetch(`${RACINE}data/produits.json`, { cache: "no-cache" }),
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
    afficherCalendriers();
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
