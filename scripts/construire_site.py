#!/usr/bin/env python3
"""Construit le site statique bilingue dans _site/ (ou le dossier passé en argument).

  _site/index.html            redirection vers /fr/ ou /en/
  _site/fr/index.html         version française
  _site/en/index.html         version anglaise
  _site/assets/               styles, scripts, icône
  _site/data/message-center/  annonces (copiées depuis data/)
  _site/calendrier-fr.ics     dates limites, en français
  _site/calendrier-en.ics     dates limites, en anglais
  _site/fr/MCxxxx/index.html  une page par annonce (et /en/MCxxxx/)
  _site/fr/flux.xml           flux RSS des annonces (et /en/flux.xml)
"""
import datetime
import email.utils
import html
import html.parser
import json
import pathlib
import re
import shutil
import sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
SITE = RACINE / "site"
SORTIE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "_site"
ID_VALIDE = re.compile(r"^MC\d{1,10}$")
URL_SITE = "https://mc.ndaotech.com"

ICS_TEXTES = {
    "fr": {"nom": "NdaoTech MC : dates limites Microsoft 365", "prefixe": "Date limite", "voir": "Détails"},
    "en": {"nom": "NdaoTech MC: Microsoft 365 deadlines", "prefixe": "Deadline", "voir": "Details"},
}


def pages(langues):
    modele = (SITE / "modele.html").read_text(encoding="utf-8")
    for langue, textes in langues.items():
        page = modele.replace("{{lang}}", langue).replace("{{url_site}}", URL_SITE)
        for cle, valeur in textes.items():
            # Les valeurs courant_* contiennent un attribut HTML : insérées telles quelles.
            page = page.replace("{{" + cle + "}}", valeur if cle.startswith("courant_") else html.escape(valeur))
        reste = re.findall(r"\{\{[a-z_]+\}\}", page)
        if reste:
            sys.exit(f"Texte manquant pour {langue} : {', '.join(sorted(set(reste)))}")
        dossier = SORTIE / langue
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "index.html").write_text(page, encoding="utf-8")


def referencement(langues, annonces):
    """sitemap.xml et robots.txt, pour les moteurs de recherche."""
    entrees = []
    chemins = [("", None)] + [(f"{a['id']}/", a.get("lastModifiedDateTime")) for a in annonces]
    for chemin, modifie in chemins:
        for langue in langues:
            alternatives = "".join(
                f'\n    <xhtml:link rel="alternate" hreflang="{autre}" href="{URL_SITE}/{autre}/{chemin}"/>'
                for autre in langues)
            date_modif = f"\n    <lastmod>{modifie[:10]}</lastmod>" if modifie else "\n    <changefreq>daily</changefreq>"
            entrees.append(f"  <url>\n    <loc>{URL_SITE}/{langue}/{chemin}</loc>{alternatives}{date_modif}\n  </url>")
    (SORTIE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(entrees) + "\n</urlset>\n", encoding="utf-8")
    (SORTIE / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nDisallow: /apercu/\n\nSitemap: {URL_SITE}/sitemap.xml\n", encoding="utf-8")


def echapper_ics(texte):
    texte = str(texte).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return texte.replace("\r\n", "\\n").replace("\n", "\\n")


def plier(ligne):
    """Coupe les lignes à 75 octets (RFC 5545)."""
    octets = ligne.encode("utf-8")
    if len(octets) <= 75:
        return ligne
    morceaux, courant = [], b""
    for car in ligne:
        b = car.encode("utf-8")
        if len(courant) + len(b) > (75 if not morceaux else 74):
            morceaux.append(courant.decode("utf-8"))
            courant = b""
        courant += b
    morceaux.append(courant.decode("utf-8"))
    return "\r\n ".join(morceaux)


def evenement_ics(a, langue, horodatage):
    """Un événement d'agenda pour la date limite d'une annonce, avec un rappel 7 jours avant."""
    t = ICS_TEXTES[langue]
    jour = datetime.date.fromisoformat(a["actionRequiredByDateTime"][:10])
    lien = f"{URL_SITE}/{langue}/{a['id']}/"
    titre = a.get("title_fr") if langue == "fr" and a.get("title_fr") else a["title"]
    return [
        "BEGIN:VEVENT",
        f"UID:{a['id']}@mc.ndaotech.com",
        f"DTSTAMP:{horodatage}",
        f"DTSTART;VALUE=DATE:{jour:%Y%m%d}",
        f"DTEND;VALUE=DATE:{jour + datetime.timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{echapper_ics(t['prefixe'] + ' : ' + a['id'] + ' ' + titre)}",
        f"DESCRIPTION:{echapper_ics(titre + chr(10) + t['voir'] + ' : ' + lien)}",
        f"URL:{lien}",
        "TRANSP:TRANSPARENT",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        "TRIGGER:-P7D",
        f"DESCRIPTION:{echapper_ics(t['prefixe'] + ' : ' + a['id'])}",
        "END:VALARM",
        "END:VEVENT",
    ]


def ecrire_ics(chemin, nom, evenements):
    lignes = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//NdaoTech MC//FR-EN//",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        f"X-WR-CALNAME:{echapper_ics(nom)}", "REFRESH-INTERVAL;VALUE=DURATION:P1D",
        "X-PUBLISHED-TTL:P1D",
    ] + evenements + ["END:VCALENDAR"]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("\r\n".join(plier(l) for l in lignes) + "\r\n", encoding="utf-8", newline="")


