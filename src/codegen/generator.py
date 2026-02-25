"""
Geant4 C++ Code Generator
==========================
Generates a complete, compilable Geant4 project from GUI configuration.

Output files:
  src/
    main.cc
    DetectorConstruction.cc / .hh
    PhysicsList.cc / .hh          (or reference list include)
    PrimaryGeneratorAction.cc / .hh
    RunAction.cc / .hh
    EventAction.cc / .hh
    SteppingAction.cc / .hh
    SensitiveDetector.cc / .hh
    CMakeLists.txt
    run.mac
    vis.mac
    README.md
"""
from __future__ import annotations
import os
from pathlib import Path
from src.geometry.models     import VolumeTree, Volume, SolidParams
from src.materials.database  import (MaterialRegistry, CustomMaterial,
                                      OpticalConfig, OPTICAL_PRESETS)
from src.physics.lists       import PhysicsConfig, EM_OPTIONS, HADRONIC_OPTIONS
from src.generator.config    import GeneratorConfig, PARTICLES
from src.scoring.config      import ScoringConfig, SensitiveDetector


# ── Indentation helper ────────────────────────────────────────────────
def ind(n: int) -> str:
    return "  " * n


def _rotation_code(v: Volume, indent: int = 1) -> str:
    """Return C++ rotation lines or empty string."""
    t = v.transform
    if t.rx == 0 and t.ry == 0 and t.rz == 0:
        return f"{ind(indent)}G4RotationMatrix* rot_{v.var_name()} = nullptr;\n"
    lines = [f"{ind(indent)}auto* rot_{v.var_name()} = new G4RotationMatrix();"]
    if t.rx: lines.append(f"{ind(indent)}rot_{v.var_name()}->rotateX({t.rx}*deg);")
    if t.ry: lines.append(f"{ind(indent)}rot_{v.var_name()}->rotateY({t.ry}*deg);")
    if t.rz: lines.append(f"{ind(indent)}rot_{v.var_name()}->rotateZ({t.rz}*deg);")
    return "\n".join(lines) + "\n"


# ════════════════════════════════════════════════════════════════════════
# DetectorConstruction
# ════════════════════════════════════════════════════════════════════════

def gen_detector_hh(tree: VolumeTree, mat_reg: MaterialRegistry) -> str:
    return """\
#pragma once
#include "G4VUserDetectorConstruction.hh"
#include "G4LogicalVolume.hh"
#include <map>
#include <string>

class G4VPhysicalVolume;

class DetectorConstruction : public G4VUserDetectorConstruction {
public:
  DetectorConstruction();
  ~DetectorConstruction() override = default;
  G4VPhysicalVolume* Construct() override;
  void ConstructSDandField() override;

private:
  void DefineMaterials();
  G4VPhysicalVolume* DefineVolumes();
  std::map<std::string, G4LogicalVolume*> fLogVols;
};
"""


