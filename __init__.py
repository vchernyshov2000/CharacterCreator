"""Blender extension entry point."""
import json
import random
from functools import lru_cache
from pathlib import Path
import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from mathutils import Vector
from . import catalog, character as cc, exchange, artist, studio, regions, pelvic_anatomy

PREVIEWS=None
ASSET_NAMES={"hair":"Причёска","anatomy":"Анатомия","interior":"Внутренние органы таза","shirt":"Верх","underwear":"Бельё",
             "trousers":"Брюки","shoes":"Обувь","beard":"Щетина","bodyhair":"Волосы на теле"}
NAMES={"short":"Короткая","long":"Длинная","none":"Нет","on":"Вкл.","off":"Выкл.",
       "external_m":"Мужской модуль","external_f":"Женский модуль","pelvis":"С мочевым пузырём и прямой кишкой"}

def target(context):
    return cc.active_rig(context) or context.scene.atelier_settings.character

def frame_view(context,rig,face=False):
    from mathutils import Euler
    from math import radians
    for area in context.screen.areas if context.screen else []:
        if area.type!="VIEW_3D": continue
        space=area.spaces.active; rv=space.region_3d
        rv.view_rotation=Euler((radians(88),0,radians(5))).to_quaternion()
        rv.view_perspective="ORTHO"
        rv.view_distance=.49 if face else 2.85
        focus=rig.data.bones["head"].head_local.copy() if face else Vector((0,0,.90))
        if face: focus.z+=.095
        rv.view_location=rig.matrix_world@focus
        space.shading.color_type="TEXTURE"; space.overlay.show_extras=False

class AtelierControls(bpy.types.PropertyGroup):
    pass

@lru_cache(maxsize=8)
def display_params(recipe_text):
    return json.loads(recipe_text)["params"]

def parameter(key,members=()):
    members=members or (key,)
    def get(self):
        if key in pelvic_anatomy.CONTROLS:
            return self.id_data.get(key,0.)
        raw=self.id_data.get("cc_recipe")
        if not raw: return 0.
        p=display_params(raw)
        return sum(p.get(k,0.) for k in members)/len(members)
    def set_value(self,v):
        rig=self.id_data; r=cc.recipe(rig)
        for member in members: r["params"][member]=float(v)
        cc.apply(rig,r)
    return FloatProperty(name=catalog.LABELS[members[0]],min=0 if key in catalog.UNIPOLAR else -1,
                         max=1,precision=2,get=get,set=set_value,options=set())

def asset(key):
    opts=catalog.CHOICES[key]
    def get(self): return opts.index(cc.recipe(self.id_data)["assets"].get(key,opts[0]))
    def set_value(self,value):
        r=cc.recipe(self.id_data); r["assets"][key]=opts[value]; cc.apply(self.id_data,r)
    return EnumProperty(name=ASSET_NAMES[key],items=[(v,NAMES[v],"",i) for i,v in enumerate(opts)],get=get,set=set_value)

AtelierControls.__annotations__={**{k:parameter(k) for k in catalog.PARAMS},
    **{"pair_"+k:parameter(k,v) for k,v in regions.PAIRS.items()},**{k:asset(k) for k in catalog.CHOICES}}

def select_character(self,context):
    if self.character and (context.object is None or cc.active_rig(context)):
        cc.select(self.character)

