import json
import shutil
import tempfile
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix
from . import character as cc, catalog

def json_file(path,data):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        name=Path(f.name)
        try: json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        except Exception:
            f.close(); name.unlink(missing_ok=True); raise
    try: name.replace(path)
    finally: name.unlink(missing_ok=True)

def read(path):
    with Path(path).open(encoding="utf-8-sig") as f: return catalog.validated(json.load(f))

def packed_skin(mat):
    # Bake a seamless, original pigment tile. All exported character files are self-contained.
    n=256; rng=np.random.default_rng(601); yy,xx=np.mgrid[0:n,0:n]
    tex=np.ones((n,n),np.float32)+rng.normal(0,.014,(n,n)).astype(np.float32)
    dark=np.array(mat.node_tree.nodes["Pigment"].color_ramp.elements[0].color[:3])
    base=np.array(mat.diffuse_color[:3])
    amount=float(np.mean(1-dark/np.maximum(.001,base)))
    for _ in range(160):
        x,y=rng.uniform(0,n,2); radius=rng.uniform(.6,2.0)
        dx=np.minimum(abs(xx-x),n-abs(xx-x)); dy=np.minimum(abs(yy-y),n-abs(yy-y))
        tex-=amount*np.exp(-(dx*dx+dy*dy)/(radius*radius))
    rgb=np.clip(base[None,None,:]*tex[:,:,None],0,1)
    srgb=np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    pixels=np.concatenate((srgb,np.ones((n,n,1))),axis=2).astype(np.float32)
    img=bpy.data.images.new("Atelier Skin",width=n,height=n)
    img.pixels.foreach_set(pixels.ravel()); img.pack()
    return img

class ExportScene:
    """Isolate character, poses and materials from the artist's scene."""
    def __init__(self,rig,all_assets=False,groom=False):
        self.src=rig; self.all_assets=all_assets; self.with_groom=groom
        self.objects=[]; self.materials={}; self.images=[]; self.datablocks=[]

    def __enter__(self):
        self.window=bpy.context.window; self.previous=self.window.scene
        self.scene=bpy.data.scenes.new("Atelier Export"); self.window.scene=self.scene
        try:
            self.scene.frame_start=self.previous.frame_start; self.scene.frame_end=self.previous.frame_end
            self.scene.render.fps=self.previous.render.fps; self.scene.render.fps_base=self.previous.render.fps_base
            self.rig=self.src.copy(); self.rig.data=self.src.data.copy()
            self.datablocks.append((bpy.data.armatures,self.rig.data))
            self.scene.collection.objects.link(self.rig); self.objects.append(self.rig)
            self.rig.matrix_world=Matrix.Identity(4)
            for pb in self.rig.pose.bones:
                for c in pb.constraints:
                    if getattr(c,"target",None)==self.src: c.target=self.rig
            a=cc.recipe(self.src)["assets"]
            copied_ids={self.src:self.rig}
            for src in self.src.children:
                role=src.get("cc_role")
                if role=="legacy_external_m": continue
                if not role:
                    if not self.with_groom or not src.get("cc_groom"): continue
                elif not self.all_assets and not cc.shown(role,a): continue
                obj=src.copy(); obj.data=src.data.copy(); obj.parent=self.rig
                if role and src.data.shape_keys: copied_ids[src.data.shape_keys]=obj.data.shape_keys
                self.datablocks.append((bpy.data.meshes if role else bpy.data.hair_curves,obj.data))
                self.scene.collection.objects.link(obj); self.objects.append(obj)
                obj.hide_viewport=False; obj.hide_render=False; obj.hide_select=False
                if role:
                    for mod in list(obj.modifiers):
                        if mod.type=="ARMATURE": mod.object=self.rig
                        elif mod.type=="NODES" and mod.node_group and mod.node_group.name.startswith(cc.tissue_contact.PREFIX): obj.modifiers.remove(mod)
                        elif mod.type in ("CLOTH","COLLISION","SUBSURF"): obj.modifiers.remove(mod)
                    for i,old in enumerate(obj.data.materials):
                        if not old or not old.get("cc_mat"): continue
                        if old not in self.materials:
                            mat=old.copy(); self.materials[old]=mat
                            bs=mat.node_tree.nodes.get("Principled BSDF")
                            if old.get("cc_native"):
                                if old["cc_native"]=="body":
                                    for link in list(bs.inputs["Normal"].links): mat.node_tree.links.remove(link)
                                    mat.node_tree.links.new(mat.node_tree.nodes["Tint"].outputs[0],bs.inputs["Base Color"])
                                obj.data.materials[i]=mat
                                continue
                            for inp in ("Normal","Base Color"):
                                for link in list(bs.inputs[inp].links): mat.node_tree.links.remove(link)
                            bs.inputs["Base Color"].default_value=old.diffuse_color
                            if old["cc_mat"]=="skin":
                                img=packed_skin(old); self.images.append(img)
                                node=mat.node_tree.nodes.new("ShaderNodeTexImage"); node.image=img
                                mat.node_tree.links.new(node.outputs["Color"],bs.inputs["Base Color"])
                        obj.data.materials[i]=self.materials[old]
            for obj in self.objects:
                keys=obj.data.shape_keys if obj.type=="MESH" else None
                if not keys or not keys.animation_data: continue
                for curve in keys.animation_data.drivers:
                    for var in curve.driver.variables:
                        for target in var.targets:
                            if target.id in copied_ids: target.id=copied_ids[target.id]
            self.scene.frame_set(self.previous.frame_current)
            return self
        except Exception:
            self.__exit__(None,None,None); raise

    def __exit__(self,*args):
        self.window.scene=self.previous
        for o in reversed(self.objects): bpy.data.objects.remove(o,do_unlink=True)
        for db,data in self.datablocks: db.remove(data)
        for mat in self.materials.values(): bpy.data.materials.remove(mat)
        for img in self.images: bpy.data.images.remove(img)
        bpy.data.scenes.remove(self.scene)

