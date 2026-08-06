"""Fonctions géospatiales génériques utilisées par les notebooks GeoDashboard.

Ce module regroupe les utilitaires bas-niveau autour de GeoPandas, Shapely
et les API géographiques françaises (geo.api.gouv.fr, API Vélov', etc.).
Il est importé par les notebooks app_01 (vélos), app_02 (géocodage) et
app_03 (communes).

Dépendances : geopandas, pandas, shapely, requests.
"""

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
import requests
import math


def buffer_gdf(gdf_user, dist_buffer):
    """Crée un buffer métrique autour des entités d'un GeoDataFrame.

    La projection est temporairement basculée en Lambert 93 (EPSG:2154) pour
    que la distance soit interprétée en mètres, puis restituée dans le CRS
    d'origine du GeoDataFrame.

    Args:
        gdf_user (GeoDataFrame): GeoDataFrame source (n'importe quel CRS).
        dist_buffer (int | float): Distance du buffer en mètres.

    Returns:
        GeoDataFrame: Nouveau GeoDataFrame avec les géométries dilatées,
        dans le CRS original de ``gdf_user``.

    Example:
        >>> gdf_zone = buffer_gdf(gdf_point_utilisateur, dist_buffer=300)
        >>> # les géométries sont maintenant des polygones circulaires de 300 m
    """
    crs_source = gdf_user.crs
    gdf_2154 = gdf_user.to_crs("EPSG:2154").copy()
    gdf_2154.geometry = gdf_2154.geometry.buffer(dist_buffer)
    gdf_buffer_4326 = gdf_2154.to_crs(crs_source)
    return gdf_buffer_4326


def dist_euclidienne(a, b):
    """Calcule la distance euclidienne entre deux points 2D.

    Args:
        a (list): Coordonnées du point A [x, y].
        b (list): Coordonnées du point B [x, y].

    Returns:
        float: Distance entre A et B (dans l'unité des coordonnées).
    """
    # ── OPTIMISATION 3 : math.hypot remplace math.sqrt(dx²+dy²) ──
    # Équivalent mathématique, mais plus lisible et légèrement plus précis
    # (math.hypot gère les débordements numériques en interne).
    return math.hypot(b[0] - a[0], b[1] - a[1])


def get_data(url):
    """Récuperer les données d'une API en entrant l'url"""
    # ── OPTIMISATION 2 : timeout + vérification du statut HTTP ──
    # timeout=10 : évite de bloquer indéfiniment si le serveur ne répond pas.
    # raise_for_status() lève une exception explicite si le serveur renvoie
    # une erreur (ex : 404 Not Found, 503 Service Unavailable) au lieu de
    # planter silencieusement plus loin lors du .json().
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()


def reprojeter(gdf, code_epsg):
    """Reprojette un GeoDataFrame dans le système de coordonnées indiqué.

    Args:
        gdf (GeoDataFrame): GeoDataFrame source à reprojeter.
        code_epsg (int): Code EPSG cible (ex : 2154 pour Lambert 93).

    Returns:
        GeoDataFrame: GeoDataFrame reprojeté dans le CRS cible.

    Example:
        >>> gdf_m = reprojeter(gdf_stations, 2154)
        >>> # les coordonnées sont maintenant en mètres
    """
    return gdf.to_crs(f"EPSG:{code_epsg}")


def lire_csv(path, separateur):
    """Lit un fichier .csv avec Pandas
    Args:
        path (str): Chemin vers le fichier .csv
        separateur (str): Séparateur de colonnes (ex : ';' ou ',')

    Returns:
        DataFrame: Contenu du fichier csv
    """
    # ── OPTIMISATION 5 : suppression de header="infer" ──
    # "infer" est la valeur par défaut de pandas.read_csv, inutile de le passer.
    return pd.read_csv(path, sep=separateur)


def supprimer_colonnes_gdf(gdf, *args):
    """Supprime une ou plusieurs colonnes d'un GeoDataFrame.

    Args:
        gdf (GeoDataFrame): Le GeoDataFrame source.
        *args (str): Noms des colonnes à supprimer (autant que nécessaire).

    Returns:
        GeoDataFrame: Nouveau GeoDataFrame sans les colonnes indiquées.

    Example:
        >>> gdf_propre = supprimer_colonnes_gdf(gdf, "status", "address")
    """
    return gdf.drop(columns=list(args), errors="ignore")


