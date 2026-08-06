from __future__ import annotations

import html as html_lib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pydeck as pdk


def _prepare_map_data(
    df: pd.DataFrame,
    subset: str = "Top 5% high-stress locations",
    apply_quality_filter: bool = True,
    selected_hour: str = "All",
    selected_activity: str = "All",
) -> pd.DataFrame:
    dff = df.copy()
    dff = dff.dropna(subset=["Latitude", "Longitude", "slope_sign_inv", "quadrant"])

    if apply_quality_filter and "hr_diff" in dff.columns:
        dff = dff[dff["hr_diff"].between(-20, 20)]

    if selected_activity and selected_activity != "All":
        dff = dff[dff["act_name"].astype(str) == selected_activity]

    if selected_hour and selected_hour != "All":
        dff = dff[dff["Hour_Category"].astype(str) == selected_hour]

    if subset in [
        "Quadrant 1 & 4 stress locations",
        "Top 10% high-stress locations",
        "Top 5% high-stress locations",
    ]:
        dff = dff[dff["quadrant"].isin(["Quadrant_1", "Quadrant_4"])]

    if subset == "Top 10% high-stress locations":
        threshold = dff["slope_sign_inv"].quantile(0.90)
        dff = dff[dff["slope_sign_inv"] >= threshold]

    elif subset == "Top 5% high-stress locations":
        threshold = dff["slope_sign_inv"].quantile(0.95)
        dff = dff[dff["slope_sign_inv"] >= threshold]

    elif subset == "Comfort locations":
        dff = dff[dff["slope_sign_inv"] <= 0]

    return dff


def _adaptive_grid_meters(subset: str, n_points: int) -> float:
    # All pedestrian activity is a density/exposure layer. 15 m keeps corridors visible
    # while still reducing the number of rendered cells for Gradio/Hugging Face.
    if subset == "All pedestrian activity":
        return 15.0

    if subset == "Comfort locations":
        return 15.0

    if n_points > 75_000:
        return 20.0

    if n_points > 30_000:
        return 10.0

    return 5.0


def make_hotspot_summary(
    map_df: pd.DataFrame,
    grid_meters: float = 5.0,
    subset: str = "",
) -> pd.DataFrame:
    if map_df.empty:
        return pd.DataFrame()

    df = map_df.copy()

    lat0 = df["Latitude"].mean()
    meters_per_degree_lat = 111_320
    meters_per_degree_lon = 111_320 * np.cos(np.deg2rad(lat0))

    df["grid_x"] = np.floor(df["Longitude"] * meters_per_degree_lon / grid_meters)
    df["grid_y"] = np.floor(df["Latitude"] * meters_per_degree_lat / grid_meters)

    hotspot = (
        df.groupby(["grid_x", "grid_y"])
        .agg(
            Latitude=("Latitude", "mean"),
            Longitude=("Longitude", "mean"),
            point_count=("slope_sign_inv", "size"),
            avg_stress=("slope_sign_inv", "mean"),
            max_stress=("slope_sign_inv", "max"),
            avg_hr=("hr", "mean"),
            dominant_quadrant=(
                "quadrant",
                lambda x: x.mode().iloc[0] if len(x.mode()) else None,
            ),
            dominant_hour_category=(
                "Hour_Category",
                lambda x: x.mode().iloc[0] if len(x.mode()) else None,
            ),
        )
        .reset_index(drop=True)
    )

    # Ranking logic depends on the selected map layer.
    #
    # Stress layers:
    #   priority_score = avg_stress × log(1 + point_count)
    #
    # Comfort locations:
    #   rank by point_count because the purpose is to find repeated low-stress
    #   movement areas. Comfort avg_stress is often near zero or negative, so
    #   stress-based ranking can incorrectly rank cells with very few observations.
    if subset in ["Comfort locations", "All pedestrian activity"]:
        hotspot["priority_score"] = hotspot["point_count"].astype(float)
        hotspot = hotspot.sort_values(
            ["point_count", "avg_hr"],
            ascending=[False, False],
        ).reset_index(drop=True)
    else:
        hotspot["priority_score"] = hotspot["avg_stress"] * np.log1p(hotspot["point_count"])
        hotspot = hotspot.sort_values("priority_score", ascending=False).reset_index(drop=True)

    hotspot.insert(0, "rank", hotspot.index + 1)
    hotspot["grid_meters"] = grid_meters

    return hotspot


