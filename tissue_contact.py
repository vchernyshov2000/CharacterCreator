"""Pose-space surface contact, downstream of skinning. Distances are in metres."""
import bpy
import numpy as np

PREFIX="Atelier · Контакт"
MARGIN=.00065
PARTS=("body","external_f","external_m","organs_f","organs_m","viscera_f","viscera_m")


class Graph:
    def __init__(self,name):
        self.tree=bpy.data.node_groups.new(name,"GeometryNodeTree")
        for direction in ("INPUT","OUTPUT"):
            self.socket("Geometry","NodeSocketGeometry",direction)
        self.src=self.node("NodeGroupInput")
        self.sink=self.node("NodeGroupOutput")
        self.pos=self.node("GeometryNodeInputPosition").outputs[0]
        self.normal=self.node("GeometryNodeInputNormal").outputs[0]

    def socket(self,name,kind,direction="INPUT"):
        return self.tree.interface.new_socket(name=name,in_out=direction,socket_type=kind)

    def node(self,kind):
        return self.tree.nodes.new(kind)

    def set(self,target,value):
        if isinstance(value,bpy.types.NodeSocket): self.tree.links.new(value,target)
        else: target.default_value=value

    def math(self,op,a,b):
        n=self.node("ShaderNodeMath"); n.operation=op
        self.set(n.inputs[0],a); self.set(n.inputs[1],b)
        return n.outputs[0]

    def vec(self,op,a,b=None):
        n=self.node("ShaderNodeVectorMath"); n.operation=op; self.set(n.inputs[0],a)
        if b is not None: self.set(n.inputs["Scale"] if op=="SCALE" else n.inputs[1],b)
        return n.outputs["Value" if op in ("LENGTH","DOT_PRODUCT") else "Vector"]

    def attr(self,name):
        n=self.node("GeometryNodeInputNamedAttribute"); n.data_type="FLOAT"
        n.inputs["Name"].default_value=name
        return self.math("GREATER_THAN",n.outputs["Attribute"],.5)

    def separate(self,geo,mask):
        n=self.node("GeometryNodeSeparateGeometry"); n.domain="FACE"
        self.set(n.inputs["Geometry"],geo); self.set(n.inputs["Selection"],mask)
        return n.outputs["Selection"]

    def obstacle(self):
        self.socket("Поверхность","NodeSocketObject")
        n=self.node("GeometryNodeObjectInfo"); n.transform_space="RELATIVE"
        self.set(n.inputs["Object"],self.src.outputs["Поверхность"])
        return n.outputs["Geometry"]

    def finish(self,out):
        self.set(self.sink.inputs[0],out)
        levels={}; rows={}
        def level(n):
            if n.name not in levels:
                levels[n.name]=1+max((level(l.from_node) for s in n.inputs for l in s.links),default=-1)
            return levels[n.name]
        for n in self.tree.nodes:
            x=level(n); y=rows.get(x,0); n.location=(210*x,-195*y); rows[x]=y+1
        return self.tree


