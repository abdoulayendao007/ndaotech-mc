#!/usr/bin/env python3
"""Traduit en français (fr-CA) le titre et le texte des annonces, avec Azure AI Translator.

Variables d'environnement :
  TRANSLATOR_TOKEN        jeton Entra ID (az account get-access-token --resource https://cognitiveservices.azure.com)
  TRANSLATOR_RESOURCE_ID  ID de la ressource Translator (/subscriptions/.../accounts/<nom>)
  TRANSLATOR_REGION       région de la ressource (ex. canadacentral)

Seules les annonces nouvelles ou modifiées sont traduites : chaque traduction garde l'empreinte
du texte anglais dont elle vient. Si le service n'est pas configuré ou échoue, le script ne bloque
rien : le site affiche alors le texte original.
"""
import hashlib
import html
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "data" / "message-center"
URL = "https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&from=en&to=fr-CA&textType=html"
# Niveau F0 : 2 millions de caractères par heure, à consommer régulièrement (environ 33 000 par minute).
LIMITE_REQUETE = 9_000  # caractères par requête (le service en accepte 50 000)
DEBIT_PAR_MINUTE = 20_000  # bonne marge sous la limite F0
MAX_PAR_EXECUTION = 200_000  # le reste sera traduit à la prochaine collecte
ID_VALIDE = re.compile(r"^MC\d{1,10}$")
AIDE = {
    400: "requête refusée, vérifier TRANSLATOR_REGION",
    401: "jeton refusé, vérifier TRANSLATOR_RESOURCE_ID et TRANSLATOR_REGION",
    403: "accès refusé, vérifier le rôle Cognitive Services User (propagation jusqu'à 10 min)",
    429: "quota ou débit dépassé",
}


# À changer quand la méthode de traduction change : toutes les annonces seront retraduites.
VERSION_TRADUCTION = "2"


def empreinte(message):
    source = VERSION_TRADUCTION + "\n" + message.get("title", "") + "\n" + message.get("body", "")
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def charger_noms():
    config = json.loads((RACINE / "config.json").read_text(encoding="utf-8"))
    noms = sorted(set(config.get("noms_proteges", [])), key=len, reverse=True)  # les plus longs d'abord
    if not noms:
        return None
    return re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in noms) + r")(?![\w-])")


NOMS = None


def proteger_noms(texte_html):
    """Entoure les noms de produits d'une balise notranslate, dans le texte seulement (jamais dans les balises)."""
    if NOMS is None:
        return texte_html
    morceaux = re.split(r"(<[^>]*>)", texte_html)
    for k, morceau in enumerate(morceaux):
        if morceau and not morceau.startswith("<"):
            morceaux[k] = NOMS.sub(r'<span class="notranslate">\1</span>', morceau)
    return "".join(morceaux)


def retirer_protection(texte_html):
    return re.sub(r'<span class="notranslate">(.*?)</span>', r"\1", texte_html, flags=re.S)


def proteger(corps):
    """Empêche la traduction du code (commandes PowerShell, noms de paramètres) et des noms de produits."""
    corps = re.sub(r"<(code|pre)(\s|>)", r'<\1 class="notranslate"\2', corps, flags=re.I)
    return proteger_noms(corps)


def appeler(textes, entetes):
    requete = urllib.request.Request(
        URL, data=json.dumps([{"Text": t} for t in textes]).encode("utf-8"), headers=entetes, method="POST")
    for essai in range(3):
        try:
            with urllib.request.urlopen(requete, timeout=60) as rep:
                return [r["translations"][0]["text"] for r in json.load(rep)]
        except urllib.error.HTTPError as erreur:
            if erreur.code in (429, 500, 503) and essai < 2:
                attente = int(erreur.headers.get("Retry-After") or 0) or 30 * (essai + 1)
                time.sleep(min(attente, 90))
                continue
            raise


