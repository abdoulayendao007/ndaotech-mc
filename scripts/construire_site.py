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
URL_SITE = "https://abdoulayendao007.github.io/radar365"

ICS_TEXTES = {
    "fr": {"nom": "Radar 365 : dates limites Microsoft 365", "prefixe": "Date limite", "voir": "Détails"},
    "en": {"nom": "Radar 365: Microsoft 365 deadlines", "prefixe": "Deadline", "voir": "Details"},
}


def pages(langues):
    modele = (SITE / "modele.html").read_text(encoding="utf-8")
    for langue, textes in langues.items():
        page = modele.replace("{{lang}}", langue)
        for cle, valeur in textes.items():
            # Les valeurs courant_* contiennent un attribut HTML : insérées telles quelles.
            page = page.replace("{{" + cle + "}}", valeur if cle.startswith("courant_") else html.escape(valeur))
        reste = re.findall(r"\{\{[a-z_]+\}\}", page)
        if reste:
            sys.exit(f"Texte manquant pour {langue} : {', '.join(sorted(set(reste)))}")
        dossier = SORTIE / langue
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "index.html").write_text(page, encoding="utf-8")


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
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Radar 365//FR-EN//",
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
                f"UID:{a['id']}@radar365",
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
    shutil.copy(source / "_index.json", cible / "_index.json")
    for a in annonces:
        shutil.copy(source / f"{a['id']}.json", cible / f"{a['id']}.json")
    calendriers(annonces)

    avec_date = sum(1 for a in annonces if a.get("actionRequiredByDateTime"))
    print(f"Site construit dans {SORTIE} : {len(annonces)} annonces, {avec_date} dates limites, langues {', '.join(langues)}.")


if __name__ == "__main__":
    main()
