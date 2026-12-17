<img src="docs/images/logo.svg" alt="" width="64" align="left">

# HeptagonesLM


[![CI](https://github.com/Valou94460/HEPTAGONES-LM/actions/workflows/ci.yml/badge.svg)](https://github.com/Valou94460/HEPTAGONES-LM/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12-blue)
![Plateformes](https://img.shields.io/badge/plateformes-Windows%20%7C%20Linux-lightgrey)
![Base](https://img.shields.io/badge/base-SQL%20Server%20%7C%20SQLite-orange)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-green)](LICENSE)

**Suivi et reporting open source de la consommation de licences FlexLM / FlexNet et RLM**
(Autodesk, Ansys, MATLAB… et tout éditeur utilisant FlexNet Publisher ; Foundry, Maxon,
Chaos… avec Reprise License Manager).
Une alternative gratuite à OpenLM pour la mesure et l'optimisation des licences.

HeptagonesLM interroge périodiquement vos serveurs de licences (`lmutil lmstat`,
`rlmutil rlmstat`) et lit leurs logs, historise la consommation dans SQL Server, puis restitue **qui utilise
quoi, quand, avec quel taux d'occupation et quels pics de contention**, dans un
tableau de bord web et en exports Excel — avec vue en direct, efficacité des jetons,
chiffrage des économies, prévision des besoins, préparation des renouvellements et
alertes immédiates par e-mail ou ticket ITSM.

![Tableau de bord](docs/images/tableau-de-bord.png)

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Démarrage rapide](#démarrage-rapide)
- [Installation en production](#installation-en-production)
- [Utilisation](#utilisation)
- [Interface web](#interface-web)
- [Configuration](#configuration)
- [Rapport mensuel par e-mail](#rapport-mensuel-par-e-mail)
- [Comparaison avec OpenLM](#comparaison-avec-openlm)
- [Documentation](#documentation)
- [Développement et tests](#développement-et-tests)

## Fonctionnalités

| | |
|---|---|
| **Collecte** | FlexLM : sondage `lmutil lmstat -a` (jetons émis/utilisés, checkouts en cours) et lecture incrémentale des logs debug (refus, sessions à la seconde). RLM : sondage `rlmutil rlmstat -a` (pools, jetons, utilisateurs, échéances). Aucun agent sur les postes clients. |
| **Historisation** | SQL Server (ou SQLite pour les essais) : sessions, refus, sondages, agrégats horaires conservés sans limite, journal des collectes. |
| **Prise en main** | Navigation en 6 rubriques avec onglets, accueil **« À traiter »** (pénuries, économies, échéances, chacune avec son bouton), **visite guidée** à la première connexion selon le rôle, aide intégrée (définition des termes au survol, pages vides expliquées), **liste de démarrage** de l'administrateur. |
| **Tableau de bord** | Alertes (collecte en échec ou arrêtée, refus, licences qui expirent, saturation, sous-utilisation), 6 indicateurs clés comparés à la période précédente avec tendance, occupation, état en direct, top produits et utilisateurs, refus, profil horaire, serveurs et échéances. |
| **En direct** | Jetons utilisés / disponibles par produit et qui les utilise, depuis quand, sur quel poste ; actualisé chaque minute. |
| **Optimisation** | Efficacité des jetons (part du temps où au moins N jetons sont utilisés), nombre de jetons recommandé, coût annuel du parc, économies potentielles, refacturation par service et **par projet**, **licences inutilisées** (coût à résilier), **réservations** (utilisateurs nommés) et leur taux d'usage réel. |
| **Achats** | **Prévision** du pic et des jetons nécessaires à 3, 6 et 12 mois (tendance, saisonnalité, fourchette à 90 %) et **rapport de renouvellement** : pour chaque échéance, usage réel, quantité à renouveler, économie ou budget chiffrés. |
| **Autodesk nominatif** | Licences Autodesk « utilisateur nommé » (sans serveur de licences) : usage lu par l'API Autodesk (Business Success Plan) ou import des exports « Usage report » du portail Autodesk Account, licences inactives ou jamais utilisées à réaffecter, coût annuel récupérable. |
| **Emprunts et sites** | Licences empruntées (utilisation hors ligne) signalées dans la vue En direct et les sessions ; site de chaque poste (règles sur le nom), filtre et répartition par site. |
| **Administration web** | Pour les administrateurs : serveurs de licences (ajout, test en direct), import des exports Autodesk et des affectations par projet, coûts et échéances, rapports planifiés par e-mail ; configuration validée et sauvegardée avant chaque écriture. |
| **Rapports** | 18 vues à la demande, filtres (période, serveurs, produits, utilisateurs, services), graphiques interactifs, mode clair / sombre, liens partageables. |
| **Exports** | Chaque rapport en Excel (avec graphique), CSV (format Excel français) ou JSON ; classeur complet 8 onglets. |
| **HeptagonesLM-Setup.exe** | **Seul fichier à télécharger.** Assistant d'installation graphique : prérequis et IIS installés automatiquement, tests de connexion, barre de progression, vérification finale ; mode silencieux. Il installe l'application (`HeptagonesLM.exe` : collecte, interface, rapports) dans `C:\HeptagonesLM`. Aucun Python requis ; rien à installer sur les postes utilisateurs (navigateur). |
| **Connexion Windows / AD** | Page de connexion avec les identifiants Windows (LDAPS), restriction par groupe AD, ou authentification unique derrière IIS. HTTPS intégré, journal d'audit des connexions et des exports. |
| **Rôles** | Administrateur, lecteur, responsable de service (ne voit que ses services, exports compris), attribués par groupe AD ou par compte, contrôlés par le serveur. |
| **Alertes et tickets** | Dès la collecte suivante : collecte en échec ou arrêtée (puis « rétablie »), nouveaux refus, plus aucun jeton disponible, licence qui expire (J-30, J-7, expirée). Par e-mail et / ou ticket automatique ServiceNow, Jira, GLPI, Teams / Slack (ouvert, complété, résolu). |
| **Rapports par e-mail** | Abonnements (destinataires, période mensuelle, hebdomadaire ou trimestrielle, filtres) : résumé HTML + classeur Excel joint ; rapports sur mesure avec les vues choisies (prévision, renouvellements, répartition par projet…), gérés depuis la page Administration. |
| **Automatisation** | Tâches planifiées Windows (collecte toutes les 5 min, rapport mensuel, envoi des e-mails, purge, interface permanente). |
| **Référentiel** | Correspondance feature technique → produit lisible (`87545ACD_2024_0F` → AutoCAD 2024), services et noms importés de l'AD. |
| **Extensible** | Architecture à collecteurs : d'autres gestionnaires (DSLS, LM-X…) s'ajoutent sans toucher au reste, comme RLM. |

<table>
<tr>
<td><img src="docs/images/en-direct-sombre.png" alt="En direct (mode sombre)"></td>
<td><img src="docs/images/efficacite.png" alt="Efficacité des jetons"></td>
</tr>
<tr>
<td align="center"><em>En direct : qui utilise quoi, maintenant</em></td>
<td align="center"><em>Efficacité : combien de jetons sont vraiment nécessaires</em></td>
</tr>
<tr>
<td><img src="docs/images/optimisation.png" alt="Optimisation et coûts"></td>
<td><img src="docs/images/usage-temps.png" alt="Usage dans le temps"></td>
</tr>
<tr>
<td align="center"><em>Optimisation : coûts et économies potentielles</em></td>
<td align="center"><em>Taux d'occupation dans le temps</em></td>
</tr>
<tr>
<td><img src="docs/images/autodesk-nommes.png" alt="Autodesk utilisateurs nommés"></td>
<td><img src="docs/images/recette-comparaison.png" alt="Recette : comparaison avec lmstat"></td>
</tr>
<tr>
<td align="center"><em>Autodesk nominatif : licences à récupérer</em></td>
<td align="center"><em>Recette : HeptagonesLM comparé à lmstat en direct</em></td>
</tr>
<tr>
<td><img src="docs/images/prevision.png" alt="Prévision du besoin"></td>
<td><img src="docs/images/renouvellements.png" alt="Rapport de renouvellement"></td>
</tr>
<tr>
<td align="center"><em>Prévision : jetons nécessaires à 3, 6 et 12 mois</em></td>
<td align="center"><em>Renouvellements : quantité à renouveler, économie chiffrée</em></td>
</tr>
<tr>
<td><img src="docs/images/administration.png" alt="Administration et liste de démarrage"></td>
<td><img src="docs/images/repartition-service.png" alt="Répartition par service"></td>
</tr>
<tr>
<td align="center"><em>Administration : liste de démarrage et serveurs de licences</em></td>
<td align="center"><em>Répartition et refacturation par service ou par projet</em></td>
</tr>
</table>

## Démarrage rapide

### Essayer sans rien installer (Windows)

1. Télécharger **`HeptagonesLM-Setup.exe`** depuis la [dernière version publiée](https://github.com/Valou94460/HEPTAGONES-LM/releases/latest).
2. Dans une invite de commandes, ouvrir l'**interface sur données fictives** (bandeau « Démonstration ») :
   `HeptagonesLM-Setup.exe web --demo --open`
3. Ou parcourir l'**assistant d'installation en simulation**, sans rien modifier sur le poste :
   `HeptagonesLM-Setup.exe setup --simulate` (bandeau « Mode simulation »).

Le Setup demande les droits administrateur à l'ouverture (il sert aussi à installer). Aucune de ces deux
commandes n'installe quoi que ce soit.

> Les exécutables sont signés par un certificat **HEPTAGONES auto-signé**, joint à chaque version
> (`HeptagonesLM.cer`). Sur un poste où il n'est pas diffusé, Windows SmartScreen peut avertir au premier
> lancement : « Informations complémentaires » › « Exécuter quand même ». En entreprise, le service informatique
> peut diffuser le certificat par GPO pour que l'éditeur soit reconnu : voir [docs/SIGNATURE.md](docs/SIGNATURE.md).
> Pour vérifier le fichier : `Get-FileHash HeptagonesLM-Setup.exe -Algorithm SHA256` doit correspondre à
> `SHA256SUMS`, publié avec la version.

### Construire HeptagonesLM-Setup.exe sur son PC (sans GitHub Actions)

Dans un clone du dépôt, double-cliquer **`scripts\construire_setup.bat`** (Python 3.11+ requis) :
tests, puis `dist\HeptagonesLM-Setup.exe`.

### Avec Python

```bash
pip install git+https://github.com/Valou94460/HEPTAGONES-LM.git
heptagoneslm web --demo --open          # interface sur données simulées
heptagoneslm demo --days 30             # ou : base + rapport Excel de démonstration dans ./demo
```

## Installation en production

### Installation assistée (recommandée)

Double-cliquer sur **`HeptagonesLM-Setup.exe`** (page [Releases](https://github.com/Valou94460/HEPTAGONES-LM/releases)) :
un assistant s'ouvre dans le navigateur et installe tout, en contrôlant chaque étape.

1. **Vérification du serveur** : Windows, droits, pilote ODBC, lmutil, rôles et modules IIS —
   ce qui manque (IIS, URL Rewrite, ARR) s'installe en un clic.
2. **Configuration guidée** avec un bouton « Tester » à chaque étape : compte de service,
   SQL Server (création de la base et des droits), serveurs de licences (lmstat en direct),
   IIS avec connexion Windows automatique et groupe AD, e-mail.
3. **Installation avec barre de progression** et journal en direct, reprise sur échec.
4. **Vérification de bout en bout** : base, collecte de chaque serveur, tâches planifiées,
   interface, site IIS et authentification Windows, pare-feu, DNS ; rapport d'installation.

![Assistant d'installation](docs/images/installation-progression.png)

Installation silencieuse (industrialisation) : `start /wait HeptagonesLM-Setup.exe setup --answers reponses.json` (voir le guide d'installation, § 5).
Démonstration sans rien modifier : `HeptagonesLM-Setup.exe setup --simulate`.
Tout est détaillé dans **[docs/INSTALLATION.md](docs/INSTALLATION.md)**.

### Installation manuelle

Prérequis sur le serveur HeptagonesLM (Windows) :

- accès réseau aux serveurs de licences (port `lmgrd` et ports des démons vendeurs) ;
- `lmutil.exe` (fourni avec tout gestionnaire FlexLM, ex. Autodesk Network License Manager) ;
- [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server) ;
- soit `HeptagonesLM.exe` (installé par l'assistant dans `C:\HeptagonesLM`), soit Python 3.10+ (64 bits).

**1. Base de données** (une fois, par un DBA) :

```powershell
sqlcmd -S SQLSRV01 -i sql\sqlserver\00_create_database.sql   # base + compte de service
```

**2. Configuration** : copier [`config/heptagoneslm.example.yaml`](config/heptagoneslm.example.yaml)
en `C:\HeptagonesLM\heptagoneslm.yaml` et renseigner la base, `lmutil` et les serveurs.

**3. Initialisation et vérification** :

```powershell
cd C:\HeptagonesLM
.\HeptagonesLM.exe -c heptagoneslm.yaml init-db                    # crée les tables (ou sql\sqlserver\01_schema.sql)
.\HeptagonesLM.exe -c heptagoneslm.yaml test-server --server AUTODESK
.\HeptagonesLM.exe -c heptagoneslm.yaml collect
```

(avec Python : `py -3 -m venv venv`, `venv\Scripts\pip install .`, puis `venv\Scripts\heptagoneslm` à la place de `HeptagonesLM.exe`)

**4. Planification** :

```powershell
powershell -ExecutionPolicy Bypass -File scripts\register_tasks.ps1 -HeptagonesLMHome C:\HeptagonesLM -ServiceAccount "DOMAINE\gmsa_heptagoneslm$"
```

Le compte de service est obligatoire (compte dédié non administrateur, gMSA
recommandé ; SYSTEM est refusé). Crée les tâches : collecte toutes les 5 minutes, rapport Excel du mois précédent
(généré une fois par mois, même si le 1er est manqué), envoi des rapports par e-mail,
purge hebdomadaire ; `-WithWebInterface` ajoute l'interface web permanente.

**5. Référentiel** (recommandé) :

```powershell
# Services et noms complets depuis l'AD
Get-ADUser -Filter * -Properties DisplayName,Department |
  Select-Object SamAccountName,DisplayName,Department |
  Export-Csv users.csv -NoTypeInformation -Encoding UTF8
.\HeptagonesLM.exe -c heptagoneslm.yaml import-users users.csv

# Reprise de l'historique depuis des logs archivés
.\HeptagonesLM.exe -c heptagoneslm.yaml import-log --server ANSYS D:\archives\license_2026-08.log
```

## Utilisation

| Commande | Rôle |
|---|---|
| `heptagoneslm init-db` | Crée / complète le schéma, référence les serveurs du YAML |
| `heptagoneslm collect [--server X]` | Une collecte (à planifier). Code retour 2 si un serveur est en échec |
| `heptagoneslm web [--open] [--port 8765] [--host …] [--demo]` | Interface web |
| `heptagoneslm report [--period last-month\|this-month\|last-week\|last-7d\|last-year]` | Rapport Excel complet |
| `heptagoneslm report --from 2026-09-01 --to 2026-10-01 --server ANSYS -o rapport.xlsx` | Période et serveurs au choix (fin exclue) |
| `heptagoneslm import-log --server X fichier.log…` | Reprise d'historique depuis des logs archivés |
| `heptagoneslm import-users users.csv` | Noms complets et services (export AD/RH) |
| `heptagoneslm import-autodesk export.csv… [--force]` | Licences Autodesk nommées : export « Usage report » du portail Autodesk Account (CSV ou Excel) |
| `heptagoneslm autodesk-login` / `autodesk-sync [--dry-run]` | API Autodesk (Business Success Plan) : connexion d'un administrateur, synchronisation de l'usage ([guide](docs/AUTODESK_API.md)) |
| `heptagoneslm send-report [--skip-sent] [--dry-run DOSSIER] [--to adresse]` | Envoi du rapport aux abonnés e-mail (aperçu `.eml` avec `--dry-run`) |
| `heptagoneslm apply-products` | Réapplique le mapping feature → produit à tout l'historique |
| `heptagoneslm purge` | Applique la politique de rétention |
| `heptagoneslm test-server --server X` | Interroge un serveur sans rien écrire |
| `heptagoneslm parse-lmstat fichier.txt` / `parse-log fichier.log` | Diagnostic des parsers (sans base) |
| `HeptagonesLM-Setup.exe setup --update` | Mise à jour silencieuse d'une installation existante (rien à ressaisir, sauvegarde préalable) |
| `heptagoneslm demo [--days N] [--connection-string …]` | Environnement de démonstration simulé |
| `heptagoneslm ddl --dialect mssql` | Script SQL du schéma |

Options globales : `-c heptagoneslm.yaml` (ou variable `HEPTAGONESLM_CONFIG`), `-v` (logs détaillés).
`HeptagonesLM.exe` accepte exactement les mêmes commandes.

## Interface web

```bash
heptagoneslm -c heptagoneslm.yaml web --open
```

La barre latérale compte six rubriques (plus *Administration* pour les administrateurs) ; les vues
d'une même rubrique sont des onglets :

| Rubrique | Vues (onglets) |
|---|---|
| **Tableau de bord** | Accueil : bloc **« À traiter »** (pénuries, économies possibles, échéances proches), alertes, indicateurs clés cliquables comparés à la période précédente, taux d'occupation, état en direct, produits, utilisateurs, refus, profil horaire, serveurs et échéances |
| **En direct** | Dernier sondage : jetons utilisés / libres par produit, utilisateurs connectés (poste, service, durée), emprunts ; actualisation chaque minute |
| **Analyse** | Synthèse (taux d'occupation par produit) · Usage dans le temps (heure, jour, semaine, mois) · Répartition (utilisateur, poste, service, site, projet… et coût refacturé) · Croisement (× produit) · Profil horaire (heure × jour) |
| **Optimisation** | Optimisation & coûts (économies potentielles, recommandation) · Efficacité (jetons nécessaires pour 95 % du temps ouvré) · Licences inutilisées · Autodesk utilisateurs nommés · Réservations · Contention · Refus |
| **Achats** | Prévision (pic et jetons nécessaires à 3, 6 et 12 mois, impact budgétaire) · Renouvellements (échéances des 12 mois, quantité à renouveler, économie ou budget) |
| **Données** | Sessions (données brutes filtrables) · Collectes (journal et état de santé) |

- **Première connexion** : une visite guidée de 5 étapes, adaptée au rôle, présente l'interface ; elle
  n'est proposée qu'une fois par utilisateur (mémorisé côté serveur) et se relance par « Revoir la visite
  guidée ». L'administrateur dispose d'une **liste de démarrage** (serveurs, coûts, échéances, projets,
  e-mail) dans *Administration* et sur le tableau de bord tant qu'elle n'est pas terminée.
- **Aide intégrée** : un « ? » sur les en-têtes explique chaque terme (jeton, taux en heures ouvrées,
  recommandé…) ; une page vide indique comment la remplir.
- **Filtres** : période (7 j, 30 j, 90 j, mois, année… ou dates), serveurs, produits,
  utilisateurs, services, sites ; seuls ceux qui s'appliquent à la vue sont affichés.
  L'adresse de la page conserve les filtres : un lien partagé rouvre le même rapport.
- **Exports** : bouton Excel / CSV / JSON sur chaque vue, avec les filtres appliqués ;
  « Rapport complet » produit le classeur 8 onglets.
- **Sécurité** : consultation en lecture seule ; seule la page *Administration* (administrateurs)
  modifie la configuration. N'écoute que sur le poste local par défaut.
  Pour un accès réseau : **connexion avec les comptes Windows / AD** et HTTPS, voir
  [docs/AUTHENTIFICATION.md](docs/AUTHENTIFICATION.md).

### Connexion Windows / Active Directory

```yaml
web:
  host: 0.0.0.0
  tls_cert: "C:/HeptagonesLM/certs/heptagoneslm.pem"
  tls_key:  "C:/HeptagonesLM/certs/heptagoneslm.key"
  auth:
    mode: ldap                                  # ou header : SSO derrière IIS
    ldap_servers: ["ldaps://dc01.entreprise.local"]
    base_dn: "DC=entreprise,DC=local"
    upn_suffix: "entreprise.local"
    allowed_groups: ["GG_HeptagonesLM_Lecteurs"]
```

Identifiants vérifiés par l'AD (jamais stockés), groupes imbriqués, blocage après
échecs répétés, session de 8 h, journal d'audit (connexions et exports). HeptagonesLM refuse
d'exposer la page de connexion sur le réseau sans HTTPS.

## Rapport mensuel par e-mail

```yaml
email:
  smtp_host: smtp.entreprise.local
  sender: "HeptagonesLM <heptagoneslm@entreprise.local>"
  subscriptions:
    - name: Direction
      recipients: [dsi@entreprise.local, achats@entreprise.local]
    - name: Simulation
      recipients: [responsable.simulation@entreprise.local]
      servers: [ANSYS]
```

Chaque abonné reçoit un résumé (indicateurs clés, produits en pénurie — avec refus ou
saturés plus de 5 % des heures ouvrées —, produits sous-utilisés, détail par produit,
lien vers l'interface) et le classeur Excel complet en pièce jointe.

**Rapport sur mesure** : avec `views`, le message reprend les vues choisies (indicateurs et premières lignes)
et le classeur joint contient une feuille par vue ; filtres `servers`, `products`, `users`, `departments`,
`sites`, axe `dimension` (Répartition / Croisement) et période `last-quarter` pour un envoi trimestriel.
Les abonnements se gèrent aussi depuis *Administration › Rapports planifiés* (avec un envoi d'essai).

```yaml
    - name: Achats
      recipients: [achats@entreprise.local]
      period: last-quarter
      views: [forecast, renewal, optimization, breakdown]
      dimension: project
```

```powershell
HeptagonesLM.exe -c heptagoneslm.yaml send-report --dry-run apercu      # .eml à ouvrir dans Outlook, rien n'est envoyé
HeptagonesLM.exe -c heptagoneslm.yaml send-report --to moi@entreprise.local   # envoi de test
```

La tâche planifiée « Envoi des rapports » (`send-report --skip-sent`, quotidienne)
n'envoie chaque abonnement qu'une fois par période et rattrape un 1er du mois manqué ;
les envois sont tracés en base (`report_delivery`).

### Alertes immédiates et tickets ITSM

```yaml
alerts:
  recipients: [exploitation@entreprise.local]         # e-mail (optionnel)
  # types: [collection, denial, saturation, expiry]   # défaut : toutes
  # repeat_hours: 24                                  # rappel d'une alerte toujours présente
  itsm:                                               # tickets automatiques (optionnel)
    - type: servicenow                                # servicenow | jira | glpi | webhook
      url: https://entreprise.service-now.com
      username: svc_heptagoneslm
      password: ${HEPTAGONESLM_ITSM_PASSWORD}
```

Évaluées après chaque collecte (toutes les 5 minutes), elles partent en un seul message :

| Type | Déclencheur |
|---|---|
| `collection` | Collecte en échec sur un serveur (puis message « rétablie »), aucune collecte depuis plus d'une heure |
| `denial` | Nouveaux refus de licence sur un produit (utilisateurs concernés) |
| `saturation` | Plus aucun jeton disponible sur une licence au dernier sondage |
| `expiry` | Licence qui expire dans `expiry_days` jours (30 par défaut), dans 7 jours, ou expirée |

Une alerte toujours présente n'est rappelée qu'après `repeat_hours` ; un SMTP indisponible ne
fait perdre aucune alerte (renvoyée à la collecte suivante). Aperçu sans envoi :
`HeptagonesLM.exe -c heptagoneslm.yaml check-alerts --dry-run apercu`.

**Tickets ITSM** : ServiceNow (incident), Jira (Cloud ou Data Center), GLPI et webhook
(JSON, Microsoft Teams, Slack). Chaque alerte ouvre un ticket, le complète à chaque rappel et
le résout quand la condition disparaît (collecte rétablie, jetons disponibles, licence
renouvelée ; pour les refus, après `repeat_hours` sans nouveau refus) — sans doublon, avec
rattrapage si l'outil était injoignable. Par défaut, seules les alertes graves
(`min_severity: serious` : pannes, refus, échéances à moins de 7 jours) ouvrent un ticket.
Le plus simple : l'étape **Tickets ITSM** de `HeptagonesLM-Setup.exe` (outil, adresse, compte
technique, bouton « Ouvrir un ticket de test ») ; le mot de passe ou les jetons y sont chiffrés par
Windows (DPAPI) dans `secrets\`, la configuration n'en garde qu'une référence `dpapi:`.
Vérification après coup : `HeptagonesLM.exe -c heptagoneslm.yaml test-itsm` (ticket de
test ouvert, commenté puis résolu). Exemples complets : `config/heptagoneslm.example.yaml`.

<img src="docs/images/profil-horaire-sombre.png" alt="Profil horaire (mode sombre)" width="720">

## Configuration

Exemple complet et commenté : [`config/heptagoneslm.example.yaml`](config/heptagoneslm.example.yaml).

```yaml
database:
  connection_string: "DRIVER={ODBC Driver 18 for SQL Server};SERVER=sqlsrv01.entreprise.local;DATABASE=HeptagonesLM;Trusted_Connection=yes;Encrypt=yes"
lmutil_path: "C:/HeptagonesLM/bin/lmutil.exe"

servers:
  - name: AUTODESK
    port_at_host: "27000@licsrv1"
    collectors: [lmstat]                 # sondage lmstat seul
    sessions_from: lmstat
  - name: ANSYS
    port_at_host: "1055@licsrv2"
    collectors: [lmstat, log]            # + log : refus et sessions à la seconde
    sessions_from: log
    log_path: "\\\\licsrv2\\ansys_logs$\\license.log"

products:                                # feature FlexLM -> produit lisible
  - { pattern: "87545ACD_2024_*", product: "AutoCAD 2024", publisher: Autodesk, annual_cost: 2300 }
  - { pattern: "MATLAB", product: "MATLAB", publisher: MathWorks, annual_cost: 2700 }

reporting:
  currency: "€"                          # devise des coûts
  target_coverage: 0.95                  # jetons recommandés : couvrir 95 % du temps ouvré
```

`annual_cost` (coût annuel d'un jeton, optionnel) active le chiffrage : coût du parc,
économies potentielles et refacturation par service. Les dates d'expiration sont lues
automatiquement dans la sortie `lmstat` (alertes à 30 et 7 jours).

**lmstat ou log ?** `lmstat` suffit pour les taux d'occupation et les sessions
(précision : l'intervalle de sondage). Le **log** ajoute les refus et des sessions
à la seconde : à activer dès que le fichier est accessible (partage réseau).

## Comparaison avec OpenLM

| | HeptagonesLM | OpenLM |
|---|:---:|:---:|
| Coût de licence | Gratuit (MIT) | Payant |
| Collecte FlexLM (lmstat + logs), sans agent client | ✅ | ✅ |
| Collecte RLM (Reprise) | ✅ | ✅ |
| Historique SQL Server | ✅ | ✅ |
| Rapports d'usage, contention, refus, par service | ✅ | ✅ |
| Tableau de bord avec alertes (serveur, refus, expiration, saturation) | ✅ | ✅ |
| Vue en direct (jetons et utilisateurs connectés) | ✅ | ✅ |
| Efficacité des jetons, recommandation de dimensionnement | ✅ | ✅ |
| Coûts, économies potentielles, refacturation par service | ✅ | ✅ |
| Interface web + exports Excel / CSV | ✅ | ✅ |
| Connexion comptes Windows / AD, restriction par groupe | ✅ | ✅ |
| Rapports périodiques par e-mail | ✅ | ✅ |
| Alertes immédiates par e-mail (collecte, refus, saturation, échéances) | ✅ | ✅ |
| Tickets ITSM automatiques (ServiceNow, Jira, GLPI, webhook Teams / Slack) | ✅ | ✅ |
| Rôles par service (groupes AD) | ✅ | ✅ |
| Licences empruntées, réservations (named user), multi-sites, licences inutilisées | ✅ | ✅ |
| Administration en ligne (serveurs, imports, coûts, rapports planifiés) | ✅ | ✅ |
| Libération de licences inactives (agent sur les postes) | ❌ | ✅ |
| Licences SaaS / cloud, offre hébergée | ❌ | ✅ |
| Autres gestionnaires (DSLS, Sentinel, LM-X… : plus de 70 chez OpenLM) | Extensible, à développer | ✅ |

Les écarts restants sont planifiés dans la [feuille de route](docs/ROADMAP.md).

## Documentation

| Document | Contenu |
|---|---|
| [docs/INSTALLATION.md](docs/INSTALLATION.md) | **Installation assistée** (HeptagonesLM-Setup.exe), installation silencieuse, serveur hors ligne, dépannage |
| [docs/AUTODESK_API.md](docs/AUTODESK_API.md) | **Connecteur API Autodesk** : application Autodesk, connexion, synchronisation, validation sur un compte réel |
| [docs/DEX_HeptagonesLM.docx](docs/DEX_HeptagonesLM.docx) | **Dossier d'exploitation (Word)** : architecture, installation, exploitation, supervision, guide de l'interface illustré, sauvegarde, sécurité, incidents, maintenance, PRA |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture, flux de collecte, schéma de base, ajout d'un gestionnaire (RLM…) |
| [docs/AUTHENTIFICATION.md](docs/AUTHENTIFICATION.md) | Interface partagée : connexion AD (LDAPS), SSO via IIS, certificat HTTPS, service permanent |
| [docs/SECURITE.md](docs/SECURITE.md) | Audit de sécurité, corrections, liste de contrôle de déploiement |
| [docs/SIGNATURE.md](docs/SIGNATURE.md) | Signature des exécutables : vérifier, diffuser le certificat par GPO, créer ou renouveler le certificat |
| [SECURITY.md](SECURITY.md) | Signaler une vulnérabilité (signalement privé), versions maintenues |
| [docs/PLAN_DE_TEST.md](docs/PLAN_DE_TEST.md) | Plan de test complet : automatisé, recette, validation sur serveurs réels |
| [docs/ROADMAP.md](docs/ROADMAP.md) | **Feuille de route** : état réel face à OpenLM, lots 26.3 à 27.3 (ITSM, rôles, prévision, prise en main, langue, gestionnaires, agent poste, cloud) |
| [docs/PLAN.md](docs/PLAN.md) | Plan d'implémentation (mise en service) |
| [CHANGELOG.md](CHANGELOG.md) | Historique des versions |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribuer : environnement, tests, conventions |

## Développement et tests

```bash
git clone https://github.com/Valou94460/HEPTAGONES-LM.git && cd HEPTAGONES-LM
pip install -e ".[dev]"
python -m pytest                     # ~380 tests, SQLite en mémoire, aucun serveur requis
heptagoneslm web --demo --open             # interface sur données simulées
```

La [CI](.github/workflows/ci.yml) exécute à chaque push : contrôle des secrets (gitleaks) sur tout
l'historique, tests unitaires (Linux et Windows, Python 3.10 et 3.12), démonstration complète avec
rapport Excel, test de l'interface, de la page de connexion et de l'assistant d'installation dans un vrai
navigateur (Playwright), démonstration contre un vrai SQL Server 2022, construction de
`HeptagonesLM-Setup.exe` et installation réelle sur Windows Server. Une étiquette `vX.Y.Z` publie
automatiquement une [Release](https://github.com/Valou94460/HEPTAGONES-LM/releases) avec le Setup,
le paquet zip et les empreintes SHA-256.

## Licence

[MIT](LICENSE) — libre d'utilisation, de modification et de redistribution.