def gen_detector_cc(tree: VolumeTree, mat_reg: MaterialRegistry,
                     scoring: ScoringConfig) -> str:
    lines = []
    lines.append('#include "DetectorConstruction.hh"')
    lines.append('#include "G4NistManager.hh"')
    lines.append('#include "G4Material.hh"')
    lines.append('#include "G4Element.hh"')
    lines.append('#include "G4Box.hh"')
    lines.append('#include "G4Sphere.hh"')
    lines.append('#include "G4Tubs.hh"')
    lines.append('#include "G4Cons.hh"')
    lines.append('#include "G4Orb.hh"')
    lines.append('#include "G4Trd.hh"')
    lines.append('#include "G4LogicalVolume.hh"')
    lines.append('#include "G4PVPlacement.hh"')
    lines.append('#include "G4RotationMatrix.hh"')
    lines.append('#include "G4SystemOfUnits.hh"')
    lines.append('#include "G4VisAttributes.hh"')
    lines.append('#include "G4Colour.hh"')
    lines.append('#include "G4SDManager.hh"')
    lines.append('#include "SensitiveDetector.hh"')
    if mat_reg.optical:
        lines.append('#include "G4MaterialPropertiesTable.hh"')
    if mat_reg.surfaces:
        lines.append('#include "G4OpticalSurface.hh"')
        lines.append('#include "G4LogicalSkinSurface.hh"')
        lines.append('#include "G4LogicalBorderSurface.hh"')
    lines.append('')
    lines.append('DetectorConstruction::DetectorConstruction() {}')
    lines.append('')
    lines.append('G4VPhysicalVolume* DetectorConstruction::Construct() {')
    lines.append('  DefineMaterials();')
    lines.append('  return DefineVolumes();')
    lines.append('}')
    lines.append('')

    # ── DefineMaterials ──────────────────────────────────────────────
    lines.append('void DetectorConstruction::DefineMaterials() {')
    lines.append('  auto* nist = G4NistManager::Instance();')
    lines.append('  // NIST materials are created on demand via nist->FindOrBuildMaterial()')
    lines.append('')
    for mat in mat_reg.custom.values():
        n = mat.name
        lines.append(f'  // Custom material: {n}')
        # Elements
        for ef in mat.elements:
            Z, A = 1, 1.0
            from src.materials.database import ELEMENTS
            if ef.symbol in ELEMENTS:
                Z, A = ELEMENTS[ef.symbol]
            lines.append(f'  auto* el_{ef.symbol}_{n} = new G4Element'
                         f'("{ef.symbol}", "{ef.symbol}", {Z}, {A:.3f}*g/mole);')
        lines.append(f'  auto* mat_{n} = new G4Material("{n}", '
                     f'{mat.density:.4f}*g/cm3, {len(mat.elements)});')
        for ef in mat.elements:
            if ef.by_atom:
                lines.append(f'  mat_{n}->AddElement(el_{ef.symbol}_{n}, {int(ef.fraction)});')
            else:
                lines.append(f'  mat_{n}->AddElement(el_{ef.symbol}_{n}, {ef.fraction:.4f});')
        lines.append('')

    # Optical properties
    for vol_name, opt in mat_reg.optical.items():
        if not opt.enabled:
            continue
        preset = OPTICAL_PRESETS.get(opt.preset, {})
        lines.append(f'  // Optical properties for material in {vol_name}')
        lines.append(f'  auto* mpt_{vol_name} = new G4MaterialPropertiesTable();')
        lines.append(f'  G4double photon_energies[] = {{2.0*eV, 4.0*eV}};')
        lines.append(f'  G4double rindex[] = {{{opt.rindex}, {opt.rindex}}};')
        lines.append(f'  G4double absl[]   = {{{opt.abs_length}*cm, {opt.abs_length}*cm}};')
        lines.append(f'  mpt_{vol_name}->AddProperty("RINDEX", photon_energies, rindex, 2);')
        lines.append(f'  mpt_{vol_name}->AddProperty("ABSLENGTH", photon_energies, absl, 2);')
        lines.append(f'  mpt_{vol_name}->AddConstProperty("SCINTILLATIONYIELD", {opt.scint_yield}/keV);')
        lines.append(f'  mpt_{vol_name}->AddConstProperty("RESOLUTIONSCALE", 1.0);')
        lines.append(f'  mpt_{vol_name}->AddConstProperty("FASTTIMECONSTANT", {opt.fast_time}*ns);')
        lines.append(f'  // Attach to material of logical volume {vol_name}')
        lines.append(f'  // fLogVols["{vol_name}"]->GetMaterial()->SetMaterialPropertiesTable(mpt_{vol_name});')
        lines.append('')

    lines.append('}')
    lines.append('')

    # ── DefineVolumes ────────────────────────────────────────────────
    lines.append('G4VPhysicalVolume* DetectorConstruction::DefineVolumes() {')
    lines.append('  auto* nist = G4NistManager::Instance();')
    lines.append('')

    # Build in BFS order (world first, then children)
    visited = []
    queue   = ["world"]
    while queue:
        uid = queue.pop(0)
        if uid in visited:
            continue
        visited.append(uid)
        vol = tree.volumes.get(uid)
        if vol:
            queue.extend(vol.children)

    for uid in visited:
        vol = tree.volumes.get(uid)
        if not vol:
            continue
        vn  = vol.var_name()
        sp  = vol.solid

        lines.append(f'  // ── {vol.name} ──')

        # Solid
        st = sp.solid_type
        if st == "G4Box":
            lines.append(f'  auto* sol_{vn} = new G4Box("{vn}_sol", '
                         f'{sp.hx}*mm, {sp.hy}*mm, {sp.hz}*mm);')
        elif st == "G4Sphere":
            lines.append(f'  auto* sol_{vn} = new G4Sphere("{vn}_sol", '
                         f'{sp.rmin}*mm, {sp.rmax}*mm, '
                         f'{sp.sphi}*deg, {sp.dphi}*deg, '
                         f'{sp.stheta}*deg, {sp.dtheta}*deg);')
        elif st == "G4Tubs":
            lines.append(f'  auto* sol_{vn} = new G4Tubs("{vn}_sol", '
                         f'{sp.rmin}*mm, {sp.rmax}*mm, {sp.hz}*mm, '
                         f'{sp.sphi}*deg, {sp.dphi}*deg);')
        elif st == "G4Cons":
            lines.append(f'  auto* sol_{vn} = new G4Cons("{vn}_sol", '
                         f'{sp.rmin1}*mm, {sp.rmax1}*mm, '
                         f'{sp.rmin2}*mm, {sp.rmax2}*mm, '
                         f'{sp.hz}*mm, {sp.sphi}*deg, {sp.dphi}*deg);')
        elif st == "G4Orb":
            lines.append(f'  auto* sol_{vn} = new G4Orb("{vn}_sol", {sp.rmax}*mm);')
        elif st == "G4Trd":
            lines.append(f'  auto* sol_{vn} = new G4Trd("{vn}_sol", '
                         f'{sp.hx1}*mm, {sp.hx2}*mm, '
                         f'{sp.hy1}*mm, {sp.hy2}*mm, {sp.hz}*mm);')
        elif st == "GDML":
            lines.append(f'  // GDML import: {sp.gdml_file}')
            lines.append(f'  // Use G4GDMLParser to load: parser.Read("{sp.gdml_file}");')
            lines.append(f'  // auto* sol_{vn} = parser.GetWorldVolume()->GetLogicalVolume()->GetSolid();')
        else:
            lines.append(f'  // Unknown solid type: {st}')
            continue

        # Material
        mat_name = vol.material
        if mat_name in [m for m in __import__(
            'src.materials.database', fromlist=['NIST_MATERIALS']
        ).NIST_MATERIALS]:
            lines.append(f'  auto* mat_{vn} = nist->FindOrBuildMaterial("{mat_name}");')
        else:
            lines.append(f'  auto* mat_{vn} = G4Material::GetMaterial("{mat_name}");')

        # Logical volume
        lines.append(f'  auto* log_{vn} = new G4LogicalVolume(sol_{vn}, mat_{vn}, "{vn}_log");')
        lines.append(f'  fLogVols["{vol.name}"] = log_{vn};')

        # Vis attributes
        r, g, b, a = vol.colour
        lines.append(f'  {{')
        lines.append(f'    auto* va = new G4VisAttributes(G4Colour({r:.2f},{g:.2f},{b:.2f},{a:.2f}));')
        lines.append(f'    va->SetVisibility({"true" if vol.visible else "false"});')
        lines.append(f'    va->SetForceSolid(false);')
        lines.append(f'    log_{vn}->SetVisAttributes(va);')
        lines.append(f'  }}')

        # Physical volume placement
        if vol.is_world:
            lines.append(f'  auto* phys_{vn} = new G4PVPlacement(')
            lines.append(f'    nullptr, G4ThreeVector(0,0,0),')
            lines.append(f'    log_{vn}, "{vn}_phys", nullptr, false, 0, true);')
        else:
            t = vol.transform
            lines.append(_rotation_code(vol, indent=1).rstrip())
            lines.append(f'  new G4PVPlacement(')
            lines.append(f'    rot_{vn},')
            lines.append(f'    G4ThreeVector({t.tx}*mm, {t.ty}*mm, {t.tz}*mm),')
            parent_vn = tree.volumes.get(vol.parent_uid, tree.world).var_name()
            lines.append(f'    log_{vn}, "{vn}_phys", log_{parent_vn}, false, {vol.copy_no}, true);')
        lines.append('')

    # Surfaces
    for surf in mat_reg.surfaces:
        if not surf.enabled:
            continue
        lines.append(f'  // Optical surface: {surf.name}')
        lines.append(f'  auto* opsurf_{surf.name} = new G4OpticalSurface("{surf.name}");')
        lines.append(f'  opsurf_{surf.name}->SetModel(G4OpticalSurface::{surf.model});')
        lines.append(f'  opsurf_{surf.name}->SetType(G4OpticalSurface::{surf.surf_type});')
        lines.append(f'  opsurf_{surf.name}->SetFinish(G4OpticalSurface::{surf.finish});')
        lines.append(f'  new G4LogicalSkinSurface("{surf.name}_skin", '
                     f'fLogVols["{surf.vol1}"], opsurf_{surf.name});')
        lines.append('')

    lines.append('  return phys_World;')
    lines.append('}')
    lines.append('')

    # ── ConstructSDandField ──────────────────────────────────────────
    lines.append('void DetectorConstruction::ConstructSDandField() {')
    lines.append('  auto* sdManager = G4SDManager::GetSDMpointer();')
    for sd in scoring.sensitive_detectors:
        vn  = sd.vol_name.replace(" ", "_")
        lines.append(f'  auto* sd_{vn} = new SensitiveDetector("{sd.sd_name}", "{sd.hc_name}");')
        lines.append(f'  sdManager->AddNewDetector(sd_{vn});')
        lines.append(f'  SetSensitiveDetector(fLogVols["{sd.vol_name}"], sd_{vn});')
    lines.append('}')
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════
# SensitiveDetector
# ════════════════════════════════════════════════════════════════════════

