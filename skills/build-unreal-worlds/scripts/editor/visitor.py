"""Turns the template first-person character into a quiet visitor: eye 1.65 m, walk 1.4 m/s, Shift 3.2 m/s, no arms, no head bob, 70 degree view."""

import json
import unreal

P = "/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter"
D = json.load(open(WORLD + "dimensions.json"))
bp = unreal.load_asset(P)
s = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
F = unreal.SubobjectDataBlueprintFunctionLibrary
hs = s.k2_gather_subobject_data_for_blueprint(bp)
obj = {}
for h in hs:
    o = F.get_object(F.get_data(h))
    obj[o.get_name()] = (h, o)
cap = obj["CollisionCylinder"]
HALF = 88.0
cam = next(v for k, v in obj.items() if isinstance(v[1], unreal.CameraComponent))
print("attach camera to capsule:", s.attach_subobject(cap[0], cam[0]))
cap[1].set_editor_property("capsule_half_height", HALF)
cap[1].set_editor_property("capsule_radius", 26.0)
cam[1].set_editor_property(
    "relative_location", unreal.Vector(0, 0, D["eye_height"]["v"] / 10 - HALF - 2.0)
)  # the movement component floats the capsule about 2 cm
cam[1].set_editor_property("relative_rotation", unreal.Rotator(0, 0, 0))
cam[1].set_editor_property("field_of_view", 70.0)
cam[1].set_editor_property("use_pawn_control_rotation", True)
for k in ("enable_first_person_field_of_view", "enable_first_person_scale"):
    cam[1].set_editor_property(k, False)
for k, (h, o) in obj.items():
    if isinstance(o, unreal.SkeletalMeshComponent):
        o.set_editor_property("visible", False)
        o.set_editor_property("hidden_in_game", True)
        o.set_editor_property("cast_shadow", False)
        o.set_editor_property("cast_hidden_shadow", False)
m = next(v[1] for v in obj.values() if isinstance(v[1], unreal.CharacterMovementComponent))
for k, v in dict(
    max_walk_speed=140.0,
    max_acceleration=700.0,
    braking_deceleration_walking=600.0,
    max_step_height=24.0,
    jump_z_velocity=0.0,
).items():
    m.set_editor_property(k, v)
m.set_walkable_floor_angle(42.0)
DSL = """(event `self.ReceiveTick`
  (params (DeltaSeconds :type "Float (single-precision)"))
  (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`KismetMathLibrary.SelectFloat` 320.0 140.0 (`PlayerController.IsInputKeyDown` (`GameplayStatics.GetPlayerController` 0) "LeftShift"))))"""
r = await call_tool("BlueprintToolsets.BlueprintDslToolset.Write", assetPath=P, dsl=DSL, scope="")
print(r["warnings"])
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
print("saved", unreal.EditorAssetLibrary.save_loaded_asset(bp))
