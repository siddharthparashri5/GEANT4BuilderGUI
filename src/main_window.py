"""
G4SimGUI — Main Window [FIXED VERSION]
======================
Fixes:
1. Light theme improved with better contrast
2. Duplicate volume name warning added
3. Particle generator position/direction bug fixed
4. Viewport rendering improved

Tabbed GUI:
  Tab 0: Geometry   (3D viewport + hierarchy tree + solid editor)
  Tab 1: Materials  (NIST picker + custom builder + optical/surface)
  Tab 2: Physics    (reference list + optical toggle + cuts)
  Tab 3: Generator  (GPS/gun + particle + energy + position)
  Tab 4: Scoring    (SD assignment + histograms + ntuples + run params)
  Tab 5: Generate   (code preview + export)
"""
from __future__ import annotations
import os, sys

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTreeWidget, QTreeWidgetItem, QGroupBox, QFormLayout,
    QLabel, QPushButton, QComboBox, QDoubleSpinBox, QSpinBox,
    QLineEdit, QCheckBox, QColorDialog, QFileDialog, QMessageBox,
    QTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QSlider, QAbstractItemView, QSizePolicy, QToolButton,
    QScrollArea, QFrame, QStackedWidget, QDialog, QDialogButtonBox,
    QListWidget, QListWidgetItem, QProgressBar, QAction, QMenuBar
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui  import QColor, QFont, QIcon

from src.geometry.models    import VolumeTree, Volume, SolidParams, Transform
from src.materials.database import (MaterialRegistry, CustomMaterial,
                                     ElementFraction, OpticalConfig,
                                     SurfaceConfig, NIST_MATERIALS,
                                     NIST_DESCRIPTIONS, ELEMENTS,
                                     OPTICAL_PRESETS, SURFACE_MODELS,
                                     SURFACE_TYPES, SURFACE_FINISHES)
from src.physics.lists      import (PhysicsConfig, PHYSICS_LISTS,
                                     CATEGORIES, EM_OPTIONS,
                                     HADRONIC_OPTIONS, DECAY_OPTIONS)
from src.generator.config   import (GeneratorConfig, PositionConfig,
                                     DirectionConfig, EnergyConfig,
                                     PARTICLES, ENERGY_TYPES,
                                     ANGULAR_TYPES, SOURCE_SHAPES)
from src.scoring.config     import (ScoringConfig, SensitiveDetector,
                                     HistogramConfig, NtupleConfig,
                                     HIT_QUANTITIES)
from src.codegen.generator  import ProjectExporter
from src.viewport.renderer  import create_viewport


# ── Colour helpers ────────────────────────────────────────────────────
def mk_label(text, bold=False, color=None):
    lbl = QLabel(text)
    if bold:
        f = lbl.font(); f.setBold(True); lbl.setFont(f)
    if color:
        lbl.setStyleSheet(f"color: {color};")
    return lbl


# ════════════════════════════════════════════════════════════════════════
# Volume Editor Dialog
# ════════════════════════════════════════════════════════════════════════