def gen_sd_hh() -> str:
    return """\
#pragma once
#include "G4VSensitiveDetector.hh"
#include "G4HCofThisEvent.hh"
#include "G4Step.hh"
#include "G4ThreeVector.hh"
#include <vector>
#include <string>

struct HitData {
  G4double edep       = 0;
  G4double x=0, y=0, z=0;
  G4double time       = 0;
  G4int    trackID    = 0;
  G4int    eventID    = 0;
  G4int    copyNo     = 0;
  std::string particleName;
};

class SensitiveDetector : public G4VSensitiveDetector {
public:
  SensitiveDetector(const G4String& name, const G4String& hcName);
  ~SensitiveDetector() override = default;
  void Initialize(G4HCofThisEvent*) override;
  G4bool ProcessHits(G4Step*, G4TouchableHistory*) override;
  void EndOfEvent(G4HCofThisEvent*) override;
  const std::vector<HitData>& GetHits() const { return fHits; }
  void ClearHits() { fHits.clear(); }

private:
  std::vector<HitData> fHits;
  G4String fHCName;
};
"""


def gen_sd_cc() -> str:
    return """\
#include "SensitiveDetector.hh"
#include "G4Step.hh"
#include "G4Track.hh"
#include "G4SystemOfUnits.hh"
#include "G4RunManager.hh"

SensitiveDetector::SensitiveDetector(const G4String& name,
                                     const G4String& hcName)
  : G4VSensitiveDetector(name), fHCName(hcName) {}

void SensitiveDetector::Initialize(G4HCofThisEvent*) {
  fHits.clear();
}

G4bool SensitiveDetector::ProcessHits(G4Step* step, G4TouchableHistory*) {
  G4double edep = step->GetTotalEnergyDeposit();
  if (edep <= 0) return false;
  HitData h;
  h.edep       = edep / MeV;
  auto pos     = step->GetPreStepPoint()->GetPosition();
  h.x          = pos.x() / mm;
  h.y          = pos.y() / mm;
  h.z          = pos.z() / mm;
  h.time       = step->GetPreStepPoint()->GetGlobalTime() / ns;
  h.trackID    = step->GetTrack()->GetTrackID();
  h.copyNo     = step->GetPreStepPoint()->GetTouchableHandle()->GetCopyNumber();
  h.particleName = step->GetTrack()->GetParticleDefinition()->GetParticleName();
  fHits.push_back(h);
  return true;
}

void SensitiveDetector::EndOfEvent(G4HCofThisEvent*) {}
"""


