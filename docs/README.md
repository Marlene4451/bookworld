# BookWorld : pipeline de données des ventes par pays

Projet data qui rassemble les ventes de BookWorld (entreprise fictive de vente de livres en ligne) à partir de quatre sources, produit un indicateur de ventes par pays, le stocke dans une base SQLite et l'expose via une API REST protégée par un token.

Sources utilisées :
- `data/sales_raw.csv` : ventes brutes (non publié sur GitHub car il contient des noms et prénoms, voir RGPD) ;
- `data/bookworld_reference.db` : base SQLite des référentiels (pays) ;
- https://books.toscrape.com/ : catalogue de livres (première page scrapée) ;
- API Frankfurter : taux de change livre sterling (GBP) → euro (EUR).

## 1. Installer les dépendances

Il faut Python 3.10 ou plus récent.

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate     macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Exécuter le pipeline

Placer `sales_raw.csv` (fourni avec l'énoncé, volontairement absent du dépôt) et `bookworld_reference.db` dans le dossier `data/`, puis :

```bash
python pipeline.py
```

Le script :
1. lit le CSV, la base de référence, scrape le site et récupère le taux GBP → EUR ;
2. nettoie les ventes (doublons, valeurs manquantes ou invalides), supprime les noms et prénoms, ajoute le prix scrapé de chaque livre et calcule le chiffre d'affaires (quantité × prix × (1 − remise)) en livres et en euros ;
3. agrège les ventes par pays (`sales_by_country`) ;
4. crée la base finale `data/bookworld_final.db` à partir de `schema_final.sql`.

Si une source indispensable manque (CSV, base de référence, site scrapé ou taux de change), le script affiche un message d'erreur et s'arrête.

## Explorer avec le notebook

```bash
jupyter notebook bookworld_notebook.ipynb
```

Puis menu Run > Run All Cells. Dans **Visual Studio Code** (extensions Python et Jupyter installées), il suffit d'ouvrir le fichier `.ipynb`, de choisir le noyau Python en haut à droite, puis de cliquer sur « Run All ». Le notebook réutilise les fonctions de `pipeline.py` et affiche le résultat de chaque étape.

## 3. Lancer l'API

Le pipeline doit avoir été exécuté avant, pour que la base finale existe.

```bash
# Windows (PowerShell) : $env:API_TOKEN="mon-token-secret"
# macOS / Linux :        export API_TOKEN="mon-token-secret"
python api.py
```

L'API répond sur http://127.0.0.1:5000. Si `API_TOKEN` n'est pas définie, l'API refuse de démarrer et affiche un message d'erreur : il n'existe aucun token par défaut.

Le mode debug de Flask est désactivé (il permettrait d'exécuter du code à distance). Pour le développement local uniquement, on peut l'activer avec `FLASK_DEBUG=1`.

| Méthode | Endpoint | Token | Description |
|---|---|---|---|
| GET | `/health` | non | Indique si l'API fonctionne et si la base finale est accessible (200 ou 503) |
| GET | `/sales-by-country` | oui | Renvoie les ventes agrégées par pays en JSON (401 si token absent ou faux) |

## 4. Utiliser l'authentification

### Token de l'API

Le token est défini dans la variable d'environnement `API_TOKEN` (jamais écrit dans le code ni publié sur GitHub). Chaque appel à `/sales-by-country` doit l'envoyer dans l'en-tête `Authorization` :

```bash
curl http://127.0.0.1:5000/health
curl -H "Authorization: Bearer mon-token-secret" http://127.0.0.1:5000/sales-by-country
```

Exemple de réponse :

```json
[
  {"country_code": "FR", "country_name": "France", "total_orders": 2,
   "total_quantity": 5, "total_revenue_gbp": 33.0, "total_revenue_eur": 39.27}
]
```

### Clé SSH pour GitHub

Pour envoyer le code sur GitHub sans mot de passe :

```bash
ssh-keygen -t ed25519 -C "mon-email"     # crée la clé (Entrée pour les valeurs par défaut)
cat ~/.ssh/id_ed25519.pub                # affiche la clé publique à copier
```

Coller la clé publique dans GitHub > Settings > SSH and GPG keys > New SSH key, puis tester avec `ssh -T git@github.com`. La clé privée (`id_ed25519`, sans `.pub`) ne doit jamais être partagée.

## 5. Fichiers du projet

| Fichier | Rôle |
|---|---|
| `pipeline.py` | Extraction, nettoyage, agrégation et chargement de la base finale |
| `queries.sql` | Requêtes SQL d'extraction utilisées sur la base de référence |
| `schema_final.sql` | Structure de la base finale (tables, clés, relations) |
| `api.py` | API REST Flask avec authentification par token |
| `bookworld_notebook.ipynb` | Notebook qui déroule le pipeline pas à pas, avec contrôles, graphique et test de l'API |
| `docs/` | Rapport final (`rapport_bookworld.docx`), schéma de la base (image et fichier dbdiagram) |
| `requirements.txt` | Bibliothèques Python à installer |
| `data/` | Base de référence ; y placer `sales_raw.csv`. La base finale y est générée (non publiée) |

## RGPD

Les noms et prénoms des clients sont présents dans les ventes brutes mais ne servent pas à l'indicateur de ventes par pays. Ils sont supprimés dès le nettoyage et n'existent dans aucune table de la base finale (principe de minimisation des données). Pour la même raison, le fichier brut `sales_raw.csv` n'est pas publié dans ce dépôt (exclu par `.gitignore`).
