"""Utilitaires partagés pour les modules météo de GeoDashboard (app_04).

Ce module est le socle commun importé par ``temperature``, ``precipitation``
et ``vent``. Il implémente :

- ``calc_mensuel``      — agrégation mensuelle d'un xarray Dataset MF
- ``idw``              — interpolation spatiale Inverse Distance Weighting (IDW)
- ``raster_idw``       — rendu de la grille IDW en PNG base64 pour Leaflet
- ``make_legend_html`` — colorbar HTML affichée dans la sidebar
- ``make_click_handler`` — factory de callbacks ipyleaflet pour les marqueurs
- ``update_layers``    — mise à jour coordonnée des 3 couches Leaflet (raster, marqueurs, légende)
- ``build_records_html`` — génération HTML du bloc records sur la série historique

Dépendances : numpy, pandas, matplotlib, Pillow, ipyleaflet, xarray.
"""
import io
import base64

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from PIL import Image
import ipyleaflet as L

NOMS_MOIS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]

EMPTY_PNG = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVQI12NgAAIABQ"
    "AABjsB6QAAAABJRU5ErkJggg=="
)


def calc_mensuel(variable, annee, mois, ds, noms_stations, agg="mean"):
    """Agrège les données quotidiennes d'un mois en une valeur par station.

    Sélectionne les jours du mois dans le Dataset xarray, applique l'agrégation
    choisie sur la dimension temporelle, puis joint les coordonnées géographiques
    et les noms de station pour produire un DataFrame exploitable.

    Args:
        variable (str): Nom de la variable xarray (ex. ``"T_MOY"``, ``"RR"``, ``"FFM"``).
        annee (int): Année de la période à agréger.
        mois (int): Mois de la période (1-12).
        ds (xarray.Dataset): Dataset Météo-France avec dimensions ``(time, station)``.
        noms_stations (pd.Series): Série indexée par code station, donnant le nom.
        agg (str): Mode d'agrégation — ``"mean"`` (températures, vent) ou
            ``"sum"`` (précipitations, avec min_count=1 pour exclure les mois incomplets).

    Returns:
        pd.DataFrame: Colonnes ``["station", "valeur", "lat", "lon", "nom"]``,
        sans les stations dont la valeur ou les coordonnées sont NaN.
    """
    ts = pd.Timestamp(f"{annee}-{mois:02d}-01")
    date_debut = ts.strftime("%Y-%m-%d")
    date_fin = (ts + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    da = ds[variable].sel(time=slice(date_debut, date_fin))
    if agg == "sum":
        moy = da.sum(dim="time", skipna=True, min_count=1)
    else:
        moy = da.mean(dim="time", skipna=True)
    df = moy.to_dataframe(name="valeur").reset_index()
    df["lat"] = ds["lat"].sel(station=df["station"].values).values
    df["lon"] = ds["lon"].sel(station=df["station"].values).values
    df["nom"] = noms_stations.reindex(df["station"].values).values
    return df.dropna(subset=["valeur", "lat", "lon"])


def idw(lon_pts, lat_pts, values, grid_lon, grid_lat, power=2, k=10):
    """Interpolation spatiale par la méthode des distances inverses (IDW).

    Calcule une valeur interpolée en chaque point de la grille comme la
    moyenne pondérée des ``k`` stations les plus proches, avec des poids
    inversement proportionnels à la distance à la puissance ``power``.

    L'implémentation est vectorisée avec NumPy pour éviter toute boucle
    Python sur les points de grille (résolution typique : 250 × 250).

    Args:
        lon_pts (array-like): Longitudes des stations connues (WGS84).
        lat_pts (array-like): Latitudes des stations connues (WGS84).
        values (array-like): Valeurs observées aux stations.
        grid_lon (ndarray): Grille 2D des longitudes cibles.
        grid_lat (ndarray): Grille 2D des latitudes cibles.
        power (int): Exposant de pondération — plus il est élevé, plus
            l'influence des stations lointaines est atténuée (défaut : 2).
        k (int): Nombre de voisins les plus proches à utiliser (défaut : 10).

    Returns:
        ndarray: Tableau 2D de même forme que ``grid_lon`` contenant les
        valeurs interpolées.
    """
    # Matrices (N_stations × 2) et (N_points_grille × 2) en float32 pour réduire la mémoire
    pts  = np.column_stack([lon_pts, lat_pts]).astype(np.float32)
    xi   = np.column_stack([grid_lon.ravel(), grid_lat.ravel()]).astype(np.float32)
    vals = np.asarray(values, dtype=np.float32)
    k    = min(k, len(pts))  # ne peut pas demander plus de voisins qu'il n'y a de stations

    # Broadcasting 3D : diff[i, j] = coordonnées du point de grille i − station j
    # xi[:, np.newaxis, :] → (N_grille, 1,         2)
    # pts[np.newaxis, :, :] → (1,        N_stations, 2)
    # résultat diff         → (N_grille, N_stations, 2)
    diff  = xi[:, np.newaxis, :] - pts[np.newaxis, :, :]
    dists = np.sqrt((diff ** 2).sum(axis=2))  # norme euclidienne → (N_grille, N_stations)

    if k < len(pts):
        # Sélection des k plus proches voisins par point de grille (sans tri complet)
        # argpartition est O(n) au lieu de O(n log n) d'un tri complet
        idx   = np.argpartition(dists, k, axis=1)[:, :k]
        dists = np.take_along_axis(dists, idx, axis=1)  # distances des k voisins
        vals  = vals[idx]                                # valeurs des k voisins
    else:
        # Moins de stations que k : on utilise toutes les stations pour chaque point
        vals = np.tile(vals, (len(xi), 1))

    # Évite la division par zéro quand un point de grille coïncide exactement
    # avec une station (distance < 1e-10 → poids quasi-infini → la valeur observée prévaut)
    dists = np.where(dists < 1e-10, 1e-10, dists)
    w     = 1.0 / (dists ** power)          # poids inversement proportionnels à la distance
    w    /= w.sum(axis=1, keepdims=True)    # normalisation → somme des poids = 1 par point
    return (w * vals).sum(axis=1).reshape(grid_lon.shape)


def raster_idw(df, cmap_name="RdYlBu_r", resolution=250, opacity=0.72,
               vmin=None, vmax=None):
    """Produit un raster IDW encodé en PNG base64 prêt pour Leaflet ImageOverlay.

    Étapes :
    1. Construit une grille régulière couvrant l'emprise des stations + marge.
    2. Appelle ``idw`` pour interpoler les valeurs sur la grille.
    3. Applique la colormap matplotlib et encode en PNG RGBA base64.

    Args:
        df (DataFrame): Doit contenir les colonnes ``lon``, ``lat``, ``valeur``.
        cmap_name (str): Nom de la colormap matplotlib (ex. ``"RdYlBu_r"``).
        resolution (int): Nombre de pixels côté de la grille carrée (défaut 250).
        opacity (float): Transparence du raster (0=transparent, 1=opaque).
        vmin (float | None): Borne inférieure de la colormap. Si None, utilise
            le minimum des valeurs observées.
        vmax (float | None): Borne supérieure. Si None, utilise le maximum.

    Returns:
        tuple[str, tuple[float, float, float, float]]:
            - ``b64`` : chaîne base64 du PNG (sans le préfixe ``data:…``).
            - ``bounds`` : ``(south, west, north, east)`` en WGS84.
    """
    lon_pts = df["lon"].values
    lat_pts = df["lat"].values
    values  = df["valeur"].values
    margin  = 0.15
    west,  east  = lon_pts.min() - margin, lon_pts.max() + margin
    south, north = lat_pts.min() - margin, lat_pts.max() + margin
    grid_lon, grid_lat = np.meshgrid(
        np.linspace(west,  east,  resolution),
        np.linspace(south, north, resolution),
    )
    grid_val = idw(lon_pts, lat_pts, values, grid_lon, grid_lat)
    if vmin is None:
        vmin = float(values.min())
    if vmax is None:
        vmax = float(values.max())
    norm     = mcolors.Normalize(vmin=vmin, vmax=vmax)
    cmap     = plt.colormaps[cmap_name]
    # [::-1] inverse l'axe des latitudes : la grille est construite south→north
    # (linspace croissant), mais PNG/Pillow place l'origine en haut → on flip
    rgba     = cmap(norm(grid_val[::-1]))
    # [..., 3] cible le canal alpha (RGBA) pour appliquer l'opacité globale
    rgba[..., 3] = opacity
    rgb_u8   = (rgba * 255).clip(0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb_u8, "RGBA").save(buf, format="PNG", compress_level=1)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode(), (south, west, north, east)


def make_legend_html(vmin, vmax, titre="", cmap_name="RdYlBu_r"):
    """Génère une colorbar HTML verticale affichée dans la sidebar Leaflet.

    Produit un dégradé CSS ``linear-gradient`` construit à partir de 64
    échantillons de la colormap matplotlib, avec 5 graduations de valeur.

    Args:
        vmin (float): Valeur minimale (bas de la barre).
        vmax (float): Valeur maximale (haut de la barre).
        titre (str): Texte affiché au-dessus de la colorbar (ex. ``"Temp. (°C)"``).
        cmap_name (str): Nom de la colormap matplotlib (défaut ``"RdYlBu_r"``).

    Returns:
        str: Fragment HTML à injecter dans un ``widgets.HTML`` Leaflet.
    """
    cmap   = plt.colormaps[cmap_name]
    n      = 64
    colors = [mcolors.to_hex(cmap(1.0 - i / n)) for i in range(n + 1)]
    gradient = ", ".join(colors)
    pcts  = [0, 25, 50, 75, 100]
    vals  = [vmax - (vmax - vmin) * p / 100 for p in pcts]
    ticks = "".join(
        f'<div style="position:absolute;top:{p}%;left:30px;'
        f'font-size:9px;line-height:1;transform:translateY(-50%);white-space:nowrap">'
        f'{v:.1f}</div>'
        for p, v in zip(pcts, vals)
    )
    return (
        "<div style='background:rgba(255,255,255,.92);padding:8px 14px 8px 8px;"
        "border-radius:6px;box-shadow:0 1px 5px rgba(0,0,0,.25)'>"
        f"<div style='font-size:11px;font-weight:600;text-align:center;"
        f"margin-bottom:6px'>{titre}</div>"
        "<div style='position:relative;height:160px;display:flex'>"
        f"<div style='width:22px;background:linear-gradient(to bottom,{gradient});"
        "border-radius:3px;flex-shrink:0'></div>"
        f"<div style='position:relative;width:50px;margin-left:4px'>{ticks}</div>"
        "</div></div>"
    )


def make_click_handler(nom, val, annee, mois, info_widget, unite="", alti=None):
    """Fabrique un callback ipyleaflet qui met à jour la fiche station au clic.

    Retourne une closure ``_handler`` capturant les données de la station.
    Appelé au chargement de la couche marqueurs pour enregistrer un handler
    distinct sur chaque ``CircleMarker`` Leaflet.

    Args:
        nom (str): Nom de la station météo.
        val (float): Valeur de la variable pour le mois sélectionné.
        annee (int): Année affichée.
        mois (int): Mois affiché (1-12).
        info_widget (widgets.HTML): Widget HTML dans la sidebar à mettre à jour.
        unite (str): Unité de la valeur (ex. ``"°C"``, ``"mm"``).
        alti (float | None): Altitude de la station en mètres (affichée si non None).

    Returns:
        Callable: Handler ``(**kwargs) → None`` compatible avec l'API
        ``circle.on_click(handler)`` d'ipyleaflet.
    """
    def _handler(**kwargs):
        alti_row = (
            f"<div class='info-row'><span>Altitude</span>"
            f"<span class='info-val'>{int(alti)}&thinsp;m</span></div>"
            if alti is not None and not pd.isna(alti) else ""
        )
        info_widget.value = (
            "<div class='info-card'>"
            f"<div class='info-name'>{nom}</div>"
            f"<div class='info-row'><span>Valeur</span>"
            f"<span class='info-val'>{val:.1f}&thinsp;{unite}</span></div>"
            f"{alti_row}"
            f"<div class='info-row'><span>P&eacute;riode</span>"
            f"<span class='info-val'>{mois:02d}/{annee}</span></div>"
            "</div>"
        )
    return _handler


def update_layers(df, layers, vmin, vmax, cmap_name, titre, unite, annee, mois):
    """Met à jour les trois couches Leaflet après un changement de date ou variable.

    Modifie les objets ``layers`` en place (pas de réinstanciation) pour
    éviter le clignotement des tuiles sur la carte.

    Couches mises à jour :
    - ``layers["raster"]``  : ``ImageOverlay`` avec le PNG IDW recalculé.
    - ``layers["legend"]``  : ``widgets.HTML`` avec la nouvelle colorbar.
    - ``layers["markers"]`` : ``LayerGroup`` avec les nouveaux ``CircleMarker``.
    - ``layers["info"]``    : ``widgets.HTML`` réinitialisé à l'état "cliquez".

    Args:
        df (DataFrame): Colonnes ``[lon, lat, valeur, nom, station]``.
        layers (dict): Dictionnaire des couches Leaflet à mettre à jour.
            Clés attendues : ``"raster"``, ``"legend"``, ``"markers"``, ``"info"``.
            Clé optionnelle : ``"alti"`` (Series altitude indexée par station).
        vmin (float): Borne basse de la colormap.
        vmax (float): Borne haute de la colormap.
        cmap_name (str): Colormap matplotlib (ex. ``"RdYlBu_r"``).
        titre (str): Titre de la légende (ex. ``"Temp. (°C)"``).
        unite (str): Unité affichée sur les marqueurs (ex. ``"°C"``).
        annee (int): Année en cours d'affichage.
        mois (int): Mois en cours d'affichage.
    """
    # ── Raster IDW ────────────────────────────────────────────
    b64, (south, west, north, east) = raster_idw(
        df, cmap_name=cmap_name, vmin=vmin, vmax=vmax,
    )
    # On modifie url et bounds en place plutôt que de recréer l'ImageOverlay
    # pour éviter le clignotement côté Leaflet
    layers["raster"].url    = f"data:image/png;base64,{b64}"
    layers["raster"].bounds = [[south, west], [north, east]]

    # ── Légende + fiche station (réinitialisation) ────────────
    layers["legend"].value  = make_legend_html(vmin, vmax, titre=titre, cmap_name=cmap_name)
    layers["info"].value    = "<div class='info-empty'>Cliquez sur une station.</div>"

    # ── Marqueurs par station ─────────────────────────────────
    # Série d'altitudes optionnelle (peut être absente du dict layers)
    alti_ser = layers.get("alti")
    cmap_m   = plt.colormaps[cmap_name]
    norm_m   = mcolors.Normalize(vmin=vmin, vmax=vmax)
    circles  = []
    for _, row in df.iterrows():
        # Couleur du disque = couleur de la colormap à la valeur de cette station
        color = mcolors.to_hex(cmap_m(norm_m(row["valeur"])))
        # Fallback sur le code numérique si le nom de station est absent
        nom   = row["nom"] if pd.notna(row.get("nom")) else str(int(row["station"]))
        alti  = None
        if alti_ser is not None:
            try:
                v = alti_ser.loc[row["station"]]
                alti = None if pd.isna(v) else v
            except KeyError:
                pass  # station absente de la série alti → on laisse None
        circle = L.CircleMarker(
            location=(row["lat"], row["lon"]),
            radius=7, color="white",
            fill_color=color, fill_opacity=1.0, weight=2,
            tooltip=f"{nom}  •  {row['valeur']:.1f} {unite}",
        )
        circle.on_click(
            make_click_handler(nom, row["valeur"], annee, mois, layers["info"], unite, alti=alti)
        )
        circles.append(circle)
    # Remplacement de toutes les sous-couches du LayerGroup en une seule affectation
    layers["markers"].layers = tuple(circles)


def build_records_html(extreme_a, extreme_b, titre,
                       label_a, label_b, unite,
                       color_a="#dc2626", color_b="#2563eb"):
    """Génère le bloc HTML « Records historiques » pour la sidebar de l'app_04.

    Affiche deux cartes (stat-card) côte à côte : le record le plus élevé
    (ex. mois le plus chaud) et le plus bas (ex. mois le plus froid),
    chacun avec sa valeur colorée, son label et sa date.

    Args:
        extreme_a (tuple | None): Record « haut » sous la forme
            ``(annee: int, mois: int, valeur: float)``.
        extreme_b (tuple | None): Record « bas » sous la même forme.
        titre (str): Titre de la section (ex. ``"Records 1950–2024"``).
        label_a (str): Libellé du record haut (ex. ``"Chaud"``, ``"Humide"``).
        label_b (str): Libellé du record bas (ex. ``"Froid"``, ``"Sec"``).
        unite (str): Unité des valeurs (ex. ``"°C"``, ``"mm"``).
        color_a (str): Couleur CSS du record haut (défaut rouge ``#dc2626``).
        color_b (str): Couleur CSS du record bas (défaut bleu ``#2563eb``).

    Returns:
        str: Fragment HTML, ou ``""`` si l'un des extremes est ``None``.
    """
    if not extreme_a or not extreme_b:
        return ""
    ya, ma, va = extreme_a
    yb, mb, vb = extreme_b
    # Abréviation du mois sur 4 caractères + "." pour économiser l'espace dans la stat-card
    # ex. "Janvier" → "Janv.", "Août" → "Août."
    na = NOMS_MOIS[ma - 1][:4] + "."
    nb_ = NOMS_MOIS[mb - 1][:4] + "."
    return (
        "<div class='ctrl-lbl' style='margin-top:.6rem'>"
        f"{titre}</div>"
        "<div class='stat-grid'>"
        f"<div class='stat-card'>"
        f"<div class='stat-val' style='color:{color_a}'>{va:.1f}&thinsp;{unite}</div>"
        f"<div class='stat-lbl'>&#9650;&thinsp;{label_a} &mdash; {na}&thinsp;{ya}</div>"
        "</div>"
        f"<div class='stat-card'>"
        f"<div class='stat-val' style='color:{color_b}'>{vb:.1f}&thinsp;{unite}</div>"
        f"<div class='stat-lbl'>&#9660;&thinsp;{label_b} &mdash; {nb_}&thinsp;{yb}</div>"
        "</div>"
        "</div>"
    )
