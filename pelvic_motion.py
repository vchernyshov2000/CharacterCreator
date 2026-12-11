"""Bake bounded secondary rotation on a dedicated bone in an animated pelvis."""
import math
from mathutils import Quaternion, Vector

def bake(rig,scene,assets,strength):
    module=assets["anatomy"]
    if module=="none": raise ValueError("Выберите анатомический модуль")
    male=module=="external_m"
    bone=rig.pose.bones["pelvic.inertia" if male else "vulva.inertia"]
    frame,subframe=scene.frame_current,scene.frame_subframe
    start,end=scene.frame_start,scene.frame_end
    if end<start or end-start>10000: raise ValueError("Выберите диапазон до 10001 кадра")
    dt=scene.render.fps_base/scene.render.fps
    steps=max(2,math.ceil(dt*160)); step=dt/steps
    rest=bone.parent.bone.matrix_local.inverted()@bone.bone.matrix_local
    up=Vector((0,1,0)); prev=None; speed=None; direction=None; rate=Vector((0,0,0))
    bone.rotation_mode="QUATERNION"
    try:
        for f in range(start,end+1):
            scene.frame_set(f)
            tone=max(-1.,min(1.,rig.get("tissue_fill" if male else "floor_tone",0.)))
            length=.064*(1+.30*rig.get("shaft_length",0)+.14*tone) if male else .018
            omega=(12.+(1.-strength)*9. if male else 28.+(1.-strength)*12.)*(1+.55*tone)
            limit=math.radians(30 if male else 9)*strength*(1-.58*max(0.,tone))
            world=rig.matrix_world@bone.parent.matrix@rest
            pivot=world.translation; rot=world.to_quaternion(); target=rot@up
            if direction is None: direction=target.copy()
            velocity=(pivot-prev)/dt if prev is not None else None
            accel=(velocity-speed)/dt if speed is not None else Vector((0,0,0))
            speed=velocity; prev=pivot.copy()
            length_world=max(.001,length*(world.to_3x3()@up).length)
            gravity=scene.gravity if scene.use_gravity else Vector((0,0,0))
            external=(gravity-accel)*strength/length_world
            capsules=[]
            for side in ("L","R"):
                a=rig.matrix_world@rig.pose.bones["thigh."+side].head
                b=rig.matrix_world@rig.pose.bones["shin."+side].head
                capsules.append((a,b-a))
            for _ in range(steps):
                force=(target-direction)*(omega*omega)+external-rate*(1.55*omega)
                rate+=(force-direction*force.dot(direction))*step
                direction=(direction+rate*step).normalized()
                # Frictionless contact with approximations of the inner thighs.
                for a,axis in capsules:
                    bob=pivot+direction*length_world
                    along=max(.16,min(.72,(bob-a).dot(axis)/max(1e-8,axis.length_squared)))
                    normal=bob-(a+axis*along)
                    radius=axis.length*(.19-.045*along)+length_world*.14
                    if 1e-7<normal.length<radius:
                        depth=radius-normal.length; normal.normalize()
                        direction=(direction+normal*(depth/length_world)).normalized()
                        rate-=normal*min(0.,rate.dot(normal))
                angle=target.angle(direction,0.)
                if angle>limit:
                    direction=target.slerp(direction,limit/angle)
                    outward=direction*target.dot(direction)-target
                    if outward.length>1e-7:
                        outward.normalize(); rate-=outward*max(0.,rate.dot(outward))
                rate-=direction*rate.dot(direction)
            bone.rotation_quaternion=up.rotation_difference(rot.inverted()@direction) if strength else Quaternion()
            bone.keyframe_insert(data_path="rotation_quaternion",frame=f,group=bone.name)
    finally: scene.frame_set(frame,subframe=subframe)
