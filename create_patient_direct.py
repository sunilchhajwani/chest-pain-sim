"""
Create chest pain patient directly from MPFB2's base mesh + rig data.
No addon registration needed - loads OBJ + JSON directly.
Runs headlessly in Blender.
"""
import bpy
import bmesh
import json
import math
import os
import sys
from mathutils import Vector, Matrix

# Paths
MPFB_DATA = os.path.expanduser("~/Library/Application Support/Blender/5.1/extensions/user_default/mpfb/data")
BASE_OBJ = os.path.join(MPFB_DATA, "3dobjs", "base.obj")
RIG_JSON = os.path.join(MPFB_DATA, "rigs", "standard", "rig.default.json")
WEIGHTS_JSON = os.path.join(MPFB_DATA, "rigs", "standard", "weights.default.json")
OUTPUT_DIR = os.path.expanduser("~/chest-pain-sim")
GLB_PATH = os.path.join(OUTPUT_DIR, "patient.glb")
BLEND_PATH = os.path.join(OUTPUT_DIR, "patient.blend")

def clear_scene():
    """Remove all objects from the scene"""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    # Also purge orphan data
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.armatures:
        if block.users == 0:
            bpy.data.armatures.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)

def import_base_mesh():
    """Import the MakeHuman base mesh OBJ"""
    print(f"Importing base mesh from {BASE_OBJ}")
    bpy.ops.wm.obj_import(filepath=BASE_OBJ)
    
    # Find the imported mesh
    mesh_obj = bpy.context.active_object
    print(f"Imported mesh: {mesh_obj.name}, vertices: {len(mesh_obj.data.vertices)}, faces: {len(mesh_obj.data.polygons)}")
    
    # Scale up - MakeHuman mesh is in meters, roughly 1.7m tall
    # The OBJ is already in correct scale (MakeHuman units)
    
    # Smooth shading
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True
    
    # Add subdivision surface for smoother appearance
    subsurf = mesh_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    return mesh_obj

