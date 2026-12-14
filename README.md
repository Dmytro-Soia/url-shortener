# Raccourcisseur d'URL : Flask + MySQL avec Docker Compose (dev & prod)

## 1. Fonctionnalités

Petite application web qui transforme une longue URL en lien court :
- **formulaire** sur `/` : on colle une URL (`http://` ou `https://`), on clique sur *Raccourcir* ;
- **`POST /shorten`** : vérifie l'URL, génère un code aléatoire de 6 caractères (ex. `aZ3k9Q`) et l'enregistre
  dans MySQL, puis revient sur `/` où le nouveau lien est affiché avec un bouton **Copier** ;
  si l'URL est invalide, la page s'affiche avec un message d'erreur (HTTP 400) ;
- **`GET /<code>`** : redirige vers l'URL d'origine (HTTP 302) et **ajoute 1 au compteur de clics** ;
  un code inconnu affiche une page « Lien introuvable » (HTTP 404) ;
- la page d'accueil affiche tous les liens avec leur nombre de clics et leur date de création ;
- **`/health`** : renvoie `{"status": "ok", "env": "..."}` (utilisé par le healthcheck en prod).

Un bandeau en haut de la page indique l'environnement : **rouge = DEV**, **vert = PROD**.

> Pourquoi 302 et pas 301 ? Une redirection 301 (« permanente ») est gardée en cache par le navigateur :
> au 2e clic il n'interroge plus le serveur, donc le compteur ne bougerait plus.

## 2. Architecture

| Technologie | Rôle |
|---|---|
| Python 3.12 + Flask | back-end + page HTML (template Jinja) |
| PyMySQL | pilote Python pour parler à MySQL |
| MySQL 8.4 | base de données (table `links`) |
| Adminer (dev seulement) | interface web pour consulter la base |
| Gunicorn (prod seulement) | serveur web de production |

### Table `links`

| Colonne | Type | Rôle |
|---|---|---|
| `id` | INT AUTO_INCREMENT | clé primaire |
| `code` | VARCHAR(10) UNIQUE | le code court |
| `url` | VARCHAR(2048) | l'URL d'origine |
| `clicks` | INT, défaut 0 | nombre de redirections |
| `created_at` | TIMESTAMP, défaut maintenant | date de création |

### Architecture Docker

```
              DEV (compose.dev.yaml)                            PROD (compose.prod.yaml)
┌─────────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ api      <compte>/url-shortener:dev  :5000  │      │ api   <compte>/url-shortener:prod :8000│
│          bind mount ./app -> /app           │      │       code figé dans l'image           │
│ db       mysql:8.4                   :3306  │      │ db    mysql:8.4 (non exposé)           │
│          volume db-data-dev                 │      │       volume db-data-prod              │
│ adminer  adminer:4                   :8080  │      │                                        │
└─────────────────────────────────────────────┘      └────────────────────────────────────────┘
```

| Conteneur | Image | Port (PC → conteneur) | Volumes |
|---|---|---|---|
| api (dev) | `<compte>/url-shortener:dev` (via `Dockerfile.dev`) | 5000 → 5000 | bind mount `./app:/app` |
| db (dev) | `mysql:8.4` (officielle) | 3306 → 3306 | `db-data-dev` + `db/init-dev.sql` |
| adminer (dev) | `adminer:4` (officielle) | 8080 → 8080 | aucun |
| api (prod) | `<compte>/url-shortener:prod` (via `Dockerfile.prod`) | 8000 → 5000 | aucun |
| db (prod) | `mysql:8.4` (officielle) | non exposé | `db-data-prod` + `db/init-prod.sql` |

### Fichiers

```
url-shortener/
├── app/                  code source Flask (indépendant de Docker)
│   ├── app.py            les routes : /, /shorten, /<code>, /health (+ /favicon.ico)
│   ├── requirements.txt
│   ├── templates/
│   │   ├── base.html     bandeau d'environnement + structure commune
│   │   ├── index.html    formulaire + liste des liens
│   │   └── 404.html      page « Lien introuvable »
│   └── static/
│       ├── style.css     mise en page
│       └── copy.js       boutons « Copier »
├── db/
│   ├── init-dev.sql      table + 3 liens de test (docker, flask, mysql)
│   └── init-prod.sql     table vide
├── Dockerfile.dev        image dev  (flask --debug, rechargement auto)
├── Dockerfile.prod       image prod (gunicorn, utilisateur non-root)
├── compose.dev.yaml
├── compose.prod.yaml
├── .env                  nom du compte Docker Hub (DOCKERHUB_USER)
├── .env.dev              variables de l'environnement dev
├── .env.prod             variables de l'environnement prod
└── .dockerignore
```

