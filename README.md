# Village surprise

Tire au sort une commune de France selon tes envies (mer, montagne, forêt, lac, rivière, château, ski, vignobles, gare, fromage AOP, vin AOC, charcuterie), avec des idées selon la saison. La fiche du village affiche la carte, les photos Panoramax, les webcams, la météo, le temps de trajet et son budget, les spécialités du terroir, les monuments historiques, les activités et les hébergements autour.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `index.html` | le site (une seule page) |
| `data/communes.json` | les 34 746 communes avec leurs critères pré-calculés |
| `data/terroir/` | les appellations AOP/IGP de chaque commune, un fichier par département (INAO) |
| `data/mh/` | les monuments historiques géolocalisés, un fichier par carré de 0,5° (base Mérimée) |
| `scripts/build_communes.py` | fabrique `data/communes.json` (OpenStreetMap, IGN) |
| `scripts/build_extras.py` | fabrique `data/terroir/` et `data/mh/`, et ajoute les critères de terroir |
| `scripts/village_du_vendredi.py` | tire le village du vendredi et l'envoie |
| `.github/workflows/update-data.yml` | relance les deux scripts de données le 2 de chaque mois |
| `.github/workflows/village-du-vendredi.yml` | envoie le village du vendredi, chaque vendredi matin |

## Mise en ligne

1. Mets ces fichiers à la racine du dépôt (en gardant les dossiers).
2. Settings → Pages → Source : *Deploy from a branch*, branche `main`, dossier `/ (root)`.
3. Settings → Actions → General → Workflow permissions : coche *Read and write permissions* (pour que la mise à jour mensuelle puisse enregistrer le fichier).

Pour relancer la mise à jour à la main : onglet **Actions** → *Mise à jour des communes* → **Run workflow**.

## Village du vendredi

Chaque vendredi matin, un village de saison t'arrive sur ton téléphone avec la météo du week-end. Choisis un des deux envois, dans **Settings → Secrets and variables → Actions** :

- **ntfy** (le plus simple, sans compte) : installe l'appli ntfy, abonne-toi à un nom de sujet difficile à deviner (par exemple `village-surprise-k7f2q9`), puis crée le secret `NTFY_TOPIC` avec ce nom.
- **Telegram** : crée un bot avec @BotFather, puis les secrets `TELEGRAM_TOKEN` et `TELEGRAM_CHAT_ID`.

Variables facultatives (onglet *Variables*) : `VDV_ORIGIN` = `47.9978,2.7333` (ton point de départ), `VDV_MAX_KM` = `250`, `VDV_POP_MAX` = `2000`, `SITE_URL` si ton site n'est pas à l'adresse GitHub Pages par défaut.

Pour tester tout de suite : onglet **Actions** → *Village du vendredi* → **Run workflow**.

## Webcams

Sans réglage, le site montre les webcams référencées sur OpenStreetMap et un lien de recherche. Pour afficher les images en direct, crée une clé gratuite sur https://api.windy.com/keys (produit *Webcams*) et colle-la dans `WINDY_KEY`, en haut du script de `index.html`. La clé sera visible dans le code de la page : c'est normal pour une clé gratuite de ce type.

## Tester sur ton ordinateur

Le site lit `data/communes.json`, ce qu'un navigateur refuse sur un fichier ouvert par double-clic. Lance plutôt, dans le dossier :

```
python -m http.server
```

puis ouvre http://localhost:8000.

## Critères (distance depuis la mairie de la commune)

mer ≤ 3 km (≤ 15 km si combinée avec montagne) · montagne : mairie à 600 m d'altitude ou plus · forêt ≤ 2 km · lac ≤ 5 km · rivière ≤ 2 km · château, fort ou abbaye classé monument historique ou référencé sur Wikidata ≤ 3 km · domaine skiable ≤ 15 km · vignes ≤ 2 km (au moins 5 parcelles) · gare ≤ 5 km.

Fromage AOP, vin AOC et charcuterie : la commune fait partie de l'aire officielle d'une appellation (INAO).

Les seuils se changent dans `CRIT` en haut de `scripts/build_communes.py`.

## Données

Communes : API Découpage administratif (geo.api.gouv.fr). Altitudes, fonds de carte, itinéraires : IGN Géoplateforme. Paysages et activités : © contributeurs OpenStreetMap (Overpass). Photos : Panoramax. Météo : Open-Meteo. Appellations : INAO. Monuments : base Mérimée (ministère de la Culture). Prix des carburants : data.economie.gouv.fr. Webcams : Windy. Résumés : Wikipédia.