def convertir_df_gdf_points(dataframe, lng, lat):
    """Convertit un DataFrame en GeoDataFrame de points à partir de colonnes de coordonnées.

    Args:
        dataframe (DataFrame): Source de données tabulaires (ex : issu de ``lire_csv``).
        lng (Series | array-like): Colonne ou tableau des longitudes (x).
        lat (Series | array-like): Colonne ou tableau des latitudes (y).

    Returns:
        GeoDataFrame: GeoDataFrame avec une colonne ``geometry`` de type Point.
        **Attention** : aucun CRS n'est défini — pensez à appeler ``.set_crs("EPSG:4326")``.

    Example:
        >>> df = lire_csv("stations.csv", ";")
        >>> gdf = convertir_df_gdf_points(df, df["lng"], df["lat"])
        >>> gdf = gdf.set_crs("EPSG:4326")
    """
    return gpd.GeoDataFrame(dataframe, geometry=gpd.points_from_xy(lng, lat))


def lire_geojson(path):
    """Lit un fichier GeoJSON (.json / .geojson) et retourne un GeoDataFrame.

    Args:
        path (str): Chemin vers le fichier .json ou .geojson

    Returns:
        GeoDataFrame: Contenu du fichier GeoJSON
    """
    return gpd.read_file(path, encoding="utf-8")


def lire_shp(path, encoding="utf-8"):
    """Lit un fichier Shapefile (.shp) et retourne un GeoDataFrame.

    Args:
        path (str): Chemin vers le fichier .shp
        encoding (str): Encodage du fichier (défaut : utf-8)

    Returns:
        GeoDataFrame: Contenu du shapefile
    """
    return gpd.read_file(path, encoding=encoding)


def filtrer_entite(data, cle, valeur):
    """Filtre les lignes d'un DataFrame ou GeoDataFrame selon une égalité stricte.

    Args:
        data (DataFrame | GeoDataFrame): Données à filtrer.
        cle (str): Nom de la colonne servant de critère.
        valeur: Valeur recherchée dans la colonne ``cle``.

    Returns:
        DataFrame | GeoDataFrame: Sous-ensemble des lignes dont ``data[cle] == valeur``.

    Example:
        >>> gdf_lyon = filtrer_entite(gdf_communes, "nom", "Lyon")
    """
    return data[data[cle] == valeur]


def filtrer_par_polygone(gdf, polygone):
    """Retourne les entités d'un GeoDataFrame dont la géométrie intersecte un polygone.

    Gère automatiquement les différences de CRS entre les deux couches
    en reprojetant le polygone dans le système de coordonnées de gdf.

    Args:
        gdf (GeoDataFrame): Couche d'entités à filtrer (ex : stations)
        polygone (GeoDataFrame): Couche polygone servant de masque (ex : arrond_1)

    Returns:
        GeoDataFrame: Sous-ensemble de gdf dont les géométries intersectent le polygone
    """
    # Reprojection du polygone si les CRS sont différents (inchangé)
    if polygone.crs != gdf.crs:
        polygone = polygone.to_crs(gdf.crs)

    # ── OPTIMISATION 6 : .clip() remplace unary_union + .intersects() ──
    # Avant : on calculait manuellement unary_union pour fusionner les géométries
    # du polygone, puis on filtrait ligne par ligne avec .intersects().
    # .clip() fait la même chose en une seule méthode GeoPandas, plus lisible
    # et plus efficace car elle utilise l'index spatial en interne.
    return gdf.clip(polygone)


def convertir_geojson(data):
    """Convertit un dictionnaire de stations issu de get_data() en GeoDataFrame.

    Parcourt la liste des stations stockée sous la clé ``'values'`` du
    dictionnaire retourné par :func:`~modules.stations.get_data`, construit
    une FeatureCollection GeoJSON en mémoire, puis la charge dans un
    GeoDataFrame GeoPandas prêt à être affiché avec ``.plot()``.

    Chaque station devient un point dont :

    - la **géométrie** est définie par les champs ``'lng'`` (longitude) et
      ``'lat'`` (latitude) de la station ;
    - les **propriétés** conservent l'ensemble des attributs originaux de la
      station (nom, statut, vélos disponibles, etc.).

    Args:
        data (dict): Dictionnaire retourné par ``get_data()``.  Doit contenir
            une clé ``'values'`` dont la valeur est une liste de dictionnaires,
            chacun possédant au minimum les champs ``'lat'`` et ``'lng'``.

    Returns:
        geopandas.GeoDataFrame: GeoDataFrame en projection **WGS 84
        (EPSG:4326)** avec :

        - une colonne ``geometry`` de type ``Point`` (longitude, latitude) ;
        - une colonne par attribut présent dans chaque station.

    Raises:
        KeyError: Si la clé ``'values'`` est absente de *data*.
        KeyError: Si une station ne possède pas les champs ``'lat'`` ou
            ``'lng'``.

    Example:
        >>> from modules.stations import get_data
        >>> from modules.geo_utils import convertir_geojson
        >>> URL = "https://example.com/api/stations.json"
        >>> data = get_data(URL)
        >>> gdf = convertir_geojson(data)
        >>> gdf.plot(color="orange", edgecolor="black")
    """
    features = []
    for station in data["values"]:
        geometry = {
            "type": "Point",
            "coordinates": [station["lng"], station["lat"]],
        }
        feature = {
            "type": "Feature",
            "geometry": geometry,
            "properties": station,
        }
        features.append(feature)

    geojson_dict = {
        "type": "FeatureCollection",
        "features": features,
    }

    gdf = gpd.GeoDataFrame.from_features(geojson_dict["features"], crs="EPSG:4326")
    return gdf


