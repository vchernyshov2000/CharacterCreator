"""Pose-space channels read evaluated bone swings relative to their own rest frames."""
from math import radians, sin
from mathutils import Vector
import numpy as np

# Bone, direction, onset and full response (degrees from the character's A-pose).
RULES={
    "raise":("upper_arm","up",4,62,"pose_shoulder"),
    "overhead":("upper_arm","up",62,110,"pose_shoulder"),
    "reach":("upper_arm","front",4,73,"pose_shoulder"),
    "scap_up":("upper_arm","up",8,96,"pose_back"),
    "scap_out":("upper_arm","front",5,72,"pose_back"),
    "scap_in":("upper_arm","back",5,38,"pose_back"),
    "elbow":("forearm","hinge",3,55,"pose_elbow"),
    "elbow_deep":("forearm","hinge",55,98,"pose_elbow"),
    "elbow_fold":("forearm","hinge",98,110,"pose_elbow"),
    "biceps":("forearm","hinge",4,92,"pose_elbow"),
    "pronate":("forearm","twist",9,72,"pose_wrist"),
    "supinate":("forearm","untwist",9,72,"pose_wrist"),
    "wrist_flex":("hand","palm",5,55,"pose_wrist"),
    "wrist_back":("hand","dorsal",5,50,"pose_wrist"),
    "hip":("thigh","front",6,82,"pose_leg"),
    "hip_side":("thigh","out",5,48,"pose_leg"),
    "knee":("shin","back",5,92,"pose_leg"),
    "knee_deep":("shin","back",92,127,"pose_leg"),
    "ankle":("foot","up",3,27,"pose_leg"),
    "trunk":("spine","front",2,27,"pose_spine"),
    "extend":("spine","back",2,22,"pose_spine"),
    "neck_flex":("neck","front",2,24,"pose_spine"),
    "trunk_left":("spine","left",2,26,"pose_spine"),
    "trunk_right":("spine","right",2,26,"pose_spine"),
}
CENTRAL={"trunk","extend","neck_flex","trunk_left","trunk_right"}
LEG_STAGES={
    "pelvic_fold":("thigh","front",(0,44,82,106,120)),
    "pelvic_side":("thigh","out",(0,38,70)),
    "popliteal_fold":("shin","back",(0,58,92,118,135,147)),
}
LEG_FITS={}
for group,(bone,direction,angles) in LEG_STAGES.items():
    for start,end in zip(angles,angles[1:]):
        kind=f"{group}_{end}"
        RULES[kind]=(bone,direction,start,end,"pose_leg")
        LEG_FITS[kind]=group
CHANNELS={"jcm_"+kind+("_"+side.lower() if side else ""):(kind,side)
          for kind in RULES for side in (("",) if kind in CENTRAL else ("L","R"))}
FORM_MIXES={key+"_"+form:(key,form) for key,(kind,_) in CHANNELS.items()
            if kind in ("elbow","elbow_deep","elbow_fold") or kind in LEG_FITS for form in ("m","f")}
FULL_MIXES={key+"_soft":key for key,(base,_) in FORM_MIXES.items() if CHANNELS[base][0] in LEG_FITS}
MUSCLE_MIXES={"jcm_"+kind+"_"+side:(kind,side) for side in ("l","r")
              for kind in ("glute_load","glute_squat","quad_load","hamstring_load")}
TARGETS=(*CHANNELS,*FORM_MIXES,*FULL_MIXES,*MUSCLE_MIXES)
LEG_TARGETS={key for key in TARGETS if any(key.startswith("jcm_"+s+"_") for s in
             ("hip","knee","pelvic_fold","pelvic_side","popliteal_fold","glute_load","glute_squat","quad_load","hamstring_load"))}

def axis_for(rig,bone,direction,side):
    """Signed swing axis in the bone's rest space. Local Y is longitudinal."""
    data=rig.data.bones
    axis=bone.tail_local-bone.head_local
    if direction in ("twist","untwist"):
        sign=1 if (side=="L")== (direction=="twist") else -1
        return Vector((0,sign,0))
    if direction=="hinge":
        upstream=bone.parent.tail_local-bone.parent.head_local
        world=upstream.cross(axis)
    elif direction in ("palm","dorsal"):
        width=data["metacarpal1."+side].tail_local-data["metacarpal4."+side].tail_local
        world=width if (side=="L")== (direction=="palm") else -width
    else:
        target={"up":(0,0,1),"front":(0,-1,0),"back":(0,1,0),"out":(1 if side=="L" else -1,0,0),
                "left":(1,0,0),"right":(-1,0,0)}[direction]
        world=axis.cross(Vector(target))
    local=bone.matrix_local.to_quaternion().inverted()@world
    local.y=0
    return local.normalized()

