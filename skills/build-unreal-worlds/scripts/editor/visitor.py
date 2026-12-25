"""Turns the template's first-person character into a quiet visitor: eyes at the height in dimensions.json, a walk of 1.4 m/s and 3.2 m/s with
Shift, a view of 70 degrees, no arms and no bobbing head."""

import json
import unreal
import in_editor

CHARACTER = "/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter"
HALF_HEIGHT = 88.0  # centimetres, of the capsule that stands for the body
FLOATS = 2.0  # centimetres: the movement component holds the capsule about this far above the ground
RUN_WITH_SHIFT = """(event `self.ReceiveTick`
  (params (DeltaSeconds :type "Float (single-precision)"))
  (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (`KismetMathLibrary.SelectFloat` 320.0 140.0 (`PlayerController.IsInputKeyDown` (`GameplayStatics.GetPlayerController` 0) "LeftShift"))))"""


def parts_of(blueprint):
    """{name: (handle, component)} for everything that the character is made of."""
    parts, library = {}, unreal.SubobjectDataBlueprintFunctionLibrary
    for handle in subobjects.k2_gather_subobject_data_for_blueprint(blueprint):
        component = library.get_object(library.get_data(handle))
        parts[component.get_name()] = (handle, component)
    return parts


def first_of(kind):
    return next((handle, component) for handle, component in parts.values() if isinstance(component, kind))


def set_properties(component, **properties):
    for name, value in properties.items():
        component.set_editor_property(name, value)


with open(WORLD + "dimensions.json") as file:
    eye_height = json.load(file)["eye_height"]["v"] / 10
subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
blueprint = unreal.load_asset(CHARACTER)
parts = parts_of(blueprint)
capsule_handle, capsule = parts["CollisionCylinder"]
camera_handle, camera = first_of(unreal.CameraComponent)
print("attach camera to capsule:", subobjects.attach_subobject(capsule_handle, camera_handle))
set_properties(capsule, capsule_half_height=HALF_HEIGHT, capsule_radius=26.0)
set_properties(
    camera,
    relative_location=unreal.Vector(0, 0, eye_height - HALF_HEIGHT - FLOATS),
    relative_rotation=unreal.Rotator(0, 0, 0),
    field_of_view=70.0,
    use_pawn_control_rotation=True,
    enable_first_person_field_of_view=False,
    enable_first_person_scale=False,
)
for _, component in parts.values():
    if isinstance(component, unreal.SkeletalMeshComponent):
        set_properties(component, visible=False, hidden_in_game=True, cast_shadow=False, cast_hidden_shadow=False)
_, movement = first_of(unreal.CharacterMovementComponent)
set_properties(
    movement,
    max_walk_speed=140.0,
    max_acceleration=700.0,
    braking_deceleration_walking=600.0,
    max_step_height=24.0,
    jump_z_velocity=0.0,
)
movement.set_walkable_floor_angle(42.0)
written = await call_tool("BlueprintToolsets.BlueprintDslToolset.Write", assetPath=CHARACTER, dsl=RUN_WITH_SHIFT, scope="")
print(written["warnings"])
unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
print("saved", in_editor.assets.save_loaded_asset(blueprint))
