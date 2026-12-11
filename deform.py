"""Linear deltas shared by Blender shape keys and exported morph targets."""
import numpy as np
from .catalog import PARAMS

def delta(points,key,role):
    x,y,z=points.T
    out=np.zeros_like(points)
    dx,dy,dz=out.T
    ax=np.abs(x); s=np.sign(x)
    def g(a,w): return np.exp(-(a/w)**2)
    face=np.clip((-y-.016)/.042,0,1)
    eyes=g(ax-.032,.028)*g(z-1.643,.022)*face
    is_eye=role in ("sclera","iris","pupils","tear_glints","lashes")
    mouth=g(x,.033)*g(z-1.578,.014)*face
    if key=="height": dz[:]=z*.075
    elif key=="legs": dz[:]=.058*np.minimum(z/.84,1)
    elif key=="frame":
        dx[:]=x*(.10*g(z-1,.55)+.035*g(z-1.64,.12))
        dy[:]=y*.10*g(z-1,.6)
    elif key=="shoulders": dx[:]=s*.030*g(z-1.4,.15)*np.clip(ax/.16,0,1)+s*.018*np.clip((ax-.18)/.08,0,1)
    elif key=="hips": dx[:]=x*.14*g(z-.895,.138)*g(x,.24)
    elif key=="waist":
        dx[:]=x*.22*g(z-1.09,.12)*g(x,.21); dy[:]=y*.18*g(z-1.09,.12)*g(x,.20)
    elif key=="chest":
        q=g(ax-.081,.058)*g(z-1.281,.067)*np.clip(-y/.067,0,1)
        dy[:]=-.047*q; dz[:]=-.011*q
    elif key=="limbs":
        arm=np.clip((ax-.18)/.036,0,1)
        mid=.345-(z-.93)*.32
        dx[:]=.17*((x-s*.112)*g(z-.54,.32)*(1-arm)+(x-s*mid)*arm*g(z-1.19,.18))
        dy[:]=y*.16*(g(z-.54,.32)+arm*g(z-1.19,.18))
    elif key=="feet": dy[:]=.20*y*g(z-.034,.052)
    elif key=="jaw": dx[:]=x*.20*g(z-1.553,.033)*g(x,.095)
    elif key=="chin":
        q=g(x,.036)*g(z-1.536,.022)*face; dy[:]=-.008*q; dz[:]=-.009*q
    elif key=="cheeks":
        q=g(ax-.043,.027)*g(z-1.620,.020)*face; dx[:]=s*.005*q; dy[:]=-.005*q
    elif key=="forehead": dz[:]=.012*np.clip((z-1.66)/.09,0,1)
    elif key in ("eyes","spacing","tilt"):
        w=np.ones_like(x) if is_eye or role=="eyelids" else eyes
        if key=="eyes":
            dx[:]=(x-s*.032)*.25*w; dz[:]=(z-1.643)*.31*w
        elif key=="spacing": dx[:]=s*.0043*w
        else: dz[:]=(ax-.032)*.19*w
    elif key in ("nose","bridge"):
        w=g(x,.019)*g(z-1.618,.029)*face
        if key=="nose": dx[:]=x*.39*w
        else: dy[:]=-.010*w
    elif key in ("mouth","lips"):
        if key=="mouth": dx[:]=x*.26*mouth
        else: dz[:]=(z-1.577)*.40*mouth; dy[:]=-.002*mouth
    elif key=="ears":
        w=np.clip((ax-.065)/.013,0,1)*g(z-1.620,.029)*g(y-.006,.027)
        dx[:]=s*.006*w; dz[:]=(z-1.62)*.18*w
    elif key in ("blink_l","blink_r"):
        sel=(x>0) if key=="blink_l" else (x<0)
        if role in ("body","lashes"):
            u=(ax-.032)/.0163
            line=1.643+.0017*u
            inner=np.sqrt(np.maximum(0,1-u*u))
            cap=np.where(z>line,.0056,.0041)*inner
            weight=np.clip(1-np.maximum(0,abs(z-line)-cap)/.012,0,1)*np.clip((1.28-abs(u))/.27,0,1)*face
            dz[:]=(line-.0012-z)*weight*sel
            dy[:]=-.0028*weight*sel
    elif key=="smile":
        q=g(ax-.025,.017)*g(z-1.578,.017)*face
        dz[:]=.008*q; dx[:]=s*.003*q
    elif key=="speak":
        q=g(x,.052)*g(z-1.559,.030)*face
        if role in ("lip_lower","tongue","teeth_lower"): dz[:]=-.012*np.clip(1-(x/.038)**2,0,1)
        elif role=="oral":
            mid=1.577+.0018*(x/.026)**2
            dz[:]=-.014*np.clip(1-(x/.026)**2,0,1)*np.clip((mid+.0014-z)/.0028,0,1)
            dy[:]=-.004
        elif role=="teeth": dz[:]=-.003*(1-np.clip((z-1.5772)/.00012,0,1))
        elif role=="body":
            seam=1.577+.0017*np.minimum(1,(x/.025)**2)
            mix=np.clip((seam-z)/.00040,0,1)
            dz[:]=-.015*g(x,.030)*g(z-1.575,.042)*mix*face
    elif key=="pucker":
        dx[:]=-.28*x*mouth; dy[:]=-.009*mouth
    elif key=="brow": dz[:]=.006*g(ax-.033,.027)*g(z-1.663,.010)*face
    elif key in ("length","volume") and role.startswith("hair_"):
        if key=="length": dz[:]=-.38*np.maximum(0,1.685-z)
        else:
            dx[:]=x*.085; dy[:]=y*.085
    elif key in ("size","projection") and role.startswith("external_"):
        if key=="size":
            dx[:]=x*.35; dz[:]=(z-.867)*.40
        else: dy[:]=-.32*np.maximum(0,-y-.065)
    return out

def geometry_keys():
    return [k for k,v in PARAMS.items() if v not in ("surface","pose_response") and k!="softness"]
