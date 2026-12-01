"""
Pipeline de données BookWorld.

Étapes :
  1. Extraire les données (CSV, SQLite, scraping, API de taux de change)
  2. Nettoyer, enrichir et agréger les ventes par pays
  3. Charger la base finale (sans noms ni prénoms, pour le RGPD)

Lancer le pipeline :  python pipeline.py
"""

import os
import sqlite3
import sys

import pandas as pd
import requests
from bs4 import BeautifulSoup

# --- Paramètres du projet -------------------------------------------------
CSV_PATH = "data/sales_raw.csv"
REFERENCE_DB_PATH = "data/bookworld_reference.db"
FINAL_DB_PATH = "data/bookworld_final.db"
SCHEMA_PATH = "schema_final.sql"
BOOKS_URL = "https://books.toscrape.com/"
EXCHANGE_API_URL = "https://api.frankfurter.dev/v1"
TIMEOUT = 10  # secondes d'attente maximum pour une requête web

# Les notes du site sont écrites en toutes lettres dans le HTML
RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

# Colonnes contenant des données personnelles, à supprimer (RGPD)
PERSONAL_COLUMNS = ["customer_first_name", "customer_last_name"]

# Requêtes SQL sur la base de référence (recopiées dans queries.sql)
# Requête avec filtre : uniquement les canaux de vente actifs
QUERY_CHANNELS = """
SELECT channel_code, channel_name, channel_group
FROM channels
WHERE is_active = 1
ORDER BY channel_code;
"""

# Requête d'enrichissement : nom de chaque pays à partir de son code.
# On garde aussi les pays inactifs : leurs ventes passées ont bien eu lieu.
QUERY_COUNTRIES = """
SELECT country_code, country_name, region, is_active
FROM countries
ORDER BY country_code;
"""


# --- 1. Extraction --------------------------------------------------------

def extract_csv(path=CSV_PATH):
    """Lit le fichier CSV des ventes brutes et renvoie un DataFrame."""
    try:
        df = pd.read_csv(path)
    except FileNotFoundError:
        print(f"[ERREUR] Fichier CSV introuvable : {path}")
        return None
    print(f"[OK] CSV lu : {len(df)} lignes")
    return df


def extract_reference(path=REFERENCE_DB_PATH):
    """Lit les référentiels pays et canaux dans la base SQLite."""
    try:
        # mode=ro : lecture seule, et erreur si le fichier n'existe pas
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        countries = pd.read_sql_query(QUERY_COUNTRIES, connection)
        channels = pd.read_sql_query(QUERY_CHANNELS, connection)
        connection.close()
    except (sqlite3.Error, pd.errors.DatabaseError) as error:
        print(f"[ERREUR] Lecture de la base SQLite impossible : {error}")
        return None, None
    print(f"[OK] Référentiels lus : {len(countries)} pays, {len(channels)} canaux")
    return countries, channels


def scrape_books(url=BOOKS_URL):
    """Récupère les livres de la première page du site books.toscrape.com."""
    try:
        response = requests.get(url, timeout=TIMEOUT)
        response.raise_for_status()  # déclenche une erreur si le code HTTP n'est pas 200
    except requests.RequestException as error:
        print(f"[ERREUR] Scraping impossible : {error}")
        return None

    response.encoding = "utf-8"  # pour lire correctement le symbole £
    soup = BeautifulSoup(response.text, "html.parser")

    books = []
    # Chaque livre de la page est dans une balise <article class="product_pod">
    for article in soup.find_all("article", class_="product_pod"):
        title = article.h3.a["title"]
        price_text = article.find("p", class_="price_color").text  # ex : "£51.77"
        rating_word = article.find("p", class_="star-rating")["class"][1]  # ex : "Three"
        availability = article.find("p", class_="availability").text.strip()

        books.append({
            "title": title,
            "price_gbp": float(price_text.replace("£", "").replace("Â", "")),
            "rating": RATINGS.get(rating_word),
            "availability": availability,
        })

    df = pd.DataFrame(books)
    print(f"[OK] Scraping : {len(df)} livres récupérés")
    return df


