-- =====================================================================
-- Base finale BookWorld (fichier : data/bookworld_final.db)
-- Créée et alimentée par pipeline.py
--
-- RGPD : les noms et prénoms des clients présents dans sales_raw.csv
-- ne sont PAS conservés. Aucune table ne contient de donnée permettant
-- d'identifier directement une personne.
-- =====================================================================

-- On repart d'une base propre à chaque exécution du pipeline
DROP TABLE IF EXISTS sales_by_country;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS countries;
DROP TABLE IF EXISTS channels;

-- Référentiel des pays (vient de la base SQLite bookworld_reference.db)
CREATE TABLE countries (
    country_code TEXT PRIMARY KEY,
    country_name TEXT NOT NULL,
    region       TEXT,
    is_active    INTEGER
);

-- Référentiel des canaux de vente (vient de bookworld_reference.db)
CREATE TABLE channels (
    channel_code  TEXT PRIMARY KEY,
    channel_name  TEXT NOT NULL,
    channel_group TEXT
);

-- Catalogue scrapé sur la première page de books.toscrape.com
-- book_id est repris du fichier de ventes (correspondance par le titre)
CREATE TABLE books (
    book_id      TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    price_gbp    REAL NOT NULL,
    price_eur    REAL NOT NULL,
    rating       INTEGER,
    availability TEXT
);

-- Ventes nettoyées, une ligne par commande, sans nom ni prénom
CREATE TABLE sales (
    order_id       TEXT    PRIMARY KEY,
    order_date     TEXT    NOT NULL,
    book_id        TEXT    NOT NULL,
    country_code   TEXT    NOT NULL,
    channel_code   TEXT,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    discount_rate  REAL    NOT NULL DEFAULT 0,
    unit_price_gbp REAL    NOT NULL,
    revenue_gbp    REAL    NOT NULL,
    revenue_eur    REAL    NOT NULL,
    FOREIGN KEY (book_id)      REFERENCES books (book_id),
    FOREIGN KEY (channel_code) REFERENCES channels (channel_code),
    FOREIGN KEY (country_code) REFERENCES countries (country_code)
);

-- Indicateur métier exposé par l'API : ventes agrégées par pays
CREATE TABLE sales_by_country (
    country_code      TEXT PRIMARY KEY,
    country_name      TEXT    NOT NULL,
    total_orders      INTEGER NOT NULL,
    total_quantity    INTEGER NOT NULL,
    total_revenue_gbp REAL    NOT NULL,
    total_revenue_eur REAL    NOT NULL,
    FOREIGN KEY (country_code) REFERENCES countries (country_code)
);
