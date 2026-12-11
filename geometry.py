"""Original lofts and facial surfaces. All dimensions are in metres."""
import math
from math import sin, cos, pi, exp, sqrt, atan2

TAU = 2*pi

def bell(x, width):
    return exp(-(x/width)**2)

class Surface:
    def __init__(self):
        self.v=[]; self.f=[]; self.w=[]; self.lip_faces=[]

    def point(self, co, weights):
        i=len(self.v)
        self.v.append(tuple(co))
        self.w.append({weights:1.0} if isinstance(weights,str) else weights)
        return i

    def loop(self, coords, weights):
        return [self.point(co,weights(co) if callable(weights) else weights) for co in coords]

    def bridge(self,a,b,align=False):
        n=len(a)
        if align:
            def cost(loop):
                return sum(sum((x-y)**2 for x,y in zip(self.v[a[i]],self.v[j])) for i,j in enumerate(loop))
            b=min((l[k:]+l[:k] for l in (b,b[::-1]) for k in range(n)), key=cost)
        self.f.extend((a[i],a[(i+1)%n],b[(i+1)%n],b[i]) for i in range(n))

    def cap(self,row,reverse=False):
        # A quad fan around a single interior pole closes even-sided contours.
        if len(row)%2:
            self.f.append(tuple(row[::-1] if reverse else row)); return
        center=tuple(sum(self.v[i][k] for i in row)/len(row) for k in range(3))
        c=self.point(center,self.w[row[0]])
        for i in range(0,len(row),2):
            f=(c,row[i],row[(i+1)%len(row)],row[(i+2)%len(row)])
            self.f.append(f[::-1] if reverse else f)

    def loft(self,rows,weights,n=24,start=None,cap=True):
        prev=start
        for i,(cx,cy,z,rx,ry) in enumerate(rows):
            row=self.loop([(cx+rx*cos(TAU*j/n),cy+ry*sin(TAU*j/n),z) for j in range(n)],weights)
            if prev is not None:
                self.bridge(prev,row,align=(i==0))
            elif cap:
                self.cap(row,True)
            prev=row
        if cap: self.cap(prev)
        return prev

    def oval(self,center,radii,bone,n=20,m=10):
        x,y,z=center
        rows=[(x,y,z+radii[2]*sin(t),radii[0]*cos(t),radii[1]*cos(t))
              for t in [pi*((i+.02)/(m+.04)-.5) for i in range(m+1)]]
        self.loft(rows,bone,n)

def fitted_cloth(kind,skin):
    garment=Surface(); remap={}
    for f in skin.f:
        x,y,z=(sum(skin.v[i][k] for i in f)/len(f) for k in range(3))
        arm=any(any(k.startswith(("upper_arm","forearm","hand","finger","thumb","clavicle"))
                    for k in skin.w[i]) for i in f)
        if kind=="shirt":
            if not (1.068<z<1.475 and (not arm or z>1.26)): continue
        elif arm or abs(x)>.23 or not ((.112 if kind=="trousers" else .764)<z<(1.075 if kind=="trousers" else .947)):
            continue
        new=[]
        for i in f:
            if i not in remap:
                vx,vy,vz=skin.v[i]; s=1 if vx>0 else -1
                leg=vz<.825 and abs(vx)>.038
                cx=s*(.11 if leg else max(.18,.342-(vz-.930)*.32) if arm else 0)
                nx=vx-cx; ny=vy-.008
                length=max(.018,sqrt(nx*nx+ny*ny))
                pad={"shirt":.0085,"underwear":.0038,"trousers":.010}[kind]
                pad+=.0013*cos(atan2(ny,nx)*13+vz*9)
                if kind=="shirt": pad+=.008*bell(vz-1.12,.10)
                drop=(.015 if kind=="trousers" else .005)*bell(vz-.81,.045)*bell(vx,.08)
                remap[i]=garment.point((vx+pad*nx/length,vy+pad*ny/length,vz-drop),skin.w[i])
            new.append(remap[i])
        garment.f.append(tuple(new))
    return garment