# ════════════════════════════════════════════════════════════════════════
# PhysicsList
# ════════════════════════════════════════════════════════════════════════

def gen_physics_hh(cfg: PhysicsConfig) -> str:
    if cfg.use_reference_list:
        return (f'// Using reference list: {cfg.reference_list}\n'
                f'// Include in main.cc:\n'
                f'// #include "{cfg.reference_list}.hh"\n')
    return """\
#pragma once
#include "G4VModularPhysicsList.hh"

class PhysicsList : public G4VModularPhysicsList {
public:
  PhysicsList();
  ~PhysicsList() override = default;
  void SetCuts() override;
};
"""


def gen_physics_cc(cfg: PhysicsConfig) -> str:
    if cfg.use_reference_list:
        return (f"// Using reference physics list: {cfg.reference_list}\n"
                f"// See main.cc for instantiation.\n")
    lines = []
    lines.append('#include "PhysicsList.hh"')
    lines.append('#include "G4SystemOfUnits.hh"')
    em = EM_OPTIONS.get(cfg.em_physics, "G4EmStandardPhysics_option4")
    had = HADRONIC_OPTIONS.get(cfg.hadronic_physics, "")
    lines.append(f'#include "{em}.hh"')
    if had:
        lines.append(f'#include "{had}.hh"')
    if cfg.decay_physics:
        lines.append(f'#include "{cfg.decay_physics}.hh"')
    if cfg.optical_physics:
        lines.append('#include "G4OpticalPhysics.hh"')
    lines.append('')
    lines.append('PhysicsList::PhysicsList() {')
    lines.append(f'  RegisterPhysics(new {em}());')
    if had:
        lines.append(f'  RegisterPhysics(new {had}());')
    if cfg.decay_physics:
        lines.append(f'  RegisterPhysics(new {cfg.decay_physics}());')
    if cfg.optical_physics:
        lines.append('  RegisterPhysics(new G4OpticalPhysics());')
    lines.append('}')
    lines.append('')
    lines.append('void PhysicsList::SetCuts() {')
    lines.append(f'  SetCutValue({cfg.cuts_gamma:.3f}*mm,    "gamma");')
    lines.append(f'  SetCutValue({cfg.cuts_electron:.3f}*mm, "e-");')
    lines.append(f'  SetCutValue({cfg.cuts_positron:.3f}*mm, "e+");')
    lines.append(f'  SetCutValue({cfg.cuts_proton:.3f}*mm,   "proton");')
    lines.append('}')
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════
# PrimaryGeneratorAction
# ════════════════════════════════════════════════════════════════════════

def gen_primary_hh(gcfg: GeneratorConfig) -> str:
    return """\
#pragma once
#include "G4VUserPrimaryGeneratorAction.hh"
#include "G4GeneralParticleSource.hh"
#include "G4ParticleGun.hh"
#include "G4Event.hh"

class PrimaryGeneratorAction : public G4VUserPrimaryGeneratorAction {
public:
  PrimaryGeneratorAction();
  ~PrimaryGeneratorAction() override;
  void GeneratePrimaries(G4Event*) override;

private:
  G4GeneralParticleSource* fGPS = nullptr;
  G4ParticleGun*           fGun = nullptr;
};
"""


