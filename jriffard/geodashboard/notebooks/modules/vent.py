"""Vent moyen mensuel (FFM — vitesse moyenne à 10 m, converti en km/h)."""
import numpy as np
from . import utils_meteo as U

CMAP  = "YlOrRd"
UNITE = "km/h"
_TITRE_LEGENDE = "Vent (km/h)"
_MS_TO_KMH = 3.6


def calc_extremes_serie(ds):
    """Retourne (venteux, calme) = (year, month, val) sur toute la série FFM."""
    monthly = (
        ds["FFM"]
        .resample(time="ME").mean(skipna=True)
        .mean(dim="station", skipna=True)
    )
    valid = monthly.dropna("time")
    if valid.sizes["time"] == 0:
        return None, None
    idx_max = int(np.argmax(valid.data))
    idx_min = int(np.argmin(valid.data))
    t_venteux = valid["time"].isel(time=idx_max)
    t_calme   = valid["time"].isel(time=idx_min)
    return (
        (int(t_venteux.dt.year), int(t_venteux.dt.month), float(valid.isel(time=idx_max)) * _MS_TO_KMH),
        (int(t_calme.dt.year),   int(t_calme.dt.month),   float(valid.isel(time=idx_min)) * _MS_TO_KMH),
    )


def build_records_html(extreme_venteux, extreme_calme):
    """Génère le HTML des records venteux/calme sur la série 1950-2024.

    Délègue à ``utils_meteo.build_records_html`` avec les couleurs et
    labels spécifiques au vent (violet=venteux, vert=calme).

    Args:
        extreme_venteux (tuple | None): ``(annee, mois, vitesse_kmh)`` du mois le plus venteux.
        extreme_calme (tuple | None): ``(annee, mois, vitesse_kmh)`` du mois le plus calme.

    Returns:
        str: Fragment HTML ou ``""`` si les données sont absentes.
    """
    return U.build_records_html(
        extreme_venteux, extreme_calme,
        titre="Records 1950&#8211;2024",
        label_a="Venteux", label_b="Calme",
        unite=UNITE, color_a="#7c3aed", color_b="#059669",
    )


def afficher(annee, mois, ds, noms_stations, layers):
    """Met à jour les couches Leaflet avec les vents du mois sélectionné.

    Calcule la vitesse mensuelle moyenne (FFM en m/s), la convertit en
    km/h via ``_MS_TO_KMH = 3.6``, puis appelle ``utils_meteo.update_layers``.

    Args:
        annee (int): Année sélectionnée par le curseur.
        mois (int): Mois sélectionné (1-12).
        ds (xarray.Dataset): Dataset Météo-France avec la variable ``"FFM"`` (m/s).
        noms_stations (pd.Series): Noms de stations indexés par code numérique.
        layers (dict): Couches Leaflet à mettre à jour (voir ``update_layers``).
    """
    df = U.calc_mensuel("FFM", annee, mois, ds, noms_stations)
    if df.empty:
        layers["raster"].url     = U.EMPTY_PNG
        layers["markers"].layers = ()
        layers["legend"].value   = ""
        print(f"Aucune donnée de vent pour {mois:02d}/{annee}.")
        return
    df["valeur"] = df["valeur"] * _MS_TO_KMH
    vmin = 0.0
    vmax = max(float(df["valeur"].max()) * 1.05, 0.1)
    U.update_layers(df, layers, vmin, vmax, CMAP, _TITRE_LEGENDE, UNITE, annee, mois)
    print(
        f"Vent — {mois:02d}/{annee} — {len(df)} stations"
        f" | moy : {df['valeur'].mean():.1f} km/h"
        f" [{df['valeur'].min():.1f} ; {df['valeur'].max():.1f}]"
    )
