import os
import json
import requests
import pandas as pd
import gradio as gr
import openpyxl
from openpyxl.styles import Font
from datetime import datetime
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ============================
# PLIKI
# ============================

UNITS_FILE = "jedn_adm.csv"

CONFIG_FILE = "bdl_latest_config.json"

CACHE_FILE = "bdl_cache.json"



# ============================
# ZMIENNE BDL
# ============================

POPULATION_VAR_ID = 745231


# Bezrobocie rejestrowane miesięczne
UNEMPLOYMENT_MONTHLY = {
    1: 461680,
    2: 461681,
    3: 461682,
    4: 461683,
    5: 461684,
    6: 461685,
    7: 461686,
    8: 461687,
    9: 461688,
    10: 461689,
    11: 461690,
    12: 461691
}


# Mediana wynagrodzeń miesięcznych brutto
WAGE_MONTHLY = {
    1: 1750141,
    2: 1750147,
    3: 1750153,
    4: 1750159,
    5: 1750165,
    6: 1750171,
    7: 1750177,
    8: 1750183,
    9: 1750189,
    10: 1750195,
    11: 1750201,
    12: 1750207
}


MONTH_NAMES = {
    1: "styczeń",
    2: "luty",
    3: "marzec",
    4: "kwiecień",
    5: "maj",
    6: "czerwiec",
    7: "lipiec",
    8: "sierpień",
    9: "wrzesień",
    10: "październik",
    11: "listopad",
    12: "grudzień"
}



# ============================
# JEDNOSTKI ADMINISTRACYJNE
# ============================

def load_units():

    df = pd.read_csv(
        UNITS_FILE,
        dtype=str,
        encoding="utf-8-sig"
    )


    df = df.dropna(
        how="all"
    )


    df["Kod"] = (
        df["Kod"]
        .astype(str)
        .str.strip()
    )


    df["Nazwa"] = (
        df["Nazwa"]
        .astype(str)
        .str.strip()
    )


    return df



UNITS = load_units()



# ============================
# CONFIG
# ============================

def save_config(data):

    with open(
        CONFIG_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4
        )



