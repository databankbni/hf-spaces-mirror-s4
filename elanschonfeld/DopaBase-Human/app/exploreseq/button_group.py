"""Grid layout for RadioButtonGroups that carry many long labels.

Bokeh renders a horizontal button group as a single non-wrapping flex row. With
few short labels that is fine, but the cluster-grouping selector carries eight
options, two of which spell out their levels ("Family (Sox6/Calb1/Gad2)",
"Disease (Kamath: Ctrl/PD/LBD)"). Their natural widths sum well past the tab
width, so the row overflows: labels collide, the trailing buttons are clipped,
and the control reads as one run-on strip rather than a set of choices.

``wide_radio_group`` re-lays the same widget as a uniform CSS grid. Columns are
equal width and the group wraps onto as many rows as it needs, so every label
stays fully visible and the choices line up. Labels wrap inside their button
rather than clipping, which keeps the control honest at narrow widths too.
"""

from __future__ import annotations

import panel as pn


def _auto_cols(n: int) -> int:
    """Column count that keeps the grid to two rows (three when very long)."""
    if n <= 4:
        return max(n, 1)
    if n <= 8:
        return (n + 1) // 2
    return (n + 2) // 3


def grid_css(ncols: int) -> str:
    """Stylesheet turning a bokeh button group into an ``ncols`` grid.

    Bokeh collapses the borders of adjacent buttons in a row (square inner
    corners, shared edges). Once the group wraps that looks wrong, so each
    button gets its own border and radius back.
    """
    return f"""
:host, .bk-input-group {{ width: 100% !important; display: block !important; }}
.bk-btn-group {{
  display: grid !important;
  grid-template-columns: repeat({ncols}, minmax(0, 1fr)) !important;
  gap: 4px !important;
  width: 100% !important;
  box-sizing: border-box !important;
}}
.bk-btn-group > .bk-btn {{
  flex: none !important;
  width: auto !important;
  min-width: 0 !important;
  max-width: none !important;
  margin: 0 !important;
  border-width: 1px !important;
  border-style: solid !important;
  border-radius: 6px !important;
  white-space: normal !important;
  overflow-wrap: anywhere;
  line-height: 1.2;
  padding: 6px 8px !important;
  font-size: 11.5px;
  min-height: 30px;
  display: flex !important;
  align-items: center;
  justify-content: center;
  text-align: center;
}}
@media (max-width: 760px) {{
  .bk-btn-group {{ grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }}
}}
"""


def wide_radio_group(*, options, value, ncols: int | None = None, **kw):
    """RadioButtonGroup laid out as a wrapping grid instead of one long row.

    The column count follows the option list. Callers may narrow `options`
    AFTER construction (the scDRS heatmap drops Disease and Dataset, 6 -> 4),
    which would otherwise leave a stylesheet cut for the old count: 4 buttons
    in a 3-column grid renders 3 + 1, stranding one option on its own row. So
    re-cut the grid whenever the options change, unless the caller pinned
    `ncols` explicitly.
    """
    cols = ncols if ncols is not None else _auto_cols(len(options))
    kw.setdefault("button_type", "default")
    kw.setdefault("button_style", "outline")
    kw.setdefault("sizing_mode", "stretch_width")
    stylesheets = list(kw.pop("stylesheets", []))
    widget = pn.widgets.RadioButtonGroup(
        options=options, value=value,
        stylesheets=stylesheets + [grid_css(cols)], **kw)

    if ncols is None:
        def _recut(event, _w=widget, _base=tuple(stylesheets)):
            _w.stylesheets = list(_base) + [grid_css(_auto_cols(len(event.new)))]
        widget.param.watch(_recut, "options")

    return widget