class AtelierSettings(bpy.types.PropertyGroup):
    contact_object: PointerProperty(name="Поверхность",type=bpy.types.Object,poll=lambda self,o:o.type=="MESH")
    character: PointerProperty(name="Персонаж",type=bpy.types.Object,update=select_character,poll=lambda self,o:o.type=="ARMATURE" and bool(o.get("cc_uid")))
    style: EnumProperty(name="Стиль",items=[(k,v,"") for k,v in catalog.STYLES.items()])
    form: EnumProperty(name="Пресет",items=[("f","Женский",""),("m","Мужской","")])
    advanced: BoolProperty(name="Режим художника")
    group: EnumProperty(name="Область",items=[(k,v[0],"") for k,v in catalog.GROUPS.items()])
    side: EnumProperty(name="Сторона",items=[("both","Обе","Менять симметрично"),("l","Левая","Левая сторона персонажа"),("r","Правая","Правая сторона персонажа")])
    query: StringProperty(name="Поиск морфа",options={"TEXTEDIT_UPDATE"})
    physique: EnumProperty(name="Телосложение",items=[(k,v,"") for k,v in regions.BUILD_NAMES.items()])
    lock_face: BoolProperty(name="Лицо")
    lock_body: BoolProperty(name="Тело")
    lock_surface: BoolProperty(name="Материалы")
    asset_label: StringProperty(name="Имя ассета",default="Мой ассет")

def execute_safe(fn):
    def execute(self,context):
        try:
            fn(self,context); return {"FINISHED"}
        except (ValueError,TypeError,OSError,RuntimeError,KeyError,IndexError) as e:
            self.report({"ERROR"},str(e)); return {"CANCELLED"}
    return execute

class ATELIER_OT_create(bpy.types.Operator):
    bl_idname="atelier.create"; bl_label="Создать персонажа"; bl_options={"REGISTER","UNDO"}
    style: StringProperty(); form: StringProperty()
    @execute_safe
    def execute(self,context):
        settings=context.scene.atelier_settings
        style=self.style or settings.style; form=self.form or settings.form
        # Keep the user's scene intact. The first creation opens a clean studio scene.
        if not context.scene.get("cc_studio") and not any(o.get("cc_uid") for o in context.scene.objects):
            initial=context.scene
            scene=bpy.data.scenes.new("Character Atelier"); scene["cc_studio"]=True
            context.window.scene=scene; scene.atelier_settings.style=style; scene.atelier_settings.form=form
            if initial.world: scene.world=initial.world.copy()
        scene=context.scene; existing=[o for o in scene.objects if o.get("cc_uid")]
        rig=cc.create(catalog.preset(style,form),context)
        if existing: rig.location.x=max(o.location.x for o in existing)+.90
        scene.atelier_settings.character=rig; frame_view(context,rig)

