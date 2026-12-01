"""
API REST BookWorld : expose les ventes agrégées par pays.

Lancer l'API :  python api.py   (puis ouvrir http://127.0.0.1:5000/health)

Authentification : chaque appel à /sales-by-country doit envoyer l'en-tête
    Authorization: Bearer <token>
Le token attendu est lu dans la variable d'environnement API_TOKEN.
Si API_TOKEN n'est pas définie, l'API refuse de démarrer.

Mode debug de Flask : désactivé par défaut. Pour le développement uniquement,
on peut l'activer avec la variable d'environnement FLASK_DEBUG=1.
"""

import os
import sqlite3
import sys

from flask import Flask, jsonify, request

FINAL_DB_PATH = "data/bookworld_final.db"
# Le token n'est jamais écrit dans le code : on le lit dans l'environnement.
# Pas de valeur par défaut : sans token, on arrête le programme.
API_TOKEN = os.environ.get("API_TOKEN")
if not API_TOKEN:
    sys.exit(
        "[ERREUR] La variable d'environnement API_TOKEN n'est pas définie.\n"
        "Définissez-la avant de lancer l'API, par exemple :\n"
        '  Windows (PowerShell) : $env:API_TOKEN="mon-token-secret"\n'
        '  macOS / Linux :        export API_TOKEN="mon-token-secret"'
    )

app = Flask(__name__)


def token_is_valid():
    """Vérifie que la requête contient le bon token."""
    header = request.headers.get("Authorization", "")
    return header == f"Bearer {API_TOKEN}"


@app.get("/health")
def health():
    """Indique si l'API fonctionne et si la base finale est accessible."""
    try:
        connection = sqlite3.connect(f"file:{FINAL_DB_PATH}?mode=ro", uri=True)
        connection.execute("SELECT 1 FROM sales_by_country LIMIT 1;")
        connection.close()
        return jsonify({"status": "ok", "database": "ok"}), 200
    except sqlite3.Error:
        return jsonify({"status": "error", "database": "unavailable"}), 503


@app.get("/sales-by-country")
def sales_by_country():
    """Renvoie les ventes agrégées par pays (token obligatoire)."""
    if not token_is_valid():
        return jsonify({"error": "Token manquant ou invalide"}), 401

    try:
        connection = sqlite3.connect(f"file:{FINAL_DB_PATH}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row  # pour obtenir des lignes avec des noms de colonnes
        rows = connection.execute(
            "SELECT * FROM sales_by_country ORDER BY total_revenue_eur DESC;"
        ).fetchall()
        connection.close()
    except sqlite3.Error:
        return jsonify({"error": "Base de données indisponible"}), 503

    return jsonify([dict(row) for row in rows]), 200


if __name__ == "__main__":
    # Le mode debug permet d'exécuter du code à distance : il reste désactivé,
    # sauf si on l'active volontairement avec FLASK_DEBUG=1 (développement local).
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    app.run(debug=debug_mode)