def solver():
    name=PREFIX+" · Упругая поверхность"
    if name in bpy.data.node_groups: return bpy.data.node_groups[name]
    g=Graph(name)
    for label,kind in (("Collider","Geometry"),("Active","Bool"),("Reach","Float"),("Clearance","Float"),("Open patch","Bool"),("Compliance","Float")):
        g.socket(label,"NodeSocket"+kind)
    src=g.src.outputs
    bounds=g.node("GeometryNodeBoundBox"); g.set(bounds.inputs[0],src["Collider"])
    def bbox_distance(lower,upper):
        diff=g.vec("MAXIMUM",g.vec("SUBTRACT",bounds.outputs["Min"],upper),g.vec("SUBTRACT",lower,bounds.outputs["Max"]))
        return g.vec("LENGTH",g.vec("MAXIMUM",diff,(0.,0.,0.)))
    nearby=g.math("LESS_THAN",bbox_distance(g.pos,g.pos),.014)
    active=g.math("MULTIPLY",nearby,src["Active"])
    near=g.node("GeometryNodeProximity"); near.target_element="FACES"
    g.set(near.inputs["Geometry"],src["Collider"])
    sample=g.node("GeometryNodeSampleNearestSurface"); sample.data_type="FLOAT_VECTOR"
    g.set(sample.inputs["Mesh"],src["Collider"]); g.set(sample.inputs["Value"],g.normal)
    delta=g.vec("SUBTRACT",g.pos,near.outputs["Position"])
    side=g.vec("DOT_PRODUCT",delta,sample.outputs["Value"])
    inside=g.math("LESS_THAN",side,0)
    sign=g.math("SUBTRACT",1,g.math("MULTIPLY",2,inside))
    signed=g.math("MULTIPLY",near.outputs["Distance"],sign)
    depth=g.math("MAXIMUM",0,g.math("SUBTRACT",src["Clearance"],signed))
    enabled=g.math("MULTIPLY",near.outputs["Is Valid"],g.math("LESS_THAN",near.outputs["Distance"],src["Reach"]))
    # Discard extrapolation beyond the cut border of a body patch. A point above
    # the hip opening can be behind its normal while being entirely outside the leg.
    alignment=g.math("DIVIDE",g.math("ABSOLUTE",side,0),g.math("MAXIMUM",near.outputs["Distance"],.0000001))
    angular=g.math("MAXIMUM",g.math("LESS_THAN",near.outputs["Distance"],.002),
                   g.math("MINIMUM",1.,g.math("MAXIMUM",0.,g.math("MULTIPLY",7.,g.math("SUBTRACT",alignment,.76)))))
    legitimate=g.math("MAXIMUM",angular,g.math("SUBTRACT",1.,src["Open patch"]))
    enabled=g.math("MULTIPLY",enabled,legitimate)
    gated=g.node("GeometryNodeSwitch"); gated.input_type="FLOAT"
    g.set(gated.inputs["Switch"],active); g.set(gated.inputs["True"],g.math("MULTIPLY",depth,enabled))
    depth=gated.outputs[0]
    # The vector to the closest point gives the correct direction at hard edges too.
    direction=g.vec("SCALE",g.vec("NORMALIZE",delta),sign)
    switch=g.node("GeometryNodeSwitch"); switch.input_type="VECTOR"
    g.set(switch.inputs["Switch"],g.math("LESS_THAN",near.outputs["Distance"],.000001))
    g.set(switch.inputs["True"],sample.outputs["Value"]); g.set(switch.inputs["False"],direction)
    impulse=g.vec("SCALE",switch.outputs[0],depth)
    blur=g.node("GeometryNodeBlurAttribute"); blur.data_type="FLOAT_VECTOR"
    g.set(blur.inputs["Value"],impulse); blur.inputs["Iterations"].default_value=5
    broad=g.node("GeometryNodeBlurAttribute"); broad.data_type="FLOAT"
    g.set(broad.inputs["Value"],depth); broad.inputs["Iterations"].default_value=8
    bulge=g.math("MULTIPLY",.32,g.math("MAXIMUM",0,g.math("SUBTRACT",broad.outputs[0],depth)))
    spread=g.vec("ADD",g.vec("SCALE",blur.outputs[0],.85),g.vec("SCALE",g.normal,bulge))
    smooth=g.node("GeometryNodeSetPosition")
    g.set(smooth.inputs["Geometry"],src["Geometry"]); g.set(smooth.inputs["Selection"],active)
    g.set(smooth.inputs["Offset"],g.vec("SCALE",spread,src["Compliance"]))
    # Re-evaluate the distance field on the relaxed mesh before enforcing clearance.
    relaxed=g.node("GeometryNodeSwitch"); relaxed.input_type="GEOMETRY"
    g.set(relaxed.inputs["Switch"],g.math("GREATER_THAN",src["Compliance"],0))
    g.set(relaxed.inputs["True"],smooth.outputs[0]); g.set(relaxed.inputs["False"],src["Geometry"])
    hard=g.node("GeometryNodeSetPosition"); g.set(hard.inputs["Geometry"],relaxed.outputs[0])
    g.set(hard.inputs["Selection"],active); g.set(hard.inputs["Offset"],impulse)
    subject=g.node("GeometryNodeBoundBox"); g.set(subject.inputs[0],src["Geometry"])
    result=g.node("GeometryNodeSwitch"); result.input_type="GEOMETRY"
    g.set(result.inputs["Switch"],g.math("LESS_THAN",bbox_distance(subject.outputs["Min"],subject.outputs["Max"]),.014))
    g.set(result.inputs["True"],hard.outputs[0]); g.set(result.inputs["False"],src["Geometry"])
    return g.finish(result.outputs[0])


