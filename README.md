# Village surprise

Tire au sort une commune de France selon tes envies (mer, montagne, forêt, lac, rivière, château, ski, vignobles, gare), puis affiche la carte, les photos Panoramax, la météo, le temps de trajet, les activités et les hébergements autour.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `index.html` | le site (une seule page) |
| `data/communes.json` | les ~34 900 communes avec leurs critères pré-calculés |
| `scripts/build_communes.py` | le script qui fabrique `data/communes.json` |
| `.github/workflows/update-data.yml` | relance le script le 2 de chaque mois |

## Mise en ligne

1. Mets ces fichiers à la racine du dépôt (en gardant les dossiers).
2. Settings → Pages → Source : *Deploy from a branch*, branche `main`, dossier `/ (root)`.
3. Settings → Actions → General → Workflow permissions : coche *Read and write permissions* (pour que la mise à jour mensuelle puisse enregistrer le fichier).

Pour relancer la mise à jour à la main : onglet **Actions** → *Mise à jour des communes* → **Run workflow**.

## Tester sur ton ordinateur

Le site lit `data/communes.json`, ce qu'un navigateur refuse sur un fichier ouvert par double-clic. Lance plutôt, dans le dossier :

```
python -m http.server
```

puis ouvre http://localhost:8000.

## Critères (distance depuis la mairie de la commune)

mer ≤ 3 km (≤ 15 km si combinée avec montagne) · montagne : mairie à 600 m d'altitude ou plus · forêt ≤ 2 km · lac ≤ 5 km · rivière ≤ 2 km · château, fort ou abbaye classé monument historique ou référencé sur Wikidata ≤ 3 km · domaine skiable ≤ 15 km · vignes ≤ 2 km (au moins 5 parcelles) · gare ≤ 5 km.

Les seuils se changent dans `CRIT` en haut de `scripts/build_communes.py`.

## Données

Communes : API Découpage administratif (geo.api.gouv.fr). Altitudes, fonds de carte, itinéraires : IGN Géoplateforme. Paysages et activités : © contributeurs OpenStreetMap (Overpass). Photos : Panoramax. Météo : Open-Meteo. Résumés : Wikipédia.
