"""Original pelvic attachments in the HM08 rest space, in metres."""
import numpy as np
from .geometry import Surface

ROLES=("external_m","external_f","organs_m","organs_f","viscera_m","viscera_f")
COMMON={"bladder_fill":"Наполнение мочевого пузыря","rectal_width":"Просвет прямой кишки"}
MALE={"shaft_length":"Длина ствола","shaft_width":"Толщина ствола","glans_width":"Объём головки",
      "prepuce":"Покрытие крайней плотью","shaft_curve":"Боковая кривизна","sac_volume":"Объём мошонки",
      "sac_asymmetry":"Асимметрия мошонки","prostate_width":"Ширина простаты",
      "testis_volume":"Объём яичек","glans_length":"Длина головки","tissue_fill":"Наполнение эректильной ткани"}
FEMALE={"majora_volume":"Объём больших губ","minora_length":"Выступ малых губ","fold_asymmetry":"Асимметрия губ",
        "hood_length":"Длина капюшона","vestibule_width":"Ширина преддверия","canal_width":"Ширина канала",
        "uterus_width":"Ширина матки","ovary_volume":"Объём яичников","hood_width":"Ширина капюшона",
        "majora_length":"Длина больших губ","floor_tone":"Сокращение тазового дна"}
CONTROLS={**MALE,**FEMALE,**COMMON}
BONES={
    "pelvic.inertia":((0,-.061,.871),(0,-.071,.840),"soft"),
    "shaft.base":((0,-.059,.873),(0,-.079,.847),"pelvic.inertia"),
    "shaft.mid":((0,-.079,.847),(0,-.083,.822),"shaft.base"),
    "shaft.tip":((0,-.083,.822),(0,-.081,.795),"shaft.mid"),
    "scrotum":((0,-.043,.849),(0,-.046,.813),"pelvic.inertia"),
    "pelvic.floor":((0,-.012,.845),(0,.002,.880),"pelvis"),
    "vulva.inertia":((0,-.026,.851),(0,-.026,.834),"pelvic.floor"),
    "uterus":((0,.009,.912),(0,-.012,.966),"pelvic.floor")}

def tube(m,path,radii,bone,n=32,cap=True,wall=0,blind=False,recess=0):
    """Sweep elliptical sections along a transported frame, with optional lumen."""
    path=np.array(path,float); radii=np.array(radii,float)
    tang=np.gradient(path,axis=0); tang/=np.linalg.norm(tang,axis=1)[:,None]
    theta=np.arange(n)*2*np.pi/n
    axis=np.eye(3)[np.argmin(abs(tang[0]))]
    outer=[]; inner=[]
    for i,(p,t,(a,b)) in enumerate(zip(path,tang,radii)):
        if i==0 and abs(t[0])<.85: axis=np.array([1.,0,0])
        axis=axis-t*(axis@t); axis/=np.linalg.norm(axis)
        cross=np.cross(t,axis)
        weights=bone(i/(len(path)-1)) if callable(bone) else bone
        def ring(rx,ry):
            return m.loop(p+np.outer(rx*np.cos(theta),axis)+np.outer(ry*np.sin(theta),cross),weights)
        outer.append(ring(a,b))
        if i: m.bridge(outer[-2],outer[-1])
        if wall and (not blind or i<len(path)-1):
            inner.append(ring(max(a*.32,a-wall),max(b*.32,b-wall)))
            if i: m.bridge(inner[-1],inner[-2])
    if wall:
        m.bridge(inner[0],outer[0])
        if blind:
            m.cap(outer[-1]); m.cap(inner[-1],True)
        else: m.bridge(outer[-1],inner[-1])
    elif cap:
        m.cap(outer[0],True)
        if recess:
            p=p-t*recess
            inset=ring(.00075,.00165)
            m.bridge(outer[-1],inset); m.cap(inset)
        else: m.cap(outer[-1])

def ellipsoid(m,center,radii,bone):
    m.oval(center,radii,bone,32,18)