def group(kind):
    name=PREFIX+" · "+kind
    if name in bpy.data.node_groups: return bpy.data.node_groups[name]
    g=Graph(name); geo=g.src.outputs["Geometry"]
    compliance=g.socket("Податливость","NodeSocketFloat"); compliance.min_value=0.; compliance.max_value=1.
    def contact(obstacle,active=True,reach=1.e6,gap=MARGIN,open_patch=False):
        nonlocal geo
        n=g.node("GeometryNodeGroup"); n.node_tree=solver()
        for field,value in (("Geometry",geo),("Collider",obstacle),("Active",active),("Reach",reach),("Clearance",gap),("Open patch",open_patch),("Compliance",g.src.outputs["Податливость"])):
            g.set(n.inputs[field],value)
        geo=n.outputs[0]
    if kind=="Туловище":
        contact(g.separate(geo,g.attr("cc_contact_arm")),g.attr("cc_contact_soft"),.045,open_patch=True)
    elif kind=="Ответ кожи":
        reference=g.obstacle()
        hull=g.node("GeometryNodeConvexHull"); g.set(hull.inputs[0],reference)
        expand=g.node("GeometryNodeSetPosition"); g.set(expand.inputs[0],hull.outputs[0])
        g.set(expand.inputs["Offset"],g.vec("SCALE",g.normal,.0024))
        obstacle=expand.outputs[0]
        rest=g.node("GeometryNodeInputNamedAttribute"); rest.data_type="FLOAT_VECTOR"
        rest.inputs["Name"].default_value="atelier_rest"
        axes=g.node("ShaderNodeSeparateXYZ"); g.set(axes.inputs[0],rest.outputs["Attribute"])
        def clamp(v): return g.math("MINIMUM",1.,g.math("MAXIMUM",0.,v))
        # The attachment fades in rest space. Thresholding an interpolated binary
        # vertex group would leave isolated fixed corners on otherwise moving faces.
        height=clamp(g.math("MULTIPLY",g.math("SUBTRACT",.86,axes.outputs["Z"]),25.))
        for side,sign in (("l",1.),("r",-1.)):
            lateral=(sign,0.,0.)
            ray=g.node("GeometryNodeRaycast"); g.set(ray.inputs["Target Geometry"],obstacle)
            g.set(ray.inputs["Source Position"],g.vec("ADD",g.pos,(.10*sign,0.,0.)))
            ray.inputs["Ray Direction"].default_value=(-sign,0.,0.)
            ray.inputs["Ray Length"].default_value=.103
            delta=g.math("MAXIMUM",0.,g.math("SUBTRACT",.101,ray.outputs["Hit Distance"]))
            impulse=g.math("MULTIPLY",delta,ray.outputs["Is Hit"])
            blur=g.node("GeometryNodeBlurAttribute"); blur.inputs["Iterations"].default_value=4
            g.set(blur.inputs["Value"],impulse)
            spread=g.math("MAXIMUM",impulse,g.math("MULTIPLY",.75,blur.outputs[0]))
            move=g.node("GeometryNodeSetPosition"); g.set(move.inputs[0],geo)
            weight=g.math("MULTIPLY",height,clamp(g.math("MULTIPLY",axes.outputs["X"],sign*100.)))
            g.set(move.inputs["Selection"],g.math("GREATER_THAN",weight,0.))
            g.set(move.inputs["Offset"],g.vec("SCALE",lateral,g.math("MULTIPLY",weight,spread))); geo=move.outputs[0]
    elif kind in ("Мужской модуль","Женский модуль"):
        body=g.obstacle()
        # Only nearby skin triangles can enter the search radius. Crop once before
        # building the separate limb distance trees, including one extra face ring.
        box=g.node("GeometryNodeBoundBox"); g.set(box.inputs[0],geo)
        outside=g.vec("MAXIMUM",g.vec("SUBTRACT",box.outputs["Min"],g.pos),g.vec("SUBTRACT",g.pos,box.outputs["Max"]))
        distance=g.vec("LENGTH",g.vec("MAXIMUM",outside,(0.,0.,0.)))
        body=g.separate(body,g.math("LESS_THAN",distance,.080))
        if kind=="Мужской модуль":
            contact(g.separate(geo,g.attr("Мошонка")),g.attr("cc_contact_shaft"),.022,.00035)
        else:
            contact(g.separate(geo,g.attr("cc_contact_left")),g.attr("cc_contact_right"),.011,.00025)
        for name in ("cc_contact_upper","cc_contact_leg_r","cc_contact_leg_l"):
            contact(g.separate(body,g.attr(name)),True,.045,.0010,open_patch=True)
    elif kind=="Органы таза":
        contact(g.obstacle(),g.attr("cc_contact_pelvic_organs"),.032,.00035)
    else:
        if kind=="Предмет и тело":
            contact(g.obstacle(),g.attr("cc_contact_soft"),gap=.0024)
        else: contact(g.obstacle())
    return g.finish(geo)


