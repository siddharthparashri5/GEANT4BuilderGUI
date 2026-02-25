"""
Viewport Renderer [FIXED]
=================
Auto-detects best available 3D backend:
  1. PyOpenGL  (pip install PyOpenGL PyOpenGL_accelerate)
  2. Matplotlib 3D (always available, RECOMMENDED)

Renders Geant4 volumes as wireframe boxes/cylinders/spheres
with camera rotation, zoom, and volume highlighting.

FIXES:
- Better wireframe drawing (thicker lines for visibility)
- Proper axis scaling
- World volume is semi-transparent, not hidden
- Selection highlights with gold color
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
    ], dtype=np.float64)
    edges = [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),
             (6,7),(7,4),(0,4),(1,5),(2,6),(3,7)]
    return [(corners[a], corners[b]) for a,b in edges]


def _circle_points(cx, cy, cz, r, n=32, axis='z'):
    """Return n+1 points forming a circle (closed)."""
    t = np.linspace(0, 2*np.pi, n, endpoint=False)
    pts = []
    for i in range(n):
        a, b = r*np.cos(t[i]), r*np.sin(t[i])
        if axis == 'z':
            pts.append(np.array([cx+a, cy+b, cz], dtype=np.float64))
        elif axis == 'x':
            pts.append(np.array([cx, cy+a, cz+b], dtype=np.float64))
        else:
            pts.append(np.array([cx+a, cy, cz+b], dtype=np.float64))
    pts.append(pts[0])  # close loop
    return pts


def _tubs_lines(cx, cy, cz, rmin, rmax, hz):
    """Wireframe lines for a cylinder (G4Tubs)."""
    lines = []
    
    # Top and bottom circles
    for r in ([rmin, rmax] if rmin > 0 else [rmax]):
        ring_top = _circle_points(cx, cy, cz+hz, r, n=24)
        ring_bot = _circle_points(cx, cy, cz-hz, r, n=24)
        
        # Connect points in circles
        for i in range(len(ring_top)-1):
            lines.append((ring_top[i], ring_top[i+1]))
            lines.append((ring_bot[i], ring_bot[i+1]))
    
    # Axial lines connecting top to bottom
    for theta in np.linspace(0, 2*np.pi, 8, endpoint=False):
        x = cx + rmax*np.cos(theta)
        y = cy + rmax*np.sin(theta)
        lines.append((np.array([x,y,cz-hz], dtype=np.float64),
                      np.array([x,y,cz+hz], dtype=np.float64)))
    
    return lines


def _sphere_lines(cx, cy, cz, rmax, n=16):
    """Wireframe lines for a sphere (3 perpendicular great circles)."""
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
    
    try:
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
            # Approximate as box
            return _box_lines(tx, ty, tz,
                              max(sp.hx1, sp.hx2),
                              max(sp.hy1, sp.hy2), sp.hz)
        else:
            return _box_lines(tx, ty, tz, 50, 50, 50)
    except Exception as e:
        print(f"Error generating lines for {vol.name}: {e}")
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
    """3D viewport using Matplotlib — clean wireframe rendering."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._tree     = None
        self._selected = None   # uid

        self.fig = plt.figure(figsize=(6, 5), dpi=100)
        self.ax  = self.fig.add_subplot(111, projection='3d')
        self.fig.patch.set_facecolor("#ffffff")
        self.ax.set_facecolor("#ffffff")

        self.canvas  = FigureCanvas(self.fig)
        self.toolbar = NavigationToolbar(self.canvas, self)
        self.toolbar.setStyleSheet("background:#f5f5f5; color:#333;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.toolbar)
        lay.addWidget(self.canvas)

        self._style_axes()

    def _style_axes(self):
        """Style axes with light theme."""
        ax = self.ax
        ax.set_xlabel("X (mm)", color="#333", fontsize=10, fontweight='bold')
        ax.set_ylabel("Y (mm)", color="#333", fontsize=10, fontweight='bold')
        ax.set_zlabel("Z (mm)", color="#333", fontsize=10, fontweight='bold')
        
        # Pane styling
        for pane in [ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane]:
            pane.fill = False
            pane.set_edgecolor("#cccccc")
            pane.set_linewidth(0.5)
        
        ax.tick_params(colors="#666", labelsize=8, which='both')
        ax.grid(True, color="#e0e0e0", linestyle="-", linewidth=0.5, alpha=0.6)
        ax.xaxis.pane.set_edgecolor("#cccccc")
        ax.yaxis.pane.set_edgecolor("#cccccc")
        ax.zaxis.pane.set_edgecolor("#cccccc")

    def set_tree(self, tree):
        """Set the volume tree and refresh."""
        self._tree = tree
        self.refresh()

    def set_selected(self, uid: str):
        """Highlight a volume by UID."""
        self._selected = uid
        self.refresh()

    def refresh(self):
        """Redraw the 3D viewport."""
        if self._tree is None:
            return
        
        ax = self.ax
        ax.cla()
        self._style_axes()

        # Compute bounds for all volumes
        all_pts = []
        for uid, vol in self._tree.volumes.items():
            for pt_a, pt_b in volume_to_lines(vol):
                all_pts.append(pt_a)
                all_pts.append(pt_b)

        if all_pts:
            all_pts_arr = np.array(all_pts)
            x_min, x_max = all_pts_arr[:, 0].min(), all_pts_arr[:, 0].max()
            y_min, y_max = all_pts_arr[:, 1].min(), all_pts_arr[:, 1].max()
            z_min, z_max = all_pts_arr[:, 2].min(), all_pts_arr[:, 2].max()
            
            # Add 10% padding
            x_pad = (x_max - x_min) * 0.1 if (x_max - x_min) > 0 else 100
            y_pad = (y_max - y_min) * 0.1 if (y_max - y_min) > 0 else 100
            z_pad = (z_max - z_min) * 0.1 if (z_max - z_min) > 0 else 100
            
            ax.set_xlim(x_min - x_pad, x_max + x_pad)
            ax.set_ylim(y_min - y_pad, y_max + y_pad)
            ax.set_zlim(z_min - z_pad, z_max + z_pad)

        # Draw volumes
        for uid, vol in self._tree.volumes.items():
            if not vol.visible:
                continue
            
            r, g, b, a = vol.colour
            is_selected = (uid == self._selected)
            is_world = vol.is_world
            
            # Color scheme
            if is_selected:
                color = "#FFD700"  # Gold for selection
                lw = 2.5
                alpha = 1.0
            elif is_world:
                color = (0.8, 0.8, 0.8)
                lw = 0.8
                alpha = 0.3
            else:
                color = (r, g, b)
                lw = 1.2
                alpha = 0.8

            # Draw edges
            for pt_a, pt_b in volume_to_lines(vol):
                ax.plot([pt_a[0], pt_b[0]],
                        [pt_a[1], pt_b[1]],
                        [pt_a[2], pt_b[2]],
                        color=color, linewidth=lw, alpha=alpha, zorder=10)

            # Add label for non-world volumes
            if not is_world:
                t = vol.transform
                label_color = "#FFD700" if is_selected else "#444"
                ax.text(t.tx, t.ty, t.tz, f" {vol.name}",
                        color=label_color, fontsize=8, ha='left',
                        weight='bold' if is_selected else 'normal')

        ax.set_title("Geant4 Geometry Viewer", color="#333", fontsize=11,
                     fontweight='bold', pad=10)
        
        # Set initial view
        ax.view_init(elev=20, azim=-60)
        
        try:
            self.canvas.draw()
        except Exception as e:
            print(f"Draw error: {e}")

    def reset_view(self):
        """Reset to default view angle."""
        self.ax.view_init(elev=20, azim=-60)
        try:
            self.canvas.draw()
        except Exception as e:
            print(f"Reset view error: {e}")


# ════════════════════════════════════════════════════════════════════════
# Factory
# ════════════════════════════════════════════════════════════════════════

def create_viewport(parent=None) -> QWidget:
    """Return best available viewport widget."""
    backend = detect_backend()
    # Always use Matplotlib (universally reliable, PyOpenGL requires complex Qt setup)
    return MatplotlibViewport(parent)