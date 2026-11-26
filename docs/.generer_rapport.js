const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, HeadingLevel, ImageRun, Table, TableRow, TableCell,
  WidthType, ShadingType, LevelFormat, AlignmentType, BorderStyle } = require("docx");

const F = "Arial";
const TODO = (t) => new TextRun({ text: t, highlight: "yellow" });
const p = (...runs) => new Paragraph({ spacing: { after: 120 }, children: runs.map(r => typeof r === "string" ? new TextRun(r) : r) });
const b = (t) => new TextRun({ text: t, bold: true });
const code = (t) => new TextRun({ text: t, font: F });
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const li = (...runs) => new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 60 },
  children: runs.map(r => typeof r === "string" ? new TextRun(r) : r) });
const codeBlock = (lines) => lines.map((l, i) => new Paragraph({
  shading: { type: ShadingType.CLEAR, fill: "F2F2F2" }, spacing: { after: i === lines.length - 1 ? 160 : 0 },
  children: [code(l || " ")] }));

const W = 9026; // largeur utile A4 avec marges de 2,54 cm
function table(rows, widths) {
  const border = { style: BorderStyle.SINGLE, size: 4, color: "999999" };
  const borders = { top: border, bottom: border, left: border, right: border };
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: widths,
    rows: rows.map((r, ri) => new TableRow({ tableHeader: ri === 0, children: r.map((c, ci) => new TableCell({
      borders, width: { size: widths[ci], type: WidthType.DXA },
      shading: ri === 0 ? { type: ShadingType.CLEAR, fill: "DCE3EE" } : undefined,
      margins: { top: 60, bottom: 60, left: 100, right: 100 },
      children: [new Paragraph({ children: [new TextRun({ text: c, bold: ri === 0 })] })] })) })) });
}

