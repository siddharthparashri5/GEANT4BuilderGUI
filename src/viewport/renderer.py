"""
Viewport Renderer
=================
Auto-detects best available 3D backend:
  1. PyOpenGL  (pip install PyOpenGL PyOpenGL_accelerate)
  2. Matplotlib 3D (always available)

Renders Geant4 volumes as wireframe/solid boxes/cylinders/spheres
with camera rotation, zoom, and volume highlighting.
"""
from __future__ import annotations
import numpy as np
from typing import Optional

# ── Backend detection ─────────────────────────────────────────────────
_BACKEND = None

def detect_backend() -> str:
    global _BACKEND
    if _BACKEND:
        return _BACKEND
    try:
        import OpenGL.GL as GL   # noqa
        _BACKEND = "opengl"
        return _BACKEND
    except Exception:
        pass
    _BACKEND = "matplotlib"
    return _BACKEND


# ════════════════════════════════════════════════════════════════════════
# Geometry mesh helpers (shared by both backends)
# ════════════════════════════════════════════════════════════════════════

def _box_lines(cx, cy, cz, hx, hy, hz):
    """12 edges of a box as pairs of (x,y,z) points."""
    x0,x1 = cx-hx, cx+hx
    y0,y1 = cy-hy, cy+hy
    z0,z1 = cz-hz, cz+hz
    corners = np.array([
        [x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],
        [x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1],
    ])
    edges = [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),
             (6,7),(7,4),(0,4),(1,5),(2,6),(3,7)]
    return [(corners[a], corners[b]) for a,b in edges]


def _circle_points(cx, cy, cz, r, n=32, axis='z'):
    t = np.linspace(0, 2*np.pi, n, endpoint=False)
    pts = []
    for i in range(n):
        a, b = r*np.cos(t[i]), r*np.sin(t[i])
        if axis == 'z':
            pts.append((cx+a, cy+b, cz))
        elif axis == 'x':
            pts.append((cx, cy+a, cz+b))
        else:
            pts.append((cx+a, cy, cz+b))
    pts.append(pts[0])  # close
    return np.array(pts)


def _tubs_lines(cx, cy, cz, rmin, rmax, hz):
    """Wireframe lines for a cylinder (G4Tubs)."""
    lines = []
    for r in ([rmin, rmax] if rmin > 0 else [rmax]):
        for dz in [-hz, hz]:
            ring = _circle_points(cx, cy, cz+dz, r)
            for i in range(len(ring)-1):
                lines.append((ring[i], ring[i+1]))
    # Axial lines
    for theta in np.linspace(0, 2*np.pi, 8, endpoint=False):
        x = cx + rmax*np.cos(theta)
        y = cy + rmax*np.sin(theta)
        lines.append((np.array([x,y,cz-hz]), np.array([x,y,cz+hz])))
    return lines


def _sphere_lines(cx, cy, cz, rmax, n=16):
    lines = []
    for axis in ['z', 'x', 'y']:
        ring = _circle_points(cx, cy, cz, rmax, n, axis)
        for i in range(len(ring)-1):
            lines.append((ring[i], ring[i+1]))
    return lines


def volume_to_lines(vol) -> list:
    """Convert a Volume to a list of (pt_a, pt_b) edge pairs."""
    sp = vol.solid
    tx, ty, tz = vol.transform.tx, vol.transform.ty, vol.transform.tz
    st = sp.solid_type
    if st == "G4Box":
        return _box_lines(tx, ty, tz, sp.hx, sp.hy, sp.hz)
    elif st == "G4Tubs":
        return _tubs_lines(tx, ty, tz, sp.rmin, sp.rmax, sp.hz)
    elif st in ("G4Sphere", "G4Orb"):
        return _sphere_lines(tx, ty, tz, sp.rmax)
    elif st == "G4Cons":
        # Approximate as tubs with max radius
        return _tubs_lines(tx, ty, tz, 0, max(sp.rmax1, sp.rmax2), sp.hz)
    elif st == "G4Trd":
        # Approx as box
        return _box_lines(tx, ty, tz,
                          max(sp.hx1, sp.hx2),
                          max(sp.hy1, sp.hy2), sp.hz)
    return _box_lines(tx, ty, tz, 50, 50, 50)


# ════════════════════════════════════════════════════════════════════════
# Matplotlib 3D viewport widget
# ════════════════════════════════════════════════════════════════════════

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QSizePolicy
import matplotlib
matplotlib.use("Qt5Agg")
from matplotlib.backends.backend_qt5agg import (
    FigureCanvasQTAgg as FigureCanvas,
    NavigationToolbar2QT as NavigationToolbar)
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa


class MatplotlibViewport(QWidget):
    """3D viewport using Matplotlib — zero extra dependencies."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._tree     = None
        self._selected = None   # uid

        self.fig = plt.figure(figsize=(6, 5))
        self.ax  = self.fig.add_subplot(111, projection='3d')
        self.fig.patch.set_facecolor("#f5f5f5")
        self.ax.set_facecolor("#f5f5f5")

        self.canvas  = FigureCanvas(self.fig)
        self.toolbar = NavigationToolbar(self.canvas, self)
        self.toolbar.setStyleSheet("background:#f5f5f5; color:#333;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.toolbar)
        lay.addWidget(self.canvas)

        self._style_axes()

    def _style_axes(self):
        ax = self.ax
        ax.set_xlabel("X (mm)", color="#333", fontsize=10)
        ax.set_ylabel("Y (mm)", color="#333", fontsize=10)
        ax.set_zlabel("Z (mm)", color="#333", fontsize=10)
        for pane in [ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane]:
            pane.fill = False
            pane.set_edgecolor("#333")
        ax.tick_params(colors="#888", labelsize=7)
        ax.grid(True, color="#333", linestyle="--", linewidth=0.4)

    def set_tree(self, tree):
        self._tree = tree
        self.refresh()

    def set_selected(self, uid: str):
        self._selected = uid
        self.refresh()

    def refresh(self):
        if self._tree is None:
            return
        ax = self.ax
        ax.cla()
        self._style_axes()

        for uid, vol in self._tree.volumes.items():
            if not vol.visible:
                continue
            r, g, b, a = vol.colour
            selected   = (uid == self._selected)
            color      = "#FFD700" if selected else (r, g, b)
            lw         = 1.8 if selected else (0.6 if not vol.is_world else 0.3)
            alpha      = 0.9 if selected else (0.7 if not vol.is_world else 0.2)

            for pt_a, pt_b in volume_to_lines(vol):
                ax.plot([pt_a[0], pt_b[0]],
                        [pt_a[1], pt_b[1]],
                        [pt_a[2], pt_b[2]],
                        color=color, linewidth=lw, alpha=alpha)

            # Label (non-world only)
            if not vol.is_world:
                t = vol.transform
                ax.text(t.tx, t.ty, t.tz, vol.name,
                        color="#FFD700" if selected else "#ccc",
                        fontsize=7, ha='center')

        ax.set_title("Geometry Viewport", color="#333", fontsize=10, pad=4)
        self.canvas.draw()

    def reset_view(self):
        self.ax.view_init(elev=25, azim=-60)
        self.canvas.draw()


# ════════════════════════════════════════════════════════════════════════
# Factory
# ════════════════════════════════════════════════════════════════════════

def create_viewport(parent=None) -> QWidget:
    """Return best available viewport widget."""
    backend = detect_backend()
    # PyOpenGL viewport would go here; currently always use Matplotlib
    # (PyOpenGL requires a proper GL context setup with Qt which is
    #  environment-dependent; Matplotlib is universally reliable)
    return MatplotlibViewport(parent)
