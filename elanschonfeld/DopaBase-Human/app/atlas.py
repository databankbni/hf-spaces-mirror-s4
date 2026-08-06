"""Panel entrypoint for the first-class DopaBase Human atlas route."""

import sys
from pathlib import Path

import panel as pn


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

pn.extension("plotly", "tabulator", sizing_mode="stretch_width", loading_indicator=True)

from exploreseq.pages.atlas import build_atlas_page  # noqa: E402


build_atlas_page().servable()
