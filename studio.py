import math
import bpy
from mathutils import Vector

def camera(scene,rig,view="portrait"):
    col=rig.users_collection[0]
    cam=next((o for o in col.objects if o.get("cc_camera")),None)
    if not cam:
        data=bpy.data.cameras.new("Atelier Portrait")
        cam=bpy.data.objects.new("Камера · Atelier",data); col.objects.link(cam); cam["cc_camera"]=True
    height=rig.data.bones["head"].tail_local.z
    center=Vector((0,0,height*(.495 if view=="full" else .925)))
    offset={"portrait":(.14,-.85,.04),"front":(0,-.85,.012),"profile":(.85,-.005,.012),
            "three_quarter":(.55,-.68,.02),"full":(.38,-3.3,.09)}[view]
    target=rig.matrix_world@center; cam.location=target+Vector(offset)
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.lens=51 if view=="full" else 74
    scene.camera=cam
    return cam

def setup(scene,rig,view="portrait"):
    cam=camera(scene,rig,view); col=rig.users_collection[0]
    for name,pos,power,size,tint in [
            ("Key",(-1.3,-1.5,2.45),78,1.25,(1,.88,.80)),
            ("Fill",(1.35,-.85,1.8),48,1.4,(.78,.88,1)),
            ("Rim",(.45,.95,2.3),106,.80,(1,.83,.67))]:
        obj=next((o for o in col.objects if o.get("cc_light")==name),None)
        if not obj:
            data=bpy.data.lights.new(name,"AREA"); obj=bpy.data.objects.new("Atelier "+name,data)
            obj["cc_light"]=name; col.objects.link(obj)
        obj.location=rig.matrix_world@Vector(pos)
        obj.rotation_euler=(rig.matrix_world@Vector((0,0,1.40))-obj.location).to_track_quat("-Z","Y").to_euler()
        obj.data.energy=power; obj.data.shape="DISK"; obj.data.size=size; obj.data.color=tint
    if not scene.world: scene.world=bpy.data.worlds.new("Atelier Studio")
    return cam
