"""
Materials Database
==================
NIST material list, custom material builder,
optical properties (scintillators), surface properties.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

# ── NIST materials (subset — most commonly used) ───────────────────────
NIST_MATERIALS = [
    # Gases
    "G4_AIR", "G4_Galactic", "G4_N2", "G4_O2", "G4_He", "G4_Ar",
    "G4_CO2", "G4_METHANE",
    # Liquids
    "G4_WATER", "G4_lAr", "G4_lN2", "G4_ETHANOL",
    # Scintillators
    "G4_SODIUM_IODIDE", "G4_CESIUM_IODIDE", "G4_BGO",
    "G4_PLASTIC_SC_VINYLTOLUENE", "G4_ANTHRACENE",
    "G4_STILBENE", "G4_PVT",
    # Crystals / semiconductors
    "G4_Si", "G4_Ge", "G4_CsI", "G4_NaI", "G4_LaBr3",
    "G4_GERMANIUM", "G4_SILICON_DIOXIDE",
    # Metals
    "G4_Al", "G4_Fe", "G4_Cu", "G4_Pb", "G4_W", "G4_Au",
    "G4_Ag", "G4_Ti", "G4_Ni", "G4_Cr", "G4_Mo",
    "G4_STAINLESS-STEEL", "G4_BRASS",
    # Biological / medical
    "G4_TISSUE_SOFT_ICRP", "G4_BONE_COMPACT_ICRU",
    "G4_LUNG_ICRP", "G4_MUSCLE_SKELETAL_ICRP",
    "G4_ADIPOSE_TISSUE_ICRP", "G4_BRAIN_ICRP",
    # Shielding
    "G4_CONCRETE", "G4_POLYETHYLENE", "G4_POLYSTYRENE",
    "G4_Pb", "G4_PARAFFIN", "G4_BAKELITE",
    # Other
    "G4_KAPTON", "G4_MYLAR", "G4_TEFLON",
    "G4_GLASS_PLATE", "G4_PYREX_GLASS",
]

NIST_DESCRIPTIONS = {
    "G4_AIR":                    "Dry air at STP (N2+O2+Ar)",
    "G4_Galactic":               "Vacuum / galactic medium (~1e-25 g/cm³)",
    "G4_WATER":                  "Liquid water H₂O",
    "G4_SODIUM_IODIDE":          "NaI — classic gamma scintillator",
    "G4_BGO":                    "Bismuth germanate — PET/gamma detector",
    "G4_PLASTIC_SC_VINYLTOLUENE":"BC-408 type plastic scintillator",
    "G4_Si":                     "Silicon — semiconductor detector",
    "G4_Ge":                     "Germanium — HPGe detector",
    "G4_Pb":                     "Lead — gamma shielding",
    "G4_STAINLESS-STEEL":        "SS304 — structural material",
    "G4_lAr":                    "Liquid argon — noble liquid detector",
    "G4_TISSUE_SOFT_ICRP":       "Soft tissue — medical physics",
    "G4_CONCRETE":               "Standard concrete — radiation shielding",
    "G4_POLYETHYLENE":           "PE — neutron moderator/shielding",
}

# ── Elements (for custom materials) ───────────────────────────────────
ELEMENTS = {
    "H":  (1,  1.008),  "He": (2,  4.003),  "Li": (3,  6.941),
    "Be": (4,  9.012),  "B":  (5,  10.81),  "C":  (6,  12.01),
    "N":  (7,  14.01),  "O":  (8,  16.00),  "F":  (9,  19.00),
    "Ne": (10, 20.18),  "Na": (11, 22.99),  "Mg": (12, 24.31),
    "Al": (13, 26.98),  "Si": (14, 28.09),  "P":  (15, 30.97),
    "S":  (16, 32.07),  "Cl": (17, 35.45),  "Ar": (18, 39.95),
    "K":  (19, 39.10),  "Ca": (20, 40.08),  "Ti": (22, 47.87),
    "Cr": (24, 52.00),  "Mn": (25, 54.94),  "Fe": (26, 55.85),
    "Co": (27, 58.93),  "Ni": (28, 58.69),  "Cu": (29, 63.55),
    "Zn": (30, 65.38),  "Ge": (32, 72.63),  "Br": (35, 79.90),
    "Kr": (36, 83.80),  "Ag": (47, 107.87), "Cd": (48, 112.41),
    "In": (49, 114.82), "Sn": (50, 118.71), "I":  (53, 126.90),
    "Cs": (55, 132.91), "Ba": (56, 137.33), "La": (57, 138.91),
    "Ce": (58, 140.12), "Gd": (64, 157.25), "W":  (74, 183.84),
    "Pt": (78, 195.08), "Au": (79, 196.97), "Hg": (80, 200.59),
    "Pb": (82, 207.20), "Bi": (83, 208.98),
}


# ── Custom material dataclass ──────────────────────────────────────────
@dataclass
class ElementFraction:
    symbol:   str   = "H"
    fraction: float = 1.0   # mass fraction (0–1) or natoms (int mode)
    by_atom:  bool  = False  # True = natoms, False = mass fraction


@dataclass
class CustomMaterial:
    name:     str   = "MyMaterial"
    density:  float = 1.0    # g/cm³
    state:    str   = "solid"  # solid / liquid / gas
    temp:     float = 293.15   # K
    pressure: float = 1.0      # atm (gas only)
    elements: list[ElementFraction] = field(default_factory=list)

    def valid(self) -> tuple[bool, str]:
        if not self.name.strip():
            return False, "Material name is empty."
        if self.density <= 0:
            return False, "Density must be > 0."
        if not self.elements:
            return False, "Add at least one element."
        total = sum(e.fraction for e in self.elements
                    if not e.by_atom)
        if self.elements and not self.elements[0].by_atom:
            if abs(total - 1.0) > 0.01:
                return False, f"Mass fractions must sum to 1.0 (got {total:.3f})."
        return True, ""


# ── Optical properties (scintillator / Cherenkov) ──────────────────────
@dataclass
class OpticalProperty:
    """Energy-dependent optical property table."""
    name:    str         = "RINDEX"
    energies: list[float] = field(default_factory=list)   # eV
    values:   list[float] = field(default_factory=list)


OPTICAL_PRESETS = {
    "NaI(Tl)": {
        "RINDEX":        ([2.0, 4.0], [1.85, 1.85]),
        "ABSLENGTH":     ([2.0, 4.0], [50.0, 50.0]),   # cm
        "SCINTILLATIONYIELD": 38.,   # photons/keV
        "RESOLUTIONSCALE": 1.0,
        "FASTTIMECONSTANT": 250.,    # ns
    },
    "BGO": {
        "RINDEX":        ([2.0, 4.0], [2.15, 2.15]),
        "ABSLENGTH":     ([2.0, 4.0], [30.0, 30.0]),
        "SCINTILLATIONYIELD": 8.,
        "RESOLUTIONSCALE": 1.0,
        "FASTTIMECONSTANT": 300.,
    },
    "LYSO": {
        "RINDEX":        ([2.0, 4.0], [1.81, 1.81]),
        "ABSLENGTH":     ([2.0, 4.0], [20.0, 20.0]),
        "SCINTILLATIONYIELD": 32.,
        "RESOLUTIONSCALE": 1.0,
        "FASTTIMECONSTANT": 40.,
    },
    "Plastic BC-408": {
        "RINDEX":        ([2.0, 4.0], [1.58, 1.58]),
        "ABSLENGTH":     ([2.0, 4.0], [250.0, 250.0]),
        "SCINTILLATIONYIELD": 10.,
        "RESOLUTIONSCALE": 1.0,
        "FASTTIMECONSTANT": 2.1,
    },
}


@dataclass
class OpticalConfig:
    enabled:       bool  = False
    preset:        str   = "NaI(Tl)"
    scint_yield:   float = 38.0    # photons/keV
    fast_time:     float = 250.0   # ns
    slow_time:     float = 1000.0  # ns
    fast_fraction: float = 1.0
    rindex:        float = 1.85
    abs_length:    float = 50.0    # cm


# ── Surface properties ────────────────────────────────────────────────
SURFACE_MODELS  = ["glisur", "unified", "LUT", "dichroic"]
SURFACE_TYPES   = ["dielectric_metal", "dielectric_dielectric",
                   "dielectric_LUT",   "dielectric_dichroic"]
SURFACE_FINISHES = ["polished", "ground", "polishedfrontpainted",
                    "groundfrontpainted", "polishedbackpainted",
                    "groundbackpainted"]

@dataclass
class SurfaceConfig:
    enabled:     bool  = False
    name:        str   = "MySurface"
    vol1:        str   = ""
    vol2:        str   = ""
    model:       str   = "unified"
    surf_type:   str   = "dielectric_metal"
    finish:      str   = "polished"
    reflectivity: float = 0.9
    efficiency:   float = 0.0
    sigma_alpha:  float = 0.1   # ground finish roughness


# ── Material registry ─────────────────────────────────────────────────
class MaterialRegistry:
    """Holds all materials (NIST refs + custom) for the project."""

    def __init__(self):
        self.custom:   dict[str, CustomMaterial] = {}
        self.optical:  dict[str, OpticalConfig]  = {}  # keyed by vol_name
        self.surfaces: list[SurfaceConfig]       = []

    def add_custom(self, mat: CustomMaterial):
        self.custom[mat.name] = mat

    def remove_custom(self, name: str):
        self.custom.pop(name, None)

    def all_material_names(self) -> list[str]:
        return sorted(NIST_MATERIALS) + sorted(self.custom.keys())

    def set_optical(self, vol_name: str, cfg: OpticalConfig):
        self.optical[vol_name] = cfg

    def add_surface(self, surf: SurfaceConfig):
        self.surfaces.append(surf)

    def remove_surface(self, idx: int):
        if 0 <= idx < len(self.surfaces):
            self.surfaces.pop(idx)
