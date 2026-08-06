---
title: GeoDashboard
emoji: 🗺️
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
license: mit
---

# GeoDashboard

Portfolio interactif de visualisations géospatiales développées en Python, Jupyter et Voilà.

## Applications

| # | Fichier | Titre |
|---|---------|-------|
| 01 | app_01_velos.ipynb | Vélo le plus proche |
| 02 | app_02_geocodage.ipynb | Géocodeur |
| 03 | app_03_communes.ipynb | Recherche de commune |
| 04 | app_04_points_polygones.ipynb | Analyse pts / polygones |
| 05 | app_05_statistiques.ipynb | Statistiques communales |
| 06 | app_06_bassin_versant.ipynb | Bassin versant |
| 07 | app_07_visualisation_s2.ipynb | Visualisation Sentinel-2 |
| 08 | app_08_ndvi.ipynb | Indice NDVI |
| 09 | app_09_ndvi_temporel.ipynb | NDVI temporel |
| 10 | app_10_accessibilite.ipynb | Accessibilité OSMnx |

## Technologies

- **Python 3.11** · **Jupyter** · **Voilà** — application web depuis notebooks
- **ipyleaflet / leafmap** — cartographie interactive
- **geopandas / rasterio** — analyse spatiale et raster
- **OSMnx** — réseau routier et accessibilité
- **ipywidgets** — interface utilisateur

## Déploiement

Application déployée via Docker sur Hugging Face Spaces.  
L'entrée principale est `portail.ipynb` — le portail charge chaque app dans un iframe sur la même page.

> Point d'entrée : `/voila/render/portail.ipynb`
