"""Précipitations mensuelles totales (somme de RR sur le mois)."""
import numpy as np
from . import utils_meteo as U

CMAP  = "YlGnBu"
UNITE = "mm"
_TITRE_LEGENDE = "Précip. (mm)"


def calc_extremes_serie(ds):
    """Retourne (humide, sec) = (year, month, val) sur toute la série RR."""
    monthly = (
        ds["RR"]
        .resample(time="ME").sum(skipna=True, min_count=1)
        .mean(dim="station", skipna=True)
    )
    valid = monthly.dropna("time")
    if valid.sizes["time"] == 0:
        return None, None
    idx_max  = int(np.argmax(valid.data))
    idx_min  = int(np.argmin(valid.data))
    t_humide = valid["time"].isel(time=idx_max)
    t_sec    = valid["time"].isel(time=idx_min)
    return (
        (int(t_humide.dt.year), int(t_humide.dt.month), float(valid.isel(time=idx_max))),
        (int(t_sec.dt.year),    int(t_sec.dt.month),    float(valid.isel(time=idx_min))),
    )


def build_records_html(extreme_humide, extreme_sec):
    """Génère le HTML des records humide/sec sur la série 1950-2024.

    Délègue à ``utils_meteo.build_records_html`` avec les couleurs et
    labels spécifiques aux précipitations (bleu=humide, ambre=sec).

    Args:
        extreme_humide (tuple | None): ``(annee, mois, cumul_mm)`` du mois le plus humide.
        extreme_sec (tuple | None): ``(annee, mois, cumul_mm)`` du mois le plus sec.

    Returns:
        str: Fragment HTML ou ``""`` si les données sont absentes.
    """
    return U.build_records_html(
        extreme_humide, extreme_sec,
        titre="Records 1950&#8211;2024",
        label_a="Humide", label_b="Sec",
        unite=UNITE, color_a="#2563eb", color_b="#d97706",
    )


def afficher(annee, mois, ds, noms_stations, layers):
    """Met à jour les couches Leaflet avec les précipitations du mois sélectionné.

    Calcule le cumul mensuel (somme de RR quotidien), puis appelle
    ``utils_meteo.update_layers``. La borne basse de la colormap est
    fixée à 0 mm ; la borne haute est 105 % du maximum pour laisser
    une marge visuelle.

    Args:
        annee (int): Année sélectionnée par le curseur.
        mois (int): Mois sélectionné (1-12).
        ds (xarray.Dataset): Dataset Météo-France avec la variable ``"RR"``.
        noms_stations (pd.Series): Noms de stations indexés par code numérique.
        layers (dict): Couches Leaflet à mettre à jour (voir ``update_layers``).
    """
    df = U.calc_mensuel("RR", annee, mois, ds, noms_stations, agg="sum")
    if df.empty:
        layers["raster"].url     = U.EMPTY_PNG
        layers["markers"].layers = ()
        layers["legend"].value   = ""
        print(f"Aucune donnée de précipitation pour {mois:02d}/{annee}.")
        return
    vmin = 0.0
    vmax = max(float(df["valeur"].max()) * 1.05, 1.0)
    U.update_layers(df, layers, vmin, vmax, CMAP, _TITRE_LEGENDE, UNITE, annee, mois)
    print(
        f"Précipitations — {mois:02d}/{annee} — {len(df)} stations"
        f" | total moy : {df['valeur'].mean():.1f} mm"
        f" [{df['valeur'].min():.1f} ; {df['valeur'].max():.1f}]"
    )