def main():
    jeton = os.environ.get("TRANSLATOR_TOKEN")
    ressource = os.environ.get("TRANSLATOR_RESOURCE_ID")
    if not (jeton and ressource):
        print("Traduction non configurée : textes laissés en anglais.")
        return
    entetes = {
        "Authorization": f"Bearer {jeton}",
        "Ocp-Apim-ResourceId": ressource,
        "Content-Type": "application/json; charset=UTF-8",
    }
    if os.environ.get("TRANSLATOR_REGION"):
        entetes["Ocp-Apim-Subscription-Region"] = os.environ["TRANSLATOR_REGION"]

    global NOMS
    NOMS = charger_noms()
    fichiers = {p.stem: p for p in DOSSIER.glob("MC*.json") if ID_VALIDE.match(p.stem)}
    messages = {i: json.loads(p.read_text(encoding="utf-8")) for i, p in fichiers.items()}
    a_traduire = [i for i, m in messages.items() if (m.get("fr") or {}).get("empreinte") != empreinte(m)]

    # Regroupe les textes en requêtes de moins de LIMITE_REQUETE caractères.
    lots, lot, taille = [], [], 0
    for i in a_traduire:
        titre = proteger_noms(html.escape(messages[i].get("title", "")))
        corps = proteger(messages[i].get("body", ""))
        n = len(titre) + len(corps)
        if n > LIMITE_REQUETE:
            lots.append([(i, titre, corps)])  # annonce longue : envoyée seule
            continue
        if lot and taille + n > LIMITE_REQUETE:
            lots.append(lot)
            lot, taille = [], 0
        lot.append((i, titre, corps))
        taille += n
    if lot:
        lots.append(lot)

    traduites, caracteres = 0, 0
    try:
        for lot in lots:
            taille_lot = sum(len(titre) + len(corps) for _, titre, corps in lot)
            if caracteres and caracteres + taille_lot > MAX_PAR_EXECUTION:
                print(f"Limite de {MAX_PAR_EXECUTION} caractères par exécution atteinte : la suite à la prochaine collecte.")
                break
            debut = time.monotonic()
            textes = [t for _, titre, corps in lot for t in (titre, corps)]
            resultats = appeler(textes, entetes)
            for k, (i, titre, corps) in enumerate(lot):
                m = messages[i]
                m["fr"] = {
                    "title": html.unescape(retirer_protection(resultats[2 * k])),
                    "body": retirer_protection(resultats[2 * k + 1]),
                    "empreinte": empreinte(m),
                    "source": "Azure AI Translator",
                }
                fichiers[i].write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                traduites += 1
                caracteres += len(titre) + len(corps)
            # Débit régulier : pause proportionnelle à la taille du lot envoyé.
            pause = taille_lot / DEBIT_PAR_MINUTE * 60 - (time.monotonic() - debut)
            if pause > 0:
                time.sleep(pause)
    except urllib.error.HTTPError as erreur:
        # Journaux publics : seulement le code HTTP et le code d'erreur du service, jamais le message complet.
        code_service = ""
        try:
            code_service = str(json.load(erreur).get("error", {}).get("code", ""))[:12]
        except (ValueError, AttributeError):
            pass
        print(f"::warning::Traduction interrompue (HTTP {erreur.code}{' / ' + code_service if code_service else ''}) : "
              f"{AIDE.get(erreur.code, 'voir la documentation du Translator')}. Les annonces restantes restent en anglais.")
    except (urllib.error.URLError, KeyError, ValueError) as erreur:
        print(f"::warning::Traduction interrompue ({type(erreur).__name__}) : les annonces restantes restent en anglais.")

    # Ajoute les titres français à l'index utilisé par le site.
    chemin_index = DOSSIER / "_index.json"
    index = json.loads(chemin_index.read_text(encoding="utf-8"))
    for entree in index:
        fr = (messages.get(entree["id"]) or {}).get("fr") or {}
        if fr.get("empreinte") == empreinte(messages.get(entree["id"], {})):
            entree["title_fr"] = fr["title"]
        else:
            entree.pop("title_fr", None)
    chemin_index.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{len(a_traduire)} annonce(s) à traduire, {traduites} traduite(s) ({caracteres} caractères), "
          f"{len(messages) - len(a_traduire)} déjà à jour.")


if __name__ == "__main__":
    sys.exit(main())
