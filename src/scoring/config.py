"""
Scoring & Output
================
Sensitive detector configuration, hits collections,
and ROOT histogram/ntuple output settings.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

# ── Hit quantities ─────────────────────────────────────────────────────
HIT_QUANTITIES = [
    "edep",            # energy deposit (MeV)
    "position_x",      # hit X (mm)
    "position_y",
    "position_z",
    "time",            # global time (ns)
    "trackID",
    "parentID",
    "particleName",
    "pdgCode",
    "stepLength",      # mm
    "kineticEnergy",   # MeV
    "volumeName",
    "copyNo",
]

# ── Output types ───────────────────────────────────────────────────────
OUTPUT_TYPES = [
    "ROOT TTree (ntuple)",
    "ROOT TH1F histogram",
    "ROOT TH2F histogram",
    "CSV text file",
]

ACCUMULATION_MODES = [
    "per_step",    # record every step
    "per_event",   # sum over event, record once
    "per_run",     # total over run
]


@dataclass
class SensitiveDetector:
    vol_name:    str         = ""
    sd_name:     str         = "MySD"
    hc_name:     str         = "MyHitsCollection"
    quantities:  list[str]   = field(default_factory=lambda: ["edep", "position_x", "position_y", "position_z", "time"])


@dataclass
class HistogramConfig:
    name:    str   = "h_edep"
    title:   str   = "Energy Deposit"
    quantity: str  = "edep"
    nbins:   int   = 200
    xmin:    float = 0.0
    xmax:    float = 10.0     # MeV
    xlabel:  str   = "Energy (MeV)"
    ylabel:  str   = "Counts"


@dataclass
class NtupleConfig:
    name:     str        = "hits"
    title:    str        = "Hits Ntuple"
    columns:  list[str]  = field(default_factory=lambda: [
        "edep", "x", "y", "z", "time", "trackID", "eventID"])


@dataclass
class ScoringConfig:
    """Complete scoring + output setup for the project."""
    root_filename:  str   = "output.root"
    sensitive_detectors: list[SensitiveDetector] = field(default_factory=list)
    histograms:  list[HistogramConfig] = field(default_factory=list)
    ntuples:     list[NtupleConfig]    = field(default_factory=list)
    accumulation: str = "per_event"

    # Run parameters
    n_events:    int   = 1000
    n_threads:   int   = 1          # 1 = sequential, >1 = MT
    seed:        int   = 12345
    verbose_run: int   = 0
    verbose_evt: int   = 0
    verbose_trk: int   = 0

    def add_sd(self, sd: SensitiveDetector):
        self.sensitive_detectors.append(sd)

    def remove_sd(self, idx: int):
        if 0 <= idx < len(self.sensitive_detectors):
            self.sensitive_detectors.pop(idx)

    def add_histogram(self, h: HistogramConfig):
        self.histograms.append(h)

    def add_ntuple(self, n: NtupleConfig):
        self.ntuples.append(n)
