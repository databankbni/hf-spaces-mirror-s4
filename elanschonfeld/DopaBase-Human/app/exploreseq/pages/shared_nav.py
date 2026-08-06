"""Shared navigation header and UI helpers for DopaBase Human."""
import panel as pn

PAGES = [
    ("Explorer", "/"),
]

_FONT = "Aptos, Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
_EMPTY_STATE_COLOR = "#5f6b76"

_NAV_CSS = """
<style>
.m2h-nav {
    display: flex;
    gap: 0;
    padding: 0 16px;
    background: #f5f7fa;
    border-bottom: 1px solid #e5e7eb;
    margin: -10px -10px 16px -10px;
    overflow-x: auto;
}
.m2h-nav a {
    padding: 12px 20px;
    text-decoration: none;
    font-family: Aptos, Inter, -apple-system, sans-serif;
    font-size: 13px;
    font-weight: 500;
    color: #6b7280;
    border-bottom: 3px solid transparent;
    transition: color 0.15s, border-color 0.15s;
    white-space: nowrap;
}
.m2h-nav a:hover {
    color: #374151;
}
.m2h-nav a.active {
    color: #111827;
    border-bottom-color: #27ae60;
    font-weight: 600;
}
</style>
"""

# Standard margins for all Plotly figures
PLOT_MARGINS = dict(l=50, r=30, t=35, b=45)


def build_nav(active_page: str) -> pn.pane.HTML:
    """Build navigation bar HTML. active_page should match a page label."""
    links = []
    for label, href in PAGES:
        active = label == active_page
        cls = ' class="active"' if active else ""
        current = ' aria-current="page"' if active else ""
        links.append(f'<a href="{href}"{cls}{current}>{label}</a>')
    html = (
        _NAV_CSS
        + '<nav class="m2h-nav" aria-label="DopaBase sections">'
        + "".join(links)
        + "</nav>"
    )
    return pn.pane.HTML(html, sizing_mode="stretch_width", margin=(0, 0, 0, 0))


def section_header(text: str) -> pn.pane.HTML:
    """Styled section header — reuse across all pages for consistency."""
    return pn.pane.HTML(
        f'<div style="font-family:{_FONT}; font-size:11px; font-weight:600; '
        f'color:#6b7280; text-transform:uppercase; letter-spacing:1px; '
        f'margin-bottom:6px; border-bottom:2px solid #27ae60; '
        f'padding-bottom:4px;">{text}</div>',
        sizing_mode="stretch_width",
    )


def empty_state(icon: str, title: str, subtitle: str = "") -> pn.pane.HTML:
    """Centered empty state placeholder."""
    sub_html = (
        f'<div style="font-size:12px; margin-top:4px;">{subtitle}</div>'
        if subtitle else ""
    )
    return pn.pane.HTML(
        f'<div role="status" aria-live="polite" style="text-align:center; '
        f'padding:60px 20px; color:{_EMPTY_STATE_COLOR}; '
        f'font-family:{_FONT};">'
        f'<div aria-hidden="true" style="font-size:32px; margin-bottom:12px;">{icon}</div>'
        f'<div style="font-size:14px; font-weight:500;">{title}</div>'
        f'{sub_html}</div>',
        sizing_mode="stretch_width",
    )


def build_page_template(title: str, active_page: str, sidebar=None, main=None):
    """Build a FastListTemplate with shared nav for a page."""
    nav = build_nav(active_page)

    main_content = [nav]
    if main:
        main_content.extend(main if isinstance(main, list) else [main])

    template = pn.template.FastListTemplate(
        title=f"DopaBase Human: {title}",
        sidebar=sidebar or [],
        main=main_content,
        accent_base_color="#27ae60",
        header_background="#f5f7fa",
        sidebar_width=310 if sidebar else 0,
        theme_toggle=False,
    )
    return template
