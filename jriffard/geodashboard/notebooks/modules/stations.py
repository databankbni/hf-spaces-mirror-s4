"""Fonctions métier dédiées au réseau de vélos en libre-service Vélov' (Lyon).

Ce module est utilisé par le notebook app_01_velos.ipynb.

Flux de données
---------------
1. L'API JCDecaux expose les stations en temps réel (statut, vélos dispo…).
2. ``renvoi_stations_buffer`` filtre les stations ouvertes dans un rayon métrique
   autour du point GPS de l'utilisateur.
3. ``compter_velos_zone`` agrège les vélos disponibles dans ces stations.
4. ``compte_nombre_velo_arrond`` joint spatialement les stations aux polygones
   d'arrondissements pour produire des statistiques par zone.

Dépendances : numpy, pyproj, geopandas.
"""

import math
import numpy as np
import requests
from pyproj import Transformer

# Le Transformer est instancié une seule fois au chargement du module (et non à
# chaque appel de renvoi_stations_buffer) pour éviter de recharger la définition
# du CRS à chaque requête — opération coûteuse dans pyproj.
_TRANSFORMER_4326_2154 = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def compter_velos_zone(resultats):
    """Calcule le nombre total de vélos disponibles dans une liste de stations.

    Args:
        resultats (list): Liste de dictionnaires retournée par
            :func:`renvoi_stations_buffer`. Chaque élément doit contenir
            la clé ``'station'`` avec au moins le champ ``'available_bikes'``.

    Returns:
        int: Somme des vélos disponibles dans toutes les stations de la liste.

    Example:
        >>> resultats = renvoi_stations_buffer(data, user_point, 0.15, 10)
        >>> total = compter_velos_zone(resultats)
        >>> print(f"Total de vélos dans le rayon : {total}")
    """
    return sum(r["station"]["available_bikes"] for r in resultats)


def renvoi_stations_buffer(data, user_point, rayon_metres, nb_velo_dispo_min):
    """Retourne les stations ouvertes dans un rayon autour du point utilisateur.

    Reprojette les coordonnées WGS84 en Lambert 93 (EPSG:2154) avant le
    calcul afin d'obtenir des distances en mètres et non en degrés.

    Args:
        data (dict): Données retournées par :func:`get_data`.
        user_point (dict): Position de l'utilisateur
            ``{"lng": float, "lat": float}``.
        rayon_metres (int | float): Rayon de recherche en mètres.
        nb_velo_dispo_min (int): Nombre minimum de vélos disponibles
            par station.

    Returns:
        list: Liste de dictionnaires ``{"station": dict, "distance": int}``
        triée par distance croissante. ``"distance"`` est en mètres entiers.
    """
    # Transformation du point utilisateur WGS84 → Lambert 93 (en mètres)
    # On utilise le Transformer défini au niveau module (voir OPTIMISATION 1)
    user_x, user_y = _TRANSFORMER_4326_2154.transform(
        user_point["lng"], user_point["lat"]
    )

    # ── OPTIMISATION 4 : transformation vectorielle (batch) ──
    # Avant : la boucle appelait transformer.transform() pour chaque station,
    # une par une. Avec numpy, on extrait d'abord toutes les coordonnées en
    # tableaux, puis on les transforme en un seul appel — beaucoup plus rapide.

    # Étape 1 : pré-filtrage — on ne garde que les stations OPEN.
    # Inutile de transformer les coordonnées de stations fermées.
    stations_ouvertes = [s for s in data["values"] if s["status"] == "OPEN"]

    # Cas limite : aucune station ouverte
    if not stations_ouvertes:
        return []

    # Étape 2 : extraction des coordonnées sous forme de tableaux numpy.
    # Un tableau 1-D par axe, dans le même ordre que stations_ouvertes.
    lngs = np.array([s["lng"] for s in stations_ouvertes])
    lats = np.array([s["lat"] for s in stations_ouvertes])

    # Étape 3 : transformation en batch WGS84 → Lambert 93.
    # Un seul appel transforme TOUTES les stations simultanément.
    xs, ys = _TRANSFORMER_4326_2154.transform(lngs, lats)

    # Étape 4 : calcul vectoriel de toutes les distances en une opération.
    # numpy applique la formule sur l'ensemble du tableau sans boucle Python.
    dists = np.sqrt((xs - user_x) ** 2 + (ys - user_y) ** 2)

    # Étape 5 : filtrage vectoriel par rayon ET nombre de vélos minimum.
    # L'opérateur & applique un ET logique élément par élément sur les deux
    # tableaux booléens — beaucoup plus rapide qu'un if dans une boucle.
    velos = np.array([s["available_bikes"] for s in stations_ouvertes])
    masque = (dists <= rayon_metres) & (velos >= nb_velo_dispo_min)

    # Étape 6 : construction des résultats pour les indices retenus.
    # np.where(masque)[0] retourne les indices où le masque est True.
    # float() convertit le type numpy en float Python standard.
    resultats = [
        {"station": stations_ouvertes[i], "distance": round(float(dists[i]))}
        for i in np.where(masque)[0]
    ]

    # Étape 7 : tri par distance croissante (inchangé)
    resultats.sort(key=lambda x: x["distance"])
    return resultats