def calendriers(annonces, produits):
    """Calendriers des dates limites : complet, un par famille de produits, et un par annonce."""
    horodatage = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    avec_date = [a for a in annonces if a.get("actionRequiredByDateTime")]
    for langue, t in ICS_TEXTES.items():
        ecrire_ics(SORTIE / f"calendrier-{langue}.ics", t["nom"],
                   [l for a in avec_date for l in evenement_ics(a, langue, horodatage)])
        for famille in produits:
            lot = [a for a in avec_date if a.get("produit") == famille["id"]]
            if lot:
                ecrire_ics(SORTIE / f"calendrier-{langue}-{famille['id']}.ics",
                           f"{t['nom']} ({famille[langue]})",
                           [l for a in lot for l in evenement_ics(a, langue, horodatage)])
        for a in avec_date:
            ecrire_ics(SORTIE / langue / a["id"] / "echeance.ics", f"{a['id']} : {t['prefixe']}",
                       evenement_ics(a, langue, horodatage))


def classifier(annonces):
    """Ajoute à chaque annonce sa famille de produits (champ "produit"), d'après site/produits.json."""
    config = json.loads((SITE / "produits.json").read_text(encoding="utf-8"))
    familles = config["familles"]
    motifs = [
        (f["id"], re.compile(r"(?<![\w-])(" + "|".join(re.escape(m) for m in f["mots_cles"]) + r")(?![\w-])", re.I))
        for f in familles
    ]
    for a in annonces:
        a["produit"] = config["autres"]["id"]
        for source in (a.get("title", ""), " ".join(a.get("services") or [])):
            trouve = next((ident for ident, motif in motifs if motif.search(source)), None)
            if trouve:
                a["produit"] = trouve
                break
    noms = [{"id": f["id"], "fr": f["fr"], "en": f["en"]} for f in familles] + [config["autres"]]
    return noms


CHAMPS_FICHE = {"commande"}
CHAMPS_FICHE_LANGUE = {"resume", "verifier", "conseil"}


