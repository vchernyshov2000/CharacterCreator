import numpy as np
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree
from . import character as cc
from .geometry import Surface

def body(rig):
    return next(o for o in cc.meshes(rig) if o["cc_role"]=="body")

def capture(rig,obj,name):
    import uuid
    name=name.strip()
    if not name: raise ValueError("Введите имя ассета")
    key="user_"+uuid.uuid4().hex[:12]
    base=body(rig)
    if obj==base:
        sk=obj.active_shape_key
        if not sk or sk.name=="Basis" or sk.name in cc.catalog.PARAMS or sk.name.startswith("user_"):
            raise ValueError("Выберите собственный Shape Key на теле")
        a=np.empty(len(sk.data)*3,np.float32); b=a.copy()
        sk.data.foreach_get("co",a); obj.data.shape_keys.key_blocks[0].data.foreach_get("co",b)
        d=(a-b).reshape(-1,3)
        item=dict(kind="morph",label=name,value=sk.value,
                  deltas=[[int(i),*map(float,d[i])] for i in np.flatnonzero(np.any(abs(d)>1e-7,axis=1))])
        sk.name=key
    else:
        if not obj or obj.type!="MESH" or obj.get("cc_role"):
            raise ValueError("Выберите отдельный меш одежды и укажите персонажа в панели")
        mesh=obj.data
        pts=[list(rig.matrix_world.inverted()@obj.matrix_world@v.co) for v in mesh.vertices]
        if not pts or not mesh.polygons: raise ValueError("Пустая одежда")
        # The artist fits to the current character. Subtract the fitted body's displacement
        # so the reusable garment is authored in canonical rest coordinates.
        basis=base.data.shape_keys.key_blocks[0]
        canonical=np.array([list(v.co) for v in basis.data],dtype=np.float32)
        shaped=canonical.copy()
        for sk in list(base.data.shape_keys.key_blocks)[1:]:
            if sk.value:
                q=np.empty(canonical.size,np.float32); sk.data.foreach_get("co",q)
                shaped+=sk.value*(q.reshape(-1,3)-canonical)
        tree=KDTree(len(shaped))
        for i,co in enumerate(shaped): tree.insert(Vector(co),i)
        tree.balance(); weights=[]
        for i,p in enumerate(pts):
            _,index,_=tree.find(Vector(p))
            pts[i]=(np.array(p)-(shaped[index]-canonical[index])).tolist()
            weights.append({base.vertex_groups[g.group].name:g.weight for g in base.data.vertices[index].groups})
        mat=obj.active_material
        item=dict(kind="garment",label=name,vertices=pts,faces=[list(f.vertices) for f in mesh.polygons],
                  weights=weights,color=list(mat.diffuse_color if mat else (.12,.22,.25,1)),visible=True)
    r=cc.recipe(rig); r.setdefault("custom",{})[key]=item
    cc.apply(rig,r,True)
    return key

def restore(rig,r):
    custom=r.get("custom",{}); base=body(rig); keys=base.data.shape_keys.key_blocks
    for sk in list(keys):
        if sk.name.startswith("user_") and sk.name not in custom: base.shape_key_remove(sk)
    objs={o["cc_role"]:o for o in cc.meshes(rig)}
    for name,obj in objs.items():
        if name.startswith("user_") and name not in custom: bpy.data.objects.remove(obj,do_unlink=True)
    for name,item in custom.items():
        if item["kind"]=="morph":
            sk=keys.get(name)
            if not sk:
                sk=base.shape_key_add(name=name,from_mix=False); sk.slider_min=-1
                for i,x,y,z in item["deltas"]: sk.data[i].co+=Vector((x,y,z))
            sk.value=item["value"]
        else:
            obj=objs.get(name)
            if not obj:
                surf=Surface(); surf.v=item["vertices"]; surf.f=item["faces"]; surf.w=item["weights"]
                mat=bpy.data.materials.new(item["label"]); mat.diffuse_color=item["color"]
                obj=cc.mesh_object(rig,name,surf,mat); obj["cc_new"]=True
            obj.hide_viewport=not item["visible"]; obj.hide_render=not item["visible"]