const children = [
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("Projet BookWorld : pipeline de données des ventes par pays")] }),
  p(TODO("[Prénom Nom]"), " · Rapport final individuel · ", TODO("[date]"), " · Dépôt GitHub : ", TODO("[lien]")),

  h1("1. Contexte du projet"),
  p("BookWorld est une entreprise fictive de vente de livres en ligne qui souhaite mieux piloter son activité à l'international. Ses données sont dispersées entre plusieurs sources. L'objectif du projet est de construire un pipeline qui collecte ces données, produit un jeu de données propre des ventes par pays, le stocke dans une base SQL finale et l'expose via une API REST."),

  h1("2. Sources utilisées"),
  table([
    ["Source", "Contenu", "Méthode"],
    ["sales_raw.csv", "240 ventes : commande, date, livre, pays, canal, quantité, remise, nom et prénom du client (pas de prix)", "Lecture avec pandas"],
    ["bookworld_reference.db", "Référentiels : countries (10 pays), channels (4 canaux), category_rules (10 catégories)", "Requêtes SQL (sqlite3)"],
    ["books.toscrape.com", "Catalogue : titre, prix en £, note, disponibilité", "Scraping de la 1re page (requests, BeautifulSoup)"],
    ["API Frankfurter", "Taux de change GBP → EUR du jour", "Appel HTTP, réponse JSON"],
  ], [2300, 3926, 2800]),
  p(""),

  h1("3. Logique d'extraction"),
  p("Le fichier pipeline.py suit les trois étapes d'un ETL, chacune dans sa fonction : extract() appelle une fonction par source et range les données dans un dictionnaire, transform() les nettoie et les agrège, load() remplit la base finale. La fonction main() les enchaîne et sert de point d'entrée (", code("python pipeline.py"), ")."),
  li(b("CSV : "), "lecture avec pd.read_csv. Si le fichier est absent, un message d'erreur est affiché."),
  li(b("SQLite : "), "connexion en lecture seule puis exécution des requêtes de queries.sql."),
  li(b("Scraping : "), "chaque livre de la page est dans une balise article.product_pod. J'en extrais le titre, le prix (converti en nombre), la note (écrite en lettres, convertie en chiffre de 1 à 5) et la disponibilité."),
  li(b("API Frankfurter : "), "appel de https://api.frankfurter.dev/v1/latest?from=GBP&to=EUR, puis lecture du taux dans le JSON (1 GBP = 1,1947 EUR au 24/11/2026)."),
  p(b("Gestion des erreurs : "), "chaque appel réseau a un délai maximum de 10 secondes et les erreurs sont interceptées (try / except). Si l'une des quatre sources manque, le pipeline s'arrête avec un message clair, car l'indicateur ne peut pas être calculé : le CSV ne contenant pas de prix, le scraping est lui aussi indispensable."),

  h1("4. Requêtes SQL"),
  p("Les requêtes sont écrites dans pipeline.py puis regroupées dans queries.sql. Les deux principales portent sur la base de référence :"),
  p(b("Requête avec filtre : "), "récupère uniquement les canaux de vente actifs. Le canal Affiliate Network (AFF), inactif, est écarté. Elle apporte le nom et le groupe (Owned ou Partner) des codes WEB, APP et MKT présents dans le CSV."),
  ...codeBlock(["SELECT channel_code, channel_name, channel_group", "FROM channels", "WHERE is_active = 1", "ORDER BY channel_code;"]),
  p(b("Requête d'enrichissement : "), "fournit le nom de chaque pays à partir de son code, pour l'ajouter à sales_by_country. J'ai choisi de ne pas filtrer sur is_active : le Portugal est marqué inactif, mais ses 20 ventes ont bien eu lieu et doivent être comptées dans le chiffre d'affaires."),
  ...codeBlock(["SELECT country_code, country_name, region, is_active", "FROM countries", "ORDER BY country_code;"]),
  h1("5. Nettoyage et agrégation"),
  p("Le nettoyage reste volontairement simple et lisible :"),
  li("suppression des colonnes customer_first_name et customer_last_name dès le début (voir partie RGPD) ;"),
  li("suppression des lignes en double ;"),
  li("codes (pays, canal, livre) mis au même format : sans espaces, en majuscules ;"),
  li("conversion des dates, quantités et remises dans le bon type, les valeurs invalides devenant vides ;"),
  li("suppression des lignes incomplètes, des quantités nulles ou négatives et des remises hors de 0 à 1."),
  p("Ces contrôles n'ont écarté aucune des 240 lignes : il n'y avait ni doublon, ni valeur manquante, ni valeur incohérente. Ils restent utiles si le fichier change. En revanche, 19 ventes concernent les Pays-Bas (NL), un pays absent du référentiel (une requête de contrôle dans queries.sql le confirme). Sans nom de pays, elles ne peuvent pas entrer dans sales_by_country : je les ai écartées, et le script affiche un avertissement. Il reste 221 ventes sur 7 pays."),
  p(b("Enrichissement : "), "le CSV ne contient pas de prix. J'ai donc relié chaque vente au catalogue scrapé en comparant le nom du livre (book_name) au titre du site : les 20 livres vendus sont exactement les 20 livres de la première page. Le chiffre d'affaires de chaque vente est ensuite calculé ainsi : quantité × prix unitaire en £ × (1 − remise). Il est converti en euros avec le taux Frankfurter, puis le nom du pays est ajouté par jointure avec le référentiel."),
  p(b("Agrégation sales_by_country : "), "les ventes sont regroupées par pays. total_orders compte les commandes distinctes, total_quantity additionne les quantités, total_revenue_gbp et total_revenue_eur additionnent le chiffre d'affaires."),
  table([
    ["Pays", "Commandes", "Quantité", "CA (£)", "CA (€)"],
    ["DE · Germany", "40", "110", "4 014,70", "4 796,36"],
    ["FR · France", "56", "130", "3 979,22", "4 753,93"],
    ["BE · Belgium", "30", "81", "2 682,29", "3 204,55"],
    ["ES · Spain", "28", "64", "1 992,24", "2 380,12"],
    ["PT · Portugal", "20", "60", "1 985,01", "2 371,48"],
    ["IE · Ireland", "19", "46", "1 854,44", "2 215,51"],
    ["IT · Italy", "28", "57", "1 781,22", "2 128,02"],
  ], [2626, 1700, 1300, 1700, 1700]),
  new Paragraph({ spacing: { before: 60, after: 160 }, children: [new TextRun({ text: "Tableau : sales_by_country, taux du 24/11/2026.", italics: true })] }),

  h1("6. Schéma de la base finale"),
  p("La base finale bookworld_final.db est créée par schema_final.sql et contient cinq tables. La table sales est reliée à trois référentiels : countries, channels et books (plusieurs ventes pour un même pays, canal ou livre). La table sales_by_country contient une ligne par pays, reliée à countries. La table books stocke le catalogue scrapé : chaque livre y reçoit le book_id du fichier de ventes, ce qui relie sales à books (plusieurs ventes pour un livre)."),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new ImageRun({ type: "png",
    data: fs.readFileSync("/mnt/project-files/bookworld/docs/schema_dbdiagram.png"),
    transformation: { width: 480, height: 402 } })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 }, children: [new TextRun({ text: "Figure 1 : schéma de la base finale, réalisé avec dbdiagram.io", italics: true })] }),

  h1("7. Point RGPD"),
  p("Le fichier de ventes brutes contient les noms et prénoms des clients, qui sont des données personnelles au sens du RGPD. Or l'usage final de la base est un indicateur agrégé par pays : ces informations n'y servent à rien."),
  p("J'applique donc le principe de minimisation des données (article 5 du RGPD) : on ne conserve que les données nécessaires à la finalité du traitement. Les colonnes customer_first_name et customer_last_name sont supprimées dès le nettoyage et n'existent dans aucune table de la base finale. Cela réduit aussi le risque en cas de fuite de la base ou de l'API, puisqu'aucune personne ne peut être identifiée directement."),

  h1("8. API et authentification"),
  p("L'API, développée avec Flask dans api.py, lit la base finale. Elle se lance avec ", code("python api.py"), " et répond sur http://127.0.0.1:5000."),
  table([
    ["Endpoint", "Token", "Réponse"],
    ["GET /health", "Non", "200 {\"status\": \"ok\"} si l'API et la base fonctionnent, sinon 503"],
    ["GET /sales-by-country", "Oui", "200 : liste JSON des ventes par pays, triée par chiffre d'affaires ; 401 si token absent ou faux"],
  ], [2500, 1000, 5526]),
  p(""),
  p(b("Authentification : "), "le client envoie l'en-tête ", code("Authorization: Bearer <token>"), ". Le token attendu est lu dans la variable d'environnement API_TOKEN : il n'est jamais écrit dans le code ni publié sur GitHub."),
  ...codeBlock(["curl -H \"Authorization: Bearer mon-token\" http://127.0.0.1:5000/sales-by-country"]),

  h1("9. Limites et améliorations possibles"),
  li(b("Taux de change : "), "un seul taux, celui du jour, est appliqué à toutes les ventes. Il serait plus juste d'utiliser le taux de la date de chaque commande (l'API Frankfurter propose l'historique)."),
  li(b("Scraping : "), "seule la première page est récupérée (20 livres) et le script dépend de la structure HTML du site. Le lien entre ventes et prix se fait sur le titre exact : une faute de frappe dans un titre ferait perdre la vente (le script le signale)."),
  li(b("Pays manquant : "), "les ventes aux Pays-Bas sont exclues car le pays n'est pas dans le référentiel. Il faudrait l'y ajouter pour les compter."),
  li(b("Prix : "), "le prix utilisé est celui affiché aujourd'hui sur le site, pas celui payé au moment de la vente."),
  li(b("Sécurité : "), "un token unique et fixe est simple mais limité ; on pourrait utiliser des tokens par utilisateur avec expiration (JWT) et passer l'API en HTTPS."),
  li(b("Industrialisation : "), "ajouter des tests automatiques, des logs, et planifier l'exécution du pipeline."),
  li(b("Visualisation : "), "un tableau de bord Power BI branché sur la base finale permet de présenter les ventes par pays."),
];

const doc = new Document({
  styles: {
    default: { document: { run: { font: F, size: 24 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", run: { font: F, size: 24, bold: true, color: "2B4C7E" }, paragraph: { spacing: { before: 0, after: 120 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: F, size: 24, bold: true, color: "2B4C7E" }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 0 } },
    ],
  },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] }] },
  sections: [{ properties: { page: { margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } }, children }],
});
Packer.toBuffer(doc).then(buf => fs.writeFileSync("/mnt/project-files/bookworld/docs/rapport_bookworld_brouillon.docx", buf));
