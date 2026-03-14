# Dashboard Innovation DSI

Application desktop locale (Flask + SQLite) pour le suivi des activités
du pôle Innovation d'une DSI.

## Installation (une seule fois)

1. Décompressez le dossier `innovation_dashboard` où vous le souhaitez
2. Double-cliquez sur **`install.bat`**
3. Attendez la fin de l'installation (~1 min)

## Lancement quotidien

Double-cliquez sur **`run.bat`**
Le navigateur s'ouvre automatiquement sur http://localhost:5000

## Fonctionnalités

- **Vue globale** : KPIs synthétiques, derniers signaux, alertes projets
- **Veille** : saisie, édition et suppression de signaux technologiques
- **Acculturation** : suivi des ateliers, participants et satisfaction
- **Projets** : portefeuille complet avec statuts et phases
- **Statistiques** : graphiques (thématiques, participants, statuts projets)
- **Mode sombre / clair** : bascule en bas de la barre latérale

## Base de données

Le fichier `innovation.db` (SQLite) est créé automatiquement dans le dossier
de l'application. Il persiste toutes vos données localement.

## Prérequis

- Windows 10 / 11
- Python 3.8 ou supérieur (https://www.python.org/downloads/)
- Connexion internet uniquement pour l'installation des dépendances
