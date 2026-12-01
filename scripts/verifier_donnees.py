#!/usr/bin/env python3
"""Vérifie qu'aucune donnée propre au tenant ne se trouve dans data/ avant publication.

Variables d'environnement :
  TENANT_ID       ID du tenant
  TENANT_DOMAINS  domaines du tenant séparés par des virgules

Code de sortie 1 si un problème est trouvé.
Les journaux étant publics, seuls l'ID du message et la règle déclenchée sont affichés,
jamais le texte trouvé.
"""
import glob
import json
import os
import pathlib
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
FICHIERS = sorted(glob.glob(str(RACINE / "data" / "**" / "*.json"), recursive=True))

# Formulations qui indiquent une information mesurée sur NOTRE tenant (et non un texte générique).
REGLES = {
    "nombre d'utilisateurs, de licences ou d'appareils": re.compile(
        r"\b\d[\d,\s]*\s+(users|licenses|licences|mailboxes|devices|seats|accounts|utilisateurs|appareils)\b",
        re.I,
    ),
    "constat propre au tenant": re.compile(
        r"(we('ve| have)? detected|our records (show|indicate)|we('ve| have) identified"
        r"|you have \d|your (organization|tenant) (has|is using|currently has) \d)",
        re.I,
    ),
    "adresse courriel": re.compile(r"[A-Za-z0-9._%+-]+@(?!microsoft\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
}


def main():
    marqueurs = {
        "ID du tenant": [os.environ.get("TENANT_ID", "").strip().lower()],
        "domaine du tenant": [
            d.strip().lower() for d in os.environ.get("TENANT_DOMAINS", "").split(",") if d.strip()
        ],
    }
    if not any(v for liste in marqueurs.values() for v in liste):
        print("Avertissement : TENANT_ID et TENANT_DOMAINS absents, seules les règles génériques sont appliquées.")

    problemes = []
    for chemin in FICHIERS:
        texte = pathlib.Path(chemin).read_text(encoding="utf-8")
        texte_bas = texte.lower()
        try:
            ident = json.loads(texte).get("id", pathlib.Path(chemin).stem)
        except (json.JSONDecodeError, AttributeError):
            ident = pathlib.Path(chemin).stem
        for nom, valeurs in marqueurs.items():
            if any(v and v in texte_bas for v in valeurs):
                problemes.append((ident, nom))
        texte_brut = re.sub(r"<[^>]+>", " ", texte)
        for nom, motif in REGLES.items():
            if motif.search(texte_brut):
                problemes.append((ident, nom))

    print(f"{len(FICHIERS)} fichiers vérifiés.")
    if problemes:
        for ident, regle in sorted(set(problemes)):
            print(f"::error::{ident} : {regle}")
        print("Publication bloquée. Relire ces messages ; s'ils sont propres au tenant, "
              "ajouter leur ID dans exclure_ids de config.json.")
        sys.exit(1)
    print("Aucune donnée propre au tenant détectée.")


if __name__ == "__main__":
    main()
