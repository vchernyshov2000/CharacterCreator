import bpy
import numpy as np
from pathlib import Path

COLORS={"skin":(.62,.33,.22), "lip":(.40,.13,.105),"sclera":(.85,.86,.82),
        "iris":(.145,.089,.046),"pupil":(.003,.002,.002),"glint":(.95,.98,1.),
        "shadow":(.066,.019,.019),"hair":(.039,.019,.012),
        "shirt":(.056,.20,.22),"trousers":(.038,.054,.079),
        "underwear":(.15,.085,.103),"shoes":(.089,.052,.040),"nail":(.55,.32,.28),
        "gland":(.55,.265,.19),"duct":(.64,.37,.31),"mucosa":(.48,.16,.15)}

def swatch(key,p):
    rgb=np.array(COLORS[key])
    if key in ("skin","lip"):
        t=p["tone"]; rgb*=np.exp(-np.array([.88,1.10,1.22])*t) if t>=0 else (1-np.array([.24,.52,.59])*t)
    if key=="hair":
        t=p["hair_tone"]; rgb=rgb*(1+t*.8)+max(t,0)**2*np.array([.35,.20,.065])
    if key=="iris":
        t=p["iris"]; rgb=rgb*(1-abs(t))+np.array((.06,.25,.36) if t>=0 else (.23,.085,.022))*abs(t)
    return tuple(np.clip(rgb,.001,1))+(1.,)

def material(rig,key):
    name=rig["cc_uid"]+"."+key
    m=bpy.data.materials.new(name); m["cc_mat"]=key
    m.diffuse_color=(*COLORS[key],1); m.use_nodes=True
    tree=m.node_tree; bs=tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=m.diffuse_color
    bs.inputs["Roughness"].default_value={"sclera":.22,"iris":.23,"glint":.10,"hair":.36,"lip":.37}.get(key,.56)
    if key in ("skin","lip"):
        bs.inputs["Subsurface Weight"].default_value=.075
        bs.inputs["Subsurface Scale"].default_value=.0018
        tex=tree.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value=1450
        coord=tree.nodes.new("ShaderNodeTexCoord"); tree.links.new(coord.outputs["Object"],tex.inputs["Vector"])
        bump=tree.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=.13
        bump.inputs["Distance"].default_value=.00016
        tree.links.new(tex.outputs["Fac"],bump.inputs["Height"]); tree.links.new(bump.outputs[0],bs.inputs["Normal"])
        image=tree.nodes.new("ShaderNodeTexImage")
        image.image=bpy.data.images.load(str(Path(__file__).with_name("textures")/"epidermis.png"),check_existing=True)
        image.projection="BOX"; image.projection_blend=.24
        mapping=tree.nodes.new("ShaderNodeVectorMath"); mapping.operation="SCALE"
        mapping.inputs["Scale"].default_value=19
        tree.links.new(coord.outputs["Object"],mapping.inputs[0])
        tree.links.new(mapping.outputs[0],image.inputs[0]); tree.links.new(image.outputs[0],bump.inputs["Height"])
        if key=="skin":
            dots=tree.nodes.new("ShaderNodeTexVoronoi"); dots.inputs["Scale"].default_value=390
            tree.links.new(coord.outputs["Object"],dots.inputs[0])
            ramp=tree.nodes.new("ShaderNodeValToRGB"); ramp.name="Pigment"
            ramp.color_ramp.elements[0].position=.05; ramp.color_ramp.elements[1].position=.20
            tree.links.new(dots.outputs["Distance"],ramp.inputs[0]); tree.links.new(ramp.outputs[0],bs.inputs["Base Color"])
    if key=="hair":
        bs.inputs["Roughness"].default_value=.52
        spec=bs.inputs.get("Specular IOR Level") or bs.inputs.get("Specular")
        if spec: spec.default_value=.23
        tangent=bs.inputs.get("Anisotropic IOR Level") or bs.inputs.get("Anisotropic")
        if tangent: tangent.default_value=.48
    if key=="iris":
        attr=tree.nodes.new("ShaderNodeAttribute"); attr.attribute_name="iris_fibers"
        mix=tree.nodes.new("ShaderNodeMixRGB"); mix.name="Iris Fibers"; mix.inputs[1].default_value=(.012,.008,.005,1)
        mix.inputs[2].default_value=m.diffuse_color
        tree.links.new(attr.outputs["Fac"],mix.inputs[0]); tree.links.new(mix.outputs[0],bs.inputs["Base Color"])
    return m

def update(m,p):
    k=m.get("cc_mat")
    if k not in COLORS: return
    rgba=swatch(k,p); m.diffuse_color=rgba
    bs=m.node_tree.nodes.get("Principled BSDF"); bs.inputs["Base Color"].default_value=rgba
    if k=="iris": m.node_tree.nodes["Iris Fibers"].inputs[2].default_value=rgba
    if k in ("skin","lip"):
        bs.inputs["Roughness"].default_value=.48+p["roughness"]*.25
    if k=="skin":
        ramp=m.node_tree.nodes["Pigment"].color_ramp
        ramp.elements[0].color=tuple(v*(1-.6*p["freckles"]) for v in rgba[:3])+(1.,)
        ramp.elements[1].color=rgba
