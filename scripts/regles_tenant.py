"""Règles de détection des données propres au tenant.

Utilisées à deux endroits :
  - collect_message_center.py écarte tout message qui déclenche une règle ;
  - verifier_donnees.py bloque la publication si une règle se déclenche quand même.
"""
import re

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
    "identifiant GUID": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
}


def marqueurs_depuis_env(environ):
    """Valeurs propres aux tenants collectés, en minuscules (ID des tenants et domaines)."""
    valeurs = [environ.get("TENANT_ID", "")]
    valeurs += environ.get("TENANTS_SUPPLEMENTAIRES", "").split(",")
    valeurs += environ.get("TENANT_DOMAINS", "").split(",")
    return [v.strip().lower() for v in valeurs if v.strip()]


def problemes(texte, marqueurs):
    """Noms des règles déclenchées par un texte (JSON ou HTML)."""
    trouves = []
    if any(m in texte.lower() for m in marqueurs):
        trouves.append("ID ou domaine du tenant")
    brut = re.sub(r"<[^>]+>", " ", texte)
    trouves += [nom for nom, motif in REGLES.items() if motif.search(brut)]
    return trouves
