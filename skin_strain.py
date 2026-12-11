"""Tangential redistribution of skin in a bilateral squat, after fold correction."""
import bpy
import numpy as np

REST="cc_skin_rest"
MASK="cc_skin_slide"
GROUP="Atelier · Скольжение кожи"

def build_group():
    group=bpy.data.node_groups.new(GROUP,"GeometryNodeTree")
    for direction in ("INPUT","OUTPUT"):
        group.interface.new_socket(name="Geometry",in_out=direction,socket_type="NodeSocketGeometry")
    gain=group.interface.new_socket(name="Присед",in_out="INPUT",socket_type="NodeSocketFloat")
    gain.min_value=0.; gain.max_value=1.
    def node(kind):
        return group.nodes.new(kind)
    def connect(value,target):
        if isinstance(value,bpy.types.NodeSocket): group.links.new(value,target)
        else: target.default_value=value
    def math(op,a,b):
        n=node("ShaderNodeMath"); n.operation=op
        connect(a,n.inputs[0]); connect(b,n.inputs[1]); return n.outputs[0]
    def vector(op,a,b=None):
        n=node("ShaderNodeVectorMath"); n.operation=op; connect(a,n.inputs[0])
        if b is not None: connect(b,n.inputs["Scale"] if op=="SCALE" else n.inputs[1])
        return n.outputs["Value" if op in ("LENGTH","DOT_PRODUCT") else "Vector"]
    def attr(name,kind):
        n=node("GeometryNodeInputNamedAttribute"); n.data_type=kind
        n.inputs["Name"].default_value=name; return n.outputs["Attribute"]
    src=node("NodeGroupInput"); sink=node("NodeGroupOutput")
    loop=node("GeometryNodeRepeatInput"); end=node("GeometryNodeRepeatOutput")
    loop.pair_with_output(end)
    strength=src.outputs["Присед"]
    connect(math("MULTIPLY",math("GREATER_THAN",strength,.0001),24),loop.inputs["Iterations"])
    connect(src.outputs["Geometry"],loop.inputs["Geometry"])
    index=node("GeometryNodeInputIndex").outputs[0]
    offset=node("GeometryNodeOffsetCornerInFace"); connect(index,offset.inputs["Corner Index"])
    offset.inputs["Offset"].default_value=1
    corner=node("GeometryNodeVertexOfCorner"); connect(offset.outputs["Corner Index"],corner.inputs[0])
    # Each face corner contributes the spring towards the next vertex on its face.
    # On a closed mesh each edge is evaluated once from each endpoint.
    def edge(field):
        fetch=node("GeometryNodeFieldAtIndex"); fetch.data_type="FLOAT_VECTOR"; fetch.domain="POINT"
        connect(corner.outputs[0],fetch.inputs["Index"]); connect(field,fetch.inputs["Value"])
        return vector("SUBTRACT",fetch.outputs["Value"],field)
    pos=node("GeometryNodeInputPosition").outputs[0]
    delta=edge(pos)
    length=vector("LENGTH",delta)
    rest=vector("LENGTH",edge(attr(REST,"FLOAT_VECTOR")))
    # Pull from longer neighbours. Repelling already compressed edges lets
    # the crease buckle through itself when their separation approaches zero.
    tension=math("MAXIMUM",.08,math("SUBTRACT",1.,math("DIVIDE",rest,length)))
    force=vector("SCALE",delta,tension)
    avg=node("GeometryNodeFieldOnDomain"); avg.data_type="FLOAT_VECTOR"; avg.domain="CORNER"
    connect(force,avg.inputs["Value"])
    normal=node("GeometryNodeInputNormal").outputs[0]
    v=avg.outputs["Value"]
    slide=vector("SUBTRACT",v,vector("SCALE",normal,vector("DOT_PRODUCT",v,normal)))
    weight=math("MULTIPLY",strength,attr(MASK,"FLOAT"))
    move=node("GeometryNodeSetPosition")
    connect(loop.outputs["Geometry"],move.inputs["Geometry"])
    connect(vector("SCALE",slide,weight),move.inputs["Offset"])
    connect(move.outputs["Geometry"],end.inputs["Geometry"])
    connect(end.outputs["Geometry"],sink.inputs["Geometry"])
    columns={}
    def column(n):
        if n.name not in columns:
            columns[n.name]=1+max((column(link.from_node) for sock in n.inputs for link in sock.links),default=-1)
        return columns[n.name]
    rows={}
    for n in group.nodes:
        col=column(n); n.location=(210*col,-245*rows.get(col,0)); rows[col]=rows.get(col,0)+1
    return group

def bind(obj,body_keys):
    if obj.get("cc_skin_slide") or obj["cc_role"] not in ("body","trousers","underwear","shirt") and not obj["cc_role"].startswith("user_"):
        return
    mesh=obj.data
    basis=np.empty((len(mesh.vertices),3),np.float32)
    mesh.shape_keys.reference_key.data.foreach_get("co",basis.ravel())
    def ramp(x):
        t=np.clip(x,0,1); return t*t*(3.-2.*t)
    z=basis[:,2]; weights=ramp((z-.27)/.10)*ramp((1.23-z)/.11)*ramp((.36-abs(basis[:,0]))/.09)
    if not np.any(weights):
        obj["cc_skin_slide"]=True
        return
    mesh.attributes.new(REST,"FLOAT_VECTOR","POINT")
    mesh.attributes.new(MASK,"FLOAT","POINT").data.foreach_set("value",weights)
    group=bpy.data.node_groups.get(GROUP) or build_group()
    mod=obj.modifiers.new(GROUP,"NODES"); mod.node_group=group
    last=max(i for i,m in enumerate(obj.modifiers) if m.type in ("ARMATURE","CORRECTIVE_SMOOTH"))
    obj.modifiers.move(len(obj.modifiers)-1,last+1)
    socket=next(s.identifier for s in group.interface.items_tree if s.name=="Присед")
    d=getattr(mod.properties.inputs,socket).driver_add("value").driver
    from .pose_correctives import prop
    for side in ("l","r"):
        for joint,channel in (("hip","pelvic_fold_44"),("knee","popliteal_fold_58")):
            prop(d,joint+side,body_keys,body_keys.key_blocks["jcm_"+channel+"_"+side].path_from_id("value"))
    d.expression="min(hipl,hipr,kneel,kneer)"
    obj["cc_skin_slide"]=True

def update_rest(obj):
    """Lengths refer to the current authored figure in its neutral pose."""
    data=obj.data.attributes.get(REST)
    if data is None: return
    keys=obj.data.shape_keys
    basis=keys.reference_key
    rest=np.empty((len(basis.data),3),np.float32); basis.data.foreach_get("co",rest.ravel())
    base=rest.copy(); other=np.empty_like(rest); relative=np.empty_like(rest)
    for key in keys.key_blocks:
        if key==basis or key.mute or not key.value or key.name.startswith("jcm_"): continue
        key.data.foreach_get("co",other.ravel())
        if key.relative_key!=basis:
            key.relative_key.data.foreach_get("co",relative.ravel())
        rest+=key.value*(other-(base if key.relative_key==basis else relative))
    data.data.foreach_set("vector",rest.ravel())