class ATELIER_OT_action(bpy.types.Operator):
    bl_idname="atelier.action"; bl_label="Character Atelier"; bl_options={"REGISTER","UNDO"}
    task: StringProperty(); arg: StringProperty()
    @execute_safe
    def execute(self,context):
        settings=context.scene.atelier_settings; rig=target(context)
        if not rig: raise ValueError("Выберите персонажа")
        r=cc.recipe(rig); task=self.task
        if task=="preset": cc.apply(rig,catalog.preset(settings.style,settings.form))
        elif task=="build":
            r["params"].update(zip(regions.BUILD_FIELDS,regions.BUILDS[settings.physique]))
            cc.apply(rig,r)
        elif task=="random":
            locks=[k for k in ("face","body","surface") if getattr(settings,"lock_"+k)]
            cc.apply(rig,catalog.randomized(r,locks,random.randrange(2**32)))
        elif task=="reset":
            default=catalog.preset(r["style"],r["form"])
            for k,g in catalog.PARAMS.items():
                if g!=settings.group: continue
                if k in regions.PAIR_OF and settings.side!="both" and not k.endswith("_"+settings.side): continue
                r["params"][k]=default["params"][k]
            cc.apply(rig,r)
        elif task=="snapshot": rig["cc_snapshot"]=json.dumps(r)
        elif task=="compare":
            snap=rig.get("cc_snapshot")
            if not snap: raise ValueError("Сначала запомните вариант")
            cc.apply(rig,json.loads(snap)); rig["cc_snapshot"]=json.dumps(r)
        elif task=="motion_scene":
            key={"legs":"cc_leg_example","contact":"cc_contact_example"}.get(self.arg,"cc_motion_example")
            dest=context.scene.get(key) or context.scene.get("cc_motion_studio")
            if not isinstance(dest,bpy.types.Scene): raise ValueError("Сцена демонстрации отсутствует")
            context.window.scene=dest
            upgrade_loaded_figures(None)
            actor=dest.atelier_settings.character
            if actor: frame_view(context,actor)
            if self.arg in ("legs","contact") and context.screen:
                for area in context.screen.areas:
                    if area.type=="VIEW_3D":
                        rv=area.spaces.active.region_3d; rv.view_location=(0,0,.82); rv.view_distance=3.45
                        if self.arg=="contact":
                            rv.view_rotation=dest.camera.rotation_euler.to_quaternion()
                            rv.view_distance=1.35; area.spaces.active.shading.color_type="MATERIAL"
        elif task=="frame": frame_view(context,rig,self.arg=="face")
        elif task=="inspect_organs":
            area=context.area
            if not area or area.type!="VIEW_3D": raise ValueError("Откройте панель в окне 3D-вида")
            region=next(view for view in area.regions if view.type=="WINDOW")
            with context.temp_override(area=area,region=region):
                if area.spaces.active.local_view: bpy.ops.view3d.localview(frame_selected=False)
                else:
                    if r["assets"]["anatomy"]=="none": raise ValueError("Выберите анатомический модуль")
                    if r["assets"].get("interior","off")=="off": r["assets"]["interior"]="on"
                    cc.apply(rig,r)
                    role="organs_"+r["assets"]["anatomy"][-1]
                    cc.select(next(o for o in cc.meshes(rig) if o["cc_role"]==role))
                    for o in cc.meshes(rig):
                        if o["cc_role"].startswith("viscera_") and not o.hide_viewport: o.select_set(True)
                    bpy.ops.view3d.localview(frame_selected=True)
        elif task=="studio": studio.setup(context.scene,rig,self.arg or "portrait")
        elif task=="groom":
            cc.groom(rig); rig["cc_use_groom"]=not rig.get("cc_use_groom",False)
            cc.apply(rig,r); cc.select(rig)
        elif task=="cloth": cc.cloth(rig)
        elif task=="dynamic": cc.bake_soft(rig,context.scene)
        elif task=="contact_toggle":
            rig["cc_contact_enabled"]=not rig.get("cc_contact_enabled",True)
            cc.tissue_contact.configure(rig)
        elif task in ("contact_add","contact_remove"):
            cc.tissue_contact.change_obstacle(rig,settings.contact_object,task=="contact_add")
        elif task=="ik":
            for pb in rig.pose.bones:
                for c in pb.constraints:
                    if c.name=="Atelier IK": c.influence=1-c.influence
        elif task=="pose":
            cc.select(rig)
            if context.area and context.area.type=="VIEW_3D": context.space_data.overlay.show_overlays=True
            bpy.ops.object.mode_set(mode="POSE")
        elif task=="sculpt":
            obj=artist.body(rig); cc.select(obj)
            sk=obj.shape_key_add(name=settings.asset_label,from_mix=False); sk.value=1.
            obj.active_shape_key_index=len(obj.data.shape_keys.key_blocks)-1
            bpy.ops.object.mode_set(mode="SCULPT")
        elif task=="capture":
            obj=context.object
            if obj and obj.mode!="OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
            artist.capture(rig,obj,settings.asset_label)
        elif task=="user":
            item=r["custom"][self.arg]
            if item["kind"]=="garment": item["visible"]=not item["visible"]
            else: item["value"]=round((item["value"]+.25)%1.25,2)
            cc.apply(rig,r)
        elif task=="demo":
            demo(rig,context.scene)
        elif task=="hd":
            obj=sculpt_copy(rig,int(self.arg or "3"))
            cc.select(obj)
            self.report({"INFO"},f"Скульптурная копия · {len(obj.data.vertices):,} вершин")
        else: raise ValueError("Неизвестная команда")

