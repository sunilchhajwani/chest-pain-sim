# Chest Pain Patient Simulator

Interactive 3D chest pain patient simulation for medical education, built with Godot 4 + Blender.

## Features
- 3D patient model (MakeHuman base mesh, 19K vertices) with skeleton rig
- Patient posed with arms clutching precordium (classic cardiac chest pain presentation)
- 5 patient states: Stable → Mild Distress → Moderate → Severe → Cardiac Arrest
- Real-time vital signs HUD: HR, BP, SpO2, RR, Pain Score
- Color-coded vital signs (green/amber/red)
- Breathing animation with variable rate/depth
- Dark clinical lighting environment

## Controls
| Key | Action |
|-----|--------|
| 1 | Stable |
| 2 | Mild Distress |
| 3 | Moderate Distress |
| 4 | Severe Distress |
| 5 | Cardiac Arrest |
| R | Reset Camera |

## Pipeline
1. **Blender** (MPFB2 data): MakeHuman base mesh + default rig + skin weights
2. **Python script**: Poses arms over precordium, applies skin material, sets up lighting
3. **Godot 4**: Imports posed GLB, runs simulation with vitals HUD

## File Structure
```
chest-pain-sim/
├── project.godot              # Godot project config
├── patient.glb                # 3D patient model (posed, rigged, skinned)
├── scenes/
│   └── PatientScene.tscn      # Main scene: model + camera + lights + HUD
├── scripts/
│   └── PatientSimulation.gd   # State machine + vitals + breathing animation
├── create_patient_direct.py   # Blender script that generates the GLB
├── icon.svg                   # App icon
└── README.md
```

## Running
### From Godot Editor
1. Open Godot 4.6+
2. Import the project folder
3. Press F5 to run

### From Terminal
```bash
/Applications/Godot.app/Contents/MacOS/Godot --path ~/chest-pain-sim
```

## Regenerating the Patient Model
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python create_patient_direct.py
```
This requires MPFB2 data files installed in Blender's extensions directory.

## Requirements
- Godot 4.6+ (for running the simulator)
- Blender 5.1+ with MPFB2 extension (for regenerating the model)

## License
MIT
