import json
import uuid
import math
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from . import catalog, geometry, details, deform, materials, human, regions, correctives, pose_correctives
from . import skin_strain, pelvic_anatomy, pelvic_binding, pelvic_opening, tissue_contact

SKELETON=human.SKELETON

def active_rig(context):
    obj=context.object
    while obj:
        if obj.type=="ARMATURE" and obj.get("cc_uid"): return obj
        obj=obj.parent
    return None

def select(obj):
    if bpy.context.object and bpy.context.object.mode!="OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False); obj.select_set(True); bpy.context.view_layer.objects.active=obj

def recipe(rig):
    r=json.loads(rig["cc_recipe"])
    for k in pelvic_anatomy.CONTROLS:
        if k in rig: r["params"][k]=float(rig[k])
    return r

def meshes(rig):
    return [o for o in rig.children if o.type=="MESH" and o.get("cc_role")]

def fitted(points,p):
    points=np.asarray(points,dtype=np.float64); result=points.copy()
    for k,v in p.items():
        if v and (k in human.JOINTS or catalog.PARAMS[k] in ("body","face")):
            result+=v*(human.JOINTS[k] if k in human.JOINTS else deform.delta(points,k,"body"))
    for k,v in correctives.weights(p):
        if v: result+=v*human.JOINTS[k]
    return result

def rest(rig,p):
    pts=fitted([pt for a,b,_ in SKELETON.values() for pt in (a,b)],p)
    original=bpy.context.view_layer.objects.active
    mode=original.mode if original else "OBJECT"
    selected=list(bpy.context.selected_objects)
    try:
        select(rig); bpy.ops.object.mode_set(mode="EDIT")
        for i,(name,(_,_,parent)) in enumerate(SKELETON.items()):
            eb=rig.data.edit_bones.get(name)
            if eb is None: eb=rig.data.edit_bones.new(name)
            eb.head=pts[2*i]; eb.tail=pts[2*i+1]
            if parent: eb.parent=rig.data.edit_bones[parent]
            eb.use_deform=not name.startswith("IK_")
        offset=pts[2*list(SKELETON).index("soft")]-np.array(SKELETON["soft"][0])
        for name,(head,tail,parent) in pelvic_anatomy.BONES.items():
            eb=rig.data.edit_bones.get(name) or rig.data.edit_bones.new(name)
            eb.head=np.asarray(head)+offset; eb.tail=np.asarray(tail)+offset
            eb.parent=rig.data.edit_bones[parent]
    finally:
        if rig.mode=="EDIT": bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        for o in selected:
            if o.name in bpy.context.view_layer.objects: o.select_set(True)
        bpy.context.view_layer.objects.active=original
        if original and mode!="OBJECT": bpy.ops.object.mode_set(mode=mode)

def add_shapes(obj,pts,targets,keys,values=None):
    role=obj["cc_role"]
    if role=="external_m" and "shaft_length" not in targets:
        # This rigid pelvic attachment has its own soft bone. Sampling the
        # moving inner thighs independently would tear adjacent vertices apart.
        skin=human.surface("body")
        rest=np.asarray(skin.v)
        weight=np.exp(-np.sum(((rest-[0,-.066,.886])/[.023,.024,.021])**2,axis=1))
        weight/=weight.sum()
        targets=dict(targets)
        for name in pose_correctives.LEG_TARGETS:
            if name in skin.targets:
                shift=np.einsum("i,ij->j",weight,skin.targets[name])
                targets[name]=np.broadcast_to(shift,pts.shape)
                existing=obj.data.shape_keys.key_blocks.get(name)
                if existing: existing.data.foreach_set("co",np.ascontiguousarray(pts+shift,dtype=np.float32).ravel())
    blocks=obj.data.shape_keys.key_blocks
    for k in keys:
        if k in blocks: continue
        d=targets.get(k)
        if d is None:
            if k in regions.REGIONAL or k in correctives.RULES or k in pose_correctives.TARGETS: continue
            d=deform.delta(pts,k,role)
        if np.max(np.abs(d))<.000015: continue
        sk=obj.shape_key_add(name=k,from_mix=False)
        sk.slider_min=0 if k in catalog.UNIPOLAR else -1
        if k in pose_correctives.TARGETS:
            sk.slider_min=0; sk.slider_max=1.3
        sk.data.foreach_set("co",np.ascontiguousarray(pts+d,dtype=np.float32).ravel())
        sk.value=values.get(k,0.) if values else 0.