def sculpt_copy(rig,level=3):
    obj=artist.body(rig); mod=next(m for m in obj.modifiers if m.type=="SUBSURF")
    saved=mod.levels
    try:
        mod.levels=level; bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
        mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    finally: mod.levels=saved
    import numpy as np
    from . import relief
    count=len(mesh.vertices); co=np.empty(count*3,np.float32); no=co.copy(); ref=co.copy()
    mesh.vertices.foreach_get("co",co); mesh.vertices.foreach_get("normal",no)
    mesh.attributes["atelier_rest"].data.foreach_get("vector",ref)
    tile=bpy.data.images.load(str(Path(__file__).with_name("textures")/"epidermis.png"),check_existing=True)
    pixels=np.empty(tile.size[0]*tile.size[1]*4,np.float32); tile.pixels.foreach_get(pixels)
    tiledata=pixels.reshape(tile.size[1],tile.size[0],4)[:,:,0]
    coords=co.reshape(-1,3); normals=no.reshape(-1,3); rest=ref.reshape(-1,3)
    sex=cc.recipe(rig)["assets"]["anatomy"]
    for i in range(0,count,65536):
        sl=slice(i,i+65536); coords[sl]+=normals[sl]*relief.dense(rest[sl],normals[sl],sex,tiledata)[:,None]
    mesh.vertices.foreach_set("co",co); mesh.attributes.remove(mesh.attributes["atelier_rest"]); mesh.update()
    high=bpy.data.objects.new(f"HD Sculpt · L{level}",mesh); rig.users_collection[0].objects.link(high)
    high.matrix_world=obj.matrix_world.copy(); high.location.x+=.90
    high["cc_sculpt_source"]=rig["cc_uid"]; high["cc_subdivision"]=level
    return high

def demo(rig,scene):
    from math import radians
    start=scene.frame_current
    for t,turn,blink,speak in [(0,0,0,0),(8,.12,.1,.55),(11,.20,1,.15),(14,.27,0,.8),(23,.30,0,.10),(32,.16,0,0)]:
        h=rig.pose.bones["head"]; h.rotation_mode="XYZ"; h.rotation_euler.y=turn
        h.keyframe_insert(data_path="rotation_euler",frame=start+t,group="Портрет")
        for obj in cc.meshes(rig):
            for k,v in (("blink_l",blink),("blink_r",blink),("speak",speak),("smile",.16 if t else 0)):
                sk=obj.data.shape_keys.key_blocks.get(k)
                if sk: sk.value=v; sk.keyframe_insert(data_path="value",frame=start+t)
    scene.frame_set(start)

class ATELIER_OT_file(bpy.types.Operator):
    bl_idname="atelier.file"; bl_label="Файл персонажа"
    filepath:StringProperty(subtype="FILE_PATH")
    task:StringProperty()
    filter_glob:StringProperty(options={"HIDDEN"})
    def invoke(self,context,event):
        ext={"save":"json","load":"json","glb":"glb","abc":"abc","runtime":"html"}[self.task]
        self.filter_glob="*."+ext
        if self.task!="load": self.filepath="Character."+ext
        context.window_manager.fileselect_add(self); return {"RUNNING_MODAL"}
    @execute_safe
    def execute(self,context):
        rig=target(context); path=Path(bpy.path.abspath(self.filepath))
        if not rig and self.task!="load": raise ValueError("Выберите персонажа")
        if self.task=="load":
            r=exchange.read(path)
            if rig: cc.apply(rig,r)
            else:
                rig=cc.create(r,context); context.scene.atelier_settings.character=rig; frame_view(context,rig)
        elif self.task=="save": exchange.json_file(path,cc.recipe(rig))
        elif self.task=="glb": exchange.glb(path,rig)
        elif self.task=="abc": exchange.alembic(path,rig)
        elif self.task=="runtime": exchange.runtime(path.parent/path.stem,rig)
        else: raise ValueError("Неизвестный формат")
        self.report({"INFO"},"Готово · "+str(path.parent/path.stem if self.task=="runtime" else path))