def fiches(annonces):
    """Copie les fiches d'action (fiches/MCxxxx.json) et marque les annonces qui en ont une."""
    dossier = RACINE / "fiches"
    cible = SORTIE / "data" / "fiches"
    cible.mkdir(parents=True, exist_ok=True)
    ids = {a["id"] for a in annonces}
    for chemin in sorted(dossier.glob("MC*.json")) if dossier.exists() else []:
        if not ID_VALIDE.match(chemin.stem) or chemin.stem not in ids:
            print(f"Fiche ignorée (annonce absente) : {chemin.name}")
            continue
        fiche = json.loads(chemin.read_text(encoding="utf-8"))
        # Seuls des textes simples sont acceptés : le site les affiche comme texte, jamais comme HTML.
        propre = {k: str(v) for k, v in fiche.items() if k in CHAMPS_FICHE and isinstance(v, str)}
        for langue in ("fr", "en"):
            textes = fiche.get(langue) or {}
            propre[langue] = {k: str(v) for k, v in textes.items() if k in CHAMPS_FICHE_LANGUE and isinstance(v, str)}
        (cible / chemin.name).write_text(json.dumps(propre, ensure_ascii=False) + "\n", encoding="utf-8")
        for a in annonces:
            if a["id"] == chemin.stem:
                a["fiche"] = True


# ---------- Pages par annonce et flux RSS ----------

TEXTES_ANNONCE = {
    "fr": {
        "mois": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                 "septembre", "octobre", "novembre", "décembre"],
        "categories": {"planForChange": "Planifier un changement",
                       "preventOrFixIssue": "Prévenir ou corriger un problème", "stayInformed": "Pour information"},
        "themes": {"securite": "Sécurité", "general": "Général"},
        "publics": {"admins": "Admins", "utilisateurs": "Utilisateurs"},
        "fiche": "Fiche d'action",
        "archive": "Archivée",
        "archive_aide": "Microsoft a retiré cette annonce du Centre de messages. Elle reste ici pour référence.",
        "date_limite": "Date limite", "date_passee": "Date limite dépassée", "mis_a_jour": "Mis à jour le",
        "ouvrir_admin": "Ouvrir dans le centre d'administration Microsoft 365",
        "ajout_calendrier": "Ajouter à mon calendrier",
        "flux_titre": "NdaoTech MC : annonces Microsoft 365",
        "flux_description": "Les dernières annonces du Centre de messages Microsoft 365, traduites en français.",
    },
    "en": {
        "mois": ["January", "February", "March", "April", "May", "June", "July", "August",
                 "September", "October", "November", "December"],
        "categories": {"planForChange": "Plan for change",
                       "preventOrFixIssue": "Prevent or fix issue", "stayInformed": "Stay informed"},
        "themes": {"securite": "Security", "general": "General"},
        "publics": {"admins": "Admins", "utilisateurs": "Users"},
        "fiche": "Action sheet",
        "archive": "Archived",
        "archive_aide": "Microsoft removed this announcement from the Message Center. It stays here for reference.",
        "date_limite": "Deadline", "date_passee": "Deadline passed", "mis_a_jour": "Updated",
        "ouvrir_admin": "Open in the Microsoft 365 admin center",
        "ajout_calendrier": "Add to my calendar",
        "flux_titre": "NdaoTech MC: Microsoft 365 announcements",
        "flux_description": "The latest Microsoft 365 Message Center announcements.",
    },
}
NB_FLUX = 50


