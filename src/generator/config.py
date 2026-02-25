"""
Primary Generator
=================
Configures the Geant4 primary particle source.
Supports: particle gun, GPS (General Particle Source), and isotropic point source.
"""
from __future__ import annotations
from dataclasses import dataclass, field

# ── Particle list ──────────────────────────────────────────────────────
PARTICLES = [
    "gamma", "e-", "e+", "proton", "neutron",
    "mu-", "mu+", "pi+", "pi-", "pi0",
    "kaon+", "kaon-", "kaon0L", "kaon0S",
    "alpha", "He3", "deuteron", "triton",
    "C12", "O16", "Pb208",
    "geantino", "chargedgeantino",
    "opticalphoton",
]

# ── Angular distribution types ─────────────────────────────────────────
ANGULAR_TYPES = [
    "fixed",          # single direction (cos/sin of angles)
    "isotropic",      # 4π isotropic
    "beam1d",         # beam along Z
    "beam2d",         # pencil beam with divergence
    "cos",            # cosine distribution
    "user",           # user-defined (generated as GPS)
]

# ── Energy distribution types ──────────────────────────────────────────
ENERGY_TYPES = [
    "mono",           # monoenergetic
    "gauss",          # Gaussian spread
    "uniform",        # flat spectrum
    "spectrum",       # histogram (points + values)
    "backtoback",     # 511 keV back-to-back (PET)
]

# ── Source shapes (for GPS) ────────────────────────────────────────────
SOURCE_SHAPES = [
    "Point", "Plane", "Sphere", "Cylinder", "Volume"
]


@dataclass
class EnergyConfig:
    dist_type: str   = "mono"
    mono_energy: float = 0.511   # MeV
    gauss_mean:  float = 0.511
    gauss_sigma: float = 0.01
    uni_emin:    float = 0.1
    uni_emax:    float = 1.0
    # Histogram (parallel arrays)
    spec_energies: list[float] = field(default_factory=list)
    spec_weights:  list[float] = field(default_factory=list)


@dataclass
class PositionConfig:
    shape:  str   = "Point"
    x: float = 0.0   # mm
    y: float = 0.0
    z: float = 0.0
    # For extended sources
    radius:  float = 0.0
    halfz:   float = 0.0
    halfx:   float = 0.0
    halfy:   float = 0.0


@dataclass
class DirectionConfig:
    ang_type: str   = "fixed"
    dx: float = 0.0
    dy: float = 0.0
    dz: float = 1.0   # default: along +Z
    mintheta: float = 0.0    # deg
    maxtheta: float = 180.0
    minphi:   float = 0.0
    maxphi:   float = 360.0


@dataclass
class GeneratorConfig:
    source_type:  str   = "gps"          # "gun" or "gps"
    particle:     str   = "gamma"
    n_particles:  int   = 1
    position:     PositionConfig   = field(default_factory=PositionConfig)
    direction:    DirectionConfig  = field(default_factory=DirectionConfig)
    energy:       EnergyConfig     = field(default_factory=EnergyConfig)
    # PET convenience
    back_to_back: bool  = False
    ion_Z:        int   = 0    # for ion beams
    ion_A:        int   = 0