def act(layout,text,task,arg="",icon="NONE"):
    op=layout.operator("atelier.action",text=text,icon=icon); op.task=task; op.arg=arg

def visible_controls(group,side,query):
    def normalized(text): return text.casefold().replace("ё","е").replace("_"," ")
    terms=normalized(query).split()
    for region,(title,rows) in catalog.GROUPS.items():
        if not terms and region!=group: continue
        for key,label in rows:
            base=regions.PAIR_OF.get(key)
            if base and key!=regions.PAIRS[base][0]: continue
            search=normalized(" ".join((title,label,base or key,regions.SEARCH_TERMS.get(base or key,""))))
            if not all(term in search for term in terms): continue
            name=("pair_"+base if side=="both" else base+"_"+side) if base else key
            yield title,name

class ATELIER_PT_editor(bpy.types.Panel):
    bl_label="Character Atelier"; bl_idname="ATELIER_PT_editor"
    bl_space_type="VIEW_3D"; bl_region_type="UI"; bl_category="Atelier"
    def draw(self,context):
        l=self.layout; s=context.scene.atelier_settings
        row=l.row(align=True); row.prop(s,"style",text=""); row.prop(s,"form",text="")
        if PREVIEWS and s.style+"_"+s.form in PREVIEWS:
            l.template_icon(icon_value=PREVIEWS[s.style+"_"+s.form].icon_id,scale=6)
        l.operator("atelier.create",icon="OUTLINER_OB_ARMATURE")
        rig=target(context)
        if not rig: return
        l.prop(s,"character"); l.prop(s,"advanced",toggle=True,icon="SCULPTMODE_HLT")
        row=l.row(align=True); act(row,"Применить образ","preset"); act(row,"Случайный","random")
        row=l.row(align=True); row.label(text="Сохранить черты")
        for k in ("face","body","surface"): row.prop(s,"lock_"+k,text={"face":"Лицо","body":"Тело","surface":"Цвет"}[k],toggle=True)
        row=l.row(align=True); act(row,"Запомнить","snapshot"); act(row,"До / после","compare")
        row=l.row(align=True); act(row,"Лицо","frame","face","VIEWZOOM"); act(row,"Во весь рост","frame","full")
        row=l.row(align=True); row.prop(s,"physique",text=""); act(row,"Применить сложение","build")
        l.prop(s,"query",text="",icon="VIEWZOOM")
        if not s.query.strip(): l.prop(s,"group",text="Область")
        l.prop(s,"side",expand=True)
        controls=rig.atelier_controls; section=None
        assets=cc.recipe(rig)["assets"]
        for title,name in visible_controls(s.group,s.side,s.query):
            module=assets["anatomy"]
            if name in pelvic_anatomy.MALE and module!="external_m": continue
            if name in pelvic_anatomy.FEMALE and module!="external_f": continue
            if name in pelvic_anatomy.COMMON and assets.get("interior")!="pelvis": continue
            if s.query.strip() and title!=section: l.label(text=title)
            section=title
            if name in pelvic_anatomy.CONTROLS:
                l.prop(rig,'["'+name+'"]',text=catalog.LABELS[name],slider=True)
            else: l.prop(controls,name,slider=True)
        if section is None: l.label(text="Морфы не найдены")
        if not s.query.strip(): act(l,"Сбросить область","reset")
        if s.group=="pose_response" and not s.advanced: act(l,"Позирование","pose")
        if s.group=="pose_response":
            if context.scene.get("cc_motion_example"): act(l,"Открыть пример движения","motion_scene",icon="PLAY")
            if context.scene.get("cc_leg_example"): act(l,"Присед и подъём ноги","motion_scene","legs",icon="PLAY")
            if context.scene.get("cc_motion_studio"): act(l,"Вернуться в студию","motion_scene",icon="BACK")
        for key in catalog.CHOICES: l.prop(controls,key)
        if s.group=="adult" and cc.recipe(rig)["assets"]["anatomy"]!="none":
            act(l,"Вернуться из изоляции" if context.space_data.local_view else "Рассмотреть внутренние органы","inspect_organs")
        if s.group=="adult" or s.advanced:
            box=l.box()
            if context.scene.get("cc_contact_example"): act(box,"Пример контакта в движении","motion_scene","contact",icon="PLAY")
            elif context.scene.get("cc_motion_studio") and s.group=="adult": act(box,"Вернуться в студию","motion_scene",icon="BACK")
            enabled=rig.get("cc_contact_enabled",True)
            act(box,"Контакт тканей включён" if enabled else "Включить контакт тканей","contact_toggle",icon="CHECKBOX_HLT" if enabled else "CHECKBOX_DEHLT")
            if enabled:
                box.prop(s,"contact_object")
                connected=cc.tissue_contact.obstacles(rig)
                if s.contact_object in connected: act(box,"Отключить поверхность","contact_remove")
                else: act(box,"Добавить поверхность","contact_add")
                for collider in connected: box.label(text=collider.name,icon="MESH_DATA")
        if s.advanced:
            box=l.box(); box.label(text="Съёмка и анимация")
            row=box.row(align=True); act(row,"Камера и свет","studio"); act(row,"Портретный клип","demo")
            row=box.row(align=True); act(row,"Позирование","pose"); act(row,"IK / FK","ik")
            act(box,"Пряди / карточки","groom"); act(box,"Включить симуляцию ткани","cloth")
            act(box,"Запечь динамику анатомии","dynamic")
            act(box,"Скульптурная копия · 850 тыс.","hd","3")
            act(box,"Скульптурная копия · 3,4 млн","hd","4")
            box=l.box(); box.label(text="Библиотека художника"); box.prop(s,"asset_label")
            act(box,"Скульпт нового морфа","sculpt"); act(box,"Сохранить морф / одежду","capture")
            for k,item in cc.recipe(rig).get("custom",{}).items():
                act(box,item["label"]+"  "+str(item.get("value",item.get("visible",""))),"user",k)
        box=l.box(); box.label(text="Сохранение и перенос")
        for task,label in [("save","Сохранить рецепт"),("load","Загрузить рецепт"),("glb","Готовый персонаж · GLB"),
                           ("abc","Пряди · Alembic"),("runtime","Игровой редактор · папка")]:
            box.operator("atelier.file",text=label).task=task

