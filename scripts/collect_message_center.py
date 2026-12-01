#!/usr/bin/env python3
"""Collecte des messages du Centre de messages Microsoft 365 via Microsoft Graph.

Variables d'environnement :
  GRAPH_TOKEN     jeton d'accès Graph (obtenu par az après connexion OIDC)
  TENANT_ID       ID du tenant, pour écarter les messages qui le mentionnent
  TENANT_DOMAINS  domaines du tenant séparés par des virgules (ex. contoso.com,contoso.onmicrosoft.com)
  MC_INPUT        (optionnel) fichier JSON local à utiliser au lieu de Graph, pour tester

Sortie : un fichier par message dans data/message-center/, plus un index.
Seuls les messages sécurité / Entra (voir config.json) sont conservés.
"""
import json
import os
import pathlib
import re
import sys
import urllib.request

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


def est_propre_au_tenant(msg, tenant_id, domaines):
    """Vrai si le message contient des informations propres à notre tenant."""
    texte = json.dumps(msg, ensure_ascii=False).lower()
    marqueurs = [m for m in [tenant_id, *domaines] if m]
    return any(m.lower() in texte for m in marqueurs)


def nettoyer(msg):
    propre = {k: msg.get(k) for k in CHAMPS}
    propre["body"] = (msg.get("body") or {}).get("content", "")
    return propre


def main():
    config = json.loads((RACINE / "config.json").read_text(encoding="utf-8"))
    tenant_id = os.environ.get("TENANT_ID", "").strip()
    domaines = [d.strip() for d in os.environ.get("TENANT_DOMAINS", "").split(",") if d.strip()]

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

    SORTIE.mkdir(parents=True, exist_ok=True)
    gardes, ecartes_tenant = [], []
    for msg in messages:
        if not est_pertinent(msg, config):
            continue
        if est_propre_au_tenant(msg, tenant_id, domaines):
            ecartes_tenant.append(msg["id"])
            continue
        propre = nettoyer(msg)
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

    print(f"{len(messages)} messages reçus, {len(gardes)} conservés (sécurité / Entra).")
    if ecartes_tenant:
        # Seuls les ID sont affichés : le contenu propre au tenant ne sort jamais dans les journaux.
        print(f"{len(ecartes_tenant)} écartés car propres au tenant : {', '.join(ecartes_tenant)}")


if __name__ == "__main__":
    main()