def get_gbp_to_eur_rate(date="latest"):
    """Demande à l'API Frankfurter le taux de change livre sterling -> euro.

    date = "latest" (par défaut) : dernier taux publié.
    date = "2026-11-30" par exemple : taux de ce jour-là, pour reproduire un résultat.
    """
    url = f"{EXCHANGE_API_URL}/{date}"
    try:
        response = requests.get(url, params={"from": "GBP", "to": "EUR"}, timeout=TIMEOUT)
        response.raise_for_status()
        data = response.json()  # ex : {"base": "GBP", "date": "...", "rates": {"EUR": 1.19}}
        rate = data["rates"]["EUR"]
    except (requests.RequestException, KeyError, ValueError) as error:
        print(f"[ERREUR] Taux de change indisponible : {error}")
        return None
    print(f"[OK] Taux de change du {data['date']} : 1 GBP = {rate} EUR")
    return rate


# --- 2. Nettoyage, enrichissement, agrégation -----------------------------

def clean_sales(sales):
    """Nettoie les ventes brutes."""
    df = sales.copy()

    # RGPD : on supprime tout de suite les noms et prénoms, inutiles pour l'analyse
    df = df.drop(columns=PERSONAL_COLUMNS, errors="ignore")

    # On supprime les lignes en double
    df = df.drop_duplicates()

    # On met les codes au même format : sans espaces, en majuscules
    for column in ["country_code", "channel_code", "book_id"]:
        df[column] = df[column].str.strip().str.upper()
    df["book_name"] = df["book_name"].str.strip()

    # On convertit en bons types (les valeurs invalides deviennent vides)
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["discount_rate"] = pd.to_numeric(df["discount_rate"], errors="coerce").fillna(0)

    # On garde seulement les lignes complètes et cohérentes
    df = df.dropna(subset=["order_id", "order_date", "country_code", "book_name", "quantity"])
    df = df[(df["quantity"] > 0) & (df["discount_rate"].between(0, 1))]
    df["quantity"] = df["quantity"].astype(int)

    print(f"[OK] Nettoyage : {len(sales)} lignes brutes -> {len(df)} lignes propres")
    return df


def enrich_sales(sales, books, countries, rate):
    """Ajoute le prix scrapé de chaque livre, garde les pays connus et calcule le chiffre d'affaires."""
    # Le CSV ne contient pas de prix : on le récupère dans le catalogue scrapé,
    # en reliant le nom du livre (book_name) au titre du site (title)
    prices = books[["title", "price_gbp"]].rename(
        columns={"title": "book_name", "price_gbp": "unit_price_gbp"})
    df = sales.merge(prices, on="book_name", how="left")

    missing = df["unit_price_gbp"].isna().sum()
    if missing > 0:
        print(f"[ATTENTION] {missing} ventes sans prix (livre absent du catalogue) : ignorées")
        df = df.dropna(subset=["unit_price_gbp"])

    # On écarte les ventes dont le pays n'est pas dans le référentiel des pays :
    # sans nom de pays, elles ne peuvent pas entrer dans sales_by_country
    unknown = ~df["country_code"].isin(countries["country_code"])
    if unknown.any():
        codes = sorted(df.loc[unknown, "country_code"].unique())
        print(f"[ATTENTION] {unknown.sum()} ventes écartées, pays absents du référentiel : {codes}")
        df = df[~unknown]

    # Chiffre d'affaires = quantité x prix unitaire x (1 - remise)
    df["revenue_gbp"] = (df["quantity"] * df["unit_price_gbp"] * (1 - df["discount_rate"])).round(2)
    df["revenue_eur"] = (df["revenue_gbp"] * rate).round(2)
    return df