def hood(m):
    # A folded skin mantle open on the ventral side, with a rounded free margin.
    arc=np.linspace(-2.08,2.08,29)
    for i,t in enumerate(np.linspace(0,1,16)):
        cx=.0029+.0022*np.sin(t*np.pi*.68)
        cz=.0026+.0017*np.sin(t*np.pi*.76)
        y=-.058+.010*t
        z=.859-.009*t
        outside=np.column_stack((cx*np.sin(arc),y-.0012*np.cos(arc),z+cz*np.cos(arc)))
        inside=np.column_stack(((cx-.00065)*np.sin(arc),y-.0012*np.cos(arc),
                                z+(cz-.00065)*np.cos(arc)))
        ring=m.loop(np.concatenate((outside,inside[::-1])),"pelvic.floor")
        if i: m.bridge(prev,ring)
        else:
            for j in range(len(arc)-1):
                m.f.append((ring[j+1],ring[j],ring[-j-1],ring[-j-2]))
        prev=ring
    for j in range(len(arc)-1):
        m.f.append((ring[j],ring[j+1],ring[-j-2],ring[-j-1]))

def chain(t):
    knots=np.array([0.,.20,.53,.85])
    bones=("pelvis","shaft.base","shaft.mid","shaft.tip")
    weights=[np.interp(t,knots,row) for row in np.eye(4)]
    return {b:float(w) for b,w in zip(bones,weights) if w>0}

