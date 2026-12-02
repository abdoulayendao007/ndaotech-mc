# Radar 365

Plateforme communautaire gratuite et bilingue (français / anglais) qui regroupe les annonces Microsoft (Centre de messages, Roadmap, Entra, versions Windows) avec pour chaque annonce l'action à faire et la date limite.

**Phase 1 :** toutes les annonces du Centre de messages, étiquetées par thème (sécurité ou général) et par public (admins, utilisateurs). Les annonces sécurité et Entra recevront une fiche d'action : ce qui change, quoi faire, avant quelle date, et la commande pour vérifier son tenant. Les autres auront un résumé.

## Fonctionnement

1. **Collecte** : chaque jour, une GitHub Action se connecte à Entra ID en OIDC et récupère le Centre de messages par Microsoft Graph.
2. **Étiquetage et filtrage** : chaque message reçoit un thème, un public et l'indicateur `fiche_action` (voir `config.json`). Tout message qui contient une donnée propre au tenant est écarté.
3. **Validation** : les nouveautés arrivent dans une pull request. On relit avant de fusionner dans `main`.
4. **Publication** : à chaque fusion sur `main`, le site bilingue est publié sur GitHub Pages, en français (`/fr/`) et en anglais (`/en/`), avec un calendrier `.ics` des dates limites dans chaque langue.

**Site :** https://abdoulayendao007.github.io/radar365/

## Structure

```
config.json                              Services et mots-clés du thème sécurité, ID à exclure
scripts/collect_message_center.py        Collecte et filtrage du Centre de messages (Python, sans dépendance)
scripts/regles_tenant.py                 Règles de détection des données propres au tenant
scripts/traduire.py                      Traduction en français (Azure AI Translator), seulement ce qui a changé
scripts/verifier_donnees.py              Barrière avant publication (bloque si une règle se déclenche)
scripts/construire_site.py               Construit le site bilingue et les calendriers .ics dans _site/
site/modele.html                         Modèle de page commun aux deux langues
site/langues.json                        Textes de l'interface en français et en anglais
site/produits.json                       Familles de produits et leurs mots-clés (classement des annonces)
site/accueil.html                        Page d'accueil : redirige vers /fr/ ou /en/
site/assets/                             Styles, scripts (sans dépendance) et icône
data/message-center/<ID>.json            Un fichier par message conservé (généré)
data/message-center/_index.json          Index trié par date de modification (généré)
.github/workflows/collect.yml            Collecte (job sans écriture) puis publication (job sans accès Entra)
.github/workflows/verifier.yml           Vérification des pull requests ouvertes à la main
.github/workflows/pages.yml              Vérification puis publication du site sur GitHub Pages
.github/dependabot.yml                   Mises à jour des actions épinglées par SHA
.github/CODEOWNERS                       Propriétaire des workflows, scripts et configuration
SECURITY.md                              Scénarios d'attaque et protections
```

## Configuration

Le workflow se connecte en **OIDC (identité fédérée)** : aucun secret client n'est stocké dans GitHub. L'identité n'a qu'une permission, en lecture.

> Utiliser un tenant de lab ou personnel, jamais celui d'un client.

### 1. Créer l'identité (Azure CLI, Cloud Shell Bash)

```bash
REPO="abdoulayendao007/radar365"

# Inscription d'application + principal de service
APP_ID=$(az ad app create --display-name "gh-radar365" --query appId -o tsv)
az ad sp create --id "$APP_ID"

# Identité fédérée : seule la branche main de ce dépôt peut obtenir un jeton.
# GitHub inclut les ID numériques du propriétaire et du dépôt dans le subject :
#   repo:<owner>@<owner-id>/<repo>@<repo-id>:ref:refs/heads/main
# Le subject exact apparaît dans l'erreur AADSTS700213 du premier lancement si besoin.
SUBJECT="repo:abdoulayendao007@276451228/radar365@1479947209:ref:refs/heads/main"
az ad app federated-credential create --id "$APP_ID" --parameters "{
  \"name\": \"github-main\",
  \"issuer\": \"https://token.actions.githubusercontent.com\",
  \"subject\": \"${SUBJECT}\",
  \"audiences\": [\"api://AzureADTokenExchange\"]
}"

# Permission d'application Graph : ServiceMessage.Read.All (lecture du Centre de messages)
GRAPH_APP="00000003-0000-0000-c000-000000000000"
PERM_ID=$(az ad sp show --id "$GRAPH_APP" --query "appRoles[?value=='ServiceMessage.Read.All'].id" -o tsv)
az ad app permission add --id "$APP_ID" --api "$GRAPH_APP" --api-permissions "${PERM_ID}=Role"

# Consentement administrateur. "az ad app permission admin-consent" échoue dans Cloud Shell,
# on attribue donc le rôle d'application directement :
SP_OID=$(az ad sp show --id "$APP_ID" --query id -o tsv)
GRAPH_SP=$(az ad sp show --id "$GRAPH_APP" --query id -o tsv)
az rest --method POST \
  --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$GRAPH_SP/appRoleAssignedTo" \
  --body "{\"principalId\":\"$SP_OID\",\"resourceId\":\"$GRAPH_SP\",\"appRoleId\":\"$PERM_ID\"}"
# Autre option : portail Entra > Inscriptions d'applications > gh-radar365
#   > Autorisations d'API > Accorder le consentement administrateur

# Valeurs à copier dans GitHub
echo "AZURE_CLIENT_ID=$APP_ID"
echo "AZURE_TENANT_ID=$(az account show --query tenantId -o tsv)"
echo "TENANT_DOMAINS=$(az rest --uri https://graph.microsoft.com/v1.0/domains --query 'value[].id' -o tsv | paste -sd, -)"
```