def build_sales_by_country(sales, countries):
    """Agrège les ventes par pays et ajoute le nom du pays."""
    aggregated = sales.groupby("country_code").agg(
        total_orders=("order_id", "nunique"),   # nombre de commandes différentes
        total_quantity=("quantity", "sum"),
        total_revenue_gbp=("revenue_gbp", "sum"),
        total_revenue_eur=("revenue_eur", "sum"),
    ).reset_index()

    # Jointure avec le référentiel pour récupérer le nom du pays
    result = aggregated.merge(countries[["country_code", "country_name"]],
                              on="country_code", how="inner")
    result["total_revenue_gbp"] = result["total_revenue_gbp"].round(2)
    result["total_revenue_eur"] = result["total_revenue_eur"].round(2)

    columns = ["country_code", "country_name", "total_orders", "total_quantity",
               "total_revenue_gbp", "total_revenue_eur"]
    print(f"[OK] Agrégation : {len(result)} pays")
    return result[columns].sort_values("total_revenue_eur", ascending=False)


# --- 3. Chargement de la base finale --------------------------------------

def load_final_db(countries, channels, sales, books, sales_by_country, path=FINAL_DB_PATH):
    """Crée la base finale à partir de schema_final.sql puis la remplit."""
    with open(SCHEMA_PATH, encoding="utf-8") as file:
        schema = file.read()

    connection = sqlite3.connect(path)
    connection.executescript(schema)  # crée les tables vides

    # On donne à chaque livre scrapé son identifiant book_id, repris des ventes
    book_ids = sales[["book_id", "book_name"]].drop_duplicates()
    books = books.merge(book_ids, left_on="title", right_on="book_name", how="left")

    # On n'insère que les colonnes prévues dans le schéma (donc aucun nom/prénom)
    countries.to_sql("countries", connection, if_exists="append", index=False)
    channels.to_sql("channels", connection, if_exists="append", index=False)
    books[["book_id", "title", "price_gbp", "price_eur", "rating", "availability"]].to_sql(
        "books", connection, if_exists="append", index=False)
    sales[["order_id", "order_date", "book_id", "country_code", "channel_code", "quantity",
           "discount_rate", "unit_price_gbp", "revenue_gbp", "revenue_eur"]].to_sql(
        "sales", connection, if_exists="append", index=False)
    sales_by_country.to_sql("sales_by_country", connection, if_exists="append", index=False)

    connection.commit()
    connection.close()
    print(f"[OK] Base finale créée : {path}")


# --- Les trois étapes du pipeline (ETL) ----------------------------------

def extract():
    """Étape 1 : extrait les 4 sources et les range dans un dictionnaire."""
    countries, channels = extract_reference()
    data = {
        "sales_raw": extract_csv(),
        "countries": countries,
        "channels": channels,
        "books": scrape_books(),
        "rate": get_gbp_to_eur_rate(),
    }
    # Sans ces éléments, on ne peut pas calculer les ventes par pays
    # (les prix des livres viennent du scraping)
    missing = [name for name, value in data.items() if value is None]
    if missing:
        print(f"[STOP] Données indispensables manquantes : {missing}")
        sys.exit(1)
    return data


def transform(data):
    """Étape 2 : nettoie, enrichit et agrège les données."""
    rate = data["rate"]
    data["books"]["price_eur"] = (data["books"]["price_gbp"] * rate).round(2)
    sales = clean_sales(data["sales_raw"])
    data["sales"] = enrich_sales(sales, data["books"], data["countries"], rate)
    data["sales_by_country"] = build_sales_by_country(data["sales"], data["countries"])
    print(data["sales_by_country"].to_string(index=False))
    return data


def load(data):
    """Étape 3 : enregistre les données dans la base finale."""
    os.makedirs(os.path.dirname(FINAL_DB_PATH), exist_ok=True)
    load_final_db(data["countries"], data["channels"], data["sales"],
                  data["books"], data["sales_by_country"])


# --- Point d'entrée -------------------------------------------------------

def main():
    print("=== Pipeline BookWorld ===")
    data = extract()
    data = transform(data)
    load(data)
    print("=== Pipeline terminé ===")


if __name__ == "__main__":
    main()