def compte_nombre_velo_arrond(gdf_stations, arrondissements):
    """Calcule le nombre de vélos disponibles par arrondissement.

    Args:
        gdf_stations (GeoDataFrame): Stations du réseau Vélo'v.
            Doit contenir la colonne ``'available_bikes'``.
        arrondissements (GeoDataFrame): Polygones des arrondissements.

    Returns:
        GeoDataFrame: Copie de ``arrondissements`` enrichie de deux
        colonnes :

        - ``'nb_stations'`` : nombre de stations dans l'arrondissement ;
        - ``'nb_velos'``    : total de vélos disponibles.

    Example:
        >>> gdf_arrond = compte_nombre_velo_arrond(
        ...     gdf_stations, arrondissements
        ... )
        >>> gdf_arrond.explore(
        ...     column="nb_velos", cmap="YlGn", legend=True
        ... )
    """
    # ── OPTIMISATION 7 : sjoin remplace la boucle for ──
    # Avant : on bouclait sur chaque arrondissement et on appelait
    # filtrer_par_polygone() pour chacun → complexité O(n × m).
    # gpd.sjoin() effectue la jointure spatiale en une seule opération
    # grâce à un index spatial (STRtree) → beaucoup plus rapide.

    # Étape 1 : reprojection des stations dans le CRS des arrondissements.
    # sjoin exige que les deux couches soient dans le même CRS.
    stations = gdf_stations.to_crs(arrondissements.crs)

    # Étape 2 : jointure spatiale.
    # predicate="within" : ne retient que les stations à l'intérieur d'un polygone.
    # how="inner" : exclut les stations hors de tout arrondissement.
    # Le résultat contient une colonne "index_right" avec l'index de l'arrondissement
    # auquel chaque station appartient.
    joined = gpd.sjoin(stations, arrondissements, how="inner", predicate="within")

    # Étape 3 : agrégation par arrondissement.
    # groupby("index_right") regroupe les stations par arrondissement.
    # On compte le nombre de stations (count) et on somme les vélos (sum).
    stats = joined.groupby("index_right").agg(
        nb_stations=("available_bikes", "count"),
        nb_velos=("available_bikes", "sum"),
    )

    # Étape 4 : rattachement des statistiques au GeoDataFrame des arrondissements.
    # .map() associe la valeur de stats à chaque index d'arrondissement.
    # .fillna(0) gère les arrondissements sans aucune station (pas dans stats).
    result = arrondissements.copy()
    result["nb_stations"] = result.index.map(stats["nb_stations"]).fillna(0).astype(int)
    result["nb_velos"] = result.index.map(stats["nb_velos"]).fillna(0).astype(int)

    return result