def module(role):
    m=Surface(); sections={}
    def part(label,fn,*args,**kwargs):
        i=len(m.v); j=len(m.f); fn(m,*args,**kwargs)
        sections[label]=(slice(i,len(m.v)),j,len(m.f))
    if role=="external_m":
        t=np.linspace(0,1,65)
        zs=[.877,.872,.860,.846,.832,.818,.812,.810,.808,.804,.800,.795,.792]
        depths=[-.054,-.061,-.074,-.079,-.083,-.084,-.084,-.084,-.084,-.083,-.082,-.081,-.080]
        widths=[.015,.016,.016,.0154,.0149,.0142,.0131,.0143,.016,.0153,.0129,.008,.0016]
        u=np.linspace(0,1,len(zs))
        path=np.column_stack((.0007*np.sin(t*np.pi),np.interp(t,u,depths),np.interp(t,u,zs)))
        w=np.interp(t,u,widths)
        part("Ствол и головка",tube,path,np.column_stack((w,w*(.86+.04*t))),chain,48,recess=.003)
        i=np.arange(39,53)
        skin_w=w[i]+np.linspace(.00015,.00085,len(i))
        part("Крайняя плоть",tube,path[i],np.column_stack((skin_w,skin_w*(.86+.04*t[i]))),
             lambda u:chain(t[i[0]]+(t[i[-1]]-t[i[0]])*u),48,wall=.00065)
        # A continuous sac with a shallow median raphe and unequal lower poles.
        part("Мошонка",ellipsoid,(0,-.045,.832),(.025,.020,.030),"scrotum")
        sl=sections["Мошонка"][0]; p=np.array(m.v[sl])
        x,y,z=p.T; low=np.clip((.855-z)/.050,0,1)
        p[:,2]+=.004*np.tanh(x/.006)*low+.0055*np.exp(-(x/.005)**2)*low
        p[:,1]-=.0008*np.cos(23*np.arctan2(y+.045,x))*low
        m.v[sl]=p.tolist()
    elif role=="external_f":
        t=np.linspace(0,1,39); wave=np.sin(np.pi*t)**.72
        y=-.058+.070*t
        skin=np.interp(y,[-.058,-.045,-.035,-.025,-.015,-.005,.014],[.866,.850,.843,.837,.834,.833,.834])
        for side,s in (("L",1),("R",-1)):
            for label,offset,rx,ry in (("Большая губа",.012,.0068,.0075),("Малая губа",.0054,.0025,.0058)):
                outer=label=="Большая губа"
                px=s*(.0028+offset*wave)
                pz=skin+(.0028 if outer else -.0018)*wave+.001
                if not outer: pz+=.00085*np.sin(7*np.pi*t+s*.4)*wave
                path=np.column_stack((px,y,pz))
                part(label+"."+side,tube,path,np.column_stack((.00055+rx*wave,.00065+ry*wave)),
                     lambda u:{"pelvic.floor":1-.6*np.sin(np.pi*u)**2,"vulva.inertia":.6*np.sin(np.pi*u)**2},32)
        part("Головка клитора",ellipsoid,(0,-.049,.8495),(.0038,.004,.004),"pelvic.floor")
        part("Капюшон",hood)
    elif role=="organs_f":
        # Vaginal walls and the cervical opening are annular, with a continuous lumen.
        t=np.linspace(0,1,61)
        path=np.column_stack((t*0,-.016+.029*t,.835+.080*t))
        w=.011+.004*np.sin(np.pi*t)+.002*t
        depth=.0052+.003*t+.00045*np.sin((t*18+.35*np.sin(8*t))*np.pi)*np.sin(np.pi*t)
        def vaginal_support(u):
            blend=np.clip((u-.35)/.60,0,1)
            blend=blend*blend*(3-2*blend)
            return {"pelvic.floor":1-blend,"uterus":blend}
        part("Влагалище",tube,path,np.column_stack((w,depth)),vaginal_support,40,wall=.0022)
        rows=[(.908,.013,.008,.007),(.914,.014,.013,.010),(.925,.012,.014,.012),
              (.938,.004,.020,.014),(.950,-.005,.027,.016),(.963,-.012,.032,.019),
              (.970,-.013,.028,.017),(.975,-.013,.019,.012),(.977,-.013,.002,.002)]
        part("Матка и шейка",tube,[(0,y,z) for z,y,_,_ in rows],[(a,b) for _,_,a,b in rows],"uterus",48,wall=.007,blind=True)
        for side,s in (("L",1),("R",-1)):
            part("Ножка клитора."+side,tube,[(s*.002,-.046,.855),(s*.008,-.041,.865),
                 (s*.017,-.022,.864),(s*.026,.008,.852)],[(.003,.003),(.004,.0035),(.004,.0035),(.002,.002)],"pelvic.floor",24)
            part("Луковица преддверия."+side,ellipsoid,(s*.014,-.018,.849),(.005,.021,.006),"pelvic.floor")
            part("Яичник."+side,ellipsoid,(s*.047,.016,.954),(.010,.012,.016),"uterus")
            u=np.linspace(0,1,32)
            path=np.column_stack((s*(.023+.033*np.sin(u*np.pi*.73)+.007*u),
                                  -.012+.032*u+.002*np.sin(5*np.pi*u)*np.sin(np.pi*u),
                                  .965+.010*np.sin(np.pi*u)-.004*u+.0017*np.sin(4*np.pi*u)*u))
            w=.0016+.0025*u**1.5
            part("Маточная труба."+side,tube,path,np.column_stack((w,w*.87)),"uterus",24,wall=.001)
            for i in range(5):
                a=i*np.pi*2/5; dx=np.cos(a)*.003; dy=np.sin(a)*.003
                part(f"Бахромка.{side}.{i}",tube,[(s*.055+dx,.019+dy,.962),(s*.054+dx*1.6,.019+dy*1.6,.958),
                     (s*.052+dx*2,.018+dy*2,.955)],[(.0013,.0011),(.001,.0008),(.0005,.0004)],"uterus",12)
    elif role=="organs_m":
        part("Простата",ellipsoid,(0,-.020,.901),(.020,.016,.016),"pelvis")
        duct=[(0,-.018,.925),(0,-.020,.903),(0,-.017,.886),(0,-.021,.858),(0,-.040,.852),
              (0,-.060,.864),(0,-.077,.851),(0,-.082,.837),(0,-.083,.820),(0,-.081,.805),(0,-.080,.793)]
        part("Уретра",tube,duct,[(.0028,.0023)]*len(duct),
             lambda u:chain(max(0,(u-.5)*2)),20,wall=.0008)
        shaft_path=np.array(duct[5:])
        # Spongiosum envelops the penile urethra. The paired cavernosa lie dorsally.
        part("Губчатое тело",tube,shaft_path,[(.0048,.0042)]*len(shaft_path),chain,28,wall=.0014)
        for side,s in (("L",1),("R",-1)):
            path=shaft_path[:-1]+[s*.005,-.004,0]
            part("Пещеристое тело."+side,tube,path,[(.004,.0035),(.005,.0046),(.005,.0046),
                 (.0046,.0043),(.003,.003)],chain,28)
            z=.828+.003*s
            part("Яичко."+side,ellipsoid,(s*.010,-.045,z),(.0095,.014,.018),"scrotum")
            part("Придаток."+side,tube,[(s*.011,-.038,z+.016),(s*.014,-.031,z+.009),(s*.014,-.031,z-.004),(s*.011,-.036,z-.013)],
                 [(.004,.0035),(.003,.003),(.0024,.0024),(.0028,.0025)],"scrotum")
            path=[(s*.011,-.036,z-.013),(s*.016,-.028,.841),(s*.022,-.032,.866),(s*.030,-.035,.906),
                  (s*.034,-.020,.934),(s*.030,.006,.942),(s*.017,.011,.926),(s*.006,-.006,.903)]
            part("Семявыносящий проток."+side,tube,path,[(.0015,.0015)]*len(path),
                 lambda t:{"scrotum":max(0,1-3*t),"pelvis":min(1,3*t)},16)
            u=np.linspace(0,1,54); envelope=np.sin(np.pi*u)**.7
            path=np.column_stack((s*(.009+.011*u+.0026*np.sin(u*7*np.pi)*envelope),
                                  -.005+.016*u+.002*np.cos(6*np.pi*u)*envelope,.908+.030*u))
            w=.0012+.0042*envelope*(1+.23*np.cos(11*np.pi*u))
            part("Семенной пузырёк."+side,tube,path,np.column_stack((w,.76*w)),"pelvis",24)
    elif role.startswith("viscera_"):
        t=np.linspace(0,1,30); male=role.endswith("_m")
        base=.918 if male else .876
        path=np.column_stack((t*0,-.020-.015*t,base+.061*t))
        w=.003+.033*np.sin(np.pi*t)**.66
        part("Мочевой пузырь",tube,path,np.column_stack((w,w*(.78+.1*t))),"pelvis",40)
        if not male:
            part("Уретра",tube,[(0,-.020,base+.002),(0,-.027,.864),(0,-.031,.849),(0,-.036,.842)],
                 [(.0025,.0021)]*4,"pelvic.floor",20,wall=.0008)
        path=np.column_stack((.003*np.sin(np.pi*t),.040+.031*t-.011*np.sin(t*np.pi*2),.837+.151*t))
        w=.008+.012*np.sin(np.pi*t)**.75+.003*t
        part("Прямая кишка",tube,path,np.column_stack((w,w*.82)),"pelvic.floor",40,wall=.0024)
    else: raise ValueError(role)
    m.sections=sections
    for label,(sl,_,_) in sections.items():
        if label.startswith(("Яичник","Простата","Яичко")):
            p=np.array(m.v[sl]); c=(p.max(0)+p.min(0))*.5
            q=(p-c)/np.maximum(.001,(p.max(0)-p.min(0))*.5)
            if label=="Простата": relief=.07*np.abs(q[:,0])-.09*np.exp(-(q[:,0]/.24)**2)*np.maximum(0,q[:,1])
            elif label.startswith("Яичник"): relief=.040*np.sin(5*q[:,0]+3*q[:,2])*np.cos(5*q[:,1]-2*q[:,2])
            else: relief=.035*q[:,2]-.035*q[:,0]*q[:,1]
            m.v[sl]=(c+(p-c)*(1+relief[:,None])).tolist()
    m.targets=morphs(m,role)
    return m

