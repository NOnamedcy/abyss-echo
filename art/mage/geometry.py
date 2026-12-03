"""按原画板坐标构造、绘色并绑定独立的 Blender 网格。"""
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
lightweight = False
S=1/542
TAU=2*math.pi
sin,cos,pi=math.sin,math.cos,math.pi
def sat(x):return max(0,min(1,x))
def mix(a,b,t):return a+(b-a)*t
def vec(p):return Vector(((p[0]-214)*S,-p[2]*S,(564-p[1])*S))
def rgb(h):return tuple(((h>>n)&255)/255 for n in (16,8,0))
def shade(a,b,t):return tuple(mix(x,y,sat(t)) for x,y in zip(a,b))
def col(c):return rgb(c) if isinstance(c,int) else c
def cubic(rows,t):
    k=sat(t)*(len(rows)-1);i=min(len(rows)-2,int(k));f=k-i
    a=rows[max(i-1,0)];b=rows[i];c=rows[i+1];d=rows[min(i+2,len(rows)-1)]
    return tuple(.5*(2*y+(-x+z)*f+(2*x-5*y+4*z-w)*f*f+(-x+3*y-3*z+w)*f*f*f) for x,y,z,w in zip(a,b,c,d))
def profile(rows,y):
    i=next((i for i in range(len(rows)-1) if y<=rows[i+1][0]),len(rows)-2)
    a,b=rows[i:i+2];t=sat((y-a[0])/(b[0]-a[0]))
    return tuple(mix(x,z,t) for x,z in zip(a[1:],b[1:]))

def paint(x,y,base,kind,weight=.9):
    ix,iy=round(x),round(y)
    if ix<0 or ix>=w or iy<0 or iy>=h:return base
    buffer=pixels if kind=='iris' else brush
    r,g,b=(float(v) for v in buffer[iy,ix])
    if kind=='hair' and not (b>g+.035 and r>=g+.012 and b>=r-.03):return base
    if kind=='cloth' and not (b>g+.055 and r>g+.014 and max(r,g,b)<.89):return base
    if kind=='silk' and not (r>.56 and r>=b-.026 and g>r-.22):return base
    if kind=='skin' and not (r>.77 and r>g+.04 and g>=b-.045):return base
    strength={'cloth':.21,'silk':.23,'skin':.16,'hair':.39}.get(kind,1)
    return shade(base,(r,g,b),weight*strength)
def fabric(x,y,f,base,kind):
    # 转身部分在两组笔触之间过渡，侧面保留自身明暗，前后纹样不会镜印到对面。
    return paint(x if f>=0 else 926-(x-214),y,base,kind,.92*min(1,abs(f)*1.6))
def hair_ink(x,y,depth,f,base):
    # 只从同一片发丝的明部与暗部取笔触；正侧背取样按截面方向柔和过渡。
    front_x=x if f>=0 else 926-(x-214);side_x=565+depth
    for xx,weight in [(front_x,min(1,abs(f)*1.25)),(side_x,.65*(1-abs(f)))]:
        ix,iy=round(xx),round(y)
        if not (0<=ix<w and 0<=iy<h):continue
        r,g,b=(float(n) for n in brush[iy,ix])
        if b<g+.025 or r<g+.009:continue
        light=sat((g-.788)/.114)*sat((b-.875)/.082)
        dark=sat((.66-g)/.23)*sat((b-g-.065)/.095)
        base=shade(base,rgb(0xffefff),light*weight*.89)
        base=shade(base,rgb(0x846494),dark*weight*.58)
    return base
def mat(name,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes;bs=n.get('Principled BSDF');vc=n.new('ShaderNodeVertexColor');vc.layer_name='绘色'
    m.node_tree.links.new(vc.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=.39 if metal else .79
    return m
def initialize(battle):
    global lightweight, board, w, h, pixels, brush, CLOTH, FACE, HAIR, METAL
    lightweight = battle
    board = bpy.data.images.load(str(HERE / '三视图.png'), check_existing=True)
    board.pack()
    w, h = board.size
    pixels = np.empty(w*h*4, 'f')
    board.pixels.foreach_get(pixels)
    pixels = pixels.reshape(h,w,4)[::-1,:,:3]
    brush = sum(np.roll(np.roll(pixels,dy,axis=0),dx,axis=1) for dx in (-3,0,3) for dy in (-3,0,3)) / 9
    CLOTH = mat('缎面与织纹')
    FACE = mat('肤色与琉璃瞳')
    HAIR = mat('银紫发丝')
    METAL = mat('黄铜与碧玺', .28)
    parts.clear()

BLACK=0x4c344e; GOLD=0xdca35d; LIGHT=0xffde95;IVORY=0xffeee8;PLUM=0x563564
parts=[]
def mesh(name,coords,faces,colors,bone,material,smooth=True):
    data=bpy.data.meshes.new(name);data.from_pydata([vec(v) for v in coords],[],faces);data.update()
    data.materials.append(material)
    attr=data.color_attributes.new(name='绘色',type='BYTE_COLOR',domain='POINT')
    arr=np.ones((len(coords),4),'f');arr[:,:3]=colors;attr.data.foreach_set('color_srgb',arr.ravel())
    data.color_attributes.active_color=attr
    obj=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(obj)
    if smooth:data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),dtype=bool))
    if isinstance(bone,str):
        obj.vertex_groups.new(name=bone).add(range(len(coords)),1,'REPLACE')
    else:
        groups={}
        for i,xyz in enumerate(coords):
            for name,weight in bone(xyz):
                if weight>.0001:
                    if name not in groups:groups[name]=obj.vertex_groups.new(name=name)
                    groups[name].add([i],weight,'REPLACE')
    parts.append(obj);return obj
