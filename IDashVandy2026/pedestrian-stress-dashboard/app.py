from __future__ import annotations

from pathlib import Path

import gradio as gr
import pandas as pd
import plotly.express as px

from process_data import load_and_process, summarize
from map_layers import (
    make_kepler_style_map,
    get_hotspot_details,
    make_time_of_day_summary,
    export_hotspots_geojson,
)

DEFAULT_FILE = Path("data/Combined_Data_Feb_May_2023.xlsx")


TIME_LABELS = {
    "Early Morning": "Early Morning (12:00 AM–6:59 AM)",
    "Peak AM": "Peak AM Commute (7:00 AM–9:59 AM)",
    "Afternoon": "Midday / Afternoon (10:00 AM–3:59 PM)",
    "Peak PM": "Peak PM Commute (4:00 PM–6:59 PM)",
    "Late Evening": "Evening / Night (7:00 PM–11:59 PM)",
}

TIME_LOOKUP = {v: k for k, v in TIME_LABELS.items()}


def load_data(file_obj=None):
    path = Path(file_obj.name) if file_obj is not None else DEFAULT_FILE
    return load_and_process(path)


def initialize(file_obj=None):
    df = load_data(file_obj)

    participants = ["All"] + sorted(df["act_name"].dropna().astype(str).unique().tolist())
    months = sorted(df["month"].dropna().astype(int).unique().tolist())

    available_hours = sorted(df["Hour_Category"].dropna().astype(str).unique().tolist())
    hour_choices = ["All"] + [TIME_LABELS.get(h, h) for h in available_hours]

    return (
        df,
        gr.update(choices=participants, value="All"),
        gr.update(choices=months, value=months),
        gr.update(choices=hour_choices, value="All"),
        gr.update(choices=["None"], value="None"),
    )


def filter_data(df, participant, months, hour_cat):
    dff = df.copy()

    if participant and participant != "All":
        dff = dff[dff["act_name"].astype(str) == participant]

    if months and "All" not in months:
        dff = dff[dff["month"].isin([int(m) for m in months])]

    if hour_cat and hour_cat != "All":
        selected_hour = TIME_LOOKUP.get(hour_cat, hour_cat)
        dff = dff[dff["Hour_Category"].astype(str) == selected_hour]

    return dff


def make_overview_cards(df):
    stats = summarize(df)

    q14_df = df[df["quadrant"].isin(["Quadrant_1", "Quadrant_4"])].copy()
    q14_quality = q14_df[q14_df["hr_diff"].between(-20, 20)].copy()

    if len(q14_quality) > 0:
        top5_threshold = q14_quality["slope_sign_inv"].quantile(0.95)
        top10_threshold = q14_quality["slope_sign_inv"].quantile(0.90)
        top5_count = int((q14_quality["slope_sign_inv"] >= top5_threshold).sum())
        top10_count = int((q14_quality["slope_sign_inv"] >= top10_threshold).sum())
    else:
        top5_count = 0
        top10_count = 0

    q14_percent = round(100 * len(q14_quality) / len(df), 2) if len(df) else 0

    return f"""
# Vanderbilt Pedestrian Stress Response Dashboard

### Study Summary

| Metric | Value |
|---|---:|
| Total data points | {stats["rows"]:,} |
| Activities / participants | {stats["participants"]:,} |
| Study period | {stats["start_time"]} to {stats["end_time"]} |
| Average heart rate | {stats["avg_hr"]} bpm |
| Quadrant 1 & 4 stress-response points | {len(q14_quality):,} |
| Percent Quadrant 1 & 4 | {q14_percent}% |
| Top 10% high-stress points | {top10_count:,} |
| Top 5% high-stress points | {top5_count:,} |

This dashboard follows the published MPSR workflow: **RMSSD calculation, slope analysis, Quadrant 1 and 4 isolation, and spatial hotspot mapping.**
"""


def _format_hotspot_table(hotspot_df):
    if hotspot_df is None or hotspot_df.empty:
        return pd.DataFrame()

    cols = [
        "rank",
        "Latitude",
        "Longitude",
        "point_count",
        "avg_stress",
        "max_stress",
        "avg_hr",
        "dominant_quadrant",
        "dominant_hour_category",
        "priority_score",
        "grid_meters",
    ]

    cols = [c for c in cols if c in hotspot_df.columns]
    out = hotspot_df[cols].head(100).copy()

    for col in [
        "Latitude",
        "Longitude",
        "avg_stress",
        "max_stress",
        "avg_hr",
        "priority_score",
        "grid_meters",
    ]:
        if col in out.columns:
            out[col] = out[col].round(4 if col in ["Latitude", "Longitude"] else 2)

    return out


def _format_map_points_table(map_df):
    if map_df is None or map_df.empty:
        return pd.DataFrame()

    cols = [
        "act_name",
        "act_type",
        "Time",
        "hr",
        "hr_diff",
        "slope_sign_inv",
        "quadrant",
        "Latitude",
        "Longitude",
        "Hour_Category",
    ]

    cols = [c for c in cols if c in map_df.columns]
    return map_df[cols].head(1000).copy()


