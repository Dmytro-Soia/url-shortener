import logging
import os
import secrets
import string
from urllib.parse import urlparse

import pymysql
from flask import Flask, redirect, render_template, request, url_for

# --- Configuration lue depuis les variables d'environnement (.env.dev / .env.prod) ---
APP_ENV = os.getenv("APP_ENV", "dev")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("shortener")

app = Flask(__name__)

ALPHABET = string.ascii_letters + string.digits  # a-z A-Z 0-9
CODE_LENGTH = 6
CODE_MAX_LENGTH = 10   # = VARCHAR(10) de la colonne "code"
URL_MAX_LENGTH = 2048  # = VARCHAR(2048) de la colonne "url"


def get_db():
    # A utiliser avec "with get_db() as conn:" : la connexion est fermee
    # automatiquement a la fin du bloc, MEME si une requete SQL plante.
    # autocommit=True : chaque INSERT/UPDATE est enregistre tout de suite.
    return pymysql.connect(
        host=os.getenv("DB_HOST", "db"),
        database=os.getenv("MYSQL_DATABASE"),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        autocommit=True,
    )


def new_code():
    # Ex : "aZ3k9Q" (62^6 = 56 milliards de combinaisons)
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def check_url(url):
    """Renvoie un message d'erreur, ou None si l'URL est valide."""
    if not url:
        return "Colle une URL avant de cliquer sur Raccourcir."
    if len(url) > URL_MAX_LENGTH:
        return f"URL trop longue (maximum {URL_MAX_LENGTH} caracteres)."
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return "L’URL doit commencer par http:// ou https:// (ex. https://exemple.com)."
    return None


def list_links():
    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT code, url, clicks, created_at FROM links ORDER BY id DESC")
        return cur.fetchall()


def render_index(status=200, **extra):
    return render_template("index.html", links=list_links(), env=APP_ENV, debug=DEBUG,
                           host=request.host, **extra), status


@app.before_request
def log_request():
    # Visible seulement en dev (LOG_LEVEL=DEBUG)
    log.debug("Requete %s %s depuis %s", request.method, request.path, request.remote_addr)


@app.route("/")
def index():
    # ?new=<code> : le lien qu'on vient de creer, mis en evidence en haut de la page
    return render_index(new=request.args.get("new"))


@app.route("/shorten", methods=["POST"])
def shorten():
    url = request.form.get("url", "").strip()
    error = check_url(url)
    if error:
        # On reaffiche la page avec le message (400 = requete invalide) et l'URL deja tapee
        return render_index(400, error=error, url=url)

    with get_db() as conn, conn.cursor() as cur:
        for _ in range(5):  # on recommence si le code existe deja (tres rare)
            code = new_code()
            try:
                cur.execute("INSERT INTO links (code, url) VALUES (%s, %s)", (code, url))
                break
            except pymysql.err.IntegrityError:  # la contrainte UNIQUE a refuse le code
                log.warning("Code %s deja pris, nouvel essai", code)
        else:
            return render_index(500, error="Impossible de generer un code, reessaie.", url=url)

    log.info("Lien cree : %s -> %s", code, url)
    # Post/Redirect/Get : un F5 sur la page ne renvoie pas le formulaire une 2e fois
    return redirect(url_for("index", new=code))


@app.route("/health")
def health():
    return {"status": "ok", "env": APP_ENV}


@app.route("/favicon.ico")
def favicon():
    # Le navigateur la demande a chaque visite : sans cette route elle tomberait
    # dans "/<code>" et declencherait une requete SQL pour rien.
    return "", 204


# "/<code>" attrape toutes les autres adresses ("/", "/shorten" et "/health" passent avant)
@app.route("/<code>")
def go(code):
    # Un code impossible (trop long, caracteres speciaux) : 404 sans interroger la base
    if len(code) > CODE_MAX_LENGTH or not code.isascii() or not code.isalnum():
        return not_found()

    with get_db() as conn, conn.cursor() as cur:
        cur.execute("SELECT url FROM links WHERE code = %s", (code,))
        row = cur.fetchone()
        if row is None:
            return not_found()
        cur.execute("UPDATE links SET clicks = clicks + 1 WHERE code = %s", (code,))

    log.debug("Redirection %s -> %s", code, row[0])
    # 302 (temporaire) et pas 301 : sinon le navigateur garde la redirection
    # en cache et les clics suivants ne passent plus par le serveur
    return redirect(row[0], code=302)


@app.errorhandler(404)
def not_found(_error=None):
    return render_template("404.html", env=APP_ENV, debug=DEBUG), 404
