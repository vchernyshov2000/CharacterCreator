import math
import random
from math import cos, sin, sqrt, pi
from .geometry import Surface

def module(kind):
    m=Surface()
    if kind=="external_m":
        m.oval((0,-.036,.835),(.025,.023,.033),"soft",48,28)
        profile=[(.872,-.049,.016,.014),(.868,-.057,.0165,.0145),(.858,-.066,.0158,.0140),
                 (.846,-.070,.0149,.0132),(.833,-.072,.0142,.0127),(.820,-.073,.0136,.0123),
                 (.812,-.073,.0130,.0120),(.809,-.073,.0144,.0132),(.806,-.073,.0146,.0133),
                 (.800,-.073,.0138,.0128),(.794,-.072,.0107,.0103),(.792,-.072,.0073,.0078),
                 (.790,-.072,.0035,.0043)]
        m.loft([(.0008*sin((.87-z)*22),y,z,w,d) for z,y,w,d in profile],"soft",48)
    else:
        for s in (-1,1):
            m.oval((s*.009,-.073,.841),(.012,.016,.034),"soft",24,15)
    return m

def fuzz(beard,skin):
    import numpy as np
    rng=random.Random(36); mesh=Surface(); pts=np.asarray(skin.v)
    eligible=[]
    for face in skin.f:
        tri=pts[list(face[:3])]; x,y,z=tri.mean(0)
        if beard:
            if not (1.55<z<1.584 and y<-.047 and (abs(x)>.026 or z<1.569)): continue
        elif not (1.07<z<1.345 and y<-.033 and abs(x)<.105): continue
        eligible.append(face[:3])
    for _ in range(740 if beard else 450):
        indices=rng.choice(eligible); a,b,c=pts[list(indices)]
        u,v=rng.random(),rng.random()
        if u+v>1: u,v=1-u,1-v
        pos=a+u*(b-a)+v*(c-a); n=np.cross(b-a,c-a); n/=max(1e-12,np.linalg.norm(n))
        pos+=n*.0004; w=skin.w[indices[0]]
        row=[mesh.point(co,w) for co in (pos+[-.00018,0,0],pos+[.00018,0,0],pos+n*.0007+[.0003,0,-.002])]
        mesh.f.append(tuple(row))
    return mesh