def make_dashboard(
    df,
    participant,
    months,
    hour_cat,
    map_subset,
    visualization_mode,
    height_mode,
    selected_hotspot,
    radius_meters,
    apply_quality_filter,
):
    if df is None or len(df) == 0:
        df = load_data(None)

    dff = filter_data(df, participant, months, hour_cat)

    if len(dff) == 0:
        empty_fig = px.bar(title="No data")
        return (
            "No data matched the selected filters.",
            "<p>No map available.</p>",
            pd.DataFrame(),
            pd.DataFrame(),
            gr.update(choices=["None"], value="None"),
            "No hotspot selected.",
            pd.DataFrame(),
            pd.DataFrame(),
            empty_fig,
            empty_fig,
            empty_fig,
            "No data.",
            dff,
            pd.DataFrame(),
            pd.DataFrame(),
            gr.update(value=visualization_mode),
            gr.update(value=height_mode),
        )

    if map_subset == "All pedestrian activity" and height_mode == "Priority score":
        height_mode = "Point count"

    overview = make_overview_cards(dff)

    selected_rank = None
    if selected_hotspot not in [None, "", "None"]:
        try:
            selected_rank = int(selected_hotspot)
        except Exception:
            selected_rank = None

    map_html, map_df, hotspot_df = make_kepler_style_map(
        dff,
        subset=map_subset,
        height_mode=height_mode,
        apply_quality_filter=apply_quality_filter,
        visualization_mode=visualization_mode,
        selected_rank=selected_rank,
        radius_meters=float(radius_meters),
    )

    hotspot_table = _format_hotspot_table(hotspot_df)
    map_points_table = _format_map_points_table(map_df)

    hotspot_choices = ["None"]
    if hotspot_df is not None and not hotspot_df.empty:
        hotspot_choices += hotspot_df["rank"].astype(int).head(100).astype(str).tolist()

    selected_value = (
        str(selected_rank)
        if selected_rank is not None and str(selected_rank) in hotspot_choices
        else "None"
    )

    nearby_points = pd.DataFrame()
    time_summary = pd.DataFrame()
    hotspot_md = """
### No hotspot selected

Use **Select hotspot rank** only when you want to inspect a specific hotspot.

The **radius slider** is only used after a hotspot is selected. It defines the surrounding area used for the detail panel and contributing GPS points.
"""

    if selected_rank is not None and hotspot_df is not None and not hotspot_df.empty:
        nearby_points, details = get_hotspot_details(
            map_df,
            hotspot_df,
            selected_rank=selected_rank,
            radius_meters=float(radius_meters),
        )

        time_summary = make_time_of_day_summary(nearby_points)

        hotspot_md = f"""
### Selected Hotspot #{details.get("rank")}

| Metric | Value |
|---|---:|
| Latitude | {details.get("Latitude")} |
| Longitude | {details.get("Longitude")} |
| Hotspot cell point count | {details.get("point_count")} |
| Average stress | {details.get("avg_stress")} |
| Maximum stress | {details.get("max_stress")} |
| Average HR | {details.get("avg_hr")} |
| Dominant quadrant | {details.get("dominant_quadrant")} |
| Dominant time category | {details.get("dominant_hour_category")} |
| Priority score | {details.get("priority_score")} |
| Radius search | {details.get("radius_meters")} m |
| Nearby points in radius | {details.get("nearby_points")} |
| Nearby average stress | {details.get("nearby_avg_stress")} |
| Nearby maximum stress | {details.get("nearby_max_stress")} |
| Nearby average HR | {details.get("nearby_avg_hr")} |

**Column height** describes the hotspot cell itself.  
**Radius search** describes the surrounding area around the selected hotspot.
"""

    if not nearby_points.empty:
        nearby_display_cols = [
            "act_name",
            "act_type",
            "Time",
            "hr",
            "hr_diff",
            "slope_sign_inv",
            "quadrant",
            "Latitude",
            "Longitude",
            "Hour_Category",
            "distance_m",
        ]
        nearby_display_cols = [c for c in nearby_display_cols if c in nearby_points.columns]
        nearby_display = (
            nearby_points[nearby_display_cols]
            .sort_values("distance_m")
            .head(1000)
            .copy()
        )
        if "distance_m" in nearby_display.columns:
            nearby_display["distance_m"] = nearby_display["distance_m"].round(2)
    else:
        nearby_display = pd.DataFrame()

    if time_summary.empty:
        fig_time = px.bar(title="No time-of-day data. Select a hotspot to activate this panel.")
    else:
        fig_time = px.bar(
            time_summary,
            x="Hour_Category",
            y="count",
            hover_data=["avg_stress", "avg_hr"],
            title="Selected hotspot: time-of-day distribution",
        )

    q_counts = (
        dff["quadrant"]
        .value_counts()
        .rename_axis("quadrant")
        .reset_index(name="count")
    )

    fig_quadrant = px.bar(
        q_counts,
        x="quadrant",
        y="count",
        title="Quadrant assignment using heart-rate change and 2-frame RMSSD change",
    )

    scatter_df = dff.copy()
    if apply_quality_filter and "hr_diff" in scatter_df.columns:
        scatter_df = scatter_df[scatter_df["hr_diff"].between(-20, 20)]

    scatter_df = scatter_df.sample(min(len(scatter_df), 12000), random_state=7)

    fig_method = px.scatter(
        scatter_df,
        x="slope_sign_inv",
        y="hr_diff",
        color="quadrant",
        hover_data=["act_name", "Time", "hr", "2_frame_stress_score"],
        title="Methodology validation: HR change vs. slope stress score",
    )

    notes = """
# How to Use This Dashboard

This dashboard is designed to help users explore pedestrian movement, comfort locations, physiological stress-response patterns, and high-priority pedestrian stress hotspots.

The guide below explains how to move through each dashboard tab, what to select, what each option means, and how to interpret the results.

---

# Quick Start Guide

Use this table first if you are not sure where to begin.

| If you want to know... | Go To | Select | What It Tells You |
|---|---|---|---|
| Where do people walk? | High-Stress Interactive Map | All Pedestrian Activity → Heatmap → Point Count | Shows pedestrian movement density and commonly used routes |
| Where do people appear comfortable? | High-Stress Interactive Map | Comfort Locations → Heatmap → Point Count | Shows areas where pedestrians repeatedly experienced low stress |
| Where are physiological stress responses occurring? | High-Stress Interactive Map | Quadrant 1 & 4 Stress Locations → Columns + Heatmap → Priority Score | Shows locations associated with physiological stress-response patterns |
| What are the broader high-stress areas? | High-Stress Interactive Map | Top 10% High-Stress Locations → Columns + Heatmap → Priority Score | Shows major stress hotspot areas |
| What are the most critical hotspots? | High-Stress Interactive Map | Top 5% High-Stress Locations → Columns + Heatmap → Priority Score | Shows the highest-priority locations for further investigation |
| Why is a hotspot important? | Hotspot Explorer | Select Hotspot Rank and adjust Radius Search | Explains the selected hotspot using summary statistics, nearby points, and time-of-day patterns |
| Which locations rank highest? | Ranked Hotspots | Review rank and Priority Score | Provides a prioritized list of hotspot locations |
| What observations support a hotspot? | Stress Points | Review individual GPS-level records | Shows the underlying observations used in the analysis |
| How was the methodology applied? | Methodology Validation | Review quadrant and HR/stress plots | Provides transparency about the stress-response classification |
| Can I use the results in GIS? | Export | Download Hotspot GeoJSON | Allows results to be used in ArcGIS, QGIS, CARTO, Mapbox, or other GIS tools |

---

# Tab 1: High-Stress Interactive Map

## Purpose

The High-Stress Interactive Map is the main visualization tab. Use this tab to explore where pedestrians moved, where they appeared comfortable, where physiological stress responses occurred, and which locations may need further investigation.

This tab has three main controls:

1. **Map Layer**
2. **Visualization Mode**
3. **3D Height Represents**

The interpretation of the map depends on the combination of these three selections.

---

## Step 1: Choose a Map Layer

### All Pedestrian Activity

Use this layer when asking:

**Where do people walk?**

Recommended settings:

- Map Layer = All Pedestrian Activity
- Visualization = Heatmap or Columns + Heatmap
- Height = Point Count

What it shows:

- Frequently used pedestrian routes
- Popular walking corridors
- Areas with high pedestrian exposure
- Places where many GPS observations were recorded

How to interpret it:

- Bright heatmap areas indicate higher pedestrian activity.
- Taller columns indicate more pedestrian observations in that area.
- This layer is about movement density, not stress.

Use this layer first to understand where pedestrian activity is concentrated before interpreting comfort or stress locations.

---

### Comfort Locations

Use this layer when asking:

**Where do people appear physiologically comfortable?**

Recommended settings:

- Map Layer = Comfort Locations
- Visualization = Heatmap or Columns + Heatmap
- Height = Point Count

What it shows:

- Locations associated with low stress
- Comfortable pedestrian corridors
- Areas where pedestrians repeatedly experienced lower physiological stress
- Potential examples of successful pedestrian environments

How to interpret it:

- Bright heatmap areas indicate repeated low-stress observations.
- Taller columns indicate more comfort observations in that area.
- This layer helps identify where the pedestrian environment may already be working well.

This layer is useful for identifying positive examples, not just problem locations.

---

### Quadrant 1 & 4 Stress Locations

Use this layer when asking:

**Where are physiological stress-response patterns occurring?**

Recommended settings:

- Map Layer = Quadrant 1 & 4 Stress Locations
- Visualization = Columns + Heatmap
- Height = Priority Score

What it shows:

- Locations where stress-response patterns were detected
- Areas where physiological changes suggest pedestrian stress
- Corridors or intersections where repeated stress-response observations occur

How to interpret it:

- The heatmap shows the broader spatial spread of stress-response observations.
- The columns show where these stress responses are strongest or most repeated.
- Taller columns with warmer colors indicate locations with stronger planning relevance.

This is the best scientific stress-response layer because it follows the study methodology directly.

---

### Top 10% High-Stress Locations

Use this layer when asking:

**What are the broader high-stress hotspot areas?**

Recommended settings:

- Map Layer = Top 10% High-Stress Locations
- Visualization = Columns + Heatmap
- Height = Priority Score

What it shows:

- A broader set of high-stress locations
- Candidate locations for further screening
- Areas that may need closer inspection before narrowing down to the most critical hotspots

How to interpret it:

- Heatmap areas show where high-stress observations are spatially clustered.
- Columns show which hotspot cells have stronger priority values.
- This layer is useful when you want to see the broader stress landscape.

Use this before Top 5% if you want to understand the larger pattern of stress before focusing on the most severe locations.

---

### Top 5% High-Stress Locations

Use this layer when asking:

**Which locations should be investigated first?**

Recommended settings:

- Map Layer = Top 5% High-Stress Locations
- Visualization = Columns + Heatmap
- Height = Priority Score

What it shows:

- The most critical high-stress observations
- Highest-priority hotspot locations
- Locations that may be strongest candidates for intervention, field review, or planning analysis

How to interpret it:

- The heatmap shows the surrounding area of influence.
- The columns show the highest-priority hotspot cells.
- Taller columns indicate locations with greater combined stress severity and observation frequency.

This is the best layer for identifying priority locations for follow-up investigation.

---

## Step 2: Choose a Visualization Mode

### Heatmap

Use Heatmap when you want to understand the overall spatial pattern.

Best for:

- All Pedestrian Activity
- Comfort Locations
- Seeing where observations are spatially concentrated
- Understanding movement corridors or areas of influence

How to interpret it:

- Brighter areas indicate more observations or stronger spatial concentration.
- Heatmaps are easier for non-technical users to understand because they show broad patterns rather than individual cells.

---

### Columns

Use Columns when you want to compare hotspot intensity across locations.

Best for:

- Comparing hotspot cells
- Seeing which locations have higher values
- Inspecting severity or priority at specific locations

How to interpret it:

- Taller columns mean the selected height metric is higher.
- Column height depends on whether you selected Point Count, Average Stress, or Priority Score.

---

### Columns + Heatmap

Use Columns + Heatmap when you want to understand both the hotspot intensity and its surrounding spatial pattern.

Best for:

- Quadrant 1 & 4 Stress Locations
- Top 10% High-Stress Locations
- Top 5% High-Stress Locations

How to interpret it:

- The heatmap shows the spatial spread of the pattern.
- The columns show the most important hotspot cells.
- This is usually the most informative view for stress hotspot analysis.

---

## Step 3: Choose What 3D Height Represents

### Point Count

Point Count means:

**How many observations occurred here?**

Use Point Count for:

- All Pedestrian Activity
- Comfort Locations
- Understanding pedestrian exposure
- Understanding how much evidence supports a location

Interpretation:

- Taller columns mean more GPS observations occurred in that area.
- A high point count suggests a frequently used location or a location with more repeated observations.

---

### Average Stress

Average Stress means:

**How stressful is this location on average?**

Use Average Stress for:

- Comparing stress intensity
- Understanding where the typical stress response is higher

Interpretation:

- Taller columns mean the average stress score is higher.
- This can identify intense stress locations, but it may be influenced by small sample sizes if only a few points are present.

---

### Priority Score

Priority Score means:

**Which locations are both stressful and frequently experienced?**

Use Priority Score for:

- Quadrant 1 & 4 Stress Locations
- Top 10% High-Stress Locations
- Top 5% High-Stress Locations
- Planning prioritization
- Intervention screening

Priority Score is calculated as:

**Priority Score = Average Stress × log(1 + Point Count)**

Why this matters:

A location with very high stress but only a few observations may not be as important from a planning perspective as a location with moderately high stress and many observations.

Priority Score balances:

1. Stress severity
2. Observation frequency

This helps identify locations that are both stressful and repeatedly experienced by pedestrians.

---

## Time-of-Day Filter

The Time-of-Day filter allows users to examine when activity, comfort, or stress patterns occur.

| Time Category | Time Period |
|---|---|
| Early Morning | 12:00 AM–6:59 AM |
| Peak AM Commute | 7:00 AM–9:59 AM |
| Midday / Afternoon | 10:00 AM–3:59 PM |
| Peak PM Commute | 4:00 PM–6:59 PM |
| Evening / Night | 7:00 PM–11:59 PM |

Use this filter when asking:

- Do stress hotspots occur during peak commuting periods?
- Are comfort locations consistent throughout the day?
- Are some corridors more stressful in the morning or evening?
- Do activity patterns change by time of day?

---

# Tab 2: Hotspot Explorer

## Purpose

The Hotspot Explorer allows users to investigate one specific hotspot in detail.

Use this tab after identifying a hotspot on the map or in the Ranked Hotspots table.

The Interactive Map answers:

**Where is the hotspot?**

The Hotspot Explorer answers:

**Why is this hotspot important?**

---

## Step 1: Select a Hotspot Rank

Use the Select Hotspot Rank dropdown to choose a hotspot.

The hotspot ranks come from the Ranked Hotspots tab.

Example:

| Rank | Meaning |
|---|---|
| Rank 1 | Highest-priority hotspot for the selected map layer |
| Rank 2 | Second highest-priority hotspot |
| Rank 3 | Third highest-priority hotspot |

Important:

The available ranks change depending on the map layer selected.

For example:

- Top 5% High-Stress Locations shows the most critical hotspots.
- Top 10% High-Stress Locations shows a broader set of high-stress hotspots.
- Comfort Locations shows low-stress hotspot areas.
- All Pedestrian Activity shows high pedestrian activity areas.

---

## Step 2: Adjust the Radius Search

The Radius Search slider controls how much area around the selected hotspot is included in the detailed analysis.

| Radius | Interpretation |
|---|---|
| 1–10 m | Very localized hotspot area |
| 25 m | Immediate pedestrian environment |
| 50–100 m | Nearby crossing, corridor, or intersection context |
| 250–500 m | Larger neighborhood or campus context |

Important:

The radius search does **not** change:

- The hotspot rank
- The hotspot priority score
- The hotspot column height
- The map layer selection

The radius search only changes which nearby GPS observations are included in the Hotspot Explorer summary.

---

## Hotspot Summary

After selecting a hotspot, the dashboard displays summary information.

Typical metrics include:

| Metric | Meaning |
|---|---|
| Latitude / Longitude | Geographic center of the hotspot |
| Hotspot Cell Point Count | Number of observations inside the hotspot cell |
| Average Stress | Typical stress score in the hotspot |
| Maximum Stress | Highest stress score observed in the hotspot |
| Average Heart Rate | Average heart rate observed in the hotspot |
| Dominant Quadrant | Most common physiological response category |
| Dominant Time Category | Most common time-of-day period |
| Priority Score | Combined stress severity and frequency score |
| Nearby Points in Radius | Number of observations within the selected radius |

How to interpret it:

- A high point count means many observations support the hotspot.
- A high average stress means the location is consistently stressful.
- A high maximum stress may indicate extreme events or outliers.
- A high priority score suggests the location is important for planning review.

---

## Time-of-Day Analysis

This section shows when observations near the selected hotspot occurred.

Use this to determine whether a hotspot is associated with:

- Morning commuting
- Afternoon activity
- Evening travel
- Specific recurring time periods

Example interpretation:

If most observations occur during Peak PM, the hotspot may be related to evening commuting, congestion, lighting, traffic volume, or crossing conditions.

---

## Contributing GPS Points

This table shows the individual observations located within the selected radius.

Each row may include:

- Participant or activity identifier
- Timestamp
- Heart rate
- Heart-rate change
- Stress score
- Quadrant
- Latitude / Longitude
- Time category
- Distance from hotspot center

Use this table to inspect the evidence supporting the hotspot.

---

## Recommended Workflow

1. Go to the High-Stress Interactive Map.
2. Select a stress layer such as Top 5% High-Stress Locations.
3. Identify a visible hotspot.
4. Open the Ranked Hotspots tab and review the top-ranked locations.
5. Return to Hotspot Explorer.
6. Select the hotspot rank.
7. Adjust the radius slider.
8. Review the Hotspot Summary, Time-of-Day Analysis, and Contributing GPS Points.

---

## Questions This Tab Answers

- Why was this hotspot identified?
- How many observations support it?
- When does the hotspot occur?
- Is the hotspot localized or spread across a corridor?
- What nearby observations contribute to the pattern?
- Should this location be investigated further?

---

# Tab 3: Ranked Hotspots

## Purpose

The Ranked Hotspots tab transforms thousands of GPS observations into a manageable list of prioritized hotspot locations.

While the map provides a visual overview, the Ranked Hotspots tab provides the numerical summary behind the map.

Think of this tab as a planning priority list.

---

## What Each Row Represents

Each row represents a hotspot cell.

A hotspot cell is a small spatial area created by grouping nearby GPS observations together.

Depending on the dataset and map layer, the spatial cell may represent approximately:

- 5 meters
- 10 meters
- 15 meters
- 20 meters
- 25 meters

The grid_meters column shows the aggregation size used.

---

## How to Interpret the Columns

| Column | Description | Why It Matters |
|---|---|---|
| rank | Overall priority ranking of the hotspot | Helps identify which locations should be reviewed first |
| point_count | Number of observations in the hotspot cell | Indicates how much evidence supports the hotspot |
| avg_stress | Average stress score in the hotspot cell | Shows typical stress level at that location |
| max_stress | Highest stress score recorded in the hotspot | Highlights possible extreme stress events |
| avg_hr | Average heart rate in the hotspot | Provides physiological context |
| dominant_quadrant | Most common physiological response category | Shows the dominant stress-response pattern |
| dominant_hour_category | Most common time-of-day category | Helps identify when the hotspot occurs |
| priority_score | Combined stress severity and frequency score | Helps prioritize locations for planning review |
| grid_meters | Spatial size of the hotspot cell | Shows the geographic scale of the hotspot |

---

## Understanding Rank

Rank 1 is the highest-priority hotspot for the currently selected map layer.

Rank does not necessarily mean the location has the single highest stress value.

Instead, rank is based on Priority Score, which balances:

- Stress intensity
- Observation frequency

This makes rank more useful for planning because it helps identify locations that are both stressful and repeatedly experienced.

---

## Understanding Point Count

Point Count shows how many observations contributed to a hotspot.

A high point count means:

- Many observations occurred in that area.
- The hotspot is supported by more evidence.
- The pattern is less likely to be based on a single isolated observation.

For pedestrian activity and comfort layers, point count is especially important because it shows where activity or comfort occurs repeatedly.

---

## Understanding Average Stress and Maximum Stress

Average Stress shows the typical stress level in the hotspot.

Maximum Stress shows the highest stress value observed.

Use Average Stress when asking:

**Is this location consistently stressful?**

Use Maximum Stress when asking:

**Did an extreme stress event occur here?**

A location with high maximum stress but low point count should be interpreted carefully because it may reflect a limited number of observations.

---

## Understanding Priority Score

Priority Score is calculated as:

**Priority Score = Average Stress × log(1 + Point Count)**

This metric helps answer:

**Which locations are both stressful and repeatedly experienced?**

Example:

| Hotspot | Average Stress | Point Count | Interpretation |
|---|---:|---:|---|
| A | 90 | 5 | Very stressful, but limited observations |
| B | 55 | 400 | Moderately stressful and repeatedly experienced |

From a planning perspective, Hotspot B may be more important because it affects more pedestrians.

---

## How to Use This Tab

A typical workflow is:

1. Select a map layer in the Interactive Map.
2. Review the Ranked Hotspots table.
3. Identify the top-ranked locations.
4. Note the hotspot rank.
5. Open the Hotspot Explorer tab.
6. Select the same hotspot rank.
7. Review the detailed summary and nearby observations.

---

## Questions This Tab Answers

- Which hotspots rank highest?
- Which locations should be investigated first?
- Which hotspots have strong evidence?
- Which hotspots are severe but based on fewer observations?
- When do hotspots most commonly occur?
- Which locations may be candidates for planning or operational interventions?

---

# Tab 4: Stress Points

## Purpose

The Stress Points tab displays the individual GPS-level observations used to create the maps, hotspot rankings, and summaries.

Think of this tab as the evidence layer behind the dashboard.

The map and hotspot table summarize patterns. The Stress Points tab shows the underlying records.

---

## What Each Row Represents

Each row represents a single observation collected during the study.

A row may include:

- Participant or activity identifier
- Activity type
- Timestamp
- Heart rate
- Heart-rate change
- Stress score
- Physiological response quadrant
- Latitude / Longitude
- Time-of-day category

---

## How to Use This Tab

Use this tab when you want to inspect the underlying records.

A typical workflow is:

1. Identify a hotspot in the Interactive Map.
2. Review its rank in the Ranked Hotspots tab.
3. Select that hotspot in the Hotspot Explorer.
4. Review the Contributing GPS Points table.
5. Use the Stress Points tab to inspect broader map-level observations.

---

## What This Tab Helps Verify

This tab helps verify:

- The number of observations supporting a pattern
- The stress scores associated with observations
- The heart-rate values recorded
- The time periods when observations occurred
- The GPS locations used in the analysis

---

## Questions This Tab Answers

- What observations created the map pattern?
- What observations contributed to the hotspot?
- What stress values were recorded?
- What heart-rate values were observed?
- When were observations collected?
- Where were the GPS points located?

---

## Planning Interpretation

The Stress Points tab provides transparency.

It helps users confirm that hotspots are supported by actual GPS and physiological observations rather than simply appearing as map graphics.

This tab is especially useful for analysts, researchers, or practitioners who want to inspect the data behind a result before using it in a report or planning decision.

---

# Tab 5: Methodology Validation

## Purpose

The Methodology Validation tab explains how physiological stress-response locations were identified and classified.

This tab is mainly intended for users who want to understand the research method behind the dashboard.

---

## Quadrant Distribution

The Quadrant Distribution plot shows how observations are classified into physiological response categories.

Each observation is assigned to a quadrant based on changes in heart rate and stress-related metrics.

General interpretation:

| Quadrant | Interpretation |
|---|---|
| Quadrant 1 | Physiological stress-response pattern |
| Quadrant 2 | Elevated heart-rate with increasing variability |
| Quadrant 3 | Recovery or reduced physiological load |
| Quadrant 4 | Physiological stress-response pattern |

The dashboard focuses on Quadrants 1 and 4 because these are the categories most associated with physiological stress-response behavior.

---

## HR Change vs Stress Score

This plot shows the relationship between:

- Heart-rate change
- Stress score
- Physiological response category

Each point represents an individual observation.

Use this plot to understand whether the classification behaves as expected.

---

## How to Use This Tab

Use this tab when:

- Reviewing the study methodology
- Explaining how stress-response locations were identified
- Presenting results to technical audiences
- Checking whether physiological patterns are visible in the data

---

## Questions This Tab Answers

- How many observations fall into each quadrant?
- Are Quadrant 1 and Quadrant 4 observations present?
- Are stress-response patterns visible?
- Does the methodology behave as expected?
- Are hotspots supported by physiological data?

---

## Why This Matters

Traditional transportation studies often rely on pedestrian counts, travel paths, and observed behavior.

This dashboard adds physiological measurements to understand how pedestrians experience the built environment.

The Methodology Validation tab helps show that hotspot locations are supported by measurable physiological responses, not just location data or pedestrian volume.

---

# Tab 6: Export

## Purpose

The Export tab allows users to download dashboard results for reporting, GIS mapping, and further analysis.

Use this tab when you want to move results outside the dashboard.

---

## Available Exports

| Export | What It Contains | Best Use |
|---|---|---|
| Processed CSV | Full processed dataset with calculated stress metrics | Research analysis and record keeping |
| Mapped Stress Points CSV | Observations currently displayed on the map | Exporting the active map layer |
| Hotspot Summary CSV | Ranked hotspot cells and statistics | Planning reports and hotspot prioritization |
| Hotspot GeoJSON | GIS-ready hotspot locations | ArcGIS, QGIS, CARTO, Mapbox, web maps |

---

## Processed CSV

The Processed CSV contains the full processed dataset.

It may include:

- GPS coordinates
- Heart rate
- Heart-rate change
- Stress scores
- Quadrant classifications
- Time-of-day categories
- Participant or activity identifiers

Use this file for additional research analysis.

---

## Mapped Stress Points CSV

The Mapped Stress Points CSV contains only the points currently shown on the map.

The contents depend on:

- Selected map layer
- Time-of-day filter
- Participant filter
- Quality-control setting

Use this file when you want to export only the currently selected subset.

---

## Hotspot Summary CSV

The Hotspot Summary CSV contains the ranked hotspot table.

It may include:

- Rank
- Latitude / Longitude
- Point Count
- Average Stress
- Maximum Stress
- Average Heart Rate
- Dominant Quadrant
- Dominant Time Category
- Priority Score
- Grid size

Use this file for planning reports or hotspot prioritization summaries.

---

## Hotspot GeoJSON

The Hotspot GeoJSON exports hotspot locations in a GIS-ready format.

It can be imported into:

- ArcGIS Pro
- ArcGIS Online
- QGIS
- CARTO
- Mapbox
- Other GIS or web-mapping platforms

Use this file when you want to overlay hotspot results with:

- Roadway networks
- Crosswalks
- Crash data
- Land use
- Sidewalk inventory
- Transit stops
- Infrastructure layers

---

## Recommended Export Workflow

1. Explore the map layers.
2. Identify locations of interest.
3. Use Hotspot Explorer to inspect selected hotspots.
4. Review Ranked Hotspots.
5. Export Hotspot Summary CSV for reporting.
6. Export Hotspot GeoJSON for GIS mapping.
7. Use exported files in planning, safety, or operational studies.

---

## Planning Interpretation

The Export tab connects the dashboard to real-world planning workflows.

It allows users to move from interactive exploration to formal documentation, GIS analysis, and decision-making.
"""

    return (
        overview,
        map_html,
        hotspot_table,
        map_points_table,
        gr.update(choices=hotspot_choices, value=selected_value),
        hotspot_md,
        time_summary,
        nearby_display,
        fig_time,
        fig_quadrant,
        fig_method,
        notes,
        dff,
        map_df,
        hotspot_df,
        gr.update(value=visualization_mode),
        gr.update(value=height_mode),
    )


