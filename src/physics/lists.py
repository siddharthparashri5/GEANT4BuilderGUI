"""
Physics Lists
=============
Registry of Geant4 reference physics lists with descriptions,
modular EM/hadronic options, and optical physics toggle.
"""
from __future__ import annotations
from dataclasses import dataclass, field

# ── Reference physics lists ────────────────────────────────────────────
PHYSICS_LISTS = {
    # ── Standard lists ───────────────────────────────────────────────
    "FTFP_BERT": {
        "category": "Hadronic (recommended)",
        "description": (
            "Fritiof string model (FTF) + Bertini cascade (BERT). "
            "Best for hadron therapy, shielding, general high-energy physics. "
            "Recommended default for most simulations above 5 GeV."
        ),
        "use_case": "General purpose, hadronic shielding, accelerator physics",
    },
    "QGSP_BERT": {
        "category": "Hadronic",
        "description": (
            "Quark-Gluon String model (QGS) + Bertini cascade. "
            "Well-validated for high-energy hadronic interactions. "
            "Slightly slower than FTFP_BERT."
        ),
        "use_case": "High-energy physics experiments",
    },
    "QGSP_BIC": {
        "category": "Hadronic",
        "description": (
            "QGS Precompound + Binary Cascade (BIC). "
            "Better at intermediate energies (< 10 GeV) for nucleons. "
            "Good for spallation and isotope production studies."
        ),
        "use_case": "Spallation, isotope production, nuclear physics",
    },
    "FTFP_BERT_HP": {
        "category": "Hadronic + High-precision neutrons",
        "description": (
            "FTFP_BERT extended with high-precision (HP) neutron data "
            "below 20 MeV using evaluated nuclear data libraries (ENDF/B). "
            "Significantly slower but essential for neutron dosimetry."
        ),
        "use_case": "Neutron dosimetry, reactor physics, shielding with thermal neutrons",
    },
    "QGSP_BERT_HP": {
        "category": "Hadronic + High-precision neutrons",
        "description": (
            "QGSP_BERT with high-precision neutron transport below 20 MeV."
        ),
        "use_case": "Neutron transport, nuclear reactor simulation",
    },
    "QGSP_BIC_HP": {
        "category": "Hadronic + High-precision neutrons",
        "description": (
            "QGSP_BIC with HP neutron extension."
        ),
        "use_case": "Low-energy neutron studies",
    },
    # ── EM only ─────────────────────────────────────────────────────
    "FTFP_BERT_EMV": {
        "category": "EM (fast)",
        "description": (
            "FTFP_BERT with EM option 1 (fast, less precise). "
            "Suitable when EM accuracy is not critical."
        ),
        "use_case": "Fast simulations, calorimetry studies",
    },
    "FTFP_BERT_EMX": {
        "category": "EM (extended)",
        "description": (
            "FTFP_BERT with EM option 2 — better Bremsstrahlung and "
            "pair production models."
        ),
        "use_case": "Detailed EM shower studies",
    },
    "FTFP_BERT_EMZ": {
        "category": "EM (precise)",
        "description": (
            "FTFP_BERT with EM option 4 — most accurate EM physics. "
            "Uses G4EmStandardPhysics_option4. Slowest but most precise."
        ),
        "use_case": "Precision EM: medical dosimetry, detector R&D",
    },
    # ── Medical / low energy ─────────────────────────────────────────
    "Shielding": {
        "category": "Shielding",
        "description": (
            "Optimised for shielding calculations. Includes neutron HP, "
            "radioactive decay, and ion interactions."
        ),
        "use_case": "Radiation protection, shielding design",
    },
    "G4EmStandardPhysics_option4": {
        "category": "EM only (modular)",
        "description": (
            "Standalone EM physics with best precision for electrons, "
            "positrons, and photons. No hadronic physics."
        ),
        "use_case": "Pure EM simulations: X-ray, electron beam, optical",
    },
    "G4EmLivermorePhysics": {
        "category": "EM low-energy (Livermore)",
        "description": (
            "Livermore evaluated data libraries for low-energy EM physics "
            "(250 eV – 100 GeV). Best for X-ray / medical imaging."
        ),
        "use_case": "Medical imaging, X-ray simulation, low-energy electrons",
    },
    "G4EmPenelopePhysics": {
        "category": "EM low-energy (Penelope)",
        "description": (
            "PENELOPE-based low-energy EM physics. Excellent for medical "
            "dosimetry and radiation therapy."
        ),
        "use_case": "Medical dosimetry, radiation therapy",
    },
    "HADRONTHERAPY_1": {
        "category": "Medical / ion therapy",
        "description": (
            "Dedicated list for hadron therapy applications. "
            "Optimised for proton and ion beams in tissue."
        ),
        "use_case": "Proton therapy, carbon ion therapy",
    },
}

# Categories for grouping in GUI
CATEGORIES = [
    "Hadronic (recommended)",
    "Hadronic",
    "Hadronic + High-precision neutrons",
    "EM (fast)", "EM (extended)", "EM (precise)",
    "EM only (modular)", "EM low-energy (Livermore)",
    "EM low-energy (Penelope)",
    "Shielding", "Medical / ion therapy",
]

# ── Modular EM options ────────────────────────────────────────────────
EM_OPTIONS = {
    "Standard (option1)":  "G4EmStandardPhysics_option1",
    "Standard (option2)":  "G4EmStandardPhysics_option2",
    "Standard (option3)":  "G4EmStandardPhysics_option3",
    "Standard (option4)":  "G4EmStandardPhysics_option4",
    "Livermore":           "G4EmLivermorePhysics",
    "Penelope":            "G4EmPenelopePhysics",
}

# ── Hadronic options ──────────────────────────────────────────────────
HADRONIC_OPTIONS = {
    "None (EM only)":      "",
    "FTFP + Bertini":      "G4HadronPhysicsFTFP_BERT",
    "QGSP + Bertini":      "G4HadronPhysicsQGSP_BERT",
    "QGSP + BIC":          "G4HadronPhysicsQGSP_BIC",
}

# ── Decay options ─────────────────────────────────────────────────────
DECAY_OPTIONS = {
    "No decay":             "",
    "Standard decay":       "G4DecayPhysics",
    "Radioactive decay":    "G4RadioactiveDecayPhysics",
}

# ── Stopping options ──────────────────────────────────────────────────
STOPPING_OPTIONS = {
    "None":       "",
    "Standard":   "G4StoppingPhysics",
}


@dataclass
class PhysicsConfig:
    """All physics settings for the project."""
    use_reference_list: bool   = True
    reference_list:     str    = "FTFP_BERT"

    # Modular (used when use_reference_list=False)
    em_physics:       str = "Standard (option4)"
    hadronic_physics: str = "FTFP + Bertini"
    decay_physics:    str = "Standard decay"
    stopping_physics: str = "None"

    # Always-available toggles
    optical_physics:    bool  = False
    step_max:           float = 1.0    # mm (0 = no limit)
    cuts_gamma:         float = 1.0    # mm
    cuts_electron:      float = 1.0
    cuts_positron:      float = 1.0
    cuts_proton:        float = 1.0

    def list_name(self) -> str:
        if self.use_reference_list:
            return self.reference_list
        return "Custom (modular)"
