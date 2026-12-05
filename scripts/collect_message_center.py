#!/usr/bin/env python3
"""Collecte des messages du Centre de messages Microsoft 365 via Microsoft Graph.

Variables d'environnement :
  GRAPH_TOKEN     jeton d'accès Graph (obtenu par az après connexion OIDC)
  GRAPH_TOKENS_SUPPLEMENTAIRES  jetons Graph d'autres tenants de lab, un par ligne (facultatif)
  TENANTS_SUPPLEMENTAIRES       ID de ces tenants séparés par des virgules, pour les écarter aussi
  TENANT_ID       ID du tenant, pour écarter les messages qui le mentionnent
  TENANT_DOMAINS  domaines du tenant séparés par des virgules (ex. contoso.com,contoso.onmicrosoft.com)
  MC_INPUT        (optionnel) fichier JSON local à utiliser au lieu de Graph, pour tester

Sortie : un fichier par message dans data/message-center/, plus un index.
Tous les messages sont conservés et étiquetés :
  theme         "securite" (services ou mots-clés de config.json) ou "general"
  audience      "admins" et/ou "utilisateurs" (d'après les étiquettes Microsoft)
  fiche_action  true pour le thème sécurité : une fiche d'action sera rédigée
Tout message qui déclenche une règle de regles_tenant.py est écarté.
"""
import datetime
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


def fusionner(premiers, seconds):
    """Réunit deux listes d'annonces : une seule par ID, la plus récemment modifiée."""
    par_id = {}
    for msg in premiers + seconds:
        ident = msg.get("id")
        if not ident:
            continue
        actuel = par_id.get(ident)
        if actuel is None or (msg.get("lastModifiedDateTime") or "") > (actuel.get("lastModifiedDateTime") or ""):
            par_id[ident] = msg
    return list(par_id.values())


def theme(msg, config):
    regles = config["securite"]
    if set(msg.get("services") or []) & set(regles["services"]):
        return "securite"
    titre = (msg.get("title") or "").lower()
    if any(m.lower() in titre for m in regles["mots_cles"]):
        return "securite"
    return "general"


def audience(msg):
    """Public visé, d'après les étiquettes posées par Microsoft."""
    tags = set(msg.get("tags") or [])
    publics = []
    if "Admin impact" in tags or msg.get("category") in ("planForChange", "preventOrFixIssue"):
        publics.append("admins")
    if "User impact" in tags:
        publics.append("utilisateurs")
    return publics or ["admins"]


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
        # Tenants de lab supplémentaires : leurs annonces s'ajoutent. Si l'un d'eux échoue
        # (consentement retiré, par exemple), on continue avec les autres.
        lus = 1
        for supplementaire in os.environ.get("GRAPH_TOKENS_SUPPLEMENTAIRES", "").split():
            try:
                messages = fusionner(messages, lire_graph(supplementaire))
                lus += 1
            except Exception as erreur:  # pas de détail dans les journaux publics
                print(f"Un tenant supplémentaire n'a pas pu être lu ({type(erreur).__name__}).")
        print(f"{lus} tenant(s) lu(s).")

    if not messages:
        sys.exit("Aucun message reçu de Graph : arrêt pour ne pas publier de données vides.")

    # Garde les traductions existantes : traduire.py ne retraduit que ce qui a changé.
    # Sources : les données publiées (main), puis la collecte en attente de validation
    # (TRADUCTIONS_EN_ATTENTE), plus récente, qui l'emporte.
    # Les anciennes annonces sont aussi gardées en mémoire : celles que Microsoft retire
    # du Centre de messages restent publiées, marquées comme archivées.
    traductions, anciennes = {}, {}
    dossiers = [SORTIE]
    if os.environ.get("TRADUCTIONS_EN_ATTENTE"):
        dossiers.append(pathlib.Path(os.environ["TRADUCTIONS_EN_ATTENTE"]))
    for dossier in dossiers:
        for ancien in dossier.glob("MC*.json") if dossier.exists() else []:
            if not ID_VALIDE.match(ancien.stem):
                continue
            try:
                contenu = json.loads(ancien.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if not isinstance(contenu, dict):
                continue
            anciennes[ancien.stem] = contenu
            if isinstance(contenu.get("fr"), dict):
                traductions[ancien.stem] = contenu["fr"]

    # On repart de zéro, puis on réécrit les annonces reçues et les archivées.
    shutil.rmtree(SORTIE, ignore_errors=True)
    SORTIE.mkdir(parents=True)
    gardes, ecartes = [], 0
    for msg in messages:
        if not ID_VALIDE.match(str(msg.get("id", ""))):
            continue  # ID inattendu : jamais utilisé comme nom de fichier
        if msg["id"] in config["exclure_ids"]:
            continue
        propre = nettoyer(msg)
        propre["theme"] = theme(msg, config)
        propre["audience"] = audience(msg)
        propre["fiche_action"] = propre["theme"] == "securite"
        if msg["id"] in traductions:
            propre["fr"] = traductions[msg["id"]]
        if problemes(json.dumps(propre, ensure_ascii=False), marqueurs):
            ecartes += 1
            continue
        (SORTIE / f"{msg['id']}.json").write_text(
            json.dumps(propre, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        gardes.append(propre)

    # Annonces retirées par Microsoft : gardées, marquées comme archivées, et revérifiées
    # (une règle ou une exclusion ajoutée depuis s'applique aussi à elles).
    recues = {m["id"] for m in gardes}
    aujourd_hui = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    archivees = 0
    for ident, ancienne in sorted(anciennes.items()):
        if ident in recues or ident in config["exclure_ids"] or ancienne.get("id") != ident:
            continue
        propre = {k: ancienne.get(k) for k in CHAMPS + ["body", "theme", "audience", "fiche_action", "fr"]
                  if k in ancienne}
        propre["archive"] = True
        propre["archive_depuis"] = ancienne.get("archive_depuis") or aujourd_hui
        if problemes(json.dumps(propre, ensure_ascii=False), marqueurs):
            ecartes += 1
            continue
        (SORTIE / f"{ident}.json").write_text(
            json.dumps(propre, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        gardes.append(propre)
        archivees += 1

    index = sorted(
        (
            {
                "id": m["id"],
                "title": m["title"],
                "services": m["services"],
                "category": m["category"],
                "theme": m["theme"],
                "audience": m["audience"],
                "fiche_action": m["fiche_action"],
                "actionRequiredByDateTime": m["actionRequiredByDateTime"],
                "lastModifiedDateTime": m["lastModifiedDateTime"],
                **({"archive": True} if m.get("archive") else {}),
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
    securite = sum(bool(m.get("fiche_action")) for m in gardes)
    print(f"{len(messages)} messages reçus, {len(gardes)} conservés dont {securite} en sécurité "
          f"et {archivees} archivés, {ecartes} écartés par les règles de protection.")


if __name__ == "__main__":
    main()