Pour la collecte seule, aucun abonnement Azure ni rôle Azure RBAC n'est nécessaire. La traduction (étape 1 bis) ajoute un seul rôle, limité à la ressource Translator.

### 1 bis. Créer le service de traduction (Azure AI Translator, niveau gratuit F0)

Les annonces sont traduites en français (fr-CA). Les noms de produits listés dans `noms_proteges` de `config.json` (Microsoft Entra ID, Intune, Defender…) ne sont jamais traduits. Le niveau F0 inclut 2 millions de caractères par mois, et seules les annonces nouvelles ou modifiées sont retraduites.

```bash
RG="rg-radar365"
LOC="canadacentral"
TR="tr-radar365"
APP_ID="<AZURE_CLIENT_ID>"

az group create -n "$RG" -l "$LOC"
az cognitiveservices account create -n "$TR" -g "$RG" --kind TextTranslation --sku F0 -l "$LOC" --yes

# Aucune clé : seule l'authentification Entra ID (OIDC) est permise
az resource update -g "$RG" -n "$TR" --resource-type Microsoft.CognitiveServices/accounts \
  --set properties.disableLocalAuth=true

# Seul droit Azure de l'application : utiliser CE service de traduction
TR_ID=$(az cognitiveservices account show -n "$TR" -g "$RG" --query id -o tsv)
az role assignment create --assignee "$APP_ID" --role "Cognitive Services User" --scope "$TR_ID"

echo "TRANSLATOR_RESOURCE_ID=$TR_ID"
echo "TRANSLATOR_REGION=$LOC"
```

Sans ces deux secrets, la collecte fonctionne quand même : les annonces restent en anglais.

### 2. Ajouter les secrets dans GitHub

Dépôt → **Settings → Secrets and variables → Actions → New repository secret** :

| Nom | Valeur |
|---|---|
| `AZURE_CLIENT_ID` | ID de l'application |
| `AZURE_TENANT_ID` | ID du tenant |
| `TENANT_DOMAINS` | Domaines du tenant séparés par des virgules (ex. `contoso.com,contoso.onmicrosoft.com`) |
| `TRANSLATOR_RESOURCE_ID` | ID de la ressource Translator (étape 1 bis) |
| `TRANSLATOR_REGION` | Région de la ressource Translator (ex. `canadacentral`) |

### 3. Autoriser la création de pull requests

**Settings → Actions → General → Workflow permissions** : cocher **Allow GitHub Actions to create and approve pull requests**.

### 4. Protéger le dépôt

Appliquer les réglages GitHub listés dans [SECURITY.md](SECURITY.md#réglages-github-à-faire-dans-linterface).

### 5. Activer GitHub Pages

**Settings → Pages → Build and deployment → Source** : choisir **GitHub Actions**.

### 6. Lancer la première collecte

**Actions → Collecte du Centre de messages → Run workflow**. Une pull request « Nouvelles annonces à valider » s'ouvre s'il y a des nouveautés.

## Protection des données

Le dépôt est public : branches, journaux et artefacts sont visibles par tous. Les messages sont donc filtrés et vérifiés **avant** toute publication, et les journaux n'affichent que des compteurs. Le détail des scénarios d'attaque et des protections est dans [SECURITY.md](SECURITY.md).

## Avant de fusionner une pull request

- Vérifier qu'aucun message ne contient d'information propre au tenant (noms, nombres d'utilisateurs, domaines).
- Un message à ignorer définitivement : ajouter son ID dans `exclure_ids` de `config.json`.
- Si la vérification bloque, lancer `python3 scripts/verifier_donnees.py` en local (avec `TENANT_ID` et `TENANT_DOMAINS`) pour voir les fichiers concernés : en ligne, seuls des compteurs sont affichés.

## Tester le site en local

```bash
python3 scripts/construire_site.py
cd _site && python3 -m http.server 8000
# puis http://localhost:8000/fr/ ou http://localhost:8000/en/
```

Pour corriger le classement par produit : ajouter un mot-clé dans `site/produits.json` (la première famille trouvée l'emporte).

Pour ajouter ou corriger un texte de l'interface : `site/langues.json` (les deux langues doivent avoir les mêmes clés, sinon la construction échoue).

## Tester la collecte en local

```bash
MC_INPUT=exemple.json TENANT_ID=<id> TENANT_DOMAINS=contoso.com python3 scripts/collect_message_center.py
```

`exemple.json` : une réponse Graph sauvegardée (`{"value": [...]}`).

## Sources

- [Centre de messages dans Microsoft 365](https://learn.microsoft.com/fr-fr/microsoft-365/admin/manage/message-center)
- [API Graph : lister les messages de service](https://learn.microsoft.com/fr-fr/graph/api/serviceannouncement-list-messages)

## Auteur

Conçu et maintenu par **Abdoulaye Ndao**.
