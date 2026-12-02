# Sécurité de Radar 365

Ce document explique comment le projet est protégé, en partant des scénarios d'attaque.
Le principe : le dépôt est **public**, donc tout ce qui est poussé, tout ce qui apparaît dans les journaux
GitHub Actions et tout artefact est considéré comme visible par n'importe qui.

## Ce qu'un attaquant voudrait obtenir

1. Un accès au tenant Entra ID.
2. Des informations propres au tenant (domaines, utilisateurs, configuration) publiées par erreur.
3. Le contrôle du site, pour y publier de fausses annonces.

## Scénarios et protections

### Voler un secret pour se connecter au tenant

**Protection : il n'y a aucun secret à voler.**
La connexion se fait en OIDC (identité fédérée). À chaque exécution, GitHub signe un jeton temporaire ;
Entra ID l'échange contre un jeton d'accès valable environ une heure. L'application `gh-radar365` n'a
ni secret client ni certificat. Les « secrets » GitHub (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`,
`TENANT_DOMAINS`) sont des identifiants, pas des mots de passe : ils ne permettent pas de se connecter.

### Forker le dépôt et lancer le workflow depuis le fork

**Protection : l'identité fédérée n'accepte qu'un seul subject.**

```
repo:abdoulayendao007@276451228/radar365@1479947209:ref:refs/heads/main
```

Il contient les ID numériques du compte et du dépôt. Un fork a un autre ID de dépôt : Entra ID refuse
son jeton. Même un dépôt recréé avec le même nom aurait un nouvel ID. Un fork ne reçoit d'ailleurs aucun
des secrets GitHub.

### Ouvrir une pull request piégée depuis un fork

**Protection : déclencheur `pull_request`, jamais `pull_request_target`.**
Le code d'un fork tourne sans aucun secret, avec un jeton GitHub en lecture seule. Le subject OIDC d'une
pull request (`...:pull_request`) ne correspond pas à `main` : aucune connexion à Entra ID possible.
Le workflow de collecte refuse en plus de tourner ailleurs que sur `main`.

### Remplacer une action GitHub par une version malveillante

**Protection : actions épinglées par SHA de commit.**
Un tag comme `v5` peut être déplacé vers un autre commit ; un SHA ne peut pas changer. Dependabot propose
les mises à jour sous forme de pull requests à relire.

### Modifier le workflow sur `main` pour exfiltrer le jeton Graph

**Protection : rayon d'impact minimal et `main` protégée.**

- Le jeton Graph n'a qu'une permission : `ServiceMessage.Read.All`, en lecture. Il ne donne accès ni aux
  utilisateurs, ni aux courriels, ni à la configuration.
- Un seul rôle Azure RBAC : `Cognitive Services User`, limité à la ressource Translator. Il permet de
  traduire du texte, rien d'autre. Les clés de cette ressource sont désactivées (`disableLocalAuth`) :
  seul un jeton Entra ID obtenu par OIDC depuis `main` peut l'utiliser.
- `main` est protégée (voir « Réglages GitHub ») et `CODEOWNERS` couvre les workflows et les scripts.

### Récupérer le jeton GitHub depuis un script compromis

**Protection : séparation des droits en deux jobs.**

| Job | Accès Entra / Graph | Écriture dans le dépôt |
|---|---|---|
| `collecte` | oui | non (`contents: read`, `persist-credentials: false`) |
| `publication` | non | oui |

Aucun job ne possède les deux à la fois. Le jeton Graph est masqué dans les journaux et la session Azure
est fermée (`az logout`) juste après la collecte.

### Lire des données du tenant dans le dépôt, une branche, un artefact ou les journaux

**Protection : quatre couches, avant toute publication.**

1. **Le collecteur** (`collect_message_center.py`) ne garde que des champs choisis (pas d'état de lecture
   par utilisateur) et écarte tout message qui déclenche une règle de `regles_tenant.py`.
2. **1re barrière** (`verifier_donnees.py`), dans le job `collecte`, avant la création de l'artefact.
3. **2e barrière**, dans le job `publication`, juste avant le push.
4. **3e barrière**, dans `pages.yml`, juste avant la mise en ligne du site.

Règles appliquées : ID ou domaine du tenant, adresse courriel (hors microsoft.com), GUID, nombre
d'utilisateurs, de licences ou d'appareils, formulations de constat (« we detected », « our records show »).

Les journaux n'affichent **que des compteurs**, jamais un ID de message ni un extrait : savoir qu'un message
précis a été écarté révélerait déjà quelque chose sur le tenant. L'artefact n'existe que 1 jour et n'est
créé qu'après la vérification. Le collecteur s'arrête s'il ne reçoit aucun message ou si `TENANT_ID` et
`TENANT_DOMAINS` sont absents, pour ne jamais publier sans filtre.

Ces règles sont un filet de sécurité, pas une garantie : la relecture humaine de chaque pull request reste
obligatoire avant la fusion.

### Injecter un chemin de fichier via un ID de message

**Protection :** seuls les ID au format `MC` suivi de chiffres sont acceptés comme nom de fichier.

### Injecter du code dans le site via le texte d'une annonce

**Protection : assainissement et CSP.**
Le texte HTML de Microsoft est analysé dans un `<template>` (contenu inerte), puis reconstruit élément par
élément avec une liste blanche de balises. Tous les attributs sont supprimés, sauf `href` des liens en
`https://` (ouverts avec `rel="noopener noreferrer"`). Les scripts, images, iframes et formulaires sont
retirés. Le reste du site n'insère que du texte (`textContent`), jamais de HTML.

En dernier recours, une Content Security Policy interdit tout script qui ne vient pas du site lui-même,
tout script en ligne et tout gestionnaire d'événement (`onclick`, `onerror`...). Le site n'utilise aucune
bibliothèque ni police externe.

### Publier des données non vérifiées sur le site

**Protection : 3e barrière.** Le workflow `pages.yml` relance `verifier_donnees.py` avant chaque mise en
ligne. Son job de déploiement a un jeton OIDC (exigé par GitHub Pages), mais il tourne dans
l'environnement `github-pages` : son subject (`...:environment:github-pages`) ne correspond pas à
l'identité fédérée, il ne peut donc pas se connecter à Entra ID.

### Prendre le contrôle du compte GitHub

**Protection :** authentification à deux facteurs (passkey ou application), aucun jeton personnel inutile.

## Réglages GitHub (à faire dans l'interface)

- **Settings → Rules → Rulesets** : sur `main`, exiger une pull request, bloquer les force push et
  la suppression.
- **Settings → Actions → General** :
  - *Actions permissions* : autoriser seulement les actions de GitHub et les actions vérifiées
    (ou la liste `actions/*`, `azure/login@*`).
  - *Fork pull request workflows* : exiger l'approbation pour tous les contributeurs externes.
  - *Workflow permissions* : lecture seule par défaut, avec création de pull requests autorisée.
- **Settings → Code security** : activer *Secret scanning* et *Push protection*.

> La vérification `verifier.yml` ne doit pas être marquée comme obligatoire dans le ruleset :
> GitHub ne déclenche pas de workflow sur une pull request ouverte par `GITHUB_TOKEN`, la pull request
> de collecte resterait bloquée. Elle est déjà vérifiée deux fois dans `collect.yml`.

## Réglages Entra ID

- `gh-radar365` : aucun secret client ni certificat, une seule identité fédérée, un seul propriétaire.
- Permission unique : `ServiceMessage.Read.All` (application), consentement administrateur accordé.
- Rôle Azure unique : `Cognitive Services User` sur la ressource Translator, sans clé d'accès.
- La traduction se fait dans le job `collecte`, avant les barrières : le texte traduit est vérifié
  comme le reste. Le service ne reçoit que le texte des annonces (déjà filtré), jamais de donnée
  du tenant.
- Surveiller les connexions du principal de service : Entra ID → Journaux de connexion →
  *Connexions de principal de service*.

## Signaler un problème

Ouvrir une issue sans détail sensible, ou me contacter directement.