def upgrade_shapes(obj,values):
    version=obj.get("cc_regions",0)
    if version>=6 or not obj.data.shape_keys: return
    basis=obj.data.shape_keys.reference_key
    pts=np.empty((len(basis.data),3),np.float32)
    basis.data.foreach_get("co",pts.ravel())
    role=obj["cc_role"]
    surf=human.surface(role) if role in human.ROLES else None
    if surf is None or len(surf.v)!=len(pts):
        surf=geometry.Surface(); surf.v=pts
        human.fit_added(surf,human.surface("body"))
    if version<4:
        new_keys=sorted(regions.REGIONAL) if version<1 else [k for k,_ in regions.CHEST_CONTROLS]
        add_shapes(obj,pts,surf.targets,[*new_keys,*correctives.RULES,*pose_correctives.TARGETS],values)
    if role=="external_m":
        if version>=4: add_shapes(obj,pts,surf.targets,[],values)
    else:
        for name in surf.targets:
            if not name.startswith(("jcm_popliteal_fold_","jcm_pelvic_fold_","jcm_glute_squat_")): continue
            block=obj.data.shape_keys.key_blocks.get(name)
            if block:
                block.data.foreach_set("co",np.ascontiguousarray(pts+surf.targets[name],dtype=np.float32).ravel())
    obj["cc_regions"]=6

def mesh_object(rig,role,surf,mat):
    # Remove unused grid vertices inside facial apertures and shoulder openings.
    used=sorted({i for f in surf.f for i in f})
    if len(used)!=len(surf.v):
        ix={v:i for i,v in enumerate(used)}
        surf.v=[surf.v[i] for i in used]; surf.w=[surf.w[i] for i in used]
        surf.f=[tuple(ix[j] for j in f) for f in surf.f]
        if hasattr(surf,"targets"): surf.targets={k:d[used] for k,d in surf.targets.items()}
    if role.startswith("user_"): human.fit_added(surf,human.surface("body"))
    mesh=bpy.data.meshes.new(role)
    mesh.from_pydata(surf.v,[],surf.f); mesh.update()
    if not hasattr(surf,"uv"):
        bm=bmesh.new(); bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh); bm.free()
    mesh.polygons.foreach_set("use_smooth",np.ones(len(mesh.polygons),dtype=bool))
    uv=mesh.uv_layers.new(name="UVMap")
    pts=np.array(surf.v,dtype=np.float32)
    if role=="body":
        attr=mesh.attributes.new("atelier_rest","FLOAT_VECTOR","POINT")
        attr.data.foreach_set("vector",pts.ravel())
    indices=np.empty(len(mesh.loops),np.int32); mesh.loops.foreach_get("vertex_index",indices)
    # Each face uses a dominant-axis planar projection. Position controls the common texture scale.
    norms=np.empty(len(mesh.polygons)*3,np.float32); mesh.polygons.foreach_get("normal",norms)
    totals=np.empty(len(mesh.polygons),np.int32); mesh.polygons.foreach_get("loop_total",totals)
    axis=np.repeat(np.abs(norms.reshape(-1,3)).argmax(axis=1),totals)
    q=pts[indices]; uvco=np.column_stack((np.where(axis==0,q[:,1],q[:,0]),np.where(axis==2,q[:,1],q[:,2])))
    uv.data.foreach_set("uv",getattr(surf,"uv",uvco*2).astype(np.float32).ravel())
    obj=bpy.data.objects.new(role,mesh); rig.users_collection[0].objects.link(obj)
    obj.parent=rig; obj["cc_role"]=role; mesh.materials.append(mat)
    groups={}
    for i,weights in enumerate(surf.w):
        for bone,v in weights.items():
            if v<.00001: continue
            if bone not in groups: groups[bone]=obj.vertex_groups.new(name=bone)
            groups[bone].add([i],v,"REPLACE")
    arm=obj.modifiers.new("Деформация скелетом","ARMATURE"); arm.object=rig
    obj.shape_key_add(name="Basis")
    add_shapes(obj,pts,getattr(surf,"targets",{}),[*deform.geometry_keys(),*correctives.RULES,*pose_correctives.TARGETS])
    obj["cc_regions"]=6
    if role=="body":
        from .relief import female_fold
        n=np.empty(pts.size,np.float32); mesh.vertices.foreach_get("normal",n)
        offset=n.reshape(-1,3)*female_fold(pts)[:,None]
        for name,strength in (("anatomy_f",1.),("anatomy_f_size",.38),("anatomy_f_projection",.32)):
            sk=obj.shape_key_add(name=name,from_mix=False); sk.slider_min=-1
            sk.data.foreach_set("co",(pts+offset*strength).ravel())
    if role in ("body","ears",*pelvic_anatomy.ROLES,"shirt","underwear","trousers","shoes"):
        sub=obj.modifiers.new("Детализация поверхности","SUBSURF")
        sub.levels=2 if role=="body" else 1; sub.render_levels=3 if role=="body" else 2
    return obj

