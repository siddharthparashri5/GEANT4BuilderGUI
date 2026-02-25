"""
Geometry Models
===============
Dataclasses for Geant4 solids, logical volumes, physical volumes.
Supports: G4Box, G4Sphere, G4Tubs, G4Cons + GDML import.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import uuid


# ── Rotation / Translation ─────────────────────────────────────────────
@dataclass
class Transform:
    tx: float = 0.0   # mm
    ty: float = 0.0
    tz: float = 0.0
    rx: float = 0.0   # degrees
    ry: float = 0.0
    rz: float = 0.0

    def is_identity(self):
        return all(v == 0.0 for v in [self.tx, self.ty, self.tz,
                                       self.rx, self.ry, self.rz])


# ── Solid types ────────────────────────────────────────────────────────
SOLID_TYPES = ["G4Box", "G4Sphere", "G4Tubs", "G4Cons", "G4Orb",
               "G4Trd", "GDML"]

@dataclass
class SolidParams:
    """Parameter dict keyed by solid type."""
    solid_type: str = "G4Box"

    # G4Box: hx, hy, hz (half-lengths in mm)
    hx: float = 100.0
    hy: float = 100.0
    hz: float = 100.0

    # G4Sphere: rmin, rmax, sphi, dphi, stheta, dtheta
    rmin:   float = 0.0
    rmax:   float = 50.0
    sphi:   float = 0.0
    dphi:   float = 360.0
    stheta: float = 0.0
    dtheta: float = 180.0

    # G4Tubs: rmin, rmax, hz, sphi, dphi
    # (reuses rmin, rmax, hz, sphi, dphi)

    # G4Cons: rmin1, rmax1, rmin2, rmax2, hz, sphi, dphi
    rmin1: float = 0.0
    rmax1: float = 30.0
    rmin2: float = 0.0
    rmax2: float = 50.0

    # G4Orb: rmax only

    # G4Trd: hx1, hx2, hy1, hy2, hz
    hx1: float = 50.0
    hx2: float = 30.0
    hy1: float = 50.0
    hy2: float = 30.0

    # GDML import
    gdml_file: str = ""

    def bbox(self) -> tuple:
        """Return approximate bounding box (hx, hy, hz) for viewport."""
        t = self.solid_type
        if t == "G4Box":
            return (self.hx, self.hy, self.hz)
        elif t in ("G4Sphere", "G4Orb"):
            return (self.rmax, self.rmax, self.rmax)
        elif t == "G4Tubs":
            return (self.rmax, self.rmax, self.hz)
        elif t == "G4Cons":
            r = max(self.rmax1, self.rmax2)
            return (r, r, self.hz)
        elif t == "G4Trd":
            return (max(self.hx1, self.hx2),
                    max(self.hy1, self.hy2), self.hz)
        return (50.0, 50.0, 50.0)


# ── Volume ─────────────────────────────────────────────────────────────
@dataclass
class Volume:
    uid:          str           = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name:         str           = "MyVolume"
    solid:        SolidParams   = field(default_factory=SolidParams)
    material:     str           = "G4_AIR"
    is_sensitive: bool          = False
    sd_name:      str           = ""
    colour:       tuple         = (0.2, 0.5, 0.8, 0.5)   # RGBA
    visible:      bool          = True
    # Placement inside parent
    parent_uid:   Optional[str] = None     # None = World
    transform:    Transform     = field(default_factory=Transform)
    copy_no:      int           = 0
    children:     list[str]     = field(default_factory=list)  # child UIDs

    @property
    def is_world(self) -> bool:
        return self.parent_uid is None and self.name == "World"

    def var_name(self) -> str:
        """C++ variable name stem."""
        return self.name.replace(" ", "_").replace("-", "_")


# ── Scene (collection of volumes) ─────────────────────────────────────
class VolumeTree:
    """
    Holds all volumes, maintains parent/child relationships.
    Root volume is always the World (parent_uid=None).
    """

    def __init__(self):
        self.volumes: dict[str, Volume] = {}
        self._init_world()

    def _init_world(self):
        world = Volume(uid="world", name="World",
                       material="G4_AIR",
                       colour=(0., 0., 0., 1))
        world.solid = SolidParams(solid_type="G4Box",
                                   hx=500, hy=500, hz=500)
        self.volumes["world"] = world

    @property
    def world(self) -> Volume:
        return self.volumes["world"]

    def add_volume(self, vol: Volume, parent_uid: str = "world"):
        vol.parent_uid = parent_uid
        self.volumes[vol.uid] = vol
        parent = self.volumes.get(parent_uid)
        if parent and vol.uid not in parent.children:
            parent.children.append(vol.uid)

    def remove_volume(self, uid: str):
        if uid == "world":
            return
        vol = self.volumes.pop(uid, None)
        if vol and vol.parent_uid:
            parent = self.volumes.get(vol.parent_uid)
            if parent and uid in parent.children:
                parent.children.remove(uid)
        # Remove children recursively
        for child_uid in list(vol.children if vol else []):
            self.remove_volume(child_uid)

    def get_children(self, uid: str) -> list[Volume]:
        vol = self.volumes.get(uid)
        if not vol:
            return []
        return [self.volumes[c] for c in vol.children
                if c in self.volumes]

    def all_volumes(self) -> list[Volume]:
        return list(self.volumes.values())

    def depth(self, uid: str) -> int:
        vol = self.volumes.get(uid)
        if not vol or vol.parent_uid is None:
            return 0
        return 1 + self.depth(vol.parent_uid)