def patch(name,m,n,sampler,bone,material,reverse=False,wrap=False,smooth=True):
    if lightweight:
        density=.70 if material==FACE else .53
        m=max(8,round(m*density));n=max(3,round(n*density))
    pts=[];cols=[];faces=[];stride=m if wrap else m+1
    for i in range(n+1):
        for j in range(stride):
            x,y,z,c=sampler(j/m,i/n);pts.append((x,y,z));cols.append(col(c))
    for i in range(n):
        for j in range(m):
            a=i*stride+j;b=i*stride+(j+1)%stride;f=(a,a+stride,b+stride,b)
            faces.append(tuple(reversed(f)) if reverse else f)
    return mesh(name,pts,faces,cols,bone,material,smooth)
def shell(name,rows,bone,material,c,m=56,paintfn=None):
    # 各行分别给出垂直位置、中心线、半宽、半深与深度偏移。
    def fn(u,t):
        y,cx,rx,rz,cz=cubic(rows,t);a=u*TAU;x=cx+sin(a)*max(.04,rx);z=cz+cos(a)*max(.04,rz)
        color=paintfn(x,y,cos(a),u,t) if paintfn else c
        return (x,y,z,color)
    return patch(name,m,max(8,(len(rows)-1)*3),fn,bone,material,wrap=True)
def ball(name,p,r,bone,c,material=None,tilt=0):
    if material is None:material=CLOTH
    def point(u,t):
        a=TAU*u;b=pi*t;xx=r[0]*sin(b)*sin(a);yy=-r[1]*cos(b)
        return (p[0]+xx*cos(tilt)-yy*sin(tilt),p[1]+xx*sin(tilt)+yy*cos(tilt),p[2]+r[2]*sin(b)*cos(a),c)
    return patch(name,18,12,point,bone,material,wrap=True)
def tube(name,path,rad,bone,c,material=None,loops=6):
    if material is None:material=CLOTH
    verts=[];cols=[];faces=[]
    for j,p in enumerate(path):
        d=Vector(path[min(j+1,len(path)-1)])-Vector(path[max(j-1,0)]);d.normalize()
        right=d.cross(Vector((0,0,1)))
        if right.length<.09:right=d.cross(Vector((0,1,0)))
        right.normalize();up=right.cross(d).normalized()
        width=rad[j] if isinstance(rad,list) else rad
        for k in range(loops):
            a=k*TAU/loops;v=Vector(p)+width*(cos(a)*right+sin(a)*up);verts.append(v);cols.append(col(c))
        if j:
            for k in range(loops):
                a=(j-1)*loops+k;b=(j-1)*loops+(k+1)%loops;faces.append((a,b,b+loops,a+loops))
    return mesh(name,verts,faces,cols,bone,material)
def stroke(name,controls,thickness,bone,c,material=None):
    steps=(len(controls)-1)*4+1
    tube(name,[cubic(controls,j/(steps-1)) for j in range(steps)],
        [thickness*(.13+.87*max(0,sin(pi*j/(steps-1)))**.45) for j in range(steps)],bone,c,material)
def jewel(name,x,y,z,rx,ry,depth,bone,color,star=False):
    sides=8 if star else 4
    points=[(x,y,z+depth),(x,y,z-depth*.43)]
    for i in range(sides):
        a=i*TAU/sides-pi/2;f=.36 if star and i%2 else 1
        points.append((x+rx*cos(a)*f,y+ry*sin(a)*f,z))
    facets=[];verts=[];colors=[]
    for i in range(sides):
        for k in (0,1):
            a,b=2+i,2+(i+1)%sides
            vv=(a,0,b) if k==0 else (a,b,1)
            tone=shade(col(color),rgb(0xfff5da) if i%3==0 else rgb(0x59365b),(.46 if i%3==0 else .18+.10*(i%3)) if k==0 else .34)
            base=len(verts);verts.extend(points[j] for j in vv);colors.extend([tone]*3);facets.append((base,base+1,base+2))
    mesh(name,verts,facets,colors,bone,METAL,False)