def shown(role,a):
    if role=="legacy_external_m": return False
    if role.startswith(("organs_","viscera_")):
        visible=a.get("interior","off") in (("pelvis",) if role.startswith("viscera_") else ("on","pelvis"))
        return visible and a["anatomy"]=="external_"+role[-1]
    if role in ("external_m","external_f"):
        return a["anatomy"]==role and a["underwear"]=="off" and a["trousers"]=="off"
    if role in ("hair_short","hair_long"): return role=="hair_"+a["hair"]
    if role=="scalp": return a["hair"]!="none"
    if role in ("brows","lashes"): return a["hair"]!="none"
    return a.get(role,"on")=="on"

def apply(rig,r,force=False):
    r=catalog.validated(r); p=r["params"]; old=recipe(rig) if "cc_recipe" in rig else None
    diff={k for k in p if force or not old or p[k]!=old["params"].get(k,0.)}
    if "pelvic.inertia" not in rig.data.bones: rest(rig,p)
    anatomy_changed=False
    for k in pelvic_anatomy.CONTROLS:
        if k not in rig:
            rig[k]=p[k]
            anatomy_changed=True
            rig.id_properties_ui(k).update(min=-1.,max=1.,default=0.,description=catalog.LABELS[k])
        elif rig[k]!=p[k]:
            rig[k]=p[k]; anatomy_changed=True
    if anatomy_changed: rig.update_tag()
    ensure_assets(rig,r)
    if r.get("custom") or (old and old.get("custom")):
        from . import artist
        artist.restore(rig,r)
    objs=meshes(rig); mats=set()
    body=next(o for o in objs if o["cc_role"]=="body")
    pelvic_opening.configure(body,r["assets"]["anatomy"]=="external_f" and r["assets"]["interior"]!="off")
    source=body.data.shape_keys
    changed_gains=[k for k in regions.POSE_GAINS if rig.get(k)!=p[k]]
    for k in changed_gains: rig[k]=p[k]
    if changed_gains:
        rig.update_tag()
        bpy.context.view_layer.update()
    upgraded=body.get("cc_regions",0)<2
    upgrade_shapes(body,p)
    for obj in objs:
        if obj["cc_role"]=="legacy_external_m":
            obj.hide_render=True; obj.hide_viewport=True; continue
        upgrade_shapes(obj,p)
        correctives.bind(obj,source)
        pose_correctives.bind(obj,rig,source)
        previous=old or {}
        needs_rest=(not obj.get("cc_skin_slide") or obj.get("cc_new")
                    or any(k in obj.data.shape_keys.key_blocks for k in diff)
                    or r.get("custom")!=previous.get("custom")
                    or r["assets"]["anatomy"]!=previous.get("assets",{}).get("anatomy"))
        skin_strain.bind(obj,source)
        role=obj["cc_role"]; visible=shown(role,r["assets"]) and r.get("custom",{}).get(role,{}).get("visible",True)
        if role.startswith("hair_") and any(o.get("cc_groom")==role for o in rig.children) and rig.get("cc_use_groom"):
            visible=False
        obj.hide_viewport=not visible; obj.hide_render=not visible
        keys=obj.data.shape_keys
        if keys:
            for k in diff:
                sk=keys.key_blocks.get(k)
                if sk: sk.value=p[k]
            if role=="body":
                active=r["assets"]["anatomy"]=="external_f"
                for name,value in (("anatomy_f",1.),("anatomy_f_size",p["size"]),("anatomy_f_projection",p["projection"])):
                    sk=keys.key_blocks.get(name)
                    if sk: sk.value=value if active else 0.
        if obj.get("cc_new"):
            if keys:
                for sk in list(keys.key_blocks)[1:]:
                    if sk.name in p: sk.value=p[sk.name]
            for m in obj.data.materials:
                if m.get("cc_native"): human.tint(m,p,r["form"])
                else: materials.update(m,p)
            del obj["cc_new"]
        if needs_rest: skin_strain.update_rest(obj)
        mats.update(m for m in obj.data.materials if m)
    for o in rig.children:
        if o.get("cc_groom"):
            visible=bool(rig.get("cc_use_groom")) and o["cc_groom"]=="hair_"+r["assets"]["hair"]
            o.hide_viewport=not visible; o.hide_render=not visible
    if any(catalog.PARAMS[k]=="surface" for k in diff) or not old or r["form"]!=old["form"]:
        for m in mats:
            if m.get("cc_native"): human.tint(m,p,r["form"])
            else: materials.update(m,p)
    if upgraded or any(k in human.MOVES_JOINT or (catalog.PARAMS[k]=="body" and k not in human.JOINTS) for k in diff):
        rest(rig,p)
        pose_correctives.refit(rig,source)
    for o in rig.children:
        if o.get("cc_groom") and diff:
            card=next(c for c in objs if c["cc_role"]==o["cc_groom"])
            update_guides(o,card,p)
            bone=rig.data.bones["head"]
            o.matrix_parent_inverse=(bone.matrix_local@Matrix.Translation((0,bone.length,0))).inverted()
    tissue_contact.configure(rig,p["softness"])
    rig["cc_recipe"]=json.dumps(r,ensure_ascii=False)
    bpy.context.view_layer.update()