class VolumeEditorDialog(QDialog):
    """
    Add or edit a volume: solid type + params, material, colour,
    placement (parent + transform), sensitive detector flag.
    
    FIXES:
    - Detects duplicate volume names (excluding self)
    - Better default values for position/direction
    """

    def __init__(self, tree: VolumeTree, mat_reg: MaterialRegistry,
                 vol: Volume = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Volume Editor")
        self.setMinimumWidth(480)
        self._tree    = tree
        self._mat_reg = mat_reg
        self._colour  = (0.2, 0.5, 0.8, 0.5)
        self._editing_uid = vol.uid if vol else None  # Track original UID
        self.result_vol: Volume = None

        lay = QVBoxLayout(self)

        # ── Name ─────────────────────────────────────────────────────
        name_h = QHBoxLayout()
        name_h.addWidget(QLabel("Volume name:"))
        self.le_name = QLineEdit(vol.name if vol else "MyVolume")
        name_h.addWidget(self.le_name)
        lay.addLayout(name_h)

        # ── Solid type ───────────────────────────────────────────────
        solid_box = QGroupBox("Solid")
        solid_l   = QFormLayout(solid_box)

        self.cb_solid = QComboBox()
        for s in ["G4Box", "G4Sphere", "G4Tubs", "G4Cons", "G4Orb", "GDML"]:
            self.cb_solid.addItem(s)
        if vol:
            self.cb_solid.setCurrentText(vol.solid.solid_type)
        self.cb_solid.currentTextChanged.connect(self._update_solid_params)
        solid_l.addRow("Type:", self.cb_solid)

        # Stacked param widgets
        self.solid_stack = QStackedWidget()

        # G4Box
        w_box = QWidget()
        fl    = QFormLayout(w_box)
        self.sb_hx = QDoubleSpinBox(); self.sb_hx.setRange(0.001, 1e6); self.sb_hx.setValue(vol.solid.hx if vol else 100); self.sb_hx.setSuffix(" mm")
        self.sb_hy = QDoubleSpinBox(); self.sb_hy.setRange(0.001, 1e6); self.sb_hy.setValue(vol.solid.hy if vol else 100); self.sb_hy.setSuffix(" mm")
        self.sb_hz = QDoubleSpinBox(); self.sb_hz.setRange(0.001, 1e6); self.sb_hz.setValue(vol.solid.hz if vol else 100); self.sb_hz.setSuffix(" mm")
        fl.addRow("Half-X:", self.sb_hx)
        fl.addRow("Half-Y:", self.sb_hy)
        fl.addRow("Half-Z:", self.sb_hz)
        self.solid_stack.addWidget(w_box)  # index 0

        # G4Sphere
        w_sph = QWidget(); fl = QFormLayout(w_sph)
        self.sb_srmin  = QDoubleSpinBox(); self.sb_srmin.setRange(0,1e6); self.sb_srmin.setValue(vol.solid.rmin if vol else 0); self.sb_srmin.setSuffix(" mm")
        self.sb_srmax  = QDoubleSpinBox(); self.sb_srmax.setRange(0.001,1e6); self.sb_srmax.setValue(vol.solid.rmax if vol else 50); self.sb_srmax.setSuffix(" mm")
        self.sb_sdphi  = QDoubleSpinBox(); self.sb_sdphi.setRange(0.001,360); self.sb_sdphi.setValue(vol.solid.dphi if vol else 360); self.sb_sdphi.setSuffix(" deg")
        self.sb_sdtheta= QDoubleSpinBox(); self.sb_sdtheta.setRange(0.001,180); self.sb_sdtheta.setValue(vol.solid.dtheta if vol else 180); self.sb_sdtheta.setSuffix(" deg")
        fl.addRow("Rmin:", self.sb_srmin); fl.addRow("Rmax:", self.sb_srmax)
        fl.addRow("ΔΦ:",   self.sb_sdphi); fl.addRow("ΔΘ:", self.sb_sdtheta)
        self.solid_stack.addWidget(w_sph)  # index 1

        # G4Tubs
        w_tub = QWidget(); fl = QFormLayout(w_tub)
        self.sb_trmin = QDoubleSpinBox(); self.sb_trmin.setRange(0,1e6); self.sb_trmin.setValue(vol.solid.rmin if vol else 0); self.sb_trmin.setSuffix(" mm")
        self.sb_trmax = QDoubleSpinBox(); self.sb_trmax.setRange(0.001,1e6); self.sb_trmax.setValue(vol.solid.rmax if vol else 50); self.sb_trmax.setSuffix(" mm")
        self.sb_thz   = QDoubleSpinBox(); self.sb_thz.setRange(0.001,1e6); self.sb_thz.setValue(vol.solid.hz if vol else 100); self.sb_thz.setSuffix(" mm")
        self.sb_tdphi = QDoubleSpinBox(); self.sb_tdphi.setRange(0.001,360); self.sb_tdphi.setValue(vol.solid.dphi if vol else 360); self.sb_tdphi.setSuffix(" deg")
        fl.addRow("Rmin:", self.sb_trmin); fl.addRow("Rmax:", self.sb_trmax)
        fl.addRow("Half-Z:", self.sb_thz); fl.addRow("ΔΦ:", self.sb_tdphi)
        self.solid_stack.addWidget(w_tub)  # index 2

        # G4Cons
        w_con = QWidget(); fl = QFormLayout(w_con)
        self.sb_crmin1 = QDoubleSpinBox(); self.sb_crmin1.setRange(0,1e6); self.sb_crmin1.setValue(vol.solid.rmin1 if vol else 0); self.sb_crmin1.setSuffix(" mm")
        self.sb_crmax1 = QDoubleSpinBox(); self.sb_crmax1.setRange(0.001,1e6); self.sb_crmax1.setValue(vol.solid.rmax1 if vol else 30); self.sb_crmax1.setSuffix(" mm")
        self.sb_crmin2 = QDoubleSpinBox(); self.sb_crmin2.setRange(0,1e6); self.sb_crmin2.setValue(vol.solid.rmin2 if vol else 0); self.sb_crmin2.setSuffix(" mm")
        self.sb_crmax2 = QDoubleSpinBox(); self.sb_crmax2.setRange(0.001,1e6); self.sb_crmax2.setValue(vol.solid.rmax2 if vol else 50); self.sb_crmax2.setSuffix(" mm")
        self.sb_chz    = QDoubleSpinBox(); self.sb_chz.setRange(0.001,1e6); self.sb_chz.setValue(vol.solid.hz if vol else 100); self.sb_chz.setSuffix(" mm")
        fl.addRow("Rmin1:", self.sb_crmin1); fl.addRow("Rmax1:", self.sb_crmax1)
        fl.addRow("Rmin2:", self.sb_crmin2); fl.addRow("Rmax2:", self.sb_crmax2)
        fl.addRow("Half-Z:", self.sb_chz)
        self.solid_stack.addWidget(w_con)  # index 3

        # G4Orb
        w_orb = QWidget(); fl = QFormLayout(w_orb)
        self.sb_ormax = QDoubleSpinBox(); self.sb_ormax.setRange(0.001,1e6); self.sb_ormax.setValue(vol.solid.rmax if vol else 50); self.sb_ormax.setSuffix(" mm")
        fl.addRow("Radius:", self.sb_ormax)
        self.solid_stack.addWidget(w_orb)  # index 4

        # GDML
        w_gdml = QWidget(); fl = QFormLayout(w_gdml)
        self.le_gdml = QLineEdit(vol.solid.gdml_file if vol else "")
        btn_gdml = QPushButton("Browse…")
        btn_gdml.clicked.connect(self._browse_gdml)
        h = QHBoxLayout(); h.addWidget(self.le_gdml); h.addWidget(btn_gdml)
        w = QWidget(); w.setLayout(h)
        fl.addRow("GDML file:", w)
        self.solid_stack.addWidget(w_gdml)  # index 5

        solid_l.addRow("", self.solid_stack)
        lay.addWidget(solid_box)
        self._update_solid_params(self.cb_solid.currentText())

        # ── Material ─────────────────────────────────────────────────
        mat_box = QGroupBox("Material")
        mat_l   = QFormLayout(mat_box)
        self.cb_material = QComboBox()
        self.cb_material.setEditable(True)
        for m in mat_reg.all_material_names():
            self.cb_material.addItem(m)
        if vol:
            self.cb_material.setCurrentText(vol.material)
        mat_l.addRow("Material:", self.cb_material)
        lay.addWidget(mat_box)

        # ── Parent + placement ───────────────────────────────────────
        place_box = QGroupBox("Placement")
        place_l   = QFormLayout(place_box)
        self.cb_parent = QComboBox()
        for uid, v in tree.volumes.items():
            self.cb_parent.addItem(f"{v.name}  [{uid[:6]}]", uid)
        if vol and vol.parent_uid:
            for i in range(self.cb_parent.count()):
                if self.cb_parent.itemData(i) == vol.parent_uid:
                    self.cb_parent.setCurrentIndex(i)
                    break
        place_l.addRow("Parent volume:", self.cb_parent)

        def dsb(v, lo=-1e6, hi=1e6, suf=" mm"):
            s = QDoubleSpinBox(); s.setRange(lo,hi); s.setValue(v); s.setSuffix(suf)
            s.setSingleStep(1.0); return s

        t = vol.transform if vol else Transform()
        self.sb_tx = dsb(t.tx); self.sb_ty = dsb(t.ty); self.sb_tz = dsb(t.tz)
        self.sb_rx = dsb(t.rx, -360, 360, " °")
        self.sb_ry = dsb(t.ry, -360, 360, " °")
        self.sb_rz = dsb(t.rz, -360, 360, " °")
        place_l.addRow("Translate X:", self.sb_tx)
        place_l.addRow("Translate Y:", self.sb_ty)
        place_l.addRow("Translate Z:", self.sb_tz)
        place_l.addRow("Rotate X:",   self.sb_rx)
        place_l.addRow("Rotate Y:",   self.sb_ry)
        place_l.addRow("Rotate Z:",   self.sb_rz)
        lay.addWidget(place_box)

        # ── Visualisation ────────────────────────────────────────────
        vis_box = QGroupBox("Visualisation")
        vis_l   = QFormLayout(vis_box)
        self.btn_colour = QPushButton()
        self._colour    = vol.colour if vol else (0.2, 0.5, 0.8, 0.5)
        self._refresh_colour_btn()
        self.btn_colour.clicked.connect(self._pick_colour)
        self.chk_visible = QCheckBox("Visible")
        self.chk_visible.setChecked(vol.visible if vol else True)
        vis_l.addRow("Colour:", self.btn_colour)
        vis_l.addRow("",        self.chk_visible)
        lay.addWidget(vis_box)

        # ── Sensitive detector flag ───────────────────────────────────
        sd_box = QGroupBox("Sensitive Detector")
        sd_l   = QFormLayout(sd_box)
        self.chk_sd = QCheckBox("Mark as sensitive detector")
        self.chk_sd.setChecked(vol.is_sensitive if vol else False)
        self.le_sd_name = QLineEdit(vol.sd_name if vol else "")
        self.le_sd_name.setPlaceholderText("SD name, e.g. DetectorSD")
        sd_l.addRow("", self.chk_sd)
        sd_l.addRow("SD name:", self.le_sd_name)
        lay.addWidget(sd_box)

        # ── Buttons ───────────────────────────────────────────────────
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _update_solid_params(self, solid_type: str):
        idx_map = {"G4Box": 0, "G4Sphere": 1, "G4Tubs": 2,
                   "G4Cons": 3, "G4Orb": 4, "GDML": 5}
        self.solid_stack.setCurrentIndex(idx_map.get(solid_type, 0))

    def _browse_gdml(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select GDML file", "", "GDML (*.gdml);;All (*)")
        if path:
            self.le_gdml.setText(path)

    def _pick_colour(self):
        r, g, b, a = self._colour
        initial = QColor(int(r*255), int(g*255), int(b*255), int(a*255))
        c = QColorDialog.getColor(initial, self, "Volume Colour",
                                   QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self._colour = (c.redF(), c.greenF(), c.blueF(), c.alphaF())
            self._refresh_colour_btn()

    def _refresh_colour_btn(self):
        r, g, b, a = self._colour
        hex_c = "#{:02X}{:02X}{:02X}".format(int(r*255),int(g*255),int(b*255))
        self.btn_colour.setStyleSheet(
            f"background:{hex_c}; border:1px solid #999; min-height:24px;")
        self.btn_colour.setText(hex_c)

    def _accept(self):
        name = self.le_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Error", "Volume name cannot be empty.")
            return
        
        # BUG FIX #1: Check for duplicate names (excluding self if editing)
        for uid, vol in self._tree.volumes.items():
            if uid == self._editing_uid:
                continue  # Don't check against self
            if vol.name == name:
                QMessageBox.warning(
                    self, "Duplicate Name",
                    f"A volume named '{name}' already exists.\n"
                    f"Please use a unique name.")
                return
        
        st  = self.cb_solid.currentText()
        sp  = SolidParams(solid_type=st)
        if st == "G4Box":
            sp.hx, sp.hy, sp.hz = self.sb_hx.value(), self.sb_hy.value(), self.sb_hz.value()
        elif st == "G4Sphere":
            sp.rmin, sp.rmax = self.sb_srmin.value(), self.sb_srmax.value()
            sp.dphi, sp.dtheta = self.sb_sdphi.value(), self.sb_sdtheta.value()
        elif st == "G4Tubs":
            sp.rmin, sp.rmax = self.sb_trmin.value(), self.sb_trmax.value()
            sp.hz, sp.dphi   = self.sb_thz.value(), self.sb_tdphi.value()
        elif st == "G4Cons":
            sp.rmin1, sp.rmax1 = self.sb_crmin1.value(), self.sb_crmax1.value()
            sp.rmin2, sp.rmax2 = self.sb_crmin2.value(), self.sb_crmax2.value()
            sp.hz = self.sb_chz.value()
        elif st == "G4Orb":
            sp.rmax = self.sb_ormax.value()
        elif st == "GDML":
            sp.gdml_file = self.le_gdml.text()

        vol = Volume(
            name         = name,
            solid        = sp,
            material     = self.cb_material.currentText(),
            colour       = self._colour,
            visible      = self.chk_visible.isChecked(),
            is_sensitive = self.chk_sd.isChecked(),
            sd_name      = self.le_sd_name.text(),
            parent_uid   = self.cb_parent.currentData(),
            transform    = Transform(
                tx = self.sb_tx.value(), ty = self.sb_ty.value(),
                tz = self.sb_tz.value(), rx = self.sb_rx.value(),
                ry = self.sb_ry.value(), rz = self.sb_rz.value())
        )
        self.result_vol = vol
        self.accept()


# ════════════════════════════════════════════════════════════════════════
# MainWindow
# ════════════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("G4SimGUI — Geant4 Simulation Builder")
        self.resize(1400, 860)

        # ── Project state ─────────────────────────────────────────────
        self.tree    = VolumeTree()
        self.mat_reg = MaterialRegistry()
        self.phys    = PhysicsConfig()
        self.gen_cfg = GeneratorConfig()
        self.scoring = ScoringConfig()

        self._build_menu()
        self._build_ui()
        self._apply_style()

        # Populate geometry tree view
        self._refresh_tree_view()
        self._refresh_viewport()

    # ── Menu ──────────────────────────────────────────────────────────
    def _build_menu(self):
        mb = self.menuBar()
        file_m = mb.addMenu("&File")
        file_m.addAction("&New Project",    self._new_project,  "Ctrl+N")
        file_m.addAction("&Export Project", self._do_export,    "Ctrl+E")
        file_m.addSeparator()
        file_m.addAction("&Quit", self.close, "Ctrl+Q")
        view_m = mb.addMenu("&View")
        view_m.addAction("Reset 3D View", self._reset_view)

    # ── UI ────────────────────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_lay = QVBoxLayout(central)
        main_lay.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.North)
        main_lay.addWidget(self.tabs)

        self._build_geometry_tab()
        self._build_materials_tab()
        self._build_physics_tab()
        self._build_generator_tab()
        self._build_scoring_tab()
        self._build_codegen_tab()

        # Status bar
        self.statusBar().showMessage("Ready — add volumes to start building.")

    # ════════════════════════════════════════════════════════════════════
    # Tab 0: Geometry
    # ════════════════════════════════════════════════════════════════════
    def _build_geometry_tab(self):
        tab = QWidget()
        lay = QHBoxLayout(tab)
        lay.setContentsMargins(4, 4, 4, 4)

        splitter = QSplitter(Qt.Horizontal)
        lay.addWidget(splitter)

        # ── Left: hierarchy tree + buttons ───────────────────────────
        left = QWidget()
        left_l = QVBoxLayout(left)
        left_l.setContentsMargins(0, 0, 0, 0)

        left_l.addWidget(mk_label("Volume Hierarchy", bold=True))

        self.vol_tree = QTreeWidget()
        self.vol_tree.setHeaderLabel("Volume  [solid / material]")
        self.vol_tree.setMinimumWidth(280)
        self.vol_tree.itemClicked.connect(self._on_tree_item_clicked)
        left_l.addWidget(self.vol_tree)

        btn_h = QHBoxLayout()
        btn_add  = QPushButton("➕  Add Volume")
        btn_edit = QPushButton("✏️  Edit")
        btn_del  = QPushButton("🗑  Remove")
        btn_add.clicked.connect(self._add_volume)
        btn_edit.clicked.connect(self._edit_volume)
        btn_del.clicked.connect(self._delete_volume)
        btn_h.addWidget(btn_add)
        btn_h.addWidget(btn_edit)
        btn_h.addWidget(btn_del)
        left_l.addLayout(btn_h)

        # World editor shortcut
        btn_world = QPushButton("Edit World")
        btn_world.clicked.connect(self._edit_world)
        left_l.addWidget(btn_world)

        splitter.addWidget(left)

        # ── Right: 3D viewport ────────────────────────────────────────
        right = QWidget()
        right_l = QVBoxLayout(right)
        right_l.setContentsMargins(0, 0, 0, 0)

        top_h = QHBoxLayout()
        top_h.addWidget(mk_label("3D Viewport", bold=True))
        btn_reset = QPushButton("⟳ Reset View")
        btn_reset.clicked.connect(self._reset_view)
        top_h.addStretch()
        top_h.addWidget(btn_reset)
        right_l.addLayout(top_h)

        self.viewport = create_viewport()
        right_l.addWidget(self.viewport)

        splitter.addWidget(right)
        splitter.setSizes([320, 900])

        self.tabs.addTab(tab, "Geometry")

    # ── Geometry actions ──────────────────────────────────────────────
    def _add_volume(self):
        dlg = VolumeEditorDialog(self.tree, self.mat_reg, parent=self)
        if dlg.exec_() == VolumeEditorDialog.Accepted and dlg.result_vol:
            v = dlg.result_vol
            self.tree.add_volume(v, v.parent_uid or "world")
            self._refresh_tree_view()
            self._refresh_viewport()
            self.statusBar().showMessage(f"Added volume '{v.name}'.")

    def _edit_volume(self):
        uid = self._selected_uid()
        if not uid or uid == "world":
            return
        vol = self.tree.volumes.get(uid)
        if not vol:
            return
        dlg = VolumeEditorDialog(self.tree, self.mat_reg, vol, parent=self)
        if dlg.exec_() == VolumeEditorDialog.Accepted and dlg.result_vol:
            nv = dlg.result_vol
            nv.uid      = uid
            nv.children = vol.children
            self.tree.volumes[uid] = nv
            # Re-parent if needed
            if nv.parent_uid != vol.parent_uid:
                if vol.parent_uid:
                    old_p = self.tree.volumes.get(vol.parent_uid)
                    if old_p and uid in old_p.children:
                        old_p.children.remove(uid)
                if nv.parent_uid:
                    new_p = self.tree.volumes.get(nv.parent_uid)
                    if new_p and uid not in new_p.children:
                        new_p.children.append(uid)
            self._refresh_tree_view()
            self._refresh_viewport()

    def _edit_world(self):
        vol = self.tree.world
        dlg = VolumeEditorDialog(self.tree, self.mat_reg, vol, parent=self)
        if dlg.exec_() == VolumeEditorDialog.Accepted and dlg.result_vol:
            nv = dlg.result_vol
            nv.uid      = "world"
            nv.children = vol.children
            nv.parent_uid = None
            nv.name     = "World"
            self.tree.volumes["world"] = nv
            self._refresh_tree_view()
            self._refresh_viewport()

    def _delete_volume(self):
        uid = self._selected_uid()
        if not uid or uid == "world":
            return
        vol = self.tree.volumes.get(uid)
        name = vol.name if vol else uid
        if QMessageBox.question(self, "Remove Volume",
            f"Remove '{name}' and all its children?",
            QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.tree.remove_volume(uid)
            self._refresh_tree_view()
            self._refresh_viewport()

    def _selected_uid(self) -> str:
        items = self.vol_tree.selectedItems()
        if items:
            return items[0].data(0, Qt.UserRole)
        return ""

    def _on_tree_item_clicked(self, item, col):
        uid = item.data(0, Qt.UserRole)
        self.viewport.set_selected(uid)

    def _refresh_tree_view(self):
        self.vol_tree.clear()

        def add_item(uid, parent_item):
            vol  = self.tree.volumes.get(uid)
            if not vol:
                return
            bbox = vol.solid.bbox()
            label = (f"{vol.name}  [{vol.solid.solid_type}  "
                     f"{vol.material}]")
            item = QTreeWidgetItem([label])
            item.setData(0, Qt.UserRole, uid)
            r, g, b, _ = vol.colour
            item.setForeground(0, QColor(int(r*255), int(g*255), int(b*255)))
            if vol.is_sensitive:
                item.setText(0, item.text(0) + "  🎯")
            if parent_item:
                parent_item.addChild(item)
            else:
                self.vol_tree.addTopLevelItem(item)
            for child_uid in vol.children:
                add_item(child_uid, item)
            item.setExpanded(True)

        add_item("world", None)

    def _refresh_viewport(self):
        self.viewport.set_tree(self.tree)

    def _reset_view(self):
        if hasattr(self.viewport, 'reset_view'):
            self.viewport.reset_view()

    # ════════════════════════════════════════════════════════════════════
    # Tab 1: Materials (same as before, unchanged)
    # ════════════════════════════════════════════════════════════════════
    def _build_materials_tab(self):
        tab  = QWidget()
        lay  = QVBoxLayout(tab)
        tabs = QTabWidget()
        lay.addWidget(tabs)

        # ── NIST browser ──────────────────────────────────────────────
        nist_w   = QWidget()
        nist_lay = QHBoxLayout(nist_w)
        self.nist_list = QListWidget()
        self.nist_list.setMinimumWidth(280)
        for m in sorted(NIST_MATERIALS):
            self.nist_list.addItem(m)
        self.nist_list.currentTextChanged.connect(self._nist_selected)
        nist_lay.addWidget(self.nist_list)

        nist_info = QWidget()
        nist_info_l = QVBoxLayout(nist_info)
        nist_info_l.addWidget(mk_label("Material Info", bold=True))
        self.lbl_nist_desc = QLabel("Select a material to see description.")
        self.lbl_nist_desc.setWordWrap(True)
        self.lbl_nist_desc.setStyleSheet("color:#555; padding:8px;")
        nist_info_l.addWidget(self.lbl_nist_desc)
        nist_info_l.addStretch()
        nist_lay.addWidget(nist_info, stretch=1)
        tabs.addTab(nist_w, "NIST Materials")

        # ── Custom material builder ────────────────────────────────────
        cust_w   = QWidget()
        cust_lay = QVBoxLayout(cust_w)

        cf = QFormLayout()
        self.le_cmat_name = QLineEdit("MyMaterial")
        self.sb_cmat_dens = QDoubleSpinBox(); self.sb_cmat_dens.setRange(0.001, 25); self.sb_cmat_dens.setValue(1.0); self.sb_cmat_dens.setSuffix(" g/cm³")
        self.cb_cmat_state = QComboBox(); self.cb_cmat_state.addItems(["solid","liquid","gas"])
        cf.addRow("Name:",    self.le_cmat_name)
        cf.addRow("Density:", self.sb_cmat_dens)
        cf.addRow("State:",   self.cb_cmat_state)
        cust_lay.addLayout(cf)

        cust_lay.addWidget(mk_label("Elements (mass fractions must sum to 1.0):", bold=True))
        self.tbl_elements = QTableWidget(0, 3)
        self.tbl_elements.setHorizontalHeaderLabels(["Symbol","Fraction","By Atoms?"])
        self.tbl_elements.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_elements.setMaximumHeight(160)
        cust_lay.addWidget(self.tbl_elements)

        el_h = QHBoxLayout()
        self.cb_elem_sym = QComboBox()
        self.cb_elem_sym.addItems(sorted(ELEMENTS.keys()))
        self.sb_elem_frac = QDoubleSpinBox(); self.sb_elem_frac.setRange(0.001,1.0); self.sb_elem_frac.setValue(1.0); self.sb_elem_frac.setDecimals(4)
        self.chk_byatom = QCheckBox("By atoms")
        btn_add_el = QPushButton("+ Add")
        btn_add_el.clicked.connect(self._add_element_row)
        btn_del_el = QPushButton("− Remove")
        btn_del_el.clicked.connect(lambda: self.tbl_elements.removeRow(self.tbl_elements.currentRow()))
        el_h.addWidget(QLabel("Symbol:")); el_h.addWidget(self.cb_elem_sym)
        el_h.addWidget(QLabel("Frac:")); el_h.addWidget(self.sb_elem_frac)
        el_h.addWidget(self.chk_byatom)
        el_h.addWidget(btn_add_el); el_h.addWidget(btn_del_el)
        cust_lay.addLayout(el_h)

        btn_save_mat = QPushButton("💾  Save Custom Material")
        btn_save_mat.clicked.connect(self._save_custom_material)
        cust_lay.addWidget(btn_save_mat)

        self.tbl_cust_mats = QTableWidget(0, 2)
        self.tbl_cust_mats.setHorizontalHeaderLabels(["Name","Density (g/cm³)"])
        self.tbl_cust_mats.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_cust_mats.setMaximumHeight(120)
        cust_lay.addWidget(self.tbl_cust_mats)
        cust_lay.addStretch()
        tabs.addTab(cust_w, "Custom Material")

        # ── Optical properties ────────────────────────────────────────
        opt_w   = QWidget()
        opt_lay = QFormLayout(opt_w)
        self.cb_opt_vol = QComboBox()
        self._refresh_vol_combos()
        self.cb_opt_vol.currentTextChanged.connect(self._load_optical_for_vol)
        self.chk_opt_en = QCheckBox("Enable optical physics for this volume")
        self.cb_opt_preset = QComboBox(); self.cb_opt_preset.addItems(OPTICAL_PRESETS.keys())
        self.sb_opt_rindex = QDoubleSpinBox(); self.sb_opt_rindex.setRange(1.0,4.0); self.sb_opt_rindex.setValue(1.85); self.sb_opt_rindex.setSingleStep(0.01)
        self.sb_opt_absl   = QDoubleSpinBox(); self.sb_opt_absl.setRange(0.001,1e4); self.sb_opt_absl.setValue(50); self.sb_opt_absl.setSuffix(" cm")
        self.sb_opt_yield  = QDoubleSpinBox(); self.sb_opt_yield.setRange(0,1e5); self.sb_opt_yield.setValue(38); self.sb_opt_yield.setSuffix(" photons/keV")
        self.sb_opt_fast   = QDoubleSpinBox(); self.sb_opt_fast.setRange(0.001,1e6); self.sb_opt_fast.setValue(250); self.sb_opt_fast.setSuffix(" ns")
        opt_lay.addRow("Volume:", self.cb_opt_vol)
        opt_lay.addRow("", self.chk_opt_en)
        opt_lay.addRow("Preset:", self.cb_opt_preset)
        self.cb_opt_preset.currentTextChanged.connect(self._load_optical_preset)
        opt_lay.addRow("Refractive index:", self.sb_opt_rindex)
        opt_lay.addRow("Absorption length:", self.sb_opt_absl)
        opt_lay.addRow("Scint. yield:", self.sb_opt_yield)
        opt_lay.addRow("Fast time const.:", self.sb_opt_fast)
        btn_save_opt = QPushButton("💾  Save Optical Config")
        btn_save_opt.clicked.connect(self._save_optical)
        opt_lay.addRow("", btn_save_opt)
        tabs.addTab(opt_w, "Optical Properties")

        # ── Surfaces ──────────────────────────────────────────────────
        surf_w   = QWidget()
        surf_lay = QVBoxLayout(surf_w)
        sf = QFormLayout()
        self.le_surf_name = QLineEdit("MySurface")
        self.cb_surf_vol1 = QComboBox(); self._refresh_vol_combos()
        self.cb_surf_vol2 = QComboBox()
        self.cb_surf_model  = QComboBox(); self.cb_surf_model.addItems(SURFACE_MODELS)
        self.cb_surf_type   = QComboBox(); self.cb_surf_type.addItems(SURFACE_TYPES)
        self.cb_surf_finish = QComboBox(); self.cb_surf_finish.addItems(SURFACE_FINISHES)
        self.sb_surf_refl  = QDoubleSpinBox(); self.sb_surf_refl.setRange(0,1); self.sb_surf_refl.setValue(0.9); self.sb_surf_refl.setSingleStep(0.01)
        sf.addRow("Name:",        self.le_surf_name)
        sf.addRow("Volume 1:",    self.cb_surf_vol1)
        sf.addRow("Volume 2:",    self.cb_surf_vol2)
        sf.addRow("Model:",       self.cb_surf_model)
        sf.addRow("Type:",        self.cb_surf_type)
        sf.addRow("Finish:",      self.cb_surf_finish)
        sf.addRow("Reflectivity:",self.sb_surf_refl)
        surf_lay.addLayout(sf)
        btn_add_surf = QPushButton("+ Add Surface")
        btn_add_surf.clicked.connect(self._add_surface)
        surf_lay.addWidget(btn_add_surf)
        self.tbl_surfaces = QTableWidget(0, 4)
        self.tbl_surfaces.setHorizontalHeaderLabels(["Name","Vol1","Vol2","Model"])
        self.tbl_surfaces.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        surf_lay.addWidget(self.tbl_surfaces)
        tabs.addTab(surf_w, "Surfaces")

        self.tabs.addTab(tab, "🧪 Materials")

    def _nist_selected(self, name: str):
        desc = NIST_DESCRIPTIONS.get(name, "Standard NIST material.")
        self.lbl_nist_desc.setText(f"<b>{name}</b><br><br>{desc}")

    def _add_element_row(self):
        r = self.tbl_elements.rowCount()
        self.tbl_elements.insertRow(r)
        self.tbl_elements.setItem(r, 0, QTableWidgetItem(self.cb_elem_sym.currentText()))
        self.tbl_elements.setItem(r, 1, QTableWidgetItem(f"{self.sb_elem_frac.value():.4f}"))
        self.tbl_elements.setItem(r, 2, QTableWidgetItem("Yes" if self.chk_byatom.isChecked() else "No"))

    def _save_custom_material(self):
        name = self.le_cmat_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Error", "Material name is empty."); return
        elems = []
        for r in range(self.tbl_elements.rowCount()):
            sym  = self.tbl_elements.item(r, 0).text()
            frac = float(self.tbl_elements.item(r, 1).text())
            atom = self.tbl_elements.item(r, 2).text() == "Yes"
            elems.append(ElementFraction(sym, frac, atom))
        mat = CustomMaterial(name=name, density=self.sb_cmat_dens.value(),
                              state=self.cb_cmat_state.currentText(), elements=elems)
        ok, err = mat.valid()
        if not ok:
            QMessageBox.warning(self, "Invalid Material", err); return
        self.mat_reg.add_custom(mat)
        r = self.tbl_cust_mats.rowCount()
        self.tbl_cust_mats.insertRow(r)
        self.tbl_cust_mats.setItem(r, 0, QTableWidgetItem(name))
        self.tbl_cust_mats.setItem(r, 1, QTableWidgetItem(f"{mat.density:.4f}"))
        self.statusBar().showMessage(f"Custom material '{name}' saved.")

    def _refresh_vol_combos(self):
        for cb in [getattr(self,'cb_opt_vol',None),
                   getattr(self,'cb_surf_vol1',None),
                   getattr(self,'cb_surf_vol2',None)]:
            if cb is None: continue
            cur = cb.currentText()
            cb.clear()
            for uid, v in self.tree.volumes.items():
                cb.addItem(v.name)
            if cur: cb.setCurrentText(cur)

    def _load_optical_preset(self, preset: str):
        p = OPTICAL_PRESETS.get(preset, {})
        if "RINDEX" in p:
            self.sb_opt_rindex.setValue(p["RINDEX"][1][0])
        if "ABSLENGTH" in p:
            self.sb_opt_absl.setValue(p["ABSLENGTH"][1][0])
        if "SCINTILLATIONYIELD" in p:
            self.sb_opt_yield.setValue(p["SCINTILLATIONYIELD"])
        if "FASTTIMECONSTANT" in p:
            self.sb_opt_fast.setValue(p["FASTTIMECONSTANT"])

    def _load_optical_for_vol(self, vol_name: str):
        cfg = self.mat_reg.optical.get(vol_name)
        if cfg:
            self.chk_opt_en.setChecked(cfg.enabled)
            self.cb_opt_preset.setCurrentText(cfg.preset)
            self.sb_opt_rindex.setValue(cfg.rindex)
            self.sb_opt_absl.setValue(cfg.abs_length)
            self.sb_opt_yield.setValue(cfg.scint_yield)
            self.sb_opt_fast.setValue(cfg.fast_time)

    def _save_optical(self):
        vol_name = self.cb_opt_vol.currentText()
        cfg = OpticalConfig(
            enabled    = self.chk_opt_en.isChecked(),
            preset     = self.cb_opt_preset.currentText(),
            rindex     = self.sb_opt_rindex.value(),
            abs_length = self.sb_opt_absl.value(),
            scint_yield= self.sb_opt_yield.value(),
            fast_time  = self.sb_opt_fast.value())
        self.mat_reg.set_optical(vol_name, cfg)
        self.statusBar().showMessage(
            f"Optical config saved for '{vol_name}'.")

    def _add_surface(self):
        surf = SurfaceConfig(
            enabled    = True,
            name       = self.le_surf_name.text(),
            vol1       = self.cb_surf_vol1.currentText(),
            vol2       = self.cb_surf_vol2.currentText(),
            model      = self.cb_surf_model.currentText(),
            surf_type  = self.cb_surf_type.currentText(),
            finish     = self.cb_surf_finish.currentText(),
            reflectivity = self.sb_surf_refl.value())
        self.mat_reg.add_surface(surf)
        r = self.tbl_surfaces.rowCount()
        self.tbl_surfaces.insertRow(r)
        for i, val in enumerate([surf.name, surf.vol1, surf.vol2, surf.model]):
            self.tbl_surfaces.setItem(r, i, QTableWidgetItem(val))

    # ════════════════════════════════════════════════════════════════════
    # Tab 2: Physics (same as before)
    # ════════════════════════════════════════════════════════════════════
    def _build_physics_tab(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)

        # Reference list selector
        ref_box = QGroupBox("Reference Physics List")
        ref_l   = QFormLayout(ref_box)
        self.chk_use_ref = QCheckBox("Use reference physics list (recommended)")
        self.chk_use_ref.setChecked(True)
        self.chk_use_ref.toggled.connect(self._toggle_physics_mode)

        self.cb_phys_list = QComboBox()
        self.cb_phys_list.setMinimumWidth(220)
        for name, info in PHYSICS_LISTS.items():
            self.cb_phys_list.addItem(f"{name}  [{info['category']}]", name)
        self.cb_phys_list.currentIndexChanged.connect(self._phys_list_changed)
        self.cb_phys_list.setToolTip("Hover over entries to see description")

        self.lbl_phys_desc = QLabel("Select a physics list to see description.")
        self.lbl_phys_desc.setWordWrap(True)
        self.lbl_phys_desc.setStyleSheet(
            "color:#333; background:#e8f4f8; padding:8px; border-radius:4px;")

        ref_l.addRow("", self.chk_use_ref)
        ref_l.addRow("List:", self.cb_phys_list)
        ref_l.addRow("", self.lbl_phys_desc)
        lay.addWidget(ref_box)

        # Modular options (shown when not using reference list)
        self.modular_box = QGroupBox("Modular Physics (advanced)")
        mod_l = QFormLayout(self.modular_box)
        self.cb_em_phys  = QComboBox(); self.cb_em_phys.addItems(EM_OPTIONS.keys())
        self.cb_had_phys = QComboBox(); self.cb_had_phys.addItems(HADRONIC_OPTIONS.keys())
        self.cb_dec_phys = QComboBox(); self.cb_dec_phys.addItems(DECAY_OPTIONS.keys())
        mod_l.addRow("EM physics:",       self.cb_em_phys)
        mod_l.addRow("Hadronic physics:", self.cb_had_phys)
        mod_l.addRow("Decay physics:",    self.cb_dec_phys)
        self.modular_box.setEnabled(False)
        lay.addWidget(self.modular_box)

        # Always-on options
        always_box = QGroupBox("Always-Available Options")
        always_l   = QFormLayout(always_box)
        self.chk_optical = QCheckBox("Enable G4OpticalPhysics  (required for scintillators)")
        self.chk_optical.setToolTip(
            "Enables Cherenkov, scintillation, and optical photon transport.")

        def cut_sb(v):
            s = QDoubleSpinBox(); s.setRange(0.001, 100)
            s.setValue(v); s.setSuffix(" mm"); s.setSingleStep(0.1); return s

        self.sb_cut_gamma = cut_sb(1.0)
        self.sb_cut_e     = cut_sb(1.0)
        self.sb_cut_ep    = cut_sb(1.0)
        self.sb_cut_p     = cut_sb(1.0)
        always_l.addRow("", self.chk_optical)
        always_l.addRow("Cut γ:",  self.sb_cut_gamma)
        always_l.addRow("Cut e⁻:", self.sb_cut_e)
        always_l.addRow("Cut e⁺:", self.sb_cut_ep)
        always_l.addRow("Cut p:",  self.sb_cut_p)
        lay.addWidget(always_box)
        lay.addStretch()

        self.tabs.addTab(tab, "⚛️ Physics")
        self._phys_list_changed(0)

    def _phys_list_changed(self, idx: int):
        name = self.cb_phys_list.currentData()
        info = PHYSICS_LISTS.get(name, {})
        desc = info.get("description", "")
        use  = info.get("use_case", "")
        self.lbl_phys_desc.setText(
            f"<b>{name}</b><br>"
            f"{desc}<br><br>"
            f"<i>Best for: {use}</i>")

    def _toggle_physics_mode(self, use_ref: bool):
        self.cb_phys_list.setEnabled(use_ref)
        self.modular_box.setEnabled(not use_ref)

    def _get_physics_config(self) -> PhysicsConfig:
        cfg = PhysicsConfig(
            use_reference_list = self.chk_use_ref.isChecked(),
            reference_list     = self.cb_phys_list.currentData() or "FTFP_BERT",
            em_physics         = self.cb_em_phys.currentText(),
            hadronic_physics   = self.cb_had_phys.currentText(),
            decay_physics      = self.cb_dec_phys.currentText(),
            optical_physics    = self.chk_optical.isChecked(),
            cuts_gamma         = self.sb_cut_gamma.value(),
            cuts_electron      = self.sb_cut_e.value(),
            cuts_positron      = self.sb_cut_ep.value(),
            cuts_proton        = self.sb_cut_p.value(),
        )
        return cfg

    # ════════════════════════════════════════════════════════════════════
    # Tab 3: Generator [FIXED]
    # ════════════════════════════════════════════════════════════════════
    def _build_generator_tab(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)

        # Source type
        src_box = QGroupBox("Source Type")
        src_l   = QFormLayout(src_box)
        self.cb_src_type = QComboBox()
        self.cb_src_type.addItem("General Particle Source (GPS) — recommended", "gps")
        self.cb_src_type.addItem("Particle Gun (simple single particle)", "gun")
        src_l.addRow("Type:", self.cb_src_type)
        lay.addWidget(src_box)

        # Particle
        part_box = QGroupBox("Particle")
        part_l   = QFormLayout(part_box)
        self.cb_particle = QComboBox()
        self.cb_particle.addItems(PARTICLES)
        self.sb_n_part = QSpinBox(); self.sb_n_part.setRange(1, 1000); self.sb_n_part.setValue(1)
        part_l.addRow("Particle:",      self.cb_particle)
        part_l.addRow("N per event:",   self.sb_n_part)
        lay.addWidget(part_box)

        # Energy [BUG FIX #2: Better defaults]
        en_box = QGroupBox("Energy Distribution")
        en_l   = QFormLayout(en_box)
        self.cb_en_type = QComboBox()
        self.cb_en_type.addItems(ENERGY_TYPES)
        self.cb_en_type.currentTextChanged.connect(self._update_energy_ui)
        self.sb_mono_e = QDoubleSpinBox(); self.sb_mono_e.setRange(0.001, 1e6); self.sb_mono_e.setValue(0.511); self.sb_mono_e.setSuffix(" MeV")
        self.sb_gauss_mean  = QDoubleSpinBox(); self.sb_gauss_mean.setRange(0.001,1e6); self.sb_gauss_mean.setValue(0.511); self.sb_gauss_mean.setSuffix(" MeV")
        self.sb_gauss_sigma = QDoubleSpinBox(); self.sb_gauss_sigma.setRange(0.0001,100); self.sb_gauss_sigma.setValue(0.01); self.sb_gauss_sigma.setSuffix(" MeV")
        self.sb_uni_emin = QDoubleSpinBox(); self.sb_uni_emin.setRange(0.001,1e6); self.sb_uni_emin.setValue(0.1); self.sb_uni_emin.setSuffix(" MeV")
        self.sb_uni_emax = QDoubleSpinBox(); self.sb_uni_emax.setRange(0.001,1e6); self.sb_uni_emax.setValue(1.0); self.sb_uni_emax.setSuffix(" MeV")
        en_l.addRow("Distribution:", self.cb_en_type)
        en_l.addRow("Energy (mono):", self.sb_mono_e)
        en_l.addRow("Mean (gauss):",  self.sb_gauss_mean)
        en_l.addRow("Sigma:",         self.sb_gauss_sigma)
        en_l.addRow("E min (uniform):", self.sb_uni_emin)
        en_l.addRow("E max:",           self.sb_uni_emax)
        lay.addWidget(en_box)

        # Position [BUG FIX #2: Initialize properly]
        pos_box = QGroupBox("Source Position")
        pos_l   = QFormLayout(pos_box)
        self.cb_pos_shape = QComboBox(); self.cb_pos_shape.addItems(SOURCE_SHAPES)
        self.sb_px = QDoubleSpinBox(); self.sb_px.setRange(-1e6,1e6); self.sb_px.setSuffix(" mm"); self.sb_px.setValue(0.0)
        self.sb_py = QDoubleSpinBox(); self.sb_py.setRange(-1e6,1e6); self.sb_py.setSuffix(" mm"); self.sb_py.setValue(0.0)
        self.sb_pz = QDoubleSpinBox(); self.sb_pz.setRange(-1e6,1e6); self.sb_pz.setSuffix(" mm"); self.sb_pz.setValue(-200.0)
        self.sb_prad = QDoubleSpinBox(); self.sb_prad.setRange(0,1e6); self.sb_prad.setSuffix(" mm"); self.sb_prad.setValue(0.0)
        pos_l.addRow("Shape:", self.cb_pos_shape)
        pos_l.addRow("X:", self.sb_px); pos_l.addRow("Y:", self.sb_py); pos_l.addRow("Z:", self.sb_pz)
        pos_l.addRow("Radius:", self.sb_prad)
        lay.addWidget(pos_box)

        # Direction [BUG FIX #2: Initialize properly]
        dir_box = QGroupBox("Angular Distribution")
        dir_l   = QFormLayout(dir_box)
        self.cb_ang_type = QComboBox(); self.cb_ang_type.addItems(ANGULAR_TYPES)
        self.sb_dx = QDoubleSpinBox(); self.sb_dx.setRange(-1,1); self.sb_dx.setSingleStep(0.01); self.sb_dx.setValue(0.0)
        self.sb_dy = QDoubleSpinBox(); self.sb_dy.setRange(-1,1); self.sb_dy.setSingleStep(0.01); self.sb_dy.setValue(0.0)
        self.sb_dz = QDoubleSpinBox(); self.sb_dz.setRange(-1,1); self.sb_dz.setSingleStep(0.01); self.sb_dz.setValue(1.0)
        dir_l.addRow("Type:", self.cb_ang_type)
        dir_l.addRow("dx:", self.sb_dx); dir_l.addRow("dy:", self.sb_dy); dir_l.addRow("dz:", self.sb_dz)
        lay.addWidget(dir_box)
        lay.addStretch()

        self.tabs.addTab(tab, "🎯 Generator")

    def _update_energy_ui(self, dist: str):
        self.sb_mono_e.setVisible(dist == "mono")
        self.sb_gauss_mean.setVisible(dist == "gauss")
        self.sb_gauss_sigma.setVisible(dist == "gauss")
        self.sb_uni_emin.setVisible(dist == "uniform")
        self.sb_uni_emax.setVisible(dist == "uniform")

    def _get_generator_config(self) -> GeneratorConfig:
        return GeneratorConfig(
            source_type = self.cb_src_type.currentData() or "gps",
            particle    = self.cb_particle.currentText(),
            n_particles = self.sb_n_part.value(),
            position    = PositionConfig(
                shape=self.cb_pos_shape.currentText(),
                x=self.sb_px.value(), y=self.sb_py.value(), z=self.sb_pz.value(),
                radius=self.sb_prad.value()),
            direction   = DirectionConfig(
                ang_type=self.cb_ang_type.currentText(),
                dx=self.sb_dx.value(), dy=self.sb_dy.value(), dz=self.sb_dz.value()),
            energy      = EnergyConfig(
                dist_type   = self.cb_en_type.currentText(),
                mono_energy = self.sb_mono_e.value(),
                gauss_mean  = self.sb_gauss_mean.value(),
                gauss_sigma = self.sb_gauss_sigma.value(),
                uni_emin    = self.sb_uni_emin.value(),
                uni_emax    = self.sb_uni_emax.value()),
        )

    # ════════════════════════════════════════════════════════════════════
    # Tab 4: Scoring (same as before, unchanged)
    # ════════════════════════════════════════════════════════════════════
    def _build_scoring_tab(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        tabs = QTabWidget()
        lay.addWidget(tabs)

        # ── Sensitive Detectors ───────────────────────────────────────
        sd_w   = QWidget()
        sd_lay = QVBoxLayout(sd_w)
        sf = QFormLayout()
        self.cb_sd_vol  = QComboBox()
        self.le_sd_name = QLineEdit("DetectorSD")
        self.le_hc_name = QLineEdit("HitsCollection")
        sf.addRow("Volume:", self.cb_sd_vol)
        sf.addRow("SD name:", self.le_sd_name)
        sf.addRow("HC name:", self.le_hc_name)
        sd_lay.addLayout(sf)

        sd_lay.addWidget(mk_label("Hit quantities to record:", bold=True))
        self.lst_hq = QListWidget()
        self.lst_hq.setSelectionMode(QAbstractItemView.MultiSelection)
        for q in HIT_QUANTITIES:
            self.lst_hq.addItem(q)
        for i in range(self.lst_hq.count()):
            if self.lst_hq.item(i).text() in ["edep","position_x","position_y","position_z","time"]:
                self.lst_hq.item(i).setSelected(True)
        self.lst_hq.setMaximumHeight(160)
        sd_lay.addWidget(self.lst_hq)

        btn_add_sd = QPushButton("+ Add Sensitive Detector")
        btn_add_sd.clicked.connect(self._add_sd)
        sd_lay.addWidget(btn_add_sd)
        self.tbl_sds = QTableWidget(0, 3)
        self.tbl_sds.setHorizontalHeaderLabels(["Volume","SD Name","HC Name"])
        self.tbl_sds.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        sd_lay.addWidget(self.tbl_sds)
        tabs.addTab(sd_w, "Sensitive Detectors")

        # ── Histograms ────────────────────────────────────────────────
        hist_w   = QWidget()
        hist_lay = QVBoxLayout(hist_w)
        hf = QFormLayout()
        self.le_h_name  = QLineEdit("h_edep")
        self.le_h_title = QLineEdit("Energy Deposit")
        self.cb_h_qty   = QComboBox(); self.cb_h_qty.addItems(HIT_QUANTITIES)
        self.sb_h_bins  = QSpinBox(); self.sb_h_bins.setRange(1,10000); self.sb_h_bins.setValue(200)
        self.sb_h_xmin  = QDoubleSpinBox(); self.sb_h_xmin.setRange(-1e6,1e6); self.sb_h_xmin.setValue(0)
        self.sb_h_xmax  = QDoubleSpinBox(); self.sb_h_xmax.setRange(-1e6,1e6); self.sb_h_xmax.setValue(10)
        self.le_h_xl    = QLineEdit("Energy (MeV)")
        self.le_h_yl    = QLineEdit("Counts")
        hf.addRow("Name:", self.le_h_name); hf.addRow("Title:", self.le_h_title)
        hf.addRow("Quantity:", self.cb_h_qty)
        hf.addRow("Bins:", self.sb_h_bins)
        hf.addRow("X min:", self.sb_h_xmin); hf.addRow("X max:", self.sb_h_xmax)
        hf.addRow("X label:", self.le_h_xl); hf.addRow("Y label:", self.le_h_yl)
        hist_lay.addLayout(hf)
        btn_add_h = QPushButton("+ Add Histogram")
        btn_add_h.clicked.connect(self._add_histogram)
        hist_lay.addWidget(btn_add_h)
        self.tbl_hists = QTableWidget(0, 3)
        self.tbl_hists.setHorizontalHeaderLabels(["Name","Quantity","Bins"])
        self.tbl_hists.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        hist_lay.addWidget(self.tbl_hists)
        tabs.addTab(hist_w, "Histograms")

        # ── Ntuple ────────────────────────────────────────────────────
        nt_w   = QWidget()
        nt_lay = QVBoxLayout(nt_w)
        nf = QFormLayout()
        self.le_nt_name  = QLineEdit("hits")
        self.le_nt_title = QLineEdit("Hits Ntuple")
        nf.addRow("Name:", self.le_nt_name); nf.addRow("Title:", self.le_nt_title)
        nt_lay.addLayout(nf)
        nt_lay.addWidget(mk_label("Columns:", bold=True))
        self.lst_nt_cols = QListWidget()
        self.lst_nt_cols.setSelectionMode(QAbstractItemView.MultiSelection)
        default_cols = ["edep","x","y","z","time","trackID","eventID"]
        for c in ["edep","x","y","z","time","trackID","eventID","copyNo","particleName"]:
            self.lst_nt_cols.addItem(c)
            if c in default_cols:
                self.lst_nt_cols.item(self.lst_nt_cols.count()-1).setSelected(True)
        nt_lay.addWidget(self.lst_nt_cols)
        btn_add_nt = QPushButton("+ Add Ntuple")
        btn_add_nt.clicked.connect(self._add_ntuple)
        nt_lay.addWidget(btn_add_nt)
        self.tbl_ntuples = QTableWidget(0, 2)
        self.tbl_ntuples.setHorizontalHeaderLabels(["Name","Columns"])
        self.tbl_ntuples.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        nt_lay.addWidget(self.tbl_ntuples)
        tabs.addTab(nt_w, "Ntuples")

        # ── Run parameters ────────────────────────────────────────────
        run_w   = QWidget()
        run_lay = QFormLayout(run_w)
        self.le_root_fn = QLineEdit("output.root")
        self.sb_nevts   = QSpinBox(); self.sb_nevts.setRange(1,10_000_000); self.sb_nevts.setValue(10000)
        self.sb_nthread = QSpinBox(); self.sb_nthread.setRange(1,128); self.sb_nthread.setValue(1)
        self.sb_seed    = QSpinBox(); self.sb_seed.setRange(1,999999999); self.sb_seed.setValue(12345)
        self.sb_verb_r  = QSpinBox(); self.sb_verb_r.setRange(0,2); self.sb_verb_r.setValue(0)
        self.sb_verb_e  = QSpinBox(); self.sb_verb_e.setRange(0,2); self.sb_verb_e.setValue(0)
        self.sb_verb_t  = QSpinBox(); self.sb_verb_t.setRange(0,2); self.sb_verb_t.setValue(0)
        run_lay.addRow("ROOT output file:", self.le_root_fn)
        run_lay.addRow("Events to simulate:", self.sb_nevts)
        run_lay.addRow("Threads (MT):", self.sb_nthread)
        run_lay.addRow("Random seed:", self.sb_seed)
        run_lay.addRow("Run verbosity:", self.sb_verb_r)
        run_lay.addRow("Event verbosity:", self.sb_verb_e)
        run_lay.addRow("Tracking verbosity:", self.sb_verb_t)
        tabs.addTab(run_w, "Run Parameters")

        self.tabs.addTab(tab, "📊 Scoring")

    def _add_sd(self):
        vol_name = self.cb_sd_vol.currentText() or "Detector"
        quantities = [self.lst_hq.item(i).text()
                      for i in range(self.lst_hq.count())
                      if self.lst_hq.item(i).isSelected()]
        sd = SensitiveDetector(
            vol_name  = vol_name,
            sd_name   = self.le_sd_name.text(),
            hc_name   = self.le_hc_name.text(),
            quantities= quantities)
        self.scoring.add_sd(sd)
        r = self.tbl_sds.rowCount()
        self.tbl_sds.insertRow(r)
        for i, v in enumerate([vol_name, sd.sd_name, sd.hc_name]):
            self.tbl_sds.setItem(r, i, QTableWidgetItem(v))

    def _add_histogram(self):
        h = HistogramConfig(
            name    = self.le_h_name.text(),
            title   = self.le_h_title.text(),
            quantity= self.cb_h_qty.currentText(),
            nbins   = self.sb_h_bins.value(),
            xmin    = self.sb_h_xmin.value(),
            xmax    = self.sb_h_xmax.value(),
            xlabel  = self.le_h_xl.text(),
            ylabel  = self.le_h_yl.text())
        self.scoring.add_histogram(h)
        r = self.tbl_hists.rowCount()
        self.tbl_hists.insertRow(r)
        for i, v in enumerate([h.name, h.quantity, str(h.nbins)]):
            self.tbl_hists.setItem(r, i, QTableWidgetItem(v))

    def _add_ntuple(self):
        cols = [self.lst_nt_cols.item(i).text()
                for i in range(self.lst_nt_cols.count())
                if self.lst_nt_cols.item(i).isSelected()]
        n = NtupleConfig(name=self.le_nt_name.text(),
                          title=self.le_nt_title.text(), columns=cols)
        self.scoring.add_ntuple(n)
        r = self.tbl_ntuples.rowCount()
        self.tbl_ntuples.insertRow(r)
        for i, v in enumerate([n.name, ", ".join(cols[:5])+"..."]):
            self.tbl_ntuples.setItem(r, i, QTableWidgetItem(v))

    def _get_scoring_config(self) -> ScoringConfig:
        self.scoring.root_filename  = self.le_root_fn.text()
        self.scoring.n_events       = self.sb_nevts.value()
        self.scoring.n_threads      = self.sb_nthread.value()
        self.scoring.seed           = self.sb_seed.value()
        self.scoring.verbose_run    = self.sb_verb_r.value()
        self.scoring.verbose_evt    = self.sb_verb_e.value()
        self.scoring.verbose_trk    = self.sb_verb_t.value()
        return self.scoring

    # ════════════════════════════════════════════════════════════════════
    # Tab 5: Code Generator (same as before)
    # ════════════════════════════════════════════════════════════════════
    def _build_codegen_tab(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)

        top_h = QHBoxLayout()
        top_h.addWidget(mk_label("Project Name:"))
        self.le_proj_name = QLineEdit("MyG4Sim")
        self.le_proj_name.setMaximumWidth(220)
        top_h.addWidget(self.le_proj_name)
        top_h.addStretch()

        self.btn_preview = QPushButton("👁  Preview Code")
        self.btn_export  = QPushButton("📦  Export Project")
        self.btn_preview.clicked.connect(self._preview_code)
        self.btn_export.clicked.connect(self._do_export)
        top_h.addWidget(self.btn_preview)
        top_h.addWidget(self.btn_export)
        lay.addLayout(top_h)

        # File selector
        file_h = QHBoxLayout()
        file_h.addWidget(QLabel("Preview file:"))
        self.cb_preview_file = QComboBox()
        self.cb_preview_file.addItems([
            "main.cc",
            "DetectorConstruction.hh",
            "DetectorConstruction.cc",
            "PrimaryGeneratorAction.cc",
            "RunAction.cc",
            "SensitiveDetector.hh",
            "SensitiveDetector.cc",
            "PhysicsList.cc",
            "CMakeLists.txt",
            "run.mac",
            "vis.mac",
            "README.md",
        ])
        self.cb_preview_file.currentIndexChanged.connect(self._preview_code)
        file_h.addWidget(self.cb_preview_file)
        file_h.addStretch()
        lay.addLayout(file_h)

        self.code_view = QTextEdit()
        self.code_view.setFont(QFont("Courier New", 10))
        self.code_view.setReadOnly(True)
        self.code_view.setStyleSheet(
            "background:#ffffff; color:#212121; border:1px solid #e0e0e0;")
        lay.addWidget(self.code_view)

        self.tabs.addTab(tab, "⚙️ Generate")

    def _collect_configs(self):
        return (self._get_physics_config(),
                self._get_generator_config(),
                self._get_scoring_config())

    def _preview_code(self):
        phys, gen_cfg, scoring = self._collect_configs()
        fname = self.cb_preview_file.currentText()
        from src.codegen import generator as cg
        content = ""
        try:
            if fname == "main.cc":
                content = cg.gen_main_cc(phys, scoring)
            elif fname == "DetectorConstruction.hh":
                content = cg.gen_detector_hh(self.tree, self.mat_reg)
            elif fname == "DetectorConstruction.cc":
                content = cg.gen_detector_cc(self.tree, self.mat_reg, scoring)
            elif fname == "PrimaryGeneratorAction.cc":
                content = cg.gen_primary_cc(gen_cfg)
            elif fname == "RunAction.cc":
                content = cg.gen_runaction_cc(scoring)
            elif fname == "SensitiveDetector.hh":
                content = cg.gen_sd_hh()
            elif fname == "SensitiveDetector.cc":
                content = cg.gen_sd_cc()
            elif fname == "PhysicsList.cc":
                content = cg.gen_physics_cc(phys)
            elif fname == "CMakeLists.txt":
                content = cg.gen_cmake(self.le_proj_name.text(), phys)
            elif fname == "run.mac":
                content = cg.gen_run_mac(scoring, phys)
            elif fname == "vis.mac":
                content = cg.gen_vis_mac()
            elif fname == "README.md":
                content = cg.gen_readme(self.le_proj_name.text(), phys, scoring)
        except Exception as e:
            content = f"// Error generating {fname}:\n// {e}"
        self.code_view.setPlainText(content)

    def _do_export(self):
        out_dir = QFileDialog.getExistingDirectory(
            self, "Select Output Directory", os.path.expanduser("~"))
        if not out_dir:
            return
        phys, gen_cfg, scoring = self._collect_configs()
        proj = self.le_proj_name.text().strip() or "MyG4Sim"
        try:
            exporter = ProjectExporter()
            written  = exporter.export(
                out_dir, proj, self.tree, self.mat_reg,
                phys, gen_cfg, scoring)
            msg = (f"Project exported to:\n{out_dir}/{proj}/\n\n"
                   f"{len(written)} files written.\n\n"
                   f"Build with:\n"
                   f"  cd {out_dir}/{proj}\n"
                   f"  mkdir build && cd build\n"
                   f"  cmake .. && make -j$(nproc)")
            QMessageBox.information(self, "Export Complete", msg)
            self.statusBar().showMessage(
                f"Exported {len(written)} files to {out_dir}/{proj}/")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    # ── Project reset ─────────────────────────────────────────────────
    def _new_project(self):
        if QMessageBox.question(self, "New Project",
                "Start a new project? All unsaved work will be lost.",
                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.tree    = VolumeTree()
            self.mat_reg = MaterialRegistry()
            self.scoring = ScoringConfig()
            self._refresh_tree_view()
            self._refresh_viewport()
            self.statusBar().showMessage("New project started.")

    # ── Style [IMPROVED LIGHT THEME] ──────────────────────────────────
    def _apply_style(self):
        self.setStyleSheet("""
        QMainWindow, QWidget { 
            background-color: #ffffff;
            color: #212121; 
            font-size: 13px; 
        }
        QMenuBar {
            background-color: #f5f5f5;
            color: #212121;
            border-bottom: 1px solid #e0e0e0;
        }
        QMenuBar::item:selected {
            background-color: #e3f2fd;
        }
        QMenu {
            background-color: #ffffff;
            color: #212121;
            border: 1px solid #bdbdbd;
        }
        QMenu::item:selected {
            background-color: #e3f2fd;
        }
        QPushButton {
            background-color: #ffffff;
            color: #1565c0;
            border: 1px solid #bdbdbd;
            border-radius: 5px;
            padding: 5px 10px;
            min-width: 70px;
            font-weight: 500;
        }
        QPushButton:hover {
            background-color: #e3f2fd;
            border-color: #1565c0;
        }
        QPushButton:pressed {
            background-color: #bbdefb;
        }
        QPushButton:checked {
            background-color: #1565c0;
            color: #fff;
        }
        QPushButton:disabled {
            color: #9e9e9e;
            background-color: #f5f5f5;
        }
        QGroupBox {
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            margin-top: 8px;
            padding-top: 4px;
            font-weight: bold;
            color: #1565c0;
            background-color: #fafafa;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 8px;
            padding: 0 3px;
        }
        QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
            background-color: #ffffff;
            border: 1px solid #bdbdbd;
            border-radius: 4px;
            padding: 3px 6px;
            color: #212121;
            selection-background-color: #1565c0;
        }
        QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {
            border: 2px solid #1565c0;
        }
        QComboBox::drop-down {
            border-left: 1px solid #bdbdbd;
            width: 20px;
        }
        QTableWidget {
            background-color: #ffffff;
            gridline-color: #e0e0e0;
            border: 1px solid #e0e0e0;
            border-radius: 4px;
        }
        QTableWidget::item {
            padding: 4px;
            color: #212121;
        }
        QTableWidget::item:selected {
            background-color: #bbdefb;
            color: #212121;
        }
        QHeaderView::section {
            background-color: #f5f5f5;
            color: #1565c0;
            border: none;
            border-right: 1px solid #e0e0e0;
            border-bottom: 1px solid #e0e0e0;
            padding: 4px;
            font-weight: bold;
        }
        QTabWidget::pane {
            border: 1px solid #e0e0e0;
            background: #ffffff;
        }
        QTabBar::tab {
            background: #f5f5f5;
            color: #616161;
            padding: 6px 16px;
            border-radius: 4px 4px 0 0;
            margin-right: 2px;
        }
        QTabBar::tab:selected {
            background: #ffffff;
            color: #1565c0;
            border-bottom: 3px solid #1565c0;
            font-weight: bold;
        }
        QTabBar::tab:hover {
            background: #e3f2fd;
        }
        QListWidget {
            background-color: #ffffff;
            border: 1px solid #e0e0e0;
            border-radius: 4px;
            color: #212121;
        }
        QListWidget::item:selected {
            background-color: #bbdefb;
            color: #212121;
        }
        QScrollArea {
            border: none;
        }
        QStatusBar {
            background: #f5f5f5;
            color: #616161;
            border-top: 1px solid #e0e0e0;
            padding: 2px;
        }
        QCheckBox {
            color: #212121;
            spacing: 5px;
        }
        QCheckBox::indicator {
            width: 14px;
            height: 14px;
            border: 1px solid #bdbdbd;
            border-radius: 3px;
            background: #ffffff;
        }
        QCheckBox::indicator:checked {
            background: #1565c0;
            border-color: #1565c0;
        }
        QCheckBox::indicator:hover {
            border-color: #1565c0;
        }
        QSlider::groove:horizontal {
            height: 4px;
            background: #e0e0e0;
            border-radius: 2px;
        }
        QSlider::handle:horizontal {
            width: 14px;
            height: 14px;
            margin: -5px 0;
            background: #1565c0;
            border-radius: 7px;
        }
        QSplitter::handle {
            background: #e0e0e0;
        }
        QTreeWidget {
            background-color: #ffffff;
            border: 1px solid #e0e0e0;
            border-radius: 4px;
            color: #212121;
        }
        QTreeWidget::item:selected {
            background-color: #bbdefb;
            color: #212121;
        }
        """)