def morphs(m,role):
    points=np.array(m.v); result={}
    for label,(sl,_,_) in m.sections.items():
        p=points[sl]; x,y,z=p.T
        def delta(name,dx=0.,dy=0.,dz=0.):
            arr=result.setdefault(name,np.zeros_like(points))
            arr[sl]=np.column_stack(np.broadcast_arrays(dx,dy,dz,np.zeros(len(p)))[:3])
        if role.endswith("_m") and (label in ("Ствол и головка","Крайняя плоть","Уретра","Губчатое тело")
                                    or label.startswith("Пещеристое тело.")):
            t=np.clip((.875-z)/.083,0,1)
            penile=np.clip((-.050-y)/.020,0,1) if label=="Уретра" else 1.
            t*=penile
            glans=np.clip((t-.72)/.18,0,1)
            center=np.interp(z,[.79,.82,.85,.877],[-.080,-.084,-.078,-.054])
            delta("shaft_length",dz=-.030*t)
            delta("shaft_width",dx=.27*x*penile,dy=.27*(y-center)*penile)
            delta("glans_width",dx=.25*x*glans,dy=.25*(y-center)*glans)
            delta("glans_length",dz=-.005*glans)
            if label=="Крайняя плоть":
                retract=np.clip((.820-z)/.014,0,1)
                delta("prepuce",dz=-.009*retract,dx=.075*x*retract)
            delta("shaft_curve",dx=.018*t*t)
            delta("tissue_fill",dx=.18*x*t,dy=.16*(y-center)*t-.007*t,dz=-.012*t)
            if role=="organs_m":
                delta("size",dx=.35*x*penile,dz=.40*(z-.867)*penile)
                delta("projection",dy=-.32*np.maximum(0,-y-.065))
        if label=="Мошонка" or label.startswith(("Яичко.","Придаток.")):
            delta("sac_volume",dx=.22*x,dy=.22*(y+.045),dz=.23*(z-.848))
            delta("sac_asymmetry",dz=.007*np.tanh(x/.008)*np.clip((.856-z)/.036,0,1))
        if label=="Простата": delta("prostate_width",dx=.26*x)
        if label.startswith("Яичко."):
            d=(p-p.mean(0))*.16; delta("testis_volume",*d.T)
        if role=="organs_m" and label.startswith(("Яичко.","Придаток.")):
            delta("size",dx=.35*x,dz=.40*(z-.867))
        if label.startswith(("Большая губа","Малая губа")):
            w=np.clip(1-((y+.023)/.035)**2,0,1)
            delta("vestibule_width",dx=np.sign(x)*.0035*w)
            delta("fold_asymmetry",dz=.0028*np.sign(x)*w)
            if label.startswith("Большая"):
                delta("majora_volume",dx=.20*x*w,dz=-.0038*w)
                delta("majora_length",dy=.16*(y+.023),dz=-.060*(y+.023))
            else: delta("minora_length",dz=-.004*w,dx=.18*x*w)
        if label=="Капюшон":
            delta("hood_length",dy=.002*(.5+(y+.053)/.014),dz=-.003)
            delta("hood_width",dx=.30*x)
        if label=="Влагалище": delta("canal_width",dx=.30*x)
        if role.endswith("_f") and (label.startswith(("Большая губа","Малая губа","Луковица")) or label=="Влагалище"):
            active=np.exp(-((y+.015)/.026)**2-((z-.844)/.031)**2)
            delta("floor_tone",dx=-.19*x*active,dy=.0017*active,dz=.0030*active)
        if role=="external_f":
            # Scale soft relief around the perineal surface without lowering the attachment.
            skin=np.interp(y,[-.058,-.045,-.035,-.025,-.015,-.005,.014],[.866,.850,.843,.837,.834,.833,.834])
            delta("size",dx=.20*x,dz=.20*(z-skin))
            delta("projection",dz=.30*(z-skin))
        if label=="Матка и шейка": delta("uterus_width",dx=.24*x*np.clip((z-.923)/.033,0,1))
        if label.startswith("Маточная труба"):
            delta("uterus_width",dx=.24*x*np.clip((.040-abs(x))/.018,0,1))
        if label.startswith("Яичник"):
            d=(p-p.mean(0))*.24; delta("ovary_volume",*d.T)
        if label=="Мочевой пузырь":
            t=np.clip((z-z.min())/.061,0,1)
            delta("bladder_fill",dx=.37*x*t,dy=.34*(y+.020)*t,dz=.030*t)
        if label=="Прямая кишка":
            t=np.clip((z-.837)/.151,0,1); center=.040+.031*t-.011*np.sin(t*np.pi*2)
            delta("rectal_width",dx=.24*(x-.003*np.sin(np.pi*t)),dy=.24*(y-center))
    return result

def fit(m,skin,role):
    """Interpolate host morphs along the midline attachment, clear of the legs."""
    rest=np.asarray(skin.v); points=np.asarray(m.v); male=role.endswith("_m")
    if male:
        anchors=np.array([[0,-.066,.886]])
    else:
        anchors=np.array([[0,-.056,.864],[0,-.040,.846],[0,-.023,.837],[0,-.008,.834],[0,.010,.834]])
    support=[]
    for a in anchors:
        dist=np.sum(((rest-a)/[.012,.013,.013])**2,axis=1)
        ids=np.argsort(dist)[:22]; w=np.exp(-(dist[ids]-dist[ids].min()))
        support.append((ids,w/w.sum()))
    for k,data in skin.targets.items():
        shifts=np.array([np.sum(data[ids]*w[:,None],axis=0) for ids,w in support])
        if np.max(abs(shifts))<.000015: continue
        if male: change=np.broadcast_to(shifts[0],points.shape)
        else:
            # The canal and external folds share the same entrance attachment.
            y=points[:,1] if role=="external_f" else np.full(len(points),-.016)
            change=np.column_stack([np.interp(y,anchors[:,1],shifts[:,j]) for j in range(3)])
        m.targets[k]=change
