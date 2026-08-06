"""Declarative spectrum, flux-mode, and feature catalog."""

FEATURES = {
    "balmer-break": {"label": "Balmer break", "range": (0.350, 0.385)},
    "ca-hk": {"label": "Ca II H & K", "range": (0.388, 0.402)},
    "h-delta": {"label": "Hδ", "range": (0.405, 0.416)},
    "h-gamma": {"label": "Hγ", "range": (0.428, 0.439)},
    "h-beta": {"label": "Hβ", "range": (0.480, 0.492)},
    "mg-b": {"label": "Mg b", "range": (0.513, 0.522)},
    "na-d": {"label": "Na D", "range": (0.585, 0.593)},
    "h-alpha": {"label": "Hα", "range": (0.650, 0.663)},
    "ca-triplet": {"label": "Ca II triplet", "range": (0.845, 0.872)},
    "paschen-gamma": {"label": "Paschen γ", "range": (1.087, 1.101)},
    "paschen-beta": {"label": "Paschen β", "range": (1.275, 1.290)},
}

COMMON_FEATURES = ("balmer-break", "mg-b", "h-beta", "h-alpha", "ca-triplet")

FLUX_MODES = {
    "normalized": {"label": "Normalized", "axis": "Normalized flux"},
    "fnu": {"label": "Fν", "axis": "F<sub>ν</sub>"},
    "flambda": {"label": "Fλ", "axis": "F<sub>λ</sub>"},
}


def spectrum(label, title, stem, synthe_file):
    return {
        "label": label,
        "title": title,
        "cwc_files": tuple(
            f"grid/spec/synthe2025_{stem}_vmic2.00_{lower}_{upper}_v0.fits"
            for lower, upper in (("3000.0", "6800.0"), ("6800.0", "10000.0"), ("10000.0", "20000.0"))
        ),
        "officialmain_files": tuple(
            f"grid/spec/synthe2025_{stem}_officialmain_vmic2.00_{lower}_{upper}_v0.fits"
            for lower, upper in (("3000.0", "6800.0"), ("6800.0", "10000.0"), ("10000.0", "20000.0"))
        ),
        "synthe_file": synthe_file,
    }


SPECTRA = {
    "solar-dwarf": spectrum(
        "5750 K · log g = 4.50 · [Fe/H] = 0.00",
        "T<sub>eff</sub> = 5750 K · log g = 4.50 · [Fe/H] = 0.00 · [α/Fe] = 0.0",
        "5750", "at12_v2026_feh+0.00_afe+0.0_t05750g4.50.spec",
    ),
    "cool-giant": spectrum(
        "4250 K · log g = 1.50 · [Fe/H] = 0.00",
        "T<sub>eff</sub> = 4250 K · log g = 1.50 · [Fe/H] = 0.00 · [α/Fe] = 0.0",
        "4250g", "at12_v2026_feh+0.00_afe+0.0_t04250g1.50.spec",
    ),
    "hot-dwarf": spectrum(
        "8500 K · log g = 4.00 · [Fe/H] = 0.00",
        "T<sub>eff</sub> = 8500 K · log g = 4.00 · [Fe/H] = 0.00 · [α/Fe] = 0.0",
        "8500", "at12_v2026_feh+0.00_afe+0.0_t08500g4.00.spec",
    ),
    "metal-poor-giant": spectrum(
        "4250 K · log g = 1.50 · [Fe/H] = −2.00",
        "T<sub>eff</sub> = 4250 K · log g = 1.50 · [Fe/H] = −2.00 · [α/Fe] = 0.0",
        "4250mp", "at12_v2026_feh-2.00_afe+0.0_t04250g1.50.spec",
    ),
    "metal-poor-dwarf": spectrum(
        "5750 K · log g = 4.50 · [Fe/H] = −2.00",
        "T<sub>eff</sub> = 5750 K · log g = 4.50 · [Fe/H] = −2.00 · [α/Fe] = 0.0",
        "5750mp", "at12_v2026_feh-2.00_afe+0.0_t05750g4.50.spec",
    ),
    "cool-dwarf": spectrum(
        "3000 K · log g = 5.00 · [Fe/H] = 0.00",
        "T<sub>eff</sub> = 3000 K · log g = 5.00 · [Fe/H] = 0.00 · [α/Fe] = 0.0",
        "3000", "at12_v2026_feh+0.00_afe+0.0_t03000g5.00.spec",
    ),
    "very-hot-dwarf": spectrum(
        "10250 K · log g = 4.00 · [Fe/H] = 0.00",
        "T<sub>eff</sub> = 10250 K · log g = 4.00 · [Fe/H] = 0.00 · [α/Fe] = 0.0",
        "10250", "at12_v2026_feh+0.00_afe+0.0_t10250g4.00.spec",
    ),
}

# Numeric parameters used to present the catalog in a predictable scientific
# order without coupling the sort to the human-readable labels above.
SPECTRUM_SORT_KEYS = {
    "solar-dwarf": (5750, 4.50, 0.00),
    "cool-giant": (4250, 1.50, 0.00),
    "hot-dwarf": (8500, 4.00, 0.00),
    "metal-poor-giant": (4250, 1.50, -2.00),
    "metal-poor-dwarf": (5750, 4.50, -2.00),
    "cool-dwarf": (3000, 5.00, 0.00),
    "very-hot-dwarf": (10250, 4.00, 0.00),
}
