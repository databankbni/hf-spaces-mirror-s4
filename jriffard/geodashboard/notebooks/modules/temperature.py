"""Températures mensuelles moyennes (T_MOY = (TN+TX)/2)."""
import numpy as np
from . import utils_meteo as U

CMAP  = "RdYlBu_r"
UNITE = "°C"
_TITRE_LEGENDE = "Temp. (°C)"


def calc_extremes_serie(ds):
    """Retourne (chaud, froid) = (year, month, val) sur toute la série T_MOY."""
    monthly = (
        ds["T_MOY"]
        .resample(time="ME").mean(skipna=True)
        .mean(dim="station", skipna=True)
    )
    valid = monthly.dropna("time")
    if valid.sizes["time"] == 0:
        return None, None
    idx_max = int(np.argmax(valid.data))
    idx_min = int(np.argmin(valid.data))
    t_chaud = valid["time"].isel(time=idx_max)
    t_froid = valid["time"].isel(time=idx_min)
    return (
        (int(t_chaud.dt.year), int(t_chaud.dt.month), float(valid.isel(time=idx_max))),
        (int(t_froid.dt.year), int(t_froid.dt.month), float(valid.isel(time=idx_min))),
    )


def build_records_html(extreme_chaud, extreme_froid):
    """Génère le HTML des records chaud/froid sur la série 1950-2024.

    Délègue à ``utils_meteo.build_records_html`` avec les couleurs et
    labels spécifiques à la température (rouge=chaud, bleu=froid).

    Args:
        extreme_chaud (tuple | None): ``(annee, mois, valeur_°C)`` du mois le plus chaud.
        extreme_froid (tuple | None): ``(annee, mois, valeur_°C)`` du mois le plus froid.

    Returns:
        str: Fragment HTML ou ``""`` si les données sont absentes.
    """
    return U.build_records_html(
        extreme_chaud, extreme_froid,
        titre="Records 1950&#8211;2024",
        label_a="Chaud", label_b="Froid",
        unite=UNITE, color_a="#dc2626", color_b="#2563eb",
    )


def afficher(annee, mois, ds, noms_stations, layers):
    """Met à jour les couches Leaflet avec les températures du mois sélectionné.

    Calcule la température moyenne mensuelle par station (T_MOY = (TN+TX)/2),
    puis appelle ``utils_meteo.update_layers`` pour mettre à jour le raster IDW,
    les marqueurs et la légende. Si aucune donnée n'est disponible pour ce mois,
    les couches sont vidées et un message est affiché dans le journal.

    Args:
        annee (int): Année sélectionnée par le curseur.
        mois (int): Mois sélectionné (1-12).
        ds (xarray.Dataset): Dataset Météo-France avec la variable ``"T_MOY"``.
        noms_stations (pd.Series): Noms de stations indexés par code numérique.
        layers (dict): Couches Leaflet à mettre à jour (voir ``update_layers``).
    """
    df = U.calc_mensuel("T_MOY", annee, mois, ds, noms_stations)
    if df.empty:
        layers["raster"].url    = U.EMPTY_PNG
        layers["markers"].layers = ()
        layers["legend"].value  = ""
        print(f"Aucune donnée de température pour {mois:02d}/{annee}.")
        return
    vmin = float(df["valeur"].min()) - 0.5
    vmax = float(df["valeur"].max()) + 0.5
    U.update_layers(df, layers, vmin, vmax, CMAP, _TITRE_LEGENDE, UNITE, annee, mois)
    print(
        f"Températures — {mois:02d}/{annee} — {len(df)} stations"
        f" | moy : {df['valeur'].mean():.1f} °C"
        f" [{df['valeur'].min():.1f} ; {df['valeur'].max():.1f}]"
    )