def get_hotspot_details(
    map_df: pd.DataFrame,
    hotspot_df: pd.DataFrame,
    selected_rank: int,
    radius_meters: float = 25.0,
) -> tuple[pd.DataFrame, dict]:
    if map_df.empty or hotspot_df.empty or selected_rank is None:
        return pd.DataFrame(), {}

    selected = hotspot_df[hotspot_df["rank"] == int(selected_rank)]
    if selected.empty:
        return pd.DataFrame(), {}

    selected = selected.iloc[0]
    lat0 = selected["Latitude"]
    lon0 = selected["Longitude"]

    meters_per_degree_lat = 111_320
    meters_per_degree_lon = 111_320 * np.cos(np.deg2rad(lat0))

    temp = map_df.copy()
    temp["distance_m"] = np.sqrt(
        ((temp["Latitude"] - lat0) * meters_per_degree_lat) ** 2
        + ((temp["Longitude"] - lon0) * meters_per_degree_lon) ** 2
    )

    nearby = temp[temp["distance_m"] <= radius_meters].copy()

    details = {
        "rank": int(selected["rank"]),
        "Latitude": float(selected["Latitude"]),
        "Longitude": float(selected["Longitude"]),
        "point_count": int(selected["point_count"]),
        "avg_stress": round(float(selected["avg_stress"]), 2),
        "max_stress": round(float(selected["max_stress"]), 2),
        "avg_hr": round(float(selected["avg_hr"]), 2),
        "dominant_quadrant": selected["dominant_quadrant"],
        "dominant_hour_category": selected["dominant_hour_category"],
        "priority_score": round(float(selected["priority_score"]), 2),
        "radius_meters": radius_meters,
        "nearby_points": int(len(nearby)),
        "nearby_avg_stress": round(float(nearby["slope_sign_inv"].mean()), 2)
        if len(nearby)
        else None,
        "nearby_max_stress": round(float(nearby["slope_sign_inv"].max()), 2)
        if len(nearby)
        else None,
        "nearby_avg_hr": round(float(nearby["hr"].mean()), 2)
        if len(nearby)
        else None,
    }

    return nearby, details


def make_time_of_day_summary(points_df: pd.DataFrame) -> pd.DataFrame:
    if points_df.empty or "Hour_Category" not in points_df.columns:
        return pd.DataFrame(columns=["Hour_Category", "count", "avg_stress", "avg_hr"])

    out = (
        points_df.groupby("Hour_Category")
        .agg(
            count=("slope_sign_inv", "size"),
            avg_stress=("slope_sign_inv", "mean"),
            avg_hr=("hr", "mean"),
        )
        .reset_index()
        .sort_values("count", ascending=False)
    )

    out["avg_stress"] = out["avg_stress"].round(2)
    out["avg_hr"] = out["avg_hr"].round(2)

    return out


def export_hotspots_geojson(hotspot_df: pd.DataFrame, output_path: str | Path) -> str:
    output_path = Path(output_path)

    features = []

    for _, row in hotspot_df.iterrows():
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        float(row["Longitude"]),
                        float(row["Latitude"]),
                    ],
                },
                "properties": {
                    "rank": int(row["rank"]),
                    "point_count": int(row["point_count"]),
                    "avg_stress": float(row["avg_stress"]),
                    "max_stress": float(row["max_stress"]),
                    "avg_hr": float(row["avg_hr"]),
                    "dominant_quadrant": str(row["dominant_quadrant"]),
                    "dominant_hour_category": str(row.get("dominant_hour_category", "")),
                    "priority_score": float(row["priority_score"]),
                    "grid_meters": float(row.get("grid_meters", 5)),
                },
            }
        )

    geojson = {
        "type": "FeatureCollection",
        "features": features,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(geojson, indent=2))

    return str(output_path)


def _make_radius_circle(
    lat: float,
    lon: float,
    radius_meters: float,
    n: int = 96,
) -> pd.DataFrame:
    angles = np.linspace(0, 2 * np.pi, n)

    meters_per_degree_lat = 111_320
    meters_per_degree_lon = 111_320 * np.cos(np.deg2rad(lat))

    return pd.DataFrame(
        {
            "Latitude": lat + (radius_meters * np.sin(angles)) / meters_per_degree_lat,
            "Longitude": lon + (radius_meters * np.cos(angles)) / meters_per_degree_lon,
        }
    )