def gen_primary_cc(gcfg: GeneratorConfig) -> str:
    p   = gcfg.position
    d   = gcfg.direction
    e   = gcfg.energy
    lines = []
    lines.append('#include "PrimaryGeneratorAction.hh"')
    lines.append('#include "G4ParticleTable.hh"')
    lines.append('#include "G4SystemOfUnits.hh"')
    lines.append('')
    lines.append('PrimaryGeneratorAction::PrimaryGeneratorAction() {')

    if gcfg.source_type == "gps":
        lines.append('  fGPS = new G4GeneralParticleSource();')
        lines.append(f'  fGPS->SetNumberOfParticles({gcfg.n_particles});')
        lines.append(f'  auto* sd = fGPS->GetCurrentSource()->GetPosDist();')
        # BUG FIX: Add SetPosDisType() FIRST (was missing, causing G4GPS001 error)
        lines.append(f'  sd->SetPosDisType("{p.shape.lower()}");')
        lines.append(f'  sd->SetCentreCoords(G4ThreeVector({p.x}*mm, {p.y}*mm, {p.z}*mm));')
        if p.shape != "Point":
            lines.append(f'  sd->SetRadius({p.radius}*mm);')
        lines.append(f'  auto* ad = fGPS->GetCurrentSource()->GetAngDist();')
        if d.ang_type == "isotropic":
            lines.append(f'  ad->SetAngDistType("iso");')
        elif d.ang_type == "fixed":
            lines.append(f'  ad->SetAngDistType("direction");')
            lines.append(f'  ad->SetParticleMomentumDirection(G4ThreeVector({d.dx},{d.dy},{d.dz}));')
        else:
            lines.append(f'  ad->SetAngDistType("iso");')
        lines.append(f'  auto* ed = fGPS->GetCurrentSource()->GetEneDist();')
        if e.dist_type == "mono":
            lines.append(f'  ed->SetEnergyDisType("Mono");')
            lines.append(f'  ed->SetMonoEnergy({e.mono_energy}*MeV);')
        elif e.dist_type == "gauss":
            lines.append(f'  ed->SetEnergyDisType("Gauss");')
            lines.append(f'  ed->SetMonoEnergy({e.gauss_mean}*MeV);')
            lines.append(f'  ed->SetBeamSigmaInE({e.gauss_sigma}*MeV);')
        elif e.dist_type == "uniform":
            lines.append(f'  ed->SetEnergyDisType("Flat");')
            lines.append(f'  ed->SetEmin({e.uni_emin}*MeV);')
            lines.append(f'  ed->SetEmax({e.uni_emax}*MeV);')
        lines.append(f'  auto* pd = fGPS->GetCurrentSource()->GetParticle();')
        lines.append(f'  auto* pt = G4ParticleTable::GetParticleTable();')
        lines.append(f'  pd->SetParticleDefinition(pt->FindParticle("{gcfg.particle}"));')
    else:
        lines.append(f'  fGun = new G4ParticleGun({gcfg.n_particles});')
        lines.append(f'  auto* pt = G4ParticleTable::GetParticleTable();')
        lines.append(f'  fGun->SetParticleDefinition(pt->FindParticle("{gcfg.particle}"));')
        lines.append(f'  fGun->SetParticlePosition(G4ThreeVector({p.x}*mm,{p.y}*mm,{p.z}*mm));')
        lines.append(f'  fGun->SetParticleMomentumDirection(G4ThreeVector({d.dx},{d.dy},{d.dz}));')
        lines.append(f'  fGun->SetParticleEnergy({e.mono_energy}*MeV);')

    lines.append('}')
    lines.append('')
    lines.append('PrimaryGeneratorAction::~PrimaryGeneratorAction() {')
    lines.append('  delete fGPS;')
    lines.append('  delete fGun;')
    lines.append('}')
    lines.append('')
    lines.append('void PrimaryGeneratorAction::GeneratePrimaries(G4Event* event) {')
    if gcfg.source_type == "gps":
        lines.append('  fGPS->GeneratePrimaryVertex(event);')
    else:
        lines.append('  fGun->GeneratePrimaryVertex(event);')
    lines.append('}')
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════
# RunAction / EventAction / SteppingAction
# ════════════════════════════════════════════════════════════════════════

def gen_runaction_hh() -> str:
    return """\
#pragma once
#include "G4UserRunAction.hh"
#include "G4Run.hh"
#include "TFile.h"
#include "TTree.h"
#include "TH1F.h"
#include <memory>

class RunAction : public G4UserRunAction {
public:
  RunAction();
  ~RunAction() override;
  void BeginOfRunAction(const G4Run*) override;
  void EndOfRunAction(const G4Run*) override;
  TTree* GetTree() const { return fTree; }
  TH1F*  GetHist() const { return fHist; }

private:
  TFile* fRootFile = nullptr;
  TTree* fTree     = nullptr;
  TH1F*  fHist     = nullptr;
};
"""