Tout ce qui concerne Docker est **en dehors** du dossier `app/` : on peut supprimer les Dockerfile
et les compose pour les réécrire soi-même sans toucher au code.

## 3. Différences dev / prod

| | DEV | PROD |
|---|---|---|
| Serveur | `flask --debug` (rechargement auto) | `gunicorn` 2 workers |
| Code | bind mount `./app` (modifs visibles tout de suite) | copié dans l'image |
| Utilisateur | root | `appuser` (non-root) |
| Logs | `DEBUG` (chaque requête est loguée) | `WARNING` + journal d'accès gunicorn |
| Base | port 3306 ouvert + Adminer | non exposée |
| Données | 3 liens de démo | vide |
| Redémarrage | non | `restart: unless-stopped` |
| Healthcheck | db | db + api |

Dans les deux cas, l'api attend que MySQL réponde (`depends_on` + `condition: service_healthy`).
C'est important avec MySQL, qui met environ 20 secondes à s'initialiser au premier lancement.

## 4. Lancer le projet

Mettre son compte Docker Hub dans `.env` (`DOCKERHUB_USER=...`).

### Dev

```bash
docker compose -f compose.dev.yaml up -d --build
```

- Application : http://localhost:5000
- Adminer : http://localhost:8080 (Système : **MySQL**, Serveur : `db`, Utilisateur : `dev`, Mot de passe : `devpass`, Base : `shortener_dev`)
- Tester un lien de démo : http://localhost:5000/docker

### Prod

```bash
docker compose -f compose.prod.yaml up -d --build
```

- Application : http://localhost:8000

### Commandes utiles

```bash
docker compose -f compose.dev.yaml ps          # état des conteneurs (healthy ?)
docker compose -f compose.dev.yaml logs -f api # logs de l'application
docker compose -f compose.dev.yaml exec db mysql -udev -pdevpass shortener_dev -e "SELECT * FROM links;"
docker compose -f compose.dev.yaml down        # arrêter (les données restent dans le volume)
docker compose -f compose.dev.yaml down -v     # arrêter ET supprimer le volume (repart de init-dev.sql)
```

### Publier les images sur Docker Hub

```bash
docker login
docker compose -f compose.dev.yaml build && docker compose -f compose.dev.yaml push api
docker compose -f compose.prod.yaml build && docker compose -f compose.prod.yaml push api
```

## 5. Points à savoir expliquer

- **`docker-entrypoint-initdb.d`** : MySQL exécute ce script SQL **seulement quand le volume est vide**
  (premier lancement). Pour le rejouer : `down -v`. C'est aussi ce qu'il faut faire après avoir modifié
  la table (ex. ajout de `created_at`) : l'ancien volume garde l'ancienne structure.
- **`MYSQL_ROOT_PASSWORD`** est obligatoire pour l'image MySQL ; `MYSQL_DATABASE`, `MYSQL_USER` et
  `MYSQL_PASSWORD` créent automatiquement la base et l'utilisateur de l'application.
- **`DB_HOST=db`** : dans un réseau Compose, chaque service est joignable par son nom.
- **`$$` dans le healthcheck** : échappe le `$` pour que la variable soit lue dans le conteneur, pas par Compose.
- **Volume nommé vs bind mount** : le volume garde les données MySQL ; le bind mount partage le code en dev.
- **Requêtes paramétrées** (`%s`) : protègent contre l'injection SQL.
- **`with get_db() as conn`** : la connexion MySQL est fermée à la fin du bloc, même en cas d'erreur.
- **Post/Redirect/Get** : après le `POST /shorten`, on redirige vers `/` ; un F5 ne recrée pas le lien.