def sources(kind):
    main=RULES[kind][0]
    if kind in ("scap_up","scap_out","scap_in"):
        return [(main,1.),("upperarm02",.65),("shoulder01",.85),("clavicle",.95)]
    if kind in ("raise","overhead","reach"): return [(main,1.),("upperarm02",.65),("shoulder01",.70)]
    if kind in ("trunk","extend","trunk_left","trunk_right"): return [(main,1.),("spine04",.8),("spine02",.8)]
    if kind=="neck_flex": return [(main,1.),("neck01",.85),("neck03",.85)]
    if kind in ("pronate","supinate"): return [(main,1.),("lowerarm02",1.)]
    return [(main,1.)]

def prop(driver,name,owner,path):
    if driver.variables.get(name): return
    var=driver.variables.new(); var.name=name; var.type="SINGLE_PROP"
    t=var.targets[0]; t.id_type="KEY" if owner.bl_rna.identifier=="Key" else "OBJECT"
    t.id=owner; t.data_path=path

def swing_driver(driver,rig,kind,side):
    _,direction,start,end,gain=RULES[kind]
    prop(driver,"gain",rig,'["'+gain+'"]')
    terms=[]
    for i,(name,weight) in enumerate(sources(kind)):
        bone=rig.data.bones[name+("."+side if side else "")]
        axis=axis_for(rig,bone,direction,side)
        for component,coef in zip("XYZ",axis):
            if abs(coef)<.0001: continue
            var_name="r"+str(i)+component.lower()
            var=driver.variables.get(var_name)
            if var is None:
                var=driver.variables.new(); var.name=var_name
                var.type="TRANSFORMS"; t=var.targets[0]; t.id=rig; t.bone_target=bone.name
                t.transform_space="LOCAL_SPACE"; t.rotation_mode="SWING_TWIST_Y"; t.transform_type="ROT_"+component
            value=var.name if component=="Y" else f"sin({var.name}/2)"
            terms.append(f"{weight*coef:.5f}*{value}")
    limits=[radians(x) for x in (start,end)]
    if direction not in ("twist","untwist"): limits=[sin(x/2) for x in limits]
    return f"gain*smoothstep({limits[0]:.6f},{limits[1]:.6f},"+"+".join(terms)+")"

def body_expression(driver,rig,keys,kind,side):
    expr=swing_driver(driver,rig,kind,side)
    if kind=="biceps":
        prop(driver,"muscle",keys,keys.key_blocks["biceps_long_"+side.lower()].path_from_id("value"))
        expr+="*(1+0.28*muscle)"
    return expr

def refit(rig,keys):
    drivers=keys.animation_data.drivers
    for key,(kind,side) in CHANNELS.items():
        block=keys.key_blocks.get(key)
        if block is None: continue
        curve=drivers.find(block.path_from_id("value"))
        if curve:
            expr=body_expression(curve.driver,rig,keys,kind,side)
            if curve.driver.expression!=expr: curve.driver.expression=expr

def bind(obj,rig,body_keys):
    revision=obj.get("cc_pose_drivers",0)
    if revision>=3: return
    keys=obj.data.shape_keys
    for key in TARGETS:
        block=keys.key_blocks.get(key)
        if block is None: continue
        refresh_squat=keys==body_keys and key.startswith("jcm_glute_squat_")
        if revision and not refresh_squat and keys.animation_data and keys.animation_data.drivers.find(block.path_from_id("value")): continue
        driver=block.driver_add("value").driver; driver.type="SCRIPTED"
        if keys==body_keys and key in MUSCLE_MIXES:
            kind,side=MUSCLE_MIXES[key]
            for var,channel in (("flex","pelvic_fold_82"),("deep","pelvic_fold_120"),
                                ("out","pelvic_side_70"),("knee","popliteal_fold_92")):
                prop(driver,var,body_keys,body_keys.key_blocks["jcm_"+channel+"_"+side].path_from_id("value"))
            gain="pose_glutes" if kind.startswith("glute") else "pose_thighs"
            tone={"glute_load":"glute_max","glute_squat":"glute_max","quad_load":"rectus_femoris","hamstring_load":"biceps_femoris"}[kind]
            if kind=="glute_squat":
                opposite="r" if side=="l" else "l"
                prop(driver,"other",body_keys,body_keys.key_blocks["jcm_pelvic_fold_106_"+opposite].path_from_id("value"))
                prop(driver,"kneedeep",body_keys,body_keys.key_blocks["jcm_popliteal_fold_147_"+side].path_from_id("value"))
                for var,angle in (("middle",118),("high",135)):
                    prop(driver,var,body_keys,body_keys.key_blocks[f"jcm_popliteal_fold_{angle}_"+side].path_from_id("value"))
                prop(driver,"frame_shape",body_keys,body_keys.key_blocks["frame"].path_from_id("value"))
                prop(driver,"fat",body_keys,body_keys.key_blocks["fat_mass"].path_from_id("value"))
            prop(driver,"strength",rig,'["'+gain+'"]')
            prop(driver,"tone",body_keys,body_keys.key_blocks[tone+"_"+side].path_from_id("value"))
            response={"glute_load":"max(0.52*flex+0.48*deep,0.55*out)",
                      "glute_squat":"min(other,flex,0.13*middle+0.38*high+0.49*kneedeep)*(0.78+0.12*frame_shape+0.16*fat)",
                      "quad_load":"max(0.85*knee,0.72*flex,0.95*out)",
                      "hamstring_load":"max(0.48*flex,0.85*knee,0.45*out)"}[kind]
            driver.expression="strength*(1+0.16*tone)*"+response
        elif keys==body_keys and key in FULL_MIXES:
            prop(driver,"bend",body_keys,body_keys.key_blocks[FULL_MIXES[key]].path_from_id("value"))
            for var,channel in (("fat","fat_mass"),("belly","belly_soft"),("leg","thigh_soft")):
                prop(driver,var,body_keys,body_keys.key_blocks[channel].path_from_id("value"))
            driver.expression="bend*smoothstep(0,1.0,0.42*fat/0.8+0.29*belly/0.68+0.29*leg/0.65)"
        elif keys==body_keys and key in FORM_MIXES:
            base,form=FORM_MIXES[key]
            prop(driver,"bend",body_keys,body_keys.key_blocks[base].path_from_id("value"))
            prop(driver,"frame_shape",body_keys,body_keys.key_blocks["frame"].path_from_id("value"))
            driver.expression="bend*smoothstep(0,.87,"+("-frame_shape" if form=="f" else "frame_shape")+")"
        elif keys==body_keys:
            kind,side=CHANNELS[key]
            driver.expression=body_expression(driver,rig,body_keys,kind,side)
        else:
            prop(driver,"skin",body_keys,body_keys.key_blocks[key].path_from_id("value"))
            driver.expression="skin"
    if revision<2 and (obj["cc_role"] in ("body","trousers","underwear","shirt") or obj["cc_role"].startswith("user_")):
        bind_hip_folds(obj,body_keys)
    obj["cc_pose_drivers"]=3