def gen_runaction_cc(scoring: ScoringConfig) -> str:
    fname = scoring.root_filename
    has_ntuple = bool(scoring.ntuples)
    has_hist   = bool(scoring.histograms)
    lines = []
    lines.append('#include "RunAction.hh"')
    lines.append('#include "G4SystemOfUnits.hh"')
    lines.append('#include "G4RunManager.hh"')
    lines.append('')
    lines.append('RunAction::RunAction() {}')
    lines.append('RunAction::~RunAction() {}')
    lines.append('')
    lines.append('void RunAction::BeginOfRunAction(const G4Run*) {')
    lines.append(f'  fRootFile = new TFile("{fname}", "RECREATE");')
    if has_ntuple:
        nt = scoring.ntuples[0]
        cols = ", ".join(f'"{c}/F"' for c in nt.columns)
        lines.append(f'  fTree = new TTree("{nt.name}", "{nt.title}");')
        lines.append(f'  // Branch setup — adapt to your HitData struct')
        lines.append(f'  // fTree->Branch("edep", &fEdep, "edep/F");')
    if has_hist:
        h = scoring.histograms[0]
        lines.append(f'  fHist = new TH1F("{h.name}", "{h.title}; {h.xlabel}; {h.ylabel}", '
                     f'{h.nbins}, {h.xmin}, {h.xmax});')
    lines.append('}')
    lines.append('')
    lines.append('void RunAction::EndOfRunAction(const G4Run* run) {')
    lines.append(f'  G4cout << "\\n>>> Run " << run->GetRunID()')
    lines.append(f'         << "  Events: " << run->GetNumberOfEvent() << G4endl;')
    lines.append('  if (fRootFile) {')
    lines.append('    fRootFile->Write();')
    lines.append('    fRootFile->Close();')
    lines.append('    delete fRootFile; fRootFile = nullptr;')
    lines.append('  }')
    lines.append('}')
    return "\n".join(lines)


def gen_eventaction_hh() -> str:
    return """\
#pragma once
#include "G4UserEventAction.hh"
#include "G4Event.hh"
class RunAction;

class EventAction : public G4UserEventAction {
public:
  explicit EventAction(RunAction* ra);
  ~EventAction() override = default;
  void BeginOfEventAction(const G4Event*) override;
  void EndOfEventAction(const G4Event*)   override;
  void AddEdep(G4double e) { fEdepSum += e; }

private:
  RunAction* fRunAction = nullptr;
  G4double   fEdepSum   = 0.0;
};
"""


def gen_eventaction_cc() -> str:
    return """\
#include "EventAction.hh"
#include "RunAction.hh"
#include "SensitiveDetector.hh"
#include "G4SDManager.hh"
#include "G4SystemOfUnits.hh"
#include "G4Event.hh"

EventAction::EventAction(RunAction* ra) : fRunAction(ra) {}

void EventAction::BeginOfEventAction(const G4Event*) {
  fEdepSum = 0.0;
}

void EventAction::EndOfEventAction(const G4Event* event) {
  if (fRunAction->GetHist() && fEdepSum > 0)
    fRunAction->GetHist()->Fill(fEdepSum);
  if (fRunAction->GetTree())
    fRunAction->GetTree()->Fill();
}
"""


def gen_steppingaction_hh() -> str:
    return """\
#pragma once
#include "G4UserSteppingAction.hh"
#include "G4Step.hh"
class EventAction;

class SteppingAction : public G4UserSteppingAction {
public:
  explicit SteppingAction(EventAction* ea);
  ~SteppingAction() override = default;
  void UserSteppingAction(const G4Step*) override;

private:
  EventAction* fEventAction = nullptr;
};
"""


def gen_steppingaction_cc() -> str:
    return """\
#include "SteppingAction.hh"
#include "EventAction.hh"
#include "G4SystemOfUnits.hh"

SteppingAction::SteppingAction(EventAction* ea) : fEventAction(ea) {}

void SteppingAction::UserSteppingAction(const G4Step* step) {
  G4double edep = step->GetTotalEnergyDeposit();
  if (edep > 0)
    fEventAction->AddEdep(edep / MeV);
}
"""


# ════════════════════════════════════════════════════════════════════════
# main.cc
# ════════════════════════════════════════════════════════════════════════