def export_processed(df):
    if df is None or len(df) == 0:
        df = load_data(None)

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    csv_path = out_dir / "processed_pedestrian_stress_data.csv"
    df.to_csv(csv_path, index=False)
    return str(csv_path)


def export_map_points(map_df):
    if map_df is None or len(map_df) == 0:
        return None

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    csv_path = out_dir / "mapped_stress_points.csv"
    map_df.to_csv(csv_path, index=False)
    return str(csv_path)


def export_hotspots_csv(hotspot_df):
    if hotspot_df is None or len(hotspot_df) == 0:
        return None

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    csv_path = out_dir / "hotspot_summary.csv"
    hotspot_df.to_csv(csv_path, index=False)
    return str(csv_path)


def export_hotspots_geojson_file(hotspot_df):
    if hotspot_df is None or len(hotspot_df) == 0:
        return None

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    geojson_path = out_dir / "hotspot_summary.geojson"
    return export_hotspots_geojson(hotspot_df, geojson_path)


with gr.Blocks(title="Vanderbilt Pedestrian Stress Response Dashboard") as demo:
    gr.Markdown(
        """
# Vanderbilt Pedestrian Stress Response Dashboard

Dashboard designed for NaTMEC demonstration:  
**RMSSD + slope analysis → Quadrant 1 & 4 → high-stress hotspot map → hotspot explorer.**
"""
    )

    state = gr.State()
    filtered_state = gr.State()
    map_state = gr.State()
    hotspot_state = gr.State()

    with gr.Row():
        file_input = gr.File(
            label="Upload study data (.xlsx, .csv, .json). Leave blank to use bundled Feb-May 2023 Excel file.",
            file_types=[".xlsx", ".xls", ".csv", ".json"],
        )
        load_btn = gr.Button("Load / Reprocess Data", variant="primary")

    with gr.Row():
        participant = gr.Dropdown(label="Participant / activity", choices=["All"], value="All")
        months = gr.CheckboxGroup(label="Month", choices=[2, 3, 4, 5], value=[2, 3, 4, 5])
        hour_cat = gr.Dropdown(
            label="Time-of-day / trajectory filter",
            choices=["All"],
            value="All",
            info=(
                "Early Morning: 12:00 AM–6:59 AM; "
                "Peak AM: 7:00–9:59 AM; "
                "Afternoon: 10:00 AM–3:59 PM; "
                "Peak PM: 4:00–6:59 PM; "
                "Late Evening: 7:00–11:59 PM."
            ),
        )

    with gr.Row():
        map_subset = gr.Radio(
            label="Map layer",
            choices=[
                "All pedestrian activity",
                "Quadrant 1 & 4 stress locations",
                "Top 10% high-stress locations",
                "Top 5% high-stress locations",
                "Comfort locations",
            ],
            value="All pedestrian activity",
        )

        visualization_mode = gr.Radio(
            label="Visualization mode",
            choices=["Columns", "Heatmap", "Columns + Heatmap"],
            value="Heatmap",
        )

        height_mode = gr.Radio(
            label="3D height represents",
            choices=["Point count", "Average stress", "Priority score"],
            value="Point count",
        )

    with gr.Row():
        selected_hotspot = gr.Dropdown(
            label="Select hotspot rank",
            choices=["None"],
            value="None",
        )

        radius_meters = gr.Slider(
            label="Radius search around selected hotspot (meters)",
            minimum=1,
            maximum=500,
            value=25,
            step=1,
        )

        apply_quality_filter = gr.Checkbox(
            label="Remove unlikely HR jumps greater than +/-20 bpm",
            value=True,
        )

    run_btn = gr.Button("Update Dashboard", variant="primary")

    overview = gr.Markdown()

    with gr.Tab("1. High-Stress Interactive Map"):
        map_html = gr.HTML(label="Kepler-style 3D stress map")

    with gr.Tab("2. Hotspot Explorer"):
        hotspot_details = gr.Markdown()
        fig_time = gr.Plot(label="Selected hotspot time-of-day distribution")
        time_summary_table = gr.Dataframe(label="Time-of-day summary", interactive=False)
        nearby_points_table = gr.Dataframe(
            label="Contributing GPS points within selected radius",
            interactive=False,
        )

    with gr.Tab("3. Ranked Hotspots"):
        hotspot_table = gr.Dataframe(
            label="Ranked hotspot cells",
            interactive=False,
        )

    with gr.Tab("4. Stress Points"):
        map_points_table = gr.Dataframe(
            label="Mapped stress points",
            interactive=False,
        )

    with gr.Tab("5. Methodology Validation"):
        fig_quadrant = gr.Plot(label="Quadrant distribution")
        fig_method = gr.Plot(label="HR change vs. slope stress")

    with gr.Tab("6. Export"):
        download_processed_btn = gr.Button("Download processed CSV")
        download_processed_file = gr.File(label="Processed CSV")

        download_points_btn = gr.Button("Download mapped stress points CSV")
        download_points_file = gr.File(label="Mapped stress points CSV")

        download_hotspots_btn = gr.Button("Download hotspot summary CSV")
        download_hotspots_file = gr.File(label="Hotspot summary CSV")

        download_geojson_btn = gr.Button("Download hotspot GeoJSON")
        download_geojson_file = gr.File(label="Hotspot GeoJSON")

    with gr.Tab("7. Interpretation"):
        notes = gr.Markdown()

    dashboard_inputs = [
        state,
        participant,
        months,
        hour_cat,
        map_subset,
        visualization_mode,
        height_mode,
        selected_hotspot,
        radius_meters,
        apply_quality_filter,
    ]

    dashboard_outputs = [
        overview,
        map_html,
        hotspot_table,
        map_points_table,
        selected_hotspot,
        hotspot_details,
        time_summary_table,
        nearby_points_table,
        fig_time,
        fig_quadrant,
        fig_method,
        notes,
        filtered_state,
        map_state,
        hotspot_state,
        visualization_mode,
        height_mode,
    ]

    load_btn.click(
        initialize,
        inputs=[file_input],
        outputs=[state, participant, months, hour_cat, selected_hotspot],
    ).then(
        make_dashboard,
        inputs=dashboard_inputs,
        outputs=dashboard_outputs,
    )

    run_btn.click(
        make_dashboard,
        inputs=dashboard_inputs,
        outputs=dashboard_outputs,
    )

    selected_hotspot.change(
        make_dashboard,
        inputs=dashboard_inputs,
        outputs=dashboard_outputs,
    )

    radius_meters.change(
        make_dashboard,
        inputs=dashboard_inputs,
        outputs=dashboard_outputs,
    )

    download_processed_btn.click(
        export_processed,
        inputs=[filtered_state],
        outputs=[download_processed_file],
    )

    download_points_btn.click(
        export_map_points,
        inputs=[map_state],
        outputs=[download_points_file],
    )

    download_hotspots_btn.click(
        export_hotspots_csv,
        inputs=[hotspot_state],
        outputs=[download_hotspots_file],
    )

    download_geojson_btn.click(
        export_hotspots_geojson_file,
        inputs=[hotspot_state],
        outputs=[download_geojson_file],
    )

    demo.load(
        initialize,
        inputs=[file_input],
        outputs=[state, participant, months, hour_cat, selected_hotspot],
    ).then(
        make_dashboard,
        inputs=dashboard_inputs,
        outputs=dashboard_outputs,
    )


if __name__ == "__main__":
    demo.launch(share=True)