def bind_hip_folds(obj,body_keys):
    """Relax the two contact patches independently after skinning and before subdivision."""
    basis=obj.data.shape_keys.reference_key
    points=np.empty((len(basis.data),3),np.float32); basis.data.foreach_get("co",points.ravel())
    x,y,z=points.T
    def ramp(v):
        t=np.clip(v,0,1); return t*t*(3.-2.*t)
    front=ramp((.117-y)/.087)
    band=ramp((z-.771)/.081)*ramp((1.245-z)/.10)*ramp((.245-abs(x))/.060)
    groin=ramp((.105-abs(x))/.039)*ramp((z-.694)/.066)*ramp((.994-z)/.075)
    contact=np.maximum(band*front,groin*ramp((.12-y)/.045))
    for side,sign in (("l",1),("r",-1)):
        cleft=ramp((.061-abs(x))/.031)*ramp((y-.072)/.044)*ramp((z-.83)/.048)*ramp((1.035-z)/.050)
        side_mask=ramp((sign*x+.039)/.048)
        w=contact*side_mask
        if w.max()<.001: continue
        group=obj.vertex_groups.new(name="Складка таза."+side.upper())
        for i in np.flatnonzero(w>.001): group.add([int(i)],float(w[i]),"REPLACE")
        mod=obj.modifiers.new(group.name,"CORRECTIVE_SMOOTH")
        mod.smooth_type="LENGTH_WEIGHTED"; mod.use_only_smooth=True
        mod.iterations=33; mod.vertex_group=group.name
        arm=next((m for m in obj.modifiers if m.type=="ARMATURE"),None)
        if arm: obj.modifiers.move(len(obj.modifiers)-1,obj.modifiers.find(arm.name)+1)
        driver=mod.driver_add("factor").driver; driver.type="SCRIPTED"
        for name,kind in (("flex","pelvic_fold_82"),("start","pelvic_fold_44"),("sideways","pelvic_side_38")):
            prop(driver,name,body_keys,body_keys.key_blocks["jcm_"+kind+"_"+side].path_from_id("value"))
        prop(driver,"belly",body_keys,body_keys.key_blocks["belly_soft"].path_from_id("value"))
        driver.expression="min(1.0,0.10*start+(0.44+0.50*belly)*flex+0.55*sideways)"
        if obj["cc_role"] in ("body","trousers","underwear") and np.max(cleft*side_mask)>.01:
            mask=cleft*side_mask
            edge=obj.vertex_groups.new(name="Ягодичная складка."+side.upper())
            for i in np.flatnonzero(mask>.001): edge.add([int(i)],float(mask[i]),"REPLACE")
            relax=obj.modifiers.new(edge.name,"CORRECTIVE_SMOOTH")
            relax.smooth_type="LENGTH_WEIGHTED"; relax.use_only_smooth=True
            relax.iterations=7; relax.vertex_group=edge.name
            if arm: obj.modifiers.move(len(obj.modifiers)-1,obj.modifiers.find(arm.name)+1)
            dr=relax.driver_add("factor").driver; dr.type="SCRIPTED"
            prop(dr,"lift",body_keys,body_keys.key_blocks["jcm_pelvic_side_70_"+side].path_from_id("value"))
            dr.expression="0.72*lift"