def gen_main_cc(phys: PhysicsConfig, scoring: ScoringConfig) -> str:
    ref = phys.reference_list if phys.use_reference_list else None
    lines = []
    lines.append('#include "G4RunManagerFactory.hh"')
    lines.append('#include "G4UImanager.hh"')
    lines.append('#include "G4UIExecutive.hh"')
    lines.append('#include "G4VisExecutive.hh"')
    lines.append('#include "DetectorConstruction.hh"')
    lines.append('#include "PrimaryGeneratorAction.hh"')
    lines.append('#include "RunAction.hh"')
    lines.append('#include "EventAction.hh"')
    lines.append('#include "SteppingAction.hh"')
    if ref:
        lines.append(f'#include "{ref}.hh"')
    else:
        lines.append('#include "PhysicsList.hh"')
    if phys.optical_physics:
        lines.append('#include "G4OpticalPhysics.hh"')
    lines.append('')
    lines.append('int main(int argc, char** argv) {')
    lines.append(f'  auto* rm = G4RunManagerFactory::CreateRunManager(')
    if scoring.n_threads > 1:
        lines.append(f'    G4RunManagerType::MT);')
        lines.append(f'  rm->SetNumberOfThreads({scoring.n_threads});')
    else:
        lines.append(f'    G4RunManagerType::Serial);')
    lines.append('')
    if ref:
        lines.append(f'  rm->SetUserInitialization(new {ref}());')
    else:
        lines.append('  rm->SetUserInitialization(new PhysicsList());')
    lines.append('  rm->SetUserInitialization(new DetectorConstruction());')
    lines.append('')
    lines.append('  auto* ra = new RunAction();')
    lines.append('  auto* ea = new EventAction(ra);')
    lines.append('  rm->SetUserAction(new PrimaryGeneratorAction());')
    lines.append('  rm->SetUserAction(ra);')
    lines.append('  rm->SetUserAction(ea);')
    lines.append('  rm->SetUserAction(new SteppingAction(ea));')
    lines.append('')
    lines.append(f'  rm->Initialize();')
    lines.append(f'  G4Random::setTheSeed({scoring.seed});')
    lines.append('')
    lines.append('  auto* ui = G4UImanager::GetUIpointer();')
    lines.append('  if (argc > 1) {')
    lines.append('    ui->ApplyCommand(G4String("/control/execute ") + argv[1]);')
    lines.append('  } else {')
    lines.append('    auto* visExec = new G4VisExecutive();')
    lines.append('    visExec->Initialize();')
    lines.append('    auto* uiExec = new G4UIExecutive(argc, argv);')
    lines.append('    ui->ApplyCommand("/control/execute vis.mac");')
    lines.append('    uiExec->SessionStart();')
    lines.append('    delete uiExec;')
    lines.append('    delete visExec;')
    lines.append('  }')
    lines.append('  delete rm;')
    lines.append('  return 0;')
    lines.append('}')
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════
# CMakeLists.txt
# ════════════════════════════════════════════════════════════════════════

def gen_cmake(project_name: str, phys: PhysicsConfig) -> str:
    ref = phys.reference_list if phys.use_reference_list else None
    comp = [f'"{ref}"'] if ref else []
    comp_str = " ".join(comp)
    return f"""\
cmake_minimum_required(VERSION 3.16)
project({project_name})

# Find Geant4
find_package(Geant4 REQUIRED ui_all vis_all {comp_str})
include(${{Geant4_USE_FILE}})

# Find ROOT (optional, for output)
find_package(ROOT QUIET)
if(ROOT_FOUND)
  include(${{ROOT_USE_FILE}})
  add_definitions(-DG4SIM_USE_ROOT)
endif()

# Sources
file(GLOB sources ${{PROJECT_SOURCE_DIR}}/src/*.cc)
file(GLOB headers ${{PROJECT_SOURCE_DIR}}/include/*.hh)

include_directories(${{PROJECT_SOURCE_DIR}}/include)

add_executable({project_name} {project_name}.cc ${{sources}})

target_link_libraries({project_name}
  ${{Geant4_LIBRARIES}}
  ${{ROOT_LIBRARIES}}
)

# Copy macro files
foreach(_script run.mac vis.mac)
  configure_file(${{PROJECT_SOURCE_DIR}}/${{_script}}
                 ${{PROJECT_BINARY_DIR}}/${{_script}} COPYONLY)
endforeach()

install(TARGETS {project_name} DESTINATION bin)
"""


# ════════════════════════════════════════════════════════════════════════
# Macro files
# ════════════════════════════════════════════════════════════════════════

def gen_run_mac(scoring: ScoringConfig, phys: PhysicsConfig) -> str:
    lines = []
    lines.append("# run.mac — batch run macro")
    lines.append(f"/run/verbose {scoring.verbose_run}")
    lines.append(f"/event/verbose {scoring.verbose_evt}")
    lines.append(f"/tracking/verbose {scoring.verbose_trk}")
    lines.append("")
    if phys.optical_physics:
        lines.append("/process/optical/verbose 0")
        lines.append("")
    lines.append("/run/initialize")
    lines.append("")
    lines.append(f"/run/beamOn {scoring.n_events}")
    return "\n".join(lines)


