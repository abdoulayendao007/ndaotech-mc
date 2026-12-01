#!/usr/bin/env python3
"""Dernière barrière avant publication : aucune donnée propre au tenant dans data/.

Variables d'environnement :
  TENANT_ID       ID du tenant
  TENANT_DOMAINS  domaines du tenant séparés par des virgules

Code de sortie 1 si un problème est trouvé.
Dans GitHub Actions (journaux publics), seuls des compteurs sont affichés : ni ID de message,
ni texte trouvé. En local, le détail par fichier est affiché.
"""
import collections
import glob
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from regles_tenant import marqueurs_depuis_env, problemes  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent
EN_CI = os.environ.get("GITHUB_ACTIONS") == "true"


def main():
    marqueurs = marqueurs_depuis_env(os.environ)
    if not marqueurs:
        print("Avertissement : TENANT_ID et TENANT_DOMAINS absents, seules les règles génériques sont appliquées.")

    fichiers = sorted(glob.glob(str(RACINE / "data" / "**" / "*.json"), recursive=True))
    par_regle = collections.Counter()
    fautifs = []
    for chemin in fichiers:
        trouves = problemes(pathlib.Path(chemin).read_text(encoding="utf-8"), marqueurs)
        if trouves:
            fautifs.append((pathlib.Path(chemin).name, trouves))
            par_regle.update(trouves)

    print(f"{len(fichiers)} fichiers vérifiés.")
    if not fautifs:
        print("Aucune donnée propre au tenant détectée.")
        return
    for regle, nombre in par_regle.items():
        print(f"::error::{nombre} fichier(s) : {regle}")
    if not EN_CI:
        for nom, trouves in fautifs:
            print(f"  {nom} : {', '.join(trouves)}")
    print("Publication bloquée. Lancer ce script en local pour voir les fichiers concernés, "
          "puis ajouter leur ID dans exclure_ids de config.json.")
    sys.exit(1)


if __name__ == "__main__":
    main()
