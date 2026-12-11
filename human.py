"""Production cage and fitted accessories from the CC0 MakeHuman system assets."""
from pathlib import Path
import json
import numpy as np
import bpy
from .geometry import Surface

ASSETS=Path(__file__).with_name("assets")
SKELETON=json.loads((ASSETS/"skeleton.json").read_text(encoding="utf8"))
with np.load(ASSETS/"joint_deltas.npz") as archive:
    JOINTS={k:archive[k] for k in archive}
MOVES_JOINT={k for k,d in JOINTS.items() if np.max(np.abs(d))>1.e-7}
ROLES=("body","sclera","brows","lashes","teeth","tongue","shirt","trousers","shoes","hair_short","hair_long")

def surface(role):
    surf=Surface()
    with np.load(ASSETS/(role+".npz"),allow_pickle=False) as data:
        surf.v=data["points"].tolist()
        corners=data["corners"]; offsets=np.concatenate(([0],np.cumsum(data["sizes"],dtype=np.int64)))
        surf.f=[tuple(corners[a:b]) for a,b in zip(offsets,offsets[1:])]
        names=list(SKELETON)
        surf.w=[{names[i]:float(w) for i,w in zip(ids,ws) if w>0} for ids,ws in zip(data["wi"],data["wv"])]
        surf.uv=data["uv"]; surf.targets={k[6:]:data[k] for k in data if k.startswith("delta_")}
    return surf

def image(filename):
    path=ASSETS/filename; return bpy.data.images.load(str(path),check_existing=True)

def fit_added(surface,skin):
    """Transfer the native targets to authored accessories by nearest skin point."""
    from mathutils.kdtree import KDTree
    tree=KDTree(len(skin.v))
    for i,p in enumerate(skin.v): tree.insert(p,i)
    tree.balance()
    ids=[tree.find(p)[1] for p in surface.v]
    surface.targets={k:d[ids] for k,d in skin.targets.items()}
    return surface

def guide_indices(mesh):
    """Trace card rows from the scalp edge to the tips using their UV direction."""
    pts=np.asarray([v.co[:] for v in mesh.vertices])
    uv=np.zeros((len(pts),2)); adjacency=[set() for _ in pts]
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            uv[mesh.loops[li].vertex_index]=mesh.uv_layers[0].data[li].uv
    for edge in mesh.edges:
        a,b=edge.vertices; adjacency[a].add(b); adjacency[b].add(a)
    paths=[]
    for direction in (-1,1):
        following=[]
        for i,neighbors in enumerate(adjacency):
            options=[j for j in neighbors if (uv[j,1]-uv[i,1])*direction>.0002]
            following.append(min(options,key=lambda j:abs(uv[i,0]-uv[j,0])/
                max(.0001,abs(uv[i,1]-uv[j,1]))) if options else -1)
        destinations=set(following)
        for i in range(len(pts)):
            if i in destinations: continue
            path=[i]
            while following[path[-1]]>=0: path.append(following[path[-1]])
            if len(path)>=3 and pts[path[0],2]>pts[path[-1],2]+.003: paths.append(path)
    if not paths: raise ValueError("Не удалось построить направляющие из UV причёски")
    a=[]; b=[]; w=[]; sizes=[]
    for path in paths:
        lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts[path],axis=0),axis=1))]
        if lengths[-1]<.005: continue
        for spread in (0,.00035,-.00035):
            n=17; samples=np.linspace(0,lengths[-1],n)
            idx=np.clip(np.searchsorted(lengths,samples)-1,0,len(path)-2)
            a.extend(np.array(path)[idx]); b.extend(np.array(path)[idx+1])
            w.extend((samples-lengths[idx])/np.maximum(1e-9,lengths[idx+1]-lengths[idx]))
            sizes.append(n)
    return np.array(a),np.array(b),np.array(w,dtype="f4"),sizes