def gen_vis_mac() -> str:
    return """\
# vis.mac — interactive visualisation macro
/vis/open OGL 800x600-0+0
/vis/drawVolume
/vis/viewer/set/viewpointThetaPhi 70 20
/vis/viewer/set/style surface
/vis/scene/add/trajectories smooth
/vis/scene/endOfEventAction accumulate 100
/vis/viewer/set/autoRefresh true
/vis/verbose errors
"""


# ════════════════════════════════════════════════════════════════════════
# README
# ════════════════════════════════════════════════════════════════════════

def gen_readme(project_name: str, phys: PhysicsConfig,
               scoring: ScoringConfig) -> str:
    return f"""\
# {project_name}

Generated by **G4SimGUI** — Geant4 Simulation Builder.

## Requirements
- Geant4 {'>= 11.0' if True else '>= 10.7'} (built with Qt, OpenGL, multithreading)
- ROOT >= 6.20 (for output histograms and ntuples)
- CMake >= 3.16
- C++17 compiler (GCC >= 9, Clang >= 10)

## Physics List
`{phys.list_name()}`{"  +  G4OpticalPhysics" if phys.optical_physics else ""}

## Build
```bash
source /path/to/geant4/bin/geant4.sh
source /path/to/root/bin/thisroot.sh

mkdir build && cd build
cmake ..
make -j$(nproc)
```

## Run
```bash
# Interactive (with visualisation):
./{project_name}

# Batch mode:
./{project_name} run.mac

# Multithreaded batch ({scoring.n_threads} threads):
./{project_name} run.mac
```

## Output
ROOT file: `{scoring.root_filename}`
- Contains histograms and/or ntuples as configured.

## Files Generated
| File | Description |
|------|-------------|
| `{project_name}.cc` | main() entry point |
| `src/DetectorConstruction.cc/.hh` | Geometry and materials |
| `src/PrimaryGeneratorAction.cc/.hh` | Particle source |
| `src/RunAction.cc/.hh` | ROOT file management |
| `src/EventAction.cc/.hh` | Per-event accumulation |
| `src/SteppingAction.cc/.hh` | Per-step scoring |
| `src/SensitiveDetector.cc/.hh` | SD hits collection |
| `CMakeLists.txt` | Build system |
| `run.mac` | Batch run macro |
| `vis.mac` | Visualisation macro |

## Notes
- Edit `run.mac` to change the number of events or verbosity.
- Edit `vis.mac` to change the visualisation style.
- Sensitive detector hit quantities can be extended in `SensitiveDetector.cc`.
- Generated by G4SimGUI on {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}.
"""


# ════════════════════════════════════════════════════════════════════════
# Master export function
# ════════════════════════════════════════════════════════════════════════

class ProjectExporter:
    """Writes the complete Geant4 project to disk."""

    def export(self,
               output_dir:   str,
               project_name: str,
               tree:         VolumeTree,
               mat_reg:      MaterialRegistry,
               phys:         PhysicsConfig,
               gen_cfg:      GeneratorConfig,
               scoring:      ScoringConfig) -> list[str]:
        """
        Write all files. Returns list of written paths.
        """
        root = Path(output_dir) / project_name
        src  = root / "src"
        inc  = root / "include"
        src.mkdir(parents=True, exist_ok=True)
        inc.mkdir(parents=True, exist_ok=True)

        written = []

        def write(path: Path, content: str):
            path.write_text(content)
            written.append(str(path))

        # main
        write(root / f"{project_name}.cc",
              gen_main_cc(phys, scoring))

        # Detector
        write(inc / "DetectorConstruction.hh",
              gen_detector_hh(tree, mat_reg))
        write(src / "DetectorConstruction.cc",
              gen_detector_cc(tree, mat_reg, scoring))

        # SD
        write(inc / "SensitiveDetector.hh", gen_sd_hh())
        write(src / "SensitiveDetector.cc", gen_sd_cc())

        # Physics
        if not phys.use_reference_list:
            write(inc / "PhysicsList.hh", gen_physics_hh(phys))
            write(src / "PhysicsList.cc", gen_physics_cc(phys))

        # Primary
        write(inc / "PrimaryGeneratorAction.hh", gen_primary_hh(gen_cfg))
        write(src / "PrimaryGeneratorAction.cc", gen_primary_cc(gen_cfg))

        # Actions
        write(inc / "RunAction.hh",      gen_runaction_hh())
        write(src / "RunAction.cc",      gen_runaction_cc(scoring))
        write(inc / "EventAction.hh",    gen_eventaction_hh())
        write(src / "EventAction.cc",    gen_eventaction_cc())
        write(inc / "SteppingAction.hh", gen_steppingaction_hh())
        write(src / "SteppingAction.cc", gen_steppingaction_cc())

        # CMake + macros + README
        write(root / "CMakeLists.txt", gen_cmake(project_name, phys))
        write(root / "run.mac",        gen_run_mac(scoring, phys))
        write(root / "vis.mac",        gen_vis_mac())
        write(root / "README.md",      gen_readme(project_name, phys, scoring))

        return written