def mask(obj,name,values):
    a=obj.data.attributes.new(name,"FLOAT","POINT")
    a.data.foreach_set("value",np.ascontiguousarray(values,dtype=np.float32))


def prepare(obj):
    role=obj.get("cc_role"); me=obj.data
    if role=="body" and "cc_contact_leg_l" not in me.attributes:
        p=np.empty((len(me.vertices),3),np.float32); me.vertices.foreach_get("co",p.ravel())
        x,y,z=p.T; x=np.abs(x)
        arms=(x>.235)&(z>.72)
        mask(obj,"cc_contact_arm",arms)
        mask(obj,"cc_contact_soft",(x<.225)&(z>.42)&(z<1.46))
        leg=(z<.818)|((x>.050)&(z<.91))
        mask(obj,"cc_contact_leg_l",leg&(p[:,0]>0) & ~arms)
        mask(obj,"cc_contact_leg_r",leg&(p[:,0]<0) & ~arms)
        mask(obj,"cc_contact_upper",arms|((z>.915)&(z<1.50)))
    elif role in ("external_m","external_f","organs_f","organs_m") and not obj.get("cc_contact_masks"):
        groups={v.index:v.name for v in obj.vertex_groups}
        def belongs(test):
            return [any(test(groups[g.group]) for g in v.groups if g.weight>.5) for v in me.vertices]
        if role=="external_m":
            mask(obj,"cc_contact_shaft",belongs(lambda n:n in ("Ствол и головка","Крайняя плоть")))
        elif role=="external_f":
            for side,key in (("L","left"),("R","right")):
                mask(obj,"cc_contact_"+key,belongs(lambda n:n.endswith("."+side) and "губа" in n))
        else:
            mask(obj,"cc_contact_pelvic_organs",belongs(lambda n:n.startswith(("Матка","Влагалище","Яичник","Простата","Семенной пузырёк"))))
        obj["cc_contact_masks"]=True


def uncompressed(rig,source):
    proxy=next((o for o in rig.children if o.get("cc_contact_source")==source),None)
    if proxy: return proxy
    # Share the shape keys and armature weights. The reference ends at skinning, so
    # both contacting surfaces can yield without a circular dependency in Blender.
    proxy=source.copy(); del proxy["cc_role"]
    proxy.name="Контактная основа · "+source.name; proxy["cc_contact_source"]=source
    for m in list(proxy.modifiers):
        if m.type not in ("ARMATURE","SUBSURF"): proxy.modifiers.remove(m)
    source.users_collection[0].objects.link(proxy)
    proxy.hide_viewport=True; proxy.hide_render=True; proxy.hide_select=True
    return proxy