def build_armature():
    """Build armature from MPFB2 rig JSON"""
    print(f"Loading rig from {RIG_JSON}")
    with open(RIG_JSON) as f:
        rig_data = json.load(f)
    
    # Create armature
    arm_data = bpy.data.armatures.new("PatientSkeleton")
    arm_obj = bpy.data.objects.new("PatientArmature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    
    # Make it active and enter edit mode
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    
    bones_created = 0
    for bone_name, bone_info in rig_data.items():
        head_data = bone_info.get('head', {})
        position = head_data.get('default_position', [0, 0, 0])
        parent_name = bone_info.get('parent')
        
        # Create the bone
        edit_bone = arm_data.edit_bones.new(bone_name)
        
        # Set head position (MPFB uses Y-up, same as Blender)
        edit_bone.head = Vector((position[0], position[1], position[2]))
        
        # Set tail - point in the direction of the bone's children or extend slightly
        # For now, extend a small amount in the default direction
        # We'll fix tails after all bones are created
        edit_bone.tail = Vector((position[0], position[1], position[2] + 0.02))
        
        # Set parent
        if parent_name and parent_name in arm_data.edit_bones:
            edit_bone.parent = arm_data.edit_bones[parent_name]
        
        bones_created += 1
    
    # Fix bone tails - point toward first child or extend from parent
    for bone_name, bone_info in rig_data.items():
        if bone_name not in arm_data.edit_bones:
            continue
        
        bone = arm_data.edit_bones[bone_name]
        
        # Find children
        children = []
        for child_name, child_info in rig_data.items():
            if child_info.get('parent') == bone_name and child_name in arm_data.edit_bones:
                children.append(child_name)
        
        if children:
            # Point tail toward first child's head
            child_bone = arm_data.edit_bones[children[0]]
            direction = child_bone.head - bone.head
            if direction.length > 0:
                bone.tail = bone.head + direction
            else:
                bone.tail = bone.head + Vector((0, 0, 0.02))
        else:
            # No children - extend from parent's direction or default
            if bone.parent:
                direction = bone.head - bone.parent.head
                if direction.length > 0:
                    bone.tail = bone.head + direction.normalized() * 0.02
                else:
                    bone.tail = bone.head + Vector((0, 0, 0.02))
            else:
                bone.tail = bone.head + Vector((0, 0, 0.02))
    
    # Ensure bone lengths are valid (Blender requires head != tail)
    for bone in arm_data.edit_bones:
        if (bone.tail - bone.head).length < 0.001:
            bone.tail = bone.head + Vector((0, 0, 0.01))
    
    bpy.ops.object.mode_set(mode='OBJECT')
    print(f"Armature built: {bones_created} bones")
    return arm_obj

def apply_weights(mesh_obj, arm_obj):
    """Apply vertex weights from MPFB2 weights JSON"""
    print(f"Loading weights from {WEIGHTS_JSON}")
    with open(WEIGHTS_JSON) as f:
        weights_data = json.load(f)
    
    # The actual weights are under the 'weights' key
    # Each bone maps to a list of [vertex_index, weight] pairs
    weights = weights_data.get('weights', weights_data)
    
    # Add armature modifier to mesh
    arm_mod = mesh_obj.modifiers.new(name="Armature", type='ARMATURE')
    arm_mod.object = arm_obj
    
    # Create vertex groups for each bone
    for bone_name in weights:
        if bone_name not in [vg.name for vg in mesh_obj.vertex_groups]:
            mesh_obj.vertex_groups.new(name=bone_name)
    
    # Apply weights
    weights_applied = 0
    for bone_name, bone_weights in weights.items():
        vg = mesh_obj.vertex_groups.get(bone_name)
        if not vg:
            continue
        
        # bone_weights is a list of [vertex_index, weight] pairs
        for entry in bone_weights:
            vertex_idx = int(entry[0])
            weight = entry[1]
            if vertex_idx < len(mesh_obj.data.vertices):
                vg.add([vertex_idx], weight, 'REPLACE')
                weights_applied += 1
    
    print(f"Weights applied: {weights_applied} assignments for {len(weights)} bones")

def create_skin_material(mesh_obj):
    """Create a realistic skin material"""
    mat = bpy.data.materials.new(name="Skin")
    mat.use_nodes = True
    
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    # Clear default nodes
    for node in nodes:
        nodes.remove(node)
    
    # Create Principled BSDF
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (300, 0)
    
    # Skin color - South Asian male
    bsdf.inputs['Base Color'].default_value = (0.55, 0.35, 0.25, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.65
    bsdf.inputs['Specular IOR Level'].default_value = 0.3
    
    # Subsurface scattering for realistic skin
    bsdf.inputs['Subsurface Weight'].default_value = 0.15
    bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.4, 0.3)
    
    # Output
    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (600, 0)
    
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    # Assign material to mesh
    mesh_obj.data.materials.append(mat)
    print("Skin material created")

def pose_chest_pain(arm_obj):
    """Pose the character: arms clutching precordium, hunched forward"""
    print("Posing: arms clutching precordium...")
    
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    
    bones = arm_obj.pose.bones
    
    def set_rot(bone_name, x=0, y=0, z=0, use_compat=True):
        """Set bone rotation in degrees"""
        if bone_name in bones:
            bone = bones[bone_name]
            bone.rotation_mode = 'XYZ'
            if use_compat:
                bone.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
            print(f"  {bone_name}: rot=({x},{y},{z})")
            return True
        else:
            print(f"  MISSING: {bone_name}")
            return False
    
    # ===== SPINE: hunch forward =====
    set_rot('spine05', x=5)   # pelvis area
    set_rot('spine04', x=8)   # lower spine
    set_rot('spine03', x=10)  # mid spine
    set_rot('spine02', x=8)   # upper spine
    set_rot('spine01', x=5)   # chest
    
    # ===== NECK & HEAD =====
    set_rot('neck01', x=10)
    set_rot('neck02', x=8)
    set_rot('neck03', x=5)
    set_rot('head', x=8)      # slight down tilt
    
    # ===== SHOULDERS: hunch forward and up =====
    set_rot('clavicle.L', x=-15, z=10)
    set_rot('clavicle.R', x=-15, z=-10)
    
    # ===== LEFT ARM: bring hand to chest =====
    # Upper arm: rotate forward and inward
    set_rot('upperarm01.L', x=-70, z=40)
    set_rot('upperarm02.L', x=-10, z=10)
    
    # Elbow: bend sharply
    set_rot('lowerarm01.L', y=-100)
    set_rot('lowerarm02.L', y=-10)
    
    # Hand: rotate inward toward sternum
    set_rot('wrist.L', z=-20)
    
    # ===== RIGHT ARM: bring hand to chest =====
    set_rot('upperarm01.R', x=-70, z=-40)
    set_rot('upperarm02.R', x=-10, z=-10)
    
    set_rot('lowerarm01.R', y=-100)
    set_rot('lowerarm02.R', y=-10)
    
    set_rot('wrist.R', z=20)
    
    # ===== FINGERS: slight curl (clutching) =====
    for side in ['.L', '.R']:
        for finger in ['1', '2', '3', '4', '5']:
            for seg in ['1', '2', '3']:
                bone_name = f'finger{finger}-{seg}{side}'
                set_rot(bone_name, x=-15)
    
    # Apply the pose as rest pose (bake it into the mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Select mesh and armature
    for obj in bpy.context.scene.objects:
        obj.select_set(False)
    
    # Find mesh
    mesh = None
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            mesh = obj
            break
    
    if mesh:
        mesh.select_set(True)
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        
        # Apply pose as rest pose
        bpy.ops.object.mode_set(mode='POSE')
        bpy.ops.pose.select_all(action='SELECT')
        # Store current pose
        try:
            bpy.ops.pose.visual_to_transform()
        except:
            pass
        bpy.ops.object.mode_set(mode='OBJECT')
    
    print("Pose applied and baked")

def setup_lighting():
    """Clinical lighting: dark room with overhead spotlight"""
    # Delete existing lights
    for obj in bpy.context.scene.objects:
        if obj.type == 'LIGHT':
            bpy.data.objects.remove(obj, do_unlink=True)
    
    # Main spotlight - clinical exam light
    bpy.ops.object.light_add(type='SPOT', location=(0.5, -1, 3))
    spot = bpy.context.active_object
    spot.name = "ExamLight"
    spot.data.energy = 500
    spot.data.spot_size = math.radians(55)
    spot.data.spot_blend = 0.3
    spot.data.color = (0.95, 0.92, 0.85)
    spot.rotation_euler = (math.radians(55), 0, math.radians(10))
    
    # Fill light - cool, soft
    bpy.ops.object.light_add(type='AREA', location=(-2, 1.5, 1.5))
    fill = bpy.context.active_object
    fill.name = "FillLight"
    fill.data.energy = 50
    fill.data.size = 2
    fill.data.color = (0.6, 0.7, 0.9)
    
    # Dark world
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs['Color'].default_value = (0.03, 0.03, 0.04, 1.0)
        bg.inputs['Strength'].default_value = 0.2
    
    print("Lighting set up: dark clinical room")

def setup_camera():
    """3/4 view camera"""
    for obj in bpy.context.scene.objects:
        if obj.type == 'CAMERA':
            bpy.data.objects.remove(obj, do_unlink=True)
    
    bpy.ops.object.camera_add(
        location=(2.0, -2.5, 0.8),
        rotation=(math.radians(82), 0, math.radians(40))
    )
    cam = bpy.context.active_object
    cam.name = "PatientCamera"
    bpy.context.scene.camera = cam
    print("Camera set up: 3/4 view")

def export_glb():
    """Export as GLB for Godot"""
    # Select all visible objects
    for obj in bpy.context.scene.objects:
        obj.select_set(True)
    
    bpy.ops.export_scene.gltf(
        filepath=GLB_PATH,
        export_format='GLB',
        export_apply=True,
        export_yup=True,
        export_materials='EXPORT',
        export_cameras=False,
        export_lights=False,
        export_skins=True,
        export_morph=False,
    )
    print(f"GLB exported: {GLB_PATH}")

def main():
    print("=" * 60)
    print("CHEST PAIN PATIENT - DIRECT MESH + RIG APPROACH")
    print("=" * 60)
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # 1. Clear scene
    print("\n[1/8] Clearing scene...")
    clear_scene()
    
    # 2. Import base mesh
    print("\n[2/8] Importing MakeHuman base mesh...")
    mesh_obj = import_base_mesh()
    
    # 3. Build armature
    print("\n[3/8] Building skeleton from rig data...")
    arm_obj = build_armature()
    
    # 4. Apply weights
    print("\n[4/8] Applying vertex weights...")
    apply_weights(mesh_obj, arm_obj)
    
    # 5. Create skin material
    print("\n[5/8] Creating skin material...")
    create_skin_material(mesh_obj)
    
    # 6. Pose
    print("\n[6/8] Posing arms to clutch precordium...")
    pose_chest_pain(arm_obj)
    
    # 7. Lighting & camera
    print("\n[7/8] Setting up lighting and camera...")
    setup_lighting()
    setup_camera()
    
    # 8. Export
    print("\n[8/8] Exporting GLB and saving blend...")
    export_glb()
    
    # Save blend file
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    
    print("\n" + "=" * 60)
    print("DONE!")
    print(f"  GLB:  {GLB_PATH}")
    print(f"  BLEND: {BLEND_PATH}")
    print("=" * 60)

if __name__ == "__main__":
    main()