def glb(path,rig,library=False):
    with ExportScene(rig,all_assets=library) as e:
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",export_extras=True,use_active_scene=True,
            export_animations=not library,export_morph=True,export_morph_normal=False,
            export_def_bones=True,export_leaf_bone=False)

def alembic(path,rig):
    source=cc.groom(rig)
    with ExportScene(rig,groom=True) as e:
        obj=next(o for o in e.objects if o.get("cc_groom")==source["cc_groom"])
        cc.select(obj)
        bpy.ops.wm.alembic_export(filepath=str(path),start=e.scene.frame_current,end=e.scene.frame_current,
            selected=True,curves_as_mesh=False,flatten=True,export_custom_properties=True)

def runtime(folder,rig):
    folder=Path(folder); folder.mkdir(exist_ok=True,parents=True)
    existing=set(cc.meshes(rig))
    try:
        cc.ensure_assets(rig,cc.recipe(rig),all_assets=True)
        cc.apply(rig,cc.recipe(rig),True)
        glb(folder/"library.glb",rig,library=True)
    finally:
        for obj in set(cc.meshes(rig))-existing:
            data=obj.data; mats=list(data.materials)
            bpy.data.objects.remove(obj,do_unlink=True); bpy.data.meshes.remove(data)
            for mat in mats:
                if mat.users==0: bpy.data.materials.remove(mat)
    json_file(folder/"character.json",cc.recipe(rig))
    json_file(folder/"catalog.json",dict(version=catalog.VERSION,base=catalog.BASE,
        groups=catalog.GROUPS,unipolar=sorted(catalog.UNIPOLAR),assets=catalog.CHOICES,
        optionalParams=list(cc.pelvic_anatomy.CONTROLS),correctives=cc.correctives.RULES))
    shutil.copyfile(Path(__file__).with_name("runtime.html"),folder/"index.html")
