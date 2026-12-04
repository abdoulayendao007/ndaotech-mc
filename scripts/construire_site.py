#!/usr/bin/env python3
"""Construit le site statique bilingue dans _site/ (ou le dossier passé en argument).

  _site/index.html            redirection vers /fr/ ou /en/
  _site/fr/index.html         version française
  _site/en/index.html         version anglaise
  _site/assets/               styles, scripts, icône
  _site/data/message-center/  annonces (copiées depuis data/)
  _site/calendrier-fr.ics     dates limites, en français
  _site/calendrier-en.ics     dates limites, en anglais
"""
import datetime
import html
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


def referencement(langues):
    """sitemap.xml et robots.txt, pour les moteurs de recherche."""
    entrees = []
    for langue in langues:
        alternatives = "".join(
            f'\n    <xhtml:link rel="alternate" hreflang="{autre}" href="{URL_SITE}/{autre}/"/>' for autre in langues)
        entrees.append(f"  <url>\n    <loc>{URL_SITE}/{langue}/</loc>{alternatives}\n    <changefreq>daily</changefreq>\n  </url>")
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


def calendriers(annonces):
    horodatage = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for langue, t in ICS_TEXTES.items():
        lignes = [
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//NdaoTech MC//FR-EN//",
            "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
            f"X-WR-CALNAME:{echapper_ics(t['nom'])}", "REFRESH-INTERVAL;VALUE=DURATION:P1D",
        ]
        for a in annonces:
            limite = a.get("actionRequiredByDateTime")
            if not limite:
                continue
            jour = datetime.date.fromisoformat(limite[:10])
            lien = f"{URL_SITE}/{langue}/"
            lignes += [
                "BEGIN:VEVENT",
                f"UID:{a['id']}@mc.ndaotech.com",
                f"DTSTAMP:{horodatage}",
                f"DTSTART;VALUE=DATE:{jour:%Y%m%d}",
                f"DTEND;VALUE=DATE:{jour + datetime.timedelta(days=1):%Y%m%d}",
                f"SUMMARY:{echapper_ics(t['prefixe'] + ' : ' + a['id'] + ' ' + a['title'])}",
                f"DESCRIPTION:{echapper_ics(a['title'] + chr(10) + t['voir'] + ' : ' + lien)}",
                f"URL:{lien}",
                "TRANSP:TRANSPARENT",
                "END:VEVENT",
            ]
        lignes.append("END:VCALENDAR")
        (SORTIE / f"calendrier-{langue}.ics").write_text(
            "\r\n".join(plier(l) for l in lignes) + "\r\n", encoding="utf-8", newline="")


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


def main():
    shutil.rmtree(SORTIE, ignore_errors=True)
    SORTIE.mkdir(parents=True)
    shutil.copytree(SITE / "assets", SORTIE / "assets")
    shutil.copy(SITE / "accueil.html", SORTIE / "index.html")
    (SORTIE / ".nojekyll").write_text("", encoding="utf-8")

    langues = json.loads((SITE / "langues.json").read_text(encoding="utf-8"))
    pages(langues)
    referencement(langues)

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
    calendriers(annonces)

    avec_date = sum(1 for a in annonces if a.get("actionRequiredByDateTime"))
    repartition = {}
    for a in annonces:
        repartition[a["produit"]] = repartition.get(a["produit"], 0) + 1
    print(f"Site construit dans {SORTIE} : {len(annonces)} annonces, {avec_date} dates limites, langues {', '.join(langues)}.")
    print("Par produit : " + ", ".join(f"{k} {v}" for k, v in sorted(repartition.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    main()