def ensure_assets(rig,r,all_assets=False):
    for o in meshes(rig):
        if o["cc_role"]=="external_m" and not o.get("cc_pelvic_model"):
            o["cc_role"]="legacy_external_m"; o.hide_render=True; o.hide_viewport=True
    present={o["cc_role"] for o in meshes(rig)}
    skin=None
    for role in (*human.ROLES,"underwear",*pelvic_anatomy.ROLES,"beard","bodyhair"):
        if role in present or (not all_assets and not shown(role,r["assets"])): continue
        if role in human.ROLES:
            surf=human.surface(role); mat=human.material(rig,role,r["form"])
        else:
            if skin is None: skin=human.surface("body")
            if role=="underwear":
                surf=geometry.fitted_cloth(role,skin); mat=materials.material(rig,"underwear")
            elif role in pelvic_anatomy.ROLES:
                surf=pelvic_anatomy.module(role)
                pelvic_anatomy.fit(surf,skin,role)
                mat=materials.material(rig,"lip" if role.startswith(("organs_","viscera_")) else "skin")
            else:
                surf=details.fuzz(role=="beard",skin); mat=materials.material(rig,"hair")
            if role not in pelvic_anatomy.ROLES: human.fit_added(surf,skin)
        o=mesh_object(rig,role,surf,mat); o["cc_new"]=True
        if role in pelvic_anatomy.ROLES:
            o["cc_pelvic_model"]=1
            o.show_in_front=role.startswith(("organs_","viscera_"))
            slots={}
            for label,(sl,start,end) in surf.sections.items():
                o.vertex_groups.new(name=label).add(list(range(sl.start,sl.stop)),1.,"REPLACE")
                if role.startswith(("organs_","viscera_")):
                    tissue=("gland" if label.startswith(("Проста","Семенной","Яич","Придаток")) else
                            "mucosa" if label.startswith(("Влагалище","Матка","Прямая")) else "duct")
                    if tissue not in slots:
                        slots[tissue]=len(o.data.materials); o.data.materials.append(materials.material(rig,tissue))
                    for face in range(start,end): o.data.polygons[face].material_index=slots[tissue]
            for name in surf.targets.keys() & pelvic_anatomy.CONTROLS.keys():
                block=o.data.shape_keys.key_blocks.get(name)
                if block:
                    d=block.driver_add("value").driver
                    pose_correctives.prop(d,"dial",rig,'["'+name+'"]')
                    d.expression="dial"
            if role=="organs_m":
                pelvic_binding.smooth_attachment(o)

def create(r,context):
    r=catalog.validated(r)
    col=bpy.data.collections.new("Atelier · "+catalog.STYLES[r["style"]]); context.scene.collection.children.link(col)
    rig=bpy.data.objects.new("Персонаж · "+catalog.STYLES[r["style"]],bpy.data.armatures.new("Atelier Human"))
    col.objects.link(rig); rig["cc_uid"]=uuid.uuid4().hex[:10]
    rig.location=context.scene.cursor.location
    try:
        select(rig); rest(rig,r["params"]); rig.data.display_type="STICK"
        for s in (".L",".R"):
            for k,ctrl in (("lowerarm02","hand"),("lowerleg02","foot")):
                c=rig.pose.bones[k+s].constraints.new("IK"); c.name="Atelier IK"
                c.target=rig; c.subtarget="IK_"+ctrl+s; c.chain_count=4; c.influence=0
        apply(rig,r,True); select(rig)
        return rig
    except Exception:
        for obj in list(col.objects): bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.collections.remove(col)
        raise

