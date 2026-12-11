"""Small physical surface offsets in metres, evaluated on the dense sculpt."""
import numpy as np

def female_fold(points):
    x,y,z=points.T
    def g(v,r): return np.exp(-np.minimum((v/r)**2,80))
    band=g(z-.843+.34*y,.025)*g(y+.011,.043)
    ridge=g(abs(x)-(.006+.003*g(y+.025,.024)),.0045)
    return band*(.0037*ridge-.0019*g(x,.0032))

def dense(points,normals,sex,tile):
    x,y,z=points.T; ax=abs(x); nx,ny,nz=normals.T
    def g(v,r): return np.exp(-np.minimum((v/r)**2,80))
    front=np.clip(-ny,0,1); back=np.clip(ny,0,1)
    # Transitions follow the neutral anatomical space across all body shapes.
    collar=.0019*g(z-(1.418-.10*ax+.004*np.cos(ax*46)),.0055)*g(ax-.085,.075)
    sternum=-.0011*g(x,.008)*g(z-1.285,.085)
    navel=-.0026*g(x,.0053)*g(z-1.058,.007)
    abdomen=-.00085*g(x,.006)*g(z-1.157,.080)
    abdomen+=.00095*g(ax-.038,.028)*g(z-1.156,.082)*np.cos((z-1.162)*113)
    iliac=.0017*g(z-(1.012+.32*(ax-.095)),.008)*g(ax-.114,.034)
    knees=.0025*g(ax-.151,.025)*g(z-.506,.025)-.00115*g(ax-.151,.031)*g(z-.482,.007)
    shin=.00105*g(ax-(.152+.06*(.49-z)),.008)*g(z-.338,.105)
    chest=.0010*g(ax-.104,.050)*g(z-(1.265+.19*(ax-.10)),.008)
    spine=-.0014*g(x,.008)*g(z-1.20,.18)
    scapula=.0017*g(ax-(.080+.34*(z-1.32)),.012)*g(z-1.329,.067)
    sacrum=-.0018*g(ax-.045,.008)*g(z-.995,.009)
    achilles=.0014*g(ax-.188,.009)*g(z-.138,.050)
    relief=front*(collar+sternum+navel+abdomen+iliac+knees+shin+chest)+back*(spine+scapula+sacrum+achilles)
    if sex=="external_f": relief+=female_fold(points)*.52
    # Triplanar sampling avoids UV seam discontinuities in the baked geometry.
    w=np.abs(normals)**4; w/=np.maximum(.001,w.sum(axis=1))[:,None]
    micro=np.zeros(len(points),np.float32); h,tw=tile.shape
    for i,(a,b) in enumerate(((y,z),(x,z),(x,y))):
        u=(a*21%1)*tw; v=(b*21%1)*h
        iu=u.astype(np.int32); iv=v.astype(np.int32)
        fu=u-iu; fv=v-iv
        s=(tile[iv%h,iu%tw]*(1-fu)+tile[iv%h,(iu+1)%tw]*fu)*(1-fv)
        s+=(tile[(iv+1)%h,iu%tw]*(1-fu)+tile[(iv+1)%h,(iu+1)%tw]*fu)*fv
        micro+=s*w[:,i]
    return relief+np.clip((micro-.42)*.00030,-.00012,.00012)