def load_config():

    if not os.path.exists(CONFIG_FILE):

        return None


    with open(
        CONFIG_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



# ============================
# CACHE
# ============================

def load_cache():

    if not os.path.exists(CACHE_FILE):

        return {}


    with open(
        CACHE_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



def save_cache(cache):

    with open(
        CACHE_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            cache,
            f,
            ensure_ascii=False
        )



CACHE = load_cache()

# ============================
# BDL API
# ============================

def bdl_request(unit_id, var_id):

    cache_key = f"{unit_id}_{var_id}"


    # sprawdz cache
    if cache_key in CACHE:

        return CACHE[cache_key]



    url = (
        "https://bdl.stat.gov.pl/api/v1/data/by-unit/"
        +
        str(unit_id)
    )


    try:

        r = requests.get(

            url,

            params={
                "var-id": var_id,
                "format": "json"
            },

            timeout=60
        )


        if r.status_code != 200:

            return None


        data = r.json()


        if data.get("totalRecords",0) == 0:

            return None



        values = (
            data["results"][0]
            ["values"]
        )


        CACHE[cache_key] = values

        save_cache(CACHE)


        return values



    except Exception:

        return None



# ============================
# NAJNOWSZY ROK
# ============================

def latest_year(values):

    if not values:

        return None


    result = max(
        values,
        key=lambda x:int(x["year"])
    )


    return {

        "year": result["year"],
        "value": result["val"]

    }



# ============================
# NAJNOWSZY MIESIĄC
# ============================

def latest_month(values):

    if not values:

        return None


    result = max(

        values,

        key=lambda x:int(x["year"])

    )


    return {

        "year": result["year"],
        "value": result["val"]

    }



# ============================
# AKTUALIZACJA NAJNOWSZYCH DANYCH
# ============================

def update_latest_bdl():


    result = {

        "updated":
            datetime.now().strftime(
                "%Y-%m-%d %H:%M"
            )

    }



    # -------------------------
    # LUDNOŚĆ
    # -------------------------

    # sprawdzamy na poziomie POLSKA
    population = bdl_request(
        "000000000000",
        POPULATION_VAR_ID
    )


    pop_latest = latest_year(
        population
    )


    result["population"] = {

        "var_id":
            POPULATION_VAR_ID,

        "year":
            pop_latest["year"]

        if pop_latest else None

    }



    # -------------------------
    # WYNAGRODZENIA
    # -------------------------

    wage_best = None


    for month,var_id in WAGE_MONTHLY.items():

        data = bdl_request(
            "000000000000",
            var_id
        )


        latest = latest_month(
            data
        )


        if latest:

            candidate = {

                "var_id":
                    var_id,

                "month":
                    month,

                "month_name":
                    MONTH_NAMES[month],

                "year":
                    latest["year"]

            }


            if wage_best is None or (

                int(candidate["year"]),

                candidate["month"]

            ) > (

                int(wage_best["year"]),

                wage_best["month"]

            ):

                wage_best = candidate



    result["wage"] = wage_best



    # -------------------------
    # BEZROBOCIE
    # -------------------------

    unemployment_best = None


    for month,var_id in UNEMPLOYMENT_MONTHLY.items():

        data = bdl_request(
            "000000000000",
            var_id
        )


        latest = latest_month(
            data
        )


        if latest:

            candidate = {

                "var_id":
                    var_id,

                "month":
                    month,

                "month_name":
                    MONTH_NAMES[month],

                "year":
                    latest["year"]

            }


            if unemployment_best is None or (

                int(candidate["year"]),

                candidate["month"]

            ) > (

                int(unemployment_best["year"]),

                unemployment_best["month"]

            ):

                unemployment_best = candidate



    result["unemployment"] = unemployment_best



    save_config(
        result
    )



    return (

        f"""
✅ Aktualizacja zakończona

Data:
{result['updated']}

👥 Ludność:
rok {result['population']['year']}

💰 Wynagrodzenia:
{result['wage']['month_name']} {result['wage']['year']}
(varId {result['wage']['var_id']})

📉 Bezrobocie:
{result['unemployment']['month_name']} {result['unemployment']['year']}
(varId {result['unemployment']['var_id']})
""",

        result

    )



# ============================
# HIERARCHIA
# ============================

def get_levels(code):

    code = str(code).strip()

    levels = []

    # Wybrana jednostka
    levels.append((
        "Wybrana jednostka",
        code
    ))

    # Powiat
    powiat = code[:9] + "000"

    if (
        powiat != code and
        powiat in UNITS["Kod"].values
    ):
        levels.append((
            "Powiat",
            powiat
        ))

    # Województwo
    woj = code[:4] + "00000000"

    if (
        woj != code and
        woj != powiat and
        woj in UNITS["Kod"].values
    ):
        levels.append((
            "Województwo",
            woj
        ))

    # Polska
    polska = "000000000000"

    if (
        polska != code and
        polska in UNITS["Kod"].values
    ):
        levels.append((
            "Polska",
            polska
        ))

    return levels



def get_unit_name(code):

    row = UNITS[
        UNITS["Kod"] == code
    ]


    if len(row):

        return row.iloc[0]["Nazwa"]


    return code



# ============================
# SZUKANIE
# ============================

def search_units(text):

    if not text or len(text)<3:

        return gr.update(
            choices=[]
        )


    result = UNITS[
        UNITS["Nazwa"]
        .str.contains(
            text,
            case=False,
            na=False
        )
    ].head(50)



    choices = [

        f"{x['Nazwa']} | {x['Kod']}"

        for _,x in result.iterrows()

    ]


    return gr.update(
        choices=choices,
        value=None
    )

    # ============================
# RAPORT
# ============================

def make_report(selection):

    if not selection:

        return (
            pd.DataFrame(),
            None
        )


    config = load_config()


    if config is None:

        return (
            pd.DataFrame(
                [{
                    "Informacja":
                    "Najpierw kliknij: Aktualizuj najnowsze dane BDL"
                }]
            ),
            None
        )


    code = (
        selection
        .split("|")[-1]
        .strip()
    )


    levels = get_levels(code)


    rows = []



    for level_name, unit_code in levels:


        unit_name = get_unit_name(unit_code)



        # =========================
        # LUDNOŚĆ
        # =========================

        population_var = (
            config["population"]["var_id"]
        )


        population = bdl_request(
            unit_code,
            population_var
        )


        pop_result = latest_year(
            population
        )


        rows.append({

            "Poziom":
                level_name,

            "Jednostka":
                unit_name,

            "Kod":
                unit_code,

            "Wskaźnik":
                "Stan ludności",

            "Rok":
                pop_result["year"]
                if pop_result
                else "",

            "Miesiąc":
                "",

            "Wartość":
                pop_result["value"]
                if pop_result
                else "Brak danych"

        })



        # =========================
        # WYNAGRODZENIA
        # =========================


        wage_var = (
            config["wage"]["var_id"]
        )


        wage_values = bdl_request(

            unit_code,

            wage_var

        )


        wage_result = latest_year(
            wage_values
        )


        rows.append({

            "Poziom":
                level_name,

            "Jednostka":
                unit_name,

            "Kod":
                unit_code,

            "Wskaźnik":
                "Mediana wynagrodzeń brutto",

            "Rok":
                wage_result["year"]
                if wage_result
                else "",

            "Miesiąc":
                config["wage"]["month_name"]
                if wage_result
                else "",

            "Wartość":
                wage_result["value"]
                if wage_result
                else "Brak danych"

        })



        # =========================
        # BEZROBOCIE
        # =========================


        unemployment_var = (
            config["unemployment"]["var_id"]
        )


        unemployment_values = bdl_request(

            unit_code,

            unemployment_var

        )


        unemployment_result = latest_year(
            unemployment_values
        )


        rows.append({

            "Poziom":
                level_name,

            "Jednostka":
                unit_name,

            "Kod":
                unit_code,

            "Wskaźnik":
                "Bezrobocie rejestrowane",

            "Rok":
                unemployment_result["year"]
                if unemployment_result
                else "",

            "Miesiąc":
                config["unemployment"]["month_name"]
                if unemployment_result
                else "",

            "Wartość":
                unemployment_result["value"]
                if unemployment_result
                else "Brak danych"

        })



    df = pd.DataFrame(rows)



    # =========================
    # EXCEL
    # =========================

    filename = "Raport_BDL.xlsx"


    df.to_excel(
        filename,
        index=False
    )


    wb = openpyxl.load_workbook(
        filename
    )


    ws = wb.active


    for cell in ws[1]:

        cell.font = Font(
            bold=True
        )


    wb.save(
        filename
    )



    pdf_file = export_pdf(df)

    return (
        df,
        filename,
        pdf_file
    )

# ============================
# PDF
# ============================

# ============================
# PDF IMPORTS
# ============================

from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph
)

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib import colors

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ============================
# EXPORT PDF
# ============================

def export_pdf(df):

    pdf_file = "Raport_BDL.pdf"


    # ============================
    # FONT POLSKIE ZNAKI
    # ============================

    font_path = (
        "/usr/share/fonts/truetype/dejavu/"
        "DejaVuSans.ttf"
    )


    pdfmetrics.registerFont(
        TTFont(
            "DejaVu",
            font_path
        )
    )


    # ============================
    # DOKUMENT LANDSCAPE A4
    # ============================

    doc = SimpleDocTemplate(

        pdf_file,

        pagesize=landscape(A4),

        rightMargin=25,

        leftMargin=25,

        topMargin=30,

        bottomMargin=30

    )


    styles = getSampleStyleSheet()


    title_style = ParagraphStyle(

        "Title",

        parent=styles["Heading1"],

        fontName="DejaVu",

        alignment=TA_CENTER,

        fontSize=14

    )


    normal_style = ParagraphStyle(

        "NormalPL",

        parent=styles["Normal"],

        fontName="DejaVu",

        fontSize=8

    )


    cell_style = ParagraphStyle(

        "CellPL",

        parent=styles["Normal"],

        fontName="DejaVu",

        fontSize=7

    )


    elements = []


    # Tytuł

    elements.append(

        Paragraph(

            "Raport GUS BDL",

            title_style

        )

    )


    elements.append(

        Paragraph(

            "Dane społeczno-ekonomiczne",

            normal_style

        )

    )


    # ============================
    # TABELA
    # ============================

    table_data = []


    # nagłówki

    table_data.append(

        [

            Paragraph(

                str(column),

                cell_style

            )

            for column in df.columns

        ]

    )


    # wartości

    for _, row in df.iterrows():

        table_data.append(

            [

                Paragraph(

                    str(value),

                    cell_style

                )

                for value in row

            ]

        )



    table = Table(

        table_data,

        repeatRows=1

    )


    table.setStyle(

        TableStyle(

            [

                (
                    "GRID",
                    (0,0),
                    (-1,-1),
                    0.3,
                    colors.black
                ),

                (
                    "BACKGROUND",
                    (0,0),
                    (-1,0),
                    colors.lightgrey
                ),

                (
                    "FONTNAME",
                    (0,0),
                    (-1,-1),
                    "DejaVu"
                ),

                (
                    "VALIGN",
                    (0,0),
                    (-1,-1),
                    "TOP"
                ),

                (
                    "ALIGN",
                    (0,0),
                    (-1,-1),
                    "CENTER"
                )

            ]

        )

    )


    elements.append(table)


    doc.build(elements)


    return pdf_file
    
# ============================
# GRADIO
# ============================

with gr.Blocks() as app:


    gr.Markdown(
"""
# 📊 Raport GUS BDL

### Instrukcja:

1. Najpierw kliknij:
**🔄 Aktualizuj najnowsze dane BDL**

2. Wpisz minimum 3 znaki nazwy jednostki.

3. Kliknij:
**🔎 Szukaj**

4. Użyj strzałki dropdown i wybierz jednostkę.

5. Kliknij:
**📊 Generuj raport**

Raport pokazuje:

- wybraną jednostkę, jej powiat i województwo

Najnowsze dane

- Stan ludności ogółem (dane roczne),

- Mediana wynagrodzeń miesięcznych brutto (dane miesięczne),

- Stopa bezrobocia rejestrowanego (dane miesięczne)

"""
    )



    update_btn = gr.Button(
        "🔄 Aktualizuj najnowsze dane BDL"
    )


    update_output = gr.Textbox(
        label="Status aktualizacji",
        lines=8
    )



    search_box = gr.Textbox(
        label="Szukaj jednostki",
        placeholder="np. Raszyn"
    )


    search_btn = gr.Button(
        "🔎 Szukaj"
    )


    dropdown = gr.Dropdown(
        label="Wybierz jednostkę",
        choices=[]
    )


    report_btn = gr.Button(
        "📊 Generuj raport"
    )


    table = gr.Dataframe(
        label="Raport",
        wrap=True
    )


    excel = gr.File(
        label="Excel"
    )
    
    pdf = gr.File(
    label="Raport PDF"
    )



    update_btn.click(

        update_latest_bdl,

        outputs=[
            update_output,
            gr.State()
        ]

    )



    search_btn.click(

        search_units,

        inputs=search_box,

        outputs=dropdown

    )



    report_btn.click(

        make_report,

        inputs=dropdown,

        outputs=[
            table,
            excel,
            pdf
        ]

    )



if __name__ == "__main__":

    app.launch()