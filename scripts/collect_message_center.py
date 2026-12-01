#!/usr/bin/env python3
"""Collecte des messages du Centre de messages Microsoft 365 via Microsoft Graph.

Variables d'environnement :
  GRAPH_TOKEN     jeton d'accès Graph (obtenu par az après connexion OIDC)
  TENANT_ID       ID du tenant, pour écarter les messages qui le mentionnent
  TENANT_DOMAINS  domaines du tenant séparés par des virgules (ex. contoso.com,contoso.onmicrosoft.com)
  MC_INPUT        (optionnel) fichier JSON local à utiliser au lieu de Graph, pour tester

Sortie : un fichier par message dans data/message-center/, plus un index.
Seuls les messages sécurité / Entra (voir config.json) sont conservés, et tout message
qui déclenche une règle de regles_tenant.py est écarté.
"""
import json
import os
import pathlib
import re
import shutil
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from regles_tenant import marqueurs_depuis_env, problemes  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent
SORTIE = RACINE / "data" / "message-center"
URL = (
    "https://graph.microsoft.com/v1.0/admin/serviceAnnouncement/messages"
    "?$top=100"
)
CHAMPS = [
    "id", "title", "category", "severity", "services", "tags", "isMajorChange",
    "startDateTime", "endDateTime", "lastModifiedDateTime",
    "actionRequiredByDateTime", "details", "body",
]


def lire_graph(jeton):
    messages, url = [], URL
    while url:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {jeton}"})
        with urllib.request.urlopen(req, timeout=60) as rep:
            page = json.load(rep)
        messages.extend(page.get("value", []))
        url = page.get("@odata.nextLink")
    return messages


def est_pertinent(msg, config):
    if msg["id"] in config["exclure_ids"]:
        return False
    if set(msg.get("services") or []) & set(config["services"]):
        return True
    titre = (msg.get("title") or "").lower()
    return any(m.lower() in titre for m in config["mots_cles"])


ID_VALIDE = re.compile(r"^MC\d{1,10}$")


def nettoyer(msg):
    propre = {k: msg.get(k) for k in CHAMPS}
    propre["body"] = (msg.get("body") or {}).get("content", "")
    return propre


def main():
    config = json.loads((RACINE / "config.json").read_text(encoding="utf-8"))
    marqueurs = marqueurs_depuis_env(os.environ)
    if not marqueurs and not os.environ.get("MC_INPUT"):
        sys.exit("TENANT_ID et TENANT_DOMAINS manquants : arrêt pour ne rien publier sans filtre.")

    if os.environ.get("MC_INPUT"):
        brut = json.loads(pathlib.Path(os.environ["MC_INPUT"]).read_text(encoding="utf-8"))
        messages = brut.get("value", brut)
    else:
        jeton = os.environ.get("GRAPH_TOKEN")
        if not jeton:
            sys.exit("GRAPH_TOKEN manquant.")
        messages = lire_graph(jeton)

    if not messages:
        sys.exit("Aucun message reçu de Graph : arrêt pour ne pas publier de données vides.")

    # On repart de zéro : un message retiré du filtre ou de Microsoft disparaît aussi du dépôt.
    shutil.rmtree(SORTIE, ignore_errors=True)
    SORTIE.mkdir(parents=True)
    gardes, ecartes = [], 0
    for msg in messages:
        if not ID_VALIDE.match(str(msg.get("id", ""))):
            continue  # ID inattendu : jamais utilisé comme nom de fichier
        if not est_pertinent(msg, config):
            continue
        propre = nettoyer(msg)
        if problemes(json.dumps(propre, ensure_ascii=False), marqueurs):
            ecartes += 1
            continue
        (SORTIE / f"{msg['id']}.json").write_text(
            json.dumps(propre, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        gardes.append(propre)

    index = sorted(
        (
            {
                "id": m["id"],
                "title": m["title"],
                "services": m["services"],
                "category": m["category"],
                "actionRequiredByDateTime": m["actionRequiredByDateTime"],
                "lastModifiedDateTime": m["lastModifiedDateTime"],
            }
            for m in gardes
        ),
        key=lambda m: m["lastModifiedDateTime"] or "",
        reverse=True,
    )
    (SORTIE / "_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Journaux publics : uniquement des compteurs, jamais d'ID ni de contenu écarté.
    print(f"{len(messages)} messages reçus, {len(gardes)} conservés, {ecartes} écartés par les règles de protection.")


if __name__ == "__main__":
    main()
