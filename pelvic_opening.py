"""Reversible vestibular rim on the body cage when the internal layer is active."""
import bpy

NAME="Atelier · Преддверие"
ATTR="cc_vestibule_faces"

def build():
    g=bpy.data.node_groups.new(NAME,"GeometryNodeTree")
    for mode in ("INPUT","OUTPUT"):
        g.interface.new_socket(name="Geometry",in_out=mode,socket_type="NodeSocketGeometry")
    src=g.nodes.new("NodeGroupInput"); sink=g.nodes.new("NodeGroupOutput")
    attr=g.nodes.new("GeometryNodeInputNamedAttribute"); attr.data_type="BOOLEAN"
    attr.inputs["Name"].default_value=ATTR
    mesh=src.outputs["Geometry"]; selection=attr.outputs["Attribute"]
    for i,(offset,scale) in enumerate((((0,0,.0013),.86),((0,.001,.0035),.72),((0,.0018,.0055),.95))):
        extrude=g.nodes.new("GeometryNodeExtrudeMesh"); extrude.mode="FACES"
        extrude.inputs["Individual"].default_value=False
        extrude.inputs["Offset"].default_value=offset; extrude.inputs["Offset Scale"].default_value=0.
        g.links.new(mesh,extrude.inputs["Mesh"]); g.links.new(selection,extrude.inputs["Selection"])
        inset=g.nodes.new("GeometryNodeScaleElements"); inset.domain="FACE"
        g.links.new(extrude.outputs["Mesh"],inset.inputs["Geometry"])
        selection=extrude.outputs["Top"]; g.links.new(selection,inset.inputs["Selection"])
        inset.inputs["Scale"].default_value=scale; mesh=inset.outputs["Geometry"]
        extrude.location=(360*i,80); inset.location=(360*i+180,80)
    cut=g.nodes.new("GeometryNodeDeleteGeometry"); cut.domain="FACE"; cut.mode="ALL"
    g.links.new(mesh,cut.inputs["Geometry"]); g.links.new(selection,cut.inputs["Selection"])
    g.links.new(cut.outputs["Geometry"],sink.inputs["Geometry"])
    src.location=(-220,150); attr.location=(-220,-60); cut.location=(1110,80); sink.location=(1310,80)
    return g

def configure(body,enabled):
    mod=body.modifiers.get(NAME)
    if not mod and enabled:
        polys=[p.index for p in body.data.polygons if abs(p.center.x)<.009 and -.023<p.center.y<-.012 and .831<p.center.z<.844]
        # A custom or remeshed body requires a new boundary chosen by its artist.
        if len(polys)!=2: return
        attr=body.data.attributes.get(ATTR) or body.data.attributes.new(ATTR,"BOOLEAN","FACE")
        for i in polys: attr.data[i].value=True
        mod=body.modifiers.new(NAME,"NODES"); mod.node_group=bpy.data.node_groups.get(NAME) or build()
        body.modifiers.move(len(body.modifiers)-1,0)
    if mod: mod.show_viewport=enabled; mod.show_render=enabled