def update_guides(obj,card,params):
    data=obj.data; count=len(data.points)
    a=np.empty(count,np.int32); b=a.copy(); w=np.empty(count,np.float32)
    data.attributes["cc_a"].data.foreach_get("value",a); data.attributes["cc_b"].data.foreach_get("value",b)
    data.attributes["cc_w"].data.foreach_get("value",w)
    base=np.empty(len(card.data.vertices)*3,np.float32); card.data.vertices.foreach_get("co",base)
    values=base.copy()
    for k,v in params.items():
        sk=card.data.shape_keys.key_blocks.get(k)
        if sk and v:
            q=np.empty_like(base); sk.data.foreach_get("co",q); values+=v*(q-base)
    pts=values.reshape(-1,3); calculated=pts[a]+(pts[b]-pts[a])*w[:,None]
    previous=np.empty(count*3,np.float32); cur=previous.copy()
    data.attributes["cc_previous_fit"].data.foreach_get("vector",previous)
    data.attributes["position"].data.foreach_get("vector",cur)
    data.attributes["position"].data.foreach_set("vector",cur+calculated.ravel()-previous)
    data.attributes["cc_previous_fit"].data.foreach_set("vector",calculated.ravel())
    data.update_tag()

def groom(rig):
    r=recipe(rig); style=r["assets"]["hair"]
    if style=="none": raise ValueError("Сначала выберите причёску")
    role="hair_"+style
    existing=next((o for o in rig.children if o.get("cc_groom")==role),None)
    if existing: return existing
    card=next(o for o in meshes(rig) if o["cc_role"]==role)
    a,b,w,sizes=human.guide_indices(card.data)
    data=bpy.data.hair_curves.new("Направляющие · "+style); data.add_curves(sizes); data.set_types(type="POLY")
    for name,atype,values in (("cc_a","INT",a),("cc_b","INT",b),("cc_w","FLOAT",w)):
        data.attributes.new(name,atype,"POINT").data.foreach_set("value",values)
    data.attributes.new("cc_previous_fit","FLOAT_VECTOR","POINT")
    offsets=np.zeros((len(a),3),np.float32)
    offsets[:,0]=np.repeat(np.resize([0,.00035,-.00035],len(sizes)),sizes)
    data.attributes["position"].data.foreach_set("vector",offsets.ravel())
    radius=data.attributes.new("radius","FLOAT","POINT")
    radius.data.foreach_set("value",np.tile(np.linspace(.00022,.000035,17,dtype=np.float32),len(sizes)))
    obj=bpy.data.objects.new("Грум · "+style,data); rig.users_collection[0].objects.link(obj)
    obj["cc_groom"]=role; obj.parent=rig; obj.parent_type="BONE"; obj.parent_bone="head"
    bone=rig.data.bones["head"]
    obj.matrix_parent_inverse=(bone.matrix_local@Matrix.Translation((0,bone.length,0))).inverted()
    data.materials.append(materials.material(rig,"hair"))
    update_guides(obj,card,r["params"])
    return obj

def cloth(rig):
    objs={o["cc_role"]:o for o in meshes(rig)}
    if "shirt" not in objs: raise ValueError("Сначала включите верх в разделе одежды")
    shirt=objs["shirt"]
    if shirt.modifiers.get("Ткань"): return
    grp=shirt.vertex_groups.new(name="Закрепление")
    for v in shirt.data.vertices:
        w=min(1,max(0,(v.co.z-1.18)/.18))
        if w: grp.add([v.index],w,"REPLACE")
    objs["body"].modifiers.new("Коллизии ткани","COLLISION")
    objs["body"].collision.thickness_outer=.002
    mod=shirt.modifiers.new("Ткань","CLOTH"); mod.settings.vertex_group_mass=grp.name
    mod.settings.quality=6; mod.collision_settings.distance_min=.002
    mod.settings.mass=.18

def bake_soft(rig,scene):
    from . import pelvic_motion
    r=recipe(rig)
    pelvic_motion.bake(rig,scene,r["assets"],r["params"]["softness"])
