-- =====================================================================
-- Requêtes SQL du projet BookWorld
-- Base de référence bookworld_reference.db : tables countries, channels,
-- category_rules. Les requêtes A1 et A2 sont celles écrites dans pipeline.py.
-- =====================================================================


-- ---------------------------------------------------------------------
-- A. Extraction depuis la base de référence (bookworld_reference.db)
-- ---------------------------------------------------------------------

-- 1. Requête avec filtre : canaux de vente actifs
--    Seuls les canaux actifs (is_active = 1) sont gardés : le canal
--    "Affiliate Network" (AFF), inactif, est écarté. La requête apporte le nom
--    et le groupe (Owned / Partner) des codes WEB, APP, MKT du CSV.
--    pipeline.py : QUERY_CHANNELS
SELECT channel_code, channel_name, channel_group
FROM channels
WHERE is_active = 1
ORDER BY channel_code;

-- 2. Requête d'enrichissement : nom de chaque pays
--    Le CSV ne contient que le code pays (ex : "FR"). Cette correspondance
--    code -> nom permet d'ajouter country_name dans sales_by_country.
--    Les pays inactifs (Portugal, Canada) sont gardés volontairement :
--    les ventes passées au Portugal ont bien eu lieu et doivent être comptées.
--    pipeline.py : QUERY_COUNTRIES
SELECT country_code, country_name, region, is_active
FROM countries
ORDER BY country_code;

-- 3. Contrôle : les Pays-Bas (NL), présents dans le CSV, existent-ils
--    dans le référentiel ? Résultat vide : non. Leurs ventes sont donc
--    écartées par le pipeline (pas de nom de pays possible).
SELECT country_code FROM countries WHERE country_code = 'NL';


-- ---------------------------------------------------------------------
-- B. Lecture de la base finale (bookworld_final.db)
-- ---------------------------------------------------------------------

-- 4. Requête utilisée par l'API (GET /sales-by-country)
SELECT *
FROM sales_by_country
ORDER BY total_revenue_eur DESC;

-- 5. Vérification : l'agrégation recalculée en SQL depuis la table sales
--    doit donner les mêmes totaux que la table sales_by_country.
SELECT
    s.country_code,
    c.country_name,
    COUNT(DISTINCT s.order_id)      AS total_orders,
    SUM(s.quantity)                 AS total_quantity,
    ROUND(SUM(s.revenue_gbp), 2)    AS total_revenue_gbp,
    ROUND(SUM(s.revenue_eur), 2)    AS total_revenue_eur
FROM sales AS s
JOIN countries AS c ON c.country_code = s.country_code
GROUP BY s.country_code, c.country_name
ORDER BY total_revenue_eur DESC;