CLASSES=(AtelierControls,AtelierSettings,ATELIER_OT_create,ATELIER_OT_action,ATELIER_OT_file,ATELIER_PT_editor)

@bpy.app.handlers.persistent
def upgrade_loaded_figures(_):
    for rig in list(bpy.context.view_layer.objects):
        if rig.library or not rig.get("cc_uid") or not rig.get("cc_recipe") or not rig.visible_get(): continue
        if "pelvic.inertia" not in rig.data.bones or any(o.get("cc_role")=="body" and o.get("cc_regions",0)<6 for o in rig.children):
            cc.apply(rig,cc.recipe(rig))
        else: cc.tissue_contact.configure(rig)

def register():
    global PREVIEWS
    for c in CLASSES: bpy.utils.register_class(c)
    bpy.types.Scene.atelier_settings=PointerProperty(type=AtelierSettings)
    bpy.types.Object.atelier_controls=PointerProperty(type=AtelierControls)
    bpy.app.handlers.load_post.append(upgrade_loaded_figures)
    PREVIEWS=bpy.utils.previews.new()
    for path in Path(__file__).with_name("previews").glob("*.png"): PREVIEWS.load(path.stem,str(path),"IMAGE")

def unregister():
    global PREVIEWS
    bpy.app.handlers.load_post.remove(upgrade_loaded_figures)
    if PREVIEWS is not None: bpy.utils.previews.remove(PREVIEWS)
    PREVIEWS=None
    del bpy.types.Scene.atelier_settings; del bpy.types.Object.atelier_controls
    for c in reversed(CLASSES): bpy.utils.unregister_class(c)