def configure(rig,softness=None):
    if softness is not None and rig.get("cc_tissue_softness")!=softness:
        rig["cc_tissue_softness"]=float(softness)
    parts={o.get("cc_role"):o for o in rig.children if o.get("cc_role") in PARTS}
    props=list(obstacles(rig))
    for role,obj in parts.items():
        cage=[]; surface=[]; hard=[]
        if rig.get("cc_contact_enabled",True):
            prepare(obj)
            if role=="body":
                cage.append(("Туловище",None))
                ext=next((p for k,p in parts.items() if k.startswith("external_") and not p.hide_render),None)
                if ext: surface.append(("Ответ кожи",uncompressed(rig,ext)))
            elif role.startswith("external_"):
                surface.append(("Мужской модуль" if role.endswith("_m") else "Женский модуль",parts["body"]))
            elif role.startswith("organs_"):
                viscera=parts.get("viscera_"+role[-1])
                if viscera and not viscera.hide_viewport: surface.append(("Органы таза",viscera))
            kind="Предмет и тело" if role=="body" else "Предмет и ткани"
            contacts=[(kind,p) for p in props]
            cage.extend(contacts); hard.extend(contacts)
            if len(contacts)>1:
                # Alternating projections resolve corners shared by moving solids.
                hard.extend(contacts[-2::-1]); hard.extend(contacts[1:])
        wanted=cage+surface+hard
        existing=[m for m in obj.modifiers if m.type=="NODES" and m.node_group and m.node_group.name.startswith(PREFIX)]
        for i,(kind,target) in enumerate(wanted):
            m=existing[i] if i<len(existing) else obj.modifiers.new(PREFIX,"NODES")
            tree=group(kind)
            if m.node_group!=tree:
                m.node_group=tree
            gain=.30+.70*rig.get("cc_tissue_softness",.32) if i<len(cage)+len(surface) else 0.
            field=getattr(m.properties.inputs,tree.interface.items_tree["Податливость"].identifier)
            if abs(field.value-gain)>1.e-6: field.value=gain
            if target:
                socket=tree.interface.items_tree["Поверхность"].identifier
                field=getattr(m.properties.inputs,socket)
                if field.value!=target: field.value=target
            label=PREFIX+" "+str(i+1)+" · "+(target.name if target in props else kind)
            if m.name!=label: m.name=label
            sub=next((s for s in obj.modifiers if s.type=="SUBSURF"),None)
            if sub:
                stack=list(obj.modifiers); index=stack.index(m); divide=stack.index(sub)
                if i<len(cage) and index>divide: obj.modifiers.move(index,divide)
                if i>=len(cage) and index<divide: obj.modifiers.move(index,divide)
        for m in existing[len(wanted):]: obj.modifiers.remove(m)


def obstacles(rig):
    return [o for o in rig.get("cc_contact_props",{}).values() if isinstance(o,bpy.types.Object)]


def change_obstacle(rig,obj,add):
    if not obj or obj.type!="MESH": raise ValueError("Укажите меш предмета в поле поверхности")
    old=obstacles(rig)
    if add:
        if obj in old: return
        # Inspect the chain of Atelier colliders before introducing an object dependency.
        pending=[obj]; seen=set()
        while pending:
            item=pending.pop()
            if item in seen: continue
            seen.add(item)
            owner=item.parent if item.get("cc_role") else None
            if owner==rig: raise ValueError("Поверхность этой фигуры уже учитывается")
            if owner and owner.get("cc_uid"): pending.extend(obstacles(owner))
        old.append(obj)
    elif obj in old: old.remove(obj)
    else: raise ValueError("Эта поверхность не подключена к персонажу")
    rig["cc_contact_props"]={str(i):p for i,p in enumerate(old)}
    configure(rig)