class _Texte(html.parser.HTMLParser):
    """Extrait le texte brut d'un HTML (pour la description), sans jamais le réinjecter comme HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.morceaux = []

    def handle_data(self, data):
        self.morceaux.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "br", "li", "div"):
            self.morceaux.append(" ")


def texte_brut(fragment):
    lecteur = _Texte()
    lecteur.feed(fragment or "")
    texte = " ".join(lecteur.morceaux)
    texte = re.sub(r"\[[^\]]{1,60}\]", " ", texte)  # titres de section entre crochets
    return re.sub(r"\s+", " ", texte).strip()


def couper(texte, longueur=200):
    if len(texte) <= longueur:
        return texte
    return texte[:longueur].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def titre_annonce(a, langue):
    return a.get("title_fr") if langue == "fr" and a.get("title_fr") else a.get("title") or a["id"]


def description_annonce(message, langue):
    if langue == "fr" and (message.get("fr") or {}).get("body"):
        return couper(texte_brut(message["fr"]["body"]))
    resume = next((d.get("value") for d in message.get("details") or [] if d.get("name") == "Summary"), "")
    return couper(re.sub(r"\s+", " ", str(resume)).strip() or texte_brut(message.get("body")))


def date_lisible(iso, langue):
    d = datetime.date.fromisoformat(iso[:10])
    mois = TEXTES_ANNONCE[langue]["mois"][d.month - 1]
    if langue == "fr":
        return f"{'1er' if d.day == 1 else d.day} {mois} {d.year}"
    return f"{mois} {d.day}, {d.year}"


def entete_annonce(a, langue):
    t = TEXTES_ANNONCE[langue]
    e = html.escape
    pastilles = []
    if a.get("fiche"):
        pastilles.append(f'<span class="pastille p-fiche">{e(t["fiche"])}</span>')
    if a.get("archive"):
        pastilles.append(f'<span class="pastille p-archive">{e(t["archive"])}</span>')
    theme = a.get("theme", "general")
    pastilles.append(f'<span class="pastille p-{e(theme)}">{e(t["themes"].get(theme, theme))}</span>')
    pastilles += [f'<span class="pastille p-public">{e(t["publics"].get(p, p))}</span>' for p in a.get("audience") or []]
    meta = " · ".join(a.get("services") or [])
    if a.get("category"):
        meta += f" · {t['categories'].get(a['category'], a['category'])}"
    dates = []
    limite = a.get("actionRequiredByDateTime")
    if limite:
        passee = limite[:10] < datetime.date.today().isoformat()
        dates.append(f'<strong class="echeance{" passee" if passee else ""}">'
                     f'{e(t["date_passee"] if passee else t["date_limite"])} : {e(date_lisible(limite, langue))}</strong>')
        if not passee:
            dates.append(f'<a class="ajout-calendrier" href="echeance.ics" download>{e(t["ajout_calendrier"])}</a>')
    if a.get("lastModifiedDateTime"):
        dates.append(e(f"{t['mis_a_jour']} {date_lisible(a['lastModifiedDateTime'], langue)}"))
    lang_titre = "fr" if langue == "fr" and a.get("title_fr") else "en"
    return (f'    <div class="carte-tete"><span class="identifiant">{e(a["id"])}</span>{"".join(pastilles)}</div>\n'
            f'    <h1 lang="{lang_titre}">{e(titre_annonce(a, langue))}</h1>\n'
            f'    <p class="meta">{e(meta)}</p>\n'
            f'    <p class="dates">{" · ".join(dates)}</p>'
            + (f'\n    <p class="note archive-page">{e(t["archive_aide"])}</p>' if a.get("archive") else ""))


def pages_annonces(langues, annonces, source):
    modele = (SITE / "annonce.html").read_text(encoding="utf-8")
    descriptions = {}
    for a in annonces:
        message = json.loads((source / f"{a['id']}.json").read_text(encoding="utf-8"))
        for langue, textes in langues.items():
            description = description_annonce(message, langue)
            descriptions[(a["id"], langue)] = description
            url = f"{URL_SITE}/{langue}/{a['id']}/"
            valeurs = {k: (v if k.startswith("courant_") else html.escape(v)) for k, v in textes.items()}
            valeurs.update({
                "lang": langue, "id": a["id"], "url_site": URL_SITE, "url": url,
                "url_fr": f"{URL_SITE}/fr/{a['id']}/", "url_en": f"{URL_SITE}/en/{a['id']}/",
                "titre": html.escape(titre_annonce(a, langue)), "description": html.escape(description),
                "theme": html.escape(a.get("theme", "general")), "modifie": html.escape(a.get("lastModifiedDateTime") or ""),
                "ouvrir_admin": html.escape(TEXTES_ANNONCE[langue]["ouvrir_admin"]),
                "entete": entete_annonce(a, langue),
            })
            # Un seul passage : un texte de Microsoft contenant {{...}} n'est jamais réinterprété.
            manquants = set()

            def remplacer(m):
                if m.group(1) not in valeurs:
                    manquants.add(m.group(1))
                    return m.group(0)
                return valeurs[m.group(1)]

            page = re.sub(r"\{\{([a-z_]+)\}\}", remplacer, modele)
            if manquants:
                sys.exit(f"Texte manquant pour les pages d'annonce ({langue}) : {', '.join(sorted(manquants))}")
            dossier = SORTIE / langue / a["id"]
            dossier.mkdir(parents=True, exist_ok=True)
            (dossier / "index.html").write_text(page, encoding="utf-8")
    return descriptions


def flux_rss(langues, annonces, descriptions):
    """Flux RSS par langue : les dernières annonces modifiées. Une mise à jour d'annonce y réapparaît."""
    recentes = sorted((a for a in annonces if a.get("lastModifiedDateTime")),
                      key=lambda a: a["lastModifiedDateTime"], reverse=True)[:NB_FLUX]
    e = html.escape
    for langue in langues:
        t = TEXTES_ANNONCE[langue]
        items = []
        for a in recentes:
            modifie = datetime.datetime.fromisoformat(a["lastModifiedDateTime"].replace("Z", "+00:00"))
            url = f"{URL_SITE}/{langue}/{a['id']}/"
            items.append(
                "    <item>\n"
                f"      <title>{e(a['id'] + ' · ' + titre_annonce(a, langue))}</title>\n"
                f"      <link>{url}</link>\n"
                f'      <guid isPermaLink="false">{e(a["id"] + "@" + a["lastModifiedDateTime"])}</guid>\n'
                f"      <pubDate>{email.utils.format_datetime(modifie)}</pubDate>\n"
                f"      <description>{e(descriptions.get((a['id'], langue), ''))}</description>\n"
                "    </item>")
        lien_flux = f"{URL_SITE}/{langue}/flux.xml"
        (SORTIE / langue / "flux.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n  <channel>\n'
            f"    <title>{e(t['flux_titre'])}</title>\n"
            f"    <link>{URL_SITE}/{langue}/</link>\n"
            f"    <description>{e(t['flux_description'])}</description>\n"
            f"    <language>{'fr-CA' if langue == 'fr' else 'en-CA'}</language>\n"
            f'    <atom:link href="{lien_flux}" rel="self" type="application/rss+xml"/>\n'
            "    <ttl>360</ttl>\n"
            + "\n".join(items) + "\n  </channel>\n</rss>\n", encoding="utf-8")