def material(rig,role,form):
    key={"body":"skin","sclera":"iris","brows":"hair","lashes":"hair","teeth":"sclera","tongue":"lip",
         "hair_short":"hair","hair_long":"hair"}.get(role,role)
    mat=bpy.data.materials.new(role+" · "+rig["cc_uid"]); mat["cc_mat"]=key; mat["cc_native"]=role
    mat.use_nodes=True; tree=mat.node_tree; bs=tree.nodes.get("Principled BSDF")
    base=tree.nodes.new("ShaderNodeTexImage"); base.name="Albedo"
    texname=("outfit" if role in ("shirt","trousers") else role)+"_color.png"
    base.image=image(("female" if form=="f" else "male")+"_skin.png" if role=="body" else texname)
    tint=tree.nodes.new("ShaderNodeMixRGB"); tint.name="Tint"; tint.blend_type="MULTIPLY"
    tint.inputs[0].default_value=1; tint.inputs[2].default_value=(1,1,1,1)
    tree.links.new(base.outputs["Color"],tint.inputs[1]); tree.links.new(tint.outputs[0],bs.inputs["Base Color"])
    if role in ("brows","lashes","hair_short","hair_long","sclera"):
        tree.links.new(base.outputs["Alpha"],bs.inputs["Alpha"])
        mat.surface_render_method="DITHERED"
    if role=="body":
        from . import materials
        coord=tree.nodes.new("ShaderNodeTexCoord"); mapping=tree.nodes.new("ShaderNodeVectorMath")
        mapping.operation="SCALE"; mapping.inputs["Scale"].default_value=20
        tree.links.new(coord.outputs["Object"],mapping.inputs[0])
        noise=tree.nodes.new("ShaderNodeTexImage"); noise.projection="BOX"; noise.projection_blend=.2
        noise.image=bpy.data.images.load(str(Path(materials.__file__).with_name("textures")/"epidermis.png"),check_existing=True)
        bump=tree.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=.24
        bump.inputs["Distance"].default_value=.00020
        tree.links.new(mapping.outputs[0],noise.inputs[0]); tree.links.new(noise.outputs[0],bump.inputs["Height"])
        tree.links.new(bump.outputs[0],bs.inputs["Normal"])
        freckles=tree.nodes.new("ShaderNodeTexVoronoi"); freckles.inputs["Scale"].default_value=160.
        tree.links.new(coord.outputs["Object"],freckles.inputs[0])
        dots=tree.nodes.new("ShaderNodeValToRGB"); dots.name="Freckles"
        dots.color_ramp.elements[0].position=.035; dots.color_ramp.elements[1].position=.105
        tree.links.new(freckles.outputs["Distance"],dots.inputs[0])
        pigment=tree.nodes.new("ShaderNodeMixRGB"); pigment.blend_type="MULTIPLY"; pigment.inputs[0].default_value=1
        tree.links.new(tint.outputs[0],pigment.inputs[1]); tree.links.new(dots.outputs[0],pigment.inputs[2])
        tree.links.new(pigment.outputs[0],bs.inputs["Base Color"])
        bs.inputs["Subsurface Weight"].default_value=.085; bs.inputs["Subsurface Scale"].default_value=.0015
    if role in ("shirt","trousers","shoes"):
        normal=tree.nodes.new("ShaderNodeTexImage"); normal.image=image(("shoes" if role=="shoes" else "outfit")+"_normal.png")
        normal.image.colorspace_settings.name="Non-Color"
        node=tree.nodes.new("ShaderNodeNormalMap"); tree.links.new(normal.outputs[0],node.inputs["Color"])
        tree.links.new(node.outputs[0],bs.inputs["Normal"])
    bs.inputs["Roughness"].default_value=.21 if role=="sclera" else .55
    return mat

def tint(mat,p,form):
    from .materials import COLORS,swatch
    role=mat["cc_native"]; key=mat["cc_mat"]; rgba=swatch(key,p)
    mat.diffuse_color=rgba
    tree=mat.node_tree; node=tree.nodes["Tint"]
    if role=="body":
        tree.nodes["Albedo"].image=image(("female" if form=="f" else "male")+"_skin.png")
        tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.48+p["roughness"]*.22
        node.inputs[2].default_value=tuple(min(2.3,v/base) for v,base in zip(rgba,COLORS["skin"]))+(1.,)
        tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value=.075
        amount=p["freckles"]; tree.nodes["Freckles"].color_ramp.elements[0].color=(1-.38*amount,1-.59*amount,1-.68*amount,1)
    if key in ("hair","iris"):
        node.inputs[2].default_value=tuple(min(4,v/base) for v,base in zip(rgba,COLORS[key]))+(1.,)