def resultats_vers_gdf(resultats, crs="EPSG:4326"):
    """Convertit une liste de résultats de buffer en GeoDataFrame.

    Transforme en mémoire la liste retournée par
    :func:`~modules.stations.renvoi_stations_buffer` en GeoDataFrame
    GeoPandas prêt à être affiché avec ``.plot()``, sans écrire de fichier
    intermédiaire.

    Chaque élément de *resultats* devient un point dont :

    - la **géométrie** est définie par les champs ``'lng'`` et ``'lat'``
      de la station ;
    - les **propriétés** conservent tous les attributs originaux de la
      station ainsi qu'une colonne ``'distance_user'`` issue du champ
      ``'distance'`` de l'élément.

    Args:
        resultats (list): Liste de dictionnaires retournée par
            ``renvoi_stations_buffer()``. Chaque élément doit contenir
            les clés ``'station'`` (dict avec ``'lat'``, ``'lng'`` et
            autres attributs) et ``'distance'`` (float).
        crs (str): Système de coordonnées (défaut : ``'EPSG:4326'`` / WGS 84).

    Returns:
        geopandas.GeoDataFrame: GeoDataFrame avec une colonne ``geometry``
        de type ``Point`` et une colonne ``distance_user`` en plus des
        attributs de chaque station.

    Example:
        >>> resultats = renvoi_stations_buffer(data, user_point, 0.15, 10)
        >>> gdf_resultats = resultats_vers_gdf(resultats)
        >>> gdf_resultats.plot(ax=ax, color="red", edgecolor="black")
    """
    features = []
    for element in resultats:
        station = element["station"]
        properties = station.copy()
        properties["distance_user"] = element["distance"]
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [station["lng"], station["lat"]],
            },
            "properties": properties,
        }
        features.append(feature)

    return gpd.GeoDataFrame.from_features(features, crs=crs)


def point_vers_gdf(point, label="user", crs="EPSG:4326"):
    """Convertit un dictionnaire {lat, lng} en GeoDataFrame à un seul point.

    Args:
        point (dict): Dictionnaire avec les clés ``'lat'`` et ``'lng'``.
        label (str): Valeur de la colonne ``'label'`` (défaut : ``'user'``).
        crs (str): Système de coordonnées (défaut : ``'EPSG:4326'`` / WGS 84).

    Returns:
        GeoDataFrame: GeoDataFrame à une ligne avec les colonnes ``'label'``
        et ``'geometry'`` (Point longitude/latitude).

    Example:
        >>> user_point = {"lat": 45.77, "lng": 4.825}
        >>> gdf_user = point_vers_gdf(user_point)
        >>> gdf_user.plot(ax=ax, color="cyan", markersize=100, marker="*")
    """
    return gpd.GeoDataFrame(
        [{"label": label}],
        geometry=[Point(point["lng"], point["lat"])],
        crs=crs,
    )


def ecrire_geojson(data, path):
    """Écrit des données au format GeoJSON dans un nouveau fichier.

    Args:
        data (list): Liste de dictionnaires contenant les entités à écrire
                     (chaque élément doit avoir les clés "station" et "distance")
        path (str): Chemin vers le fichier .geojson à créer

    Returns:
        None: Le fichier est écrit sur le disque
    """
    # ── OPTIMISATION 8 : réutilisation de resultats_vers_gdf ──
    # Avant : on construisait manuellement la structure GeoJSON avec une boucle,
    # ce qui dupliquait la logique déjà présente dans resultats_vers_gdf().
    # .to_file() avec driver="GeoJSON" délègue l'écriture à GeoPandas/Fiona,
    # ce qui garantit un GeoJSON valide sans avoir à gérer json.dump() manuellement.
    resultats_vers_gdf(data).to_file(path, driver="GeoJSON")