def make_kepler_style_map(
    df: pd.DataFrame,
    subset: str = "Top 5% high-stress locations",
    height_mode: str = "Point count",
    apply_quality_filter: bool = True,
    visualization_mode: str = "Columns",
    selected_rank: int | None = None,
    radius_meters: float = 25.0,
    selected_hour: str = "All",
    selected_activity: str = "All",
) -> tuple[str, pd.DataFrame, pd.DataFrame]:
    map_df = _prepare_map_data(
        df,
        subset=subset,
        apply_quality_filter=apply_quality_filter,
        selected_hour=selected_hour,
        selected_activity=selected_activity,
    )

    if map_df.empty:
        return "<p>No map data available for the selected filters.</p>", map_df, pd.DataFrame()

    is_activity_layer = subset == "All pedestrian activity"
    is_comfort_layer = subset == "Comfort locations"
    is_stress_layer = not is_activity_layer and not is_comfort_layer

    # Activity and comfort layers should be interpreted as density layers.
    # Force height to Point count even if the user has another radio option selected.
    if is_activity_layer or is_comfort_layer:
        height_mode = "Point count"

    grid_meters = _adaptive_grid_meters(subset, len(map_df))
    hotspot_df = make_hotspot_summary(map_df, grid_meters=grid_meters, subset=subset)

    center_lat = map_df["Latitude"].mean()
    center_lon = map_df["Longitude"].mean()

    selected_points = pd.DataFrame()
    selected_hotspot = pd.DataFrame()
    radius_circle = pd.DataFrame()

    if selected_rank is not None and not hotspot_df.empty:
        selected_points, _ = get_hotspot_details(
            map_df,
            hotspot_df,
            selected_rank=selected_rank,
            radius_meters=radius_meters,
        )

        selected_hotspot = hotspot_df[hotspot_df["rank"] == int(selected_rank)]

        if not selected_hotspot.empty:
            center_lat = selected_hotspot.iloc[0]["Latitude"]
            center_lon = selected_hotspot.iloc[0]["Longitude"]
            radius_circle = _make_radius_circle(center_lat, center_lon, radius_meters)

    if is_activity_layer:
        hotspot_df["height_value"] = hotspot_df["point_count"]
        elevation_scale = 18
        legend_text = (
            f"Heatmap intensity = pedestrian activity density in each "
            f"{grid_meters:.0f}-meter area"
        )

    elif is_comfort_layer:
        hotspot_df["height_value"] = hotspot_df["point_count"]
        elevation_scale = 22
        legend_text = (
            f"Heatmap intensity = number of comfort observations in each "
            f"{grid_meters:.0f}-meter area"
        )

    elif height_mode == "Point count":
        hotspot_df["height_value"] = hotspot_df["point_count"]
        elevation_scale = 45 if grid_meters <= 5 else 25
        legend_text = f"Column height = number of points in each {grid_meters:.0f}-meter area"

    elif height_mode == "Average stress":
        hotspot_df["height_value"] = hotspot_df["avg_stress"].clip(lower=0)
        elevation_scale = 18
        legend_text = (
            f"Column height = average stress score in each "
            f"{grid_meters:.0f}-meter area"
        )

    else:
        hotspot_df["height_value"] = hotspot_df["priority_score"].clip(lower=0)
        elevation_scale = 8 if grid_meters <= 5 else 4
        legend_text = (
            f"Column height = hotspot priority score in each "
            f"{grid_meters:.0f}-meter area"
        )

    layers = []

    if visualization_mode in ["Heatmap", "Columns + Heatmap"]:
        # Use aggregated hotspot cells, not raw GPS points, for heatmaps.
        # This is more stable in Gradio/Hugging Face and prevents very large months
        # from overwhelming the browser renderer.
        heatmap_df = hotspot_df.copy()

        if is_activity_layer:
            heatmap_df["heat_weight"] = heatmap_df["point_count"]
            heat_radius = 70
            heat_intensity = 1.35
            heat_color_range = [
                [255, 255, 178],
                [254, 217, 118],
                [254, 178, 76],
                [253, 141, 60],
                [240, 59, 32],
                [189, 0, 38],
            ]

        elif is_comfort_layer:
            heatmap_df["heat_weight"] = heatmap_df["point_count"]
            heat_radius = 65
            heat_intensity = 1.30
            heat_color_range = [
                [180, 220, 255],
                [120, 180, 255],
                [70, 140, 255],
                [30, 100, 255],
                [0, 60, 200],
                [0, 20, 140],
            ]

        else:
            heatmap_df["heat_weight"] = heatmap_df["priority_score"].clip(lower=0)
            heat_radius = 55
            heat_intensity = 1.20
            heat_color_range = [
                [255, 255, 178],
                [254, 217, 118],
                [254, 178, 76],
                [253, 141, 60],
                [240, 59, 32],
                [189, 0, 38],
            ]

        layers.append(
            pdk.Layer(
                "HeatmapLayer",
                data=heatmap_df,
                get_position="[Longitude, Latitude]",
                get_weight="heat_weight",
                radius_pixels=heat_radius,
                intensity=heat_intensity,
                threshold=0.03,
                color_range=heat_color_range,
            )
        )

    if visualization_mode in ["Columns", "Columns + Heatmap"]:
        if is_activity_layer:
            column_color = "[120, 170, 255, 190]"
        elif is_comfort_layer:
            column_color = "[80, 160, 255, 200]"
        else:
            column_color = """
            [
                avg_stress <= 0 ? 80 : avg_stress <= 25 ? 255 : avg_stress <= 50 ? 255 : 180,
                avg_stress <= 0 ? 160 : avg_stress <= 25 ? 220 : avg_stress <= 50 ? 140 : 20,
                avg_stress <= 0 ? 255 : avg_stress <= 25 ? 80 : avg_stress <= 50 ? 40 : 30,
                210
            ]
            """

        layers.append(
            pdk.Layer(
                "ColumnLayer",
                data=hotspot_df,
                get_position="[Longitude, Latitude]",
                disk_resolution=12,
                radius=max(10, grid_meters * 0.9),
                extruded=True,
                pickable=True,
                auto_highlight=True,
                get_elevation="height_value",
                elevation_scale=elevation_scale,
                get_fill_color=column_color,
                get_line_color="[255, 255, 255]",
                line_width_min_pixels=0.5,
            )
        )

    if not radius_circle.empty:
        layers.append(
            pdk.Layer(
                "PathLayer",
                data=[
                    {
                        "path": radius_circle[["Longitude", "Latitude"]].values.tolist()
                    }
                ],
                get_path="path",
                get_color="[255, 255, 255, 230]",
                width_min_pixels=3,
                pickable=False,
            )
        )

    if not selected_points.empty:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=selected_points,
                get_position="[Longitude, Latitude]",
                get_radius=4,
                get_fill_color="[255, 0, 255, 210]",
                pickable=True,
            )
        )

    if not selected_hotspot.empty:
        selected_for_layer = selected_hotspot.copy()
        if "height_value" not in selected_for_layer.columns:
            selected_for_layer["height_value"] = selected_for_layer["point_count"]

        layers.append(
            pdk.Layer(
                "ColumnLayer",
                data=selected_for_layer,
                get_position="[Longitude, Latitude]",
                disk_resolution=24,
                radius=max(18, grid_meters),
                extruded=True,
                pickable=True,
                auto_highlight=True,
                get_elevation="height_value",
                elevation_scale=elevation_scale,
                get_fill_color="[255, 0, 255, 230]",
                get_line_color="[255, 255, 255]",
                line_width_min_pixels=2,
            )
        )

    tooltip = {
        "html": """
        <b>Pedestrian map cell</b><br/>
        Rank: {rank}<br/>
        Point count: {point_count}<br/>
        Avg stress: {avg_stress}<br/>
        Max stress: {max_stress}<br/>
        Avg HR: {avg_hr}<br/>
        Dominant quadrant: {dominant_quadrant}<br/>
        Dominant time: {dominant_hour_category}<br/>
        Priority score: {priority_score}
        """,
        "style": {
            "backgroundColor": "black",
            "color": "white",
        },
    }

    view_state = pdk.ViewState(
        latitude=center_lat,
        longitude=center_lon,
        zoom=14.4 if not selected_rank else 15.2,
        pitch=62 if (is_activity_layer or is_comfort_layer) else 68,
        bearing=20 if (is_activity_layer or is_comfort_layer) else 25,
    )

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        map_provider="carto",
        map_style="dark",
        tooltip=tooltip,
    )

    raw_html = deck.to_html(as_string=True, notebook_display=False)

    if is_activity_layer:
        color_text = "Activity layer: brighter areas/taller columns = more pedestrian observations"
    elif is_comfort_layer:
        color_text = "Comfort layer: darker blue areas/tall blue columns = more low-stress observations"
    else:
        color_text = "Stress color scale: Blue ≤ 0, Yellow 0–25, Orange 25–50, Red > 50"

    if selected_rank:
        selected_text = f"""
        <br><b>Selected hotspot:</b> #{selected_rank}
        <br><b>Highlight color:</b> Magenta
        <br><b>Radius search:</b> {radius_meters} m
        """
    else:
        selected_text = """
        <br><b>Selected hotspot:</b> None
        """

    title_overlay = f"""
    <div style="
        position:absolute;
        z-index:9999;
        top:18px;
        left:18px;
        background:rgba(0,0,0,0.78);
        color:white;
        padding:12px 16px;
        border-radius:8px;
        font-family:Arial, sans-serif;
        font-size:14px;
        line-height:1.45;">
        <b>Current map layer:</b> {subset}<br>
        <b>Visualization:</b> {visualization_mode}<br>
        <b>Height mode:</b> {height_mode}<br>
        {legend_text}<br>
        <b>Mapped points:</b> {len(map_df):,}<br>
        <b>Hotspot cells:</b> {len(hotspot_df):,}<br>
        <b>{color_text}</b>
        {selected_text}
    </div>
    """

    raw_html = raw_html.replace("<body>", f"<body>{title_overlay}")

    iframe_html = f"""
    <iframe
        key="{time.time()}"
        srcdoc="{html_lib.escape(raw_html)}"
        width="100%"
        height="850"
        style="border:0;"
        allowfullscreen>
    </iframe>
    """

    return iframe_html, map_df, hotspot_df