def main():
    shutil.rmtree(SORTIE, ignore_errors=True)
    SORTIE.mkdir(parents=True)
    shutil.copytree(SITE / "assets", SORTIE / "assets")
    shutil.copy(SITE / "accueil.html", SORTIE / "index.html")
    (SORTIE / ".nojekyll").write_text("", encoding="utf-8")

    langues = json.loads((SITE / "langues.json").read_text(encoding="utf-8"))
    pages(langues)

    source = RACINE / "data" / "message-center"
    index = json.loads((source / "_index.json").read_text(encoding="utf-8"))
    annonces = [a for a in index if ID_VALIDE.match(str(a.get("id", "")))]
    cible = SORTIE / "data" / "message-center"
    cible.mkdir(parents=True)
    produits = classifier(annonces)
    fiches(annonces)
    (cible / "_index.json").write_text(json.dumps(annonces, ensure_ascii=False) + "\n", encoding="utf-8")
    (SORTIE / "data" / "produits.json").write_text(json.dumps(produits, ensure_ascii=False) + "\n", encoding="utf-8")
    for a in annonces:
        shutil.copy(source / f"{a['id']}.json", cible / f"{a['id']}.json")
    calendriers(annonces, produits)
    descriptions = pages_annonces(langues, annonces, source)
    flux_rss(langues, annonces, descriptions)
    referencement(langues, annonces)

    avec_date = sum(1 for a in annonces if a.get("actionRequiredByDateTime"))
    repartition = {}
    for a in annonces:
        repartition[a["produit"]] = repartition.get(a["produit"], 0) + 1
    print(f"Site construit dans {SORTIE} : {len(annonces)} annonces, {avec_date} dates limites, langues {', '.join(langues)}.")
    print("Par produit : " + ", ".join(f"{k} {v}" for k, v in sorted(repartition.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
