"""按原画正视图描线和侧视图截面制作独立脸模，所有坐标均为画板像素。"""
import json
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import geometry as g


GUIDES = json.loads((g.HERE / 'face-guides.json').read_text('utf-8'))
MID = GUIDES['正面中线']
DEPTH_ZERO = GUIDES['侧面深度零点']
SKIN = g.rgb(0xffe4df)
EYELINER = 0x352038
COLLECTION = '星屑 · 面部'


def bell(value, center, radius):
    return math.exp(-((value-center)/radius)**2)


def smooth_curve(rows, y):
    # 非均匀采样的保形三次插值，在轮廓拐点两侧保持同一切线。
    i=next((j for j in range(len(rows)-1) if y<=rows[j+1][0]),len(rows)-2)
    left,right=rows[i:i+2]
    span=right[0]-left[0]
    t=g.sat((y-left[0])/span)
    def tangent(j,k):
        low=max(0,j-1)
        high=min(len(rows)-1,j+1)
        a=(rows[j][k]-rows[low][k])/(rows[j][0]-rows[low][0]) if low!=j else None
        b=(rows[high][k]-rows[j][k])/(rows[high][0]-rows[j][0]) if high!=j else None
        if a is None:return b
        if b is None:return a
        return 2*a*b/(a+b) if a*b>0 else 0
    return tuple((2*t**3-3*t*t+1)*left[k]+(t**3-2*t*t+t)*span*tangent(i,k)
                 +(-2*t**3+3*t*t)*right[k]+(t**3-t*t)*span*tangent(i+1,k) for k in range(1,len(left)))


NOSE_BASE = [[24,570],[47,624],[104,648],[135,653],[150,651.5],[166,648.6],[178,646.1],
             [188,645.4],[198,642.6],[205,641.9],[211,639.4],[214.7,634.3],[216.7,626.5]]


def skull_depth(x, y):
    width, = smooth_curve(GUIDES['正面头围'], y)
    front, back = smooth_curve(GUIDES['侧面轮廓'], y)
    base_front, = smooth_curve(NOSE_BASE,y)
    relief = max(0,front-base_front) if y>130 else 0
    plain = front-relief
    d = abs(x-MID)
    v = min(1, d/width)
    # 下颌和颧部共享连续且圆润的截面。中央的鼻软骨独立隆起，鼻尖高度不会传到整排面颊。
    radius = (plain-back)*.5
    section = .68*v**1.57 + .32*(1-math.sqrt(max(0,1-v*v)))
    cheek = 2.45*bell(d,46,18)*bell(y,185,13) - 1.85*bell(d,36,16)*bell(y,163.5,10)
    nose_width = 7.0 + 4.5*bell(y,198,9)
    return plain-DEPTH_ZERO-radius*section+cheek+relief*bell(d,0,nose_width)


class ReferenceColors:
    def __init__(self):
        image = bpy.data.images.load(str(g.HERE/'正面五官.png'), check_existing=True)
        image.pack()
        image.use_fake_user = True
        self.image = image
        w, h = image.size
        data = np.empty(w*h*4, 'f')
        image.pixels.foreach_get(data)
        self.pixels = data.reshape(h,w,4)[::-1,:,:3]

    def sample(self, x, y):
        # 这是 1536 宽原稿在 (150,140) 处的无损裁切；先映回像素中心再插值。
        tx = (x+.5)*1536/1140-150.5
        ty = (y+.5)*1536/1140-140.5
        h, w = self.pixels.shape[:2]
        tx, ty = min(w-1.001,max(0,tx)), min(h-1.001,max(0,ty))
        ix, iy = int(tx), int(ty)
        a = self.pixels[iy,ix]*(1-tx+ix) + self.pixels[iy,ix+1]*(tx-ix)
        b = self.pixels[iy+1,ix]*(1-tx+ix) + self.pixels[iy+1,ix+1]*(tx-ix)
        return tuple(a*(1-ty+iy)+b*(ty-iy))


def cranium(ref):
    def surface(u, t):
        y = g.mix(24, 216.7, 1-(1-t)**1.38)
        width, = smooth_curve(GUIDES['正面头围'], y)
        front, back = smooth_curve(GUIDES['侧面轮廓'], y)
        angle = u*g.TAU
        f = math.cos(angle)
        x = MID + width*math.sin(angle)
        half = (front-back)/2
        z = skull_depth(x,y) if f >= 0 else front-DEPTH_ZERO-half + f*half
        blush = bell(abs(x-MID),45,22)*bell(y,187,12)*max(0,f)
        color = g.shade(SKIN,g.rgb(0xf7aebc),.34*blush)
        if f > 0 and blush>.035:
            ink = ref.sample(x,y)
            r,green,b = ink
            if r > .92 and .055 < r-green < .22 and green >= b-.012:
                color = g.shade(color,ink,.64*blush)
        return x,y,z,color
    g.patch('面部 · 额颧、鼻梁、鼻尖与下颌',144,108,surface,'Head',g.FACE,wrap=True)


def solid_lash(name, outline, surface_z):
    # 前盖随眼球弯曲，每个轮廓边都有侧壁；翻到侧面仍有睫根厚度。
    polygon = [Vector((x,y,0)) for x,y in outline]
    indices = {tuple(v):i for i,v in enumerate(polygon)}
    n = len(polygon)
    coords = [(x,y,surface_z(x,y)+lift) for lift in (.92,-.25) for x,y in outline]
    tris = []
    for tri in tessellate_polygon([polygon]):
        a,b,c = [v if isinstance(v,int) else indices[tuple(v)] for v in tri]
        dx,dy = polygon[b].x-polygon[a].x, polygon[b].y-polygon[a].y
        if dx*(polygon[c].y-polygon[a].y) > dy*(polygon[c].x-polygon[a].x):
            b,c = c,b
        tris.extend([(a,b,c),(c+n,b+n,a+n)])
    for i in range(n):
        j = (i+1)%n
        tris.append((i,j,j+n,i+n))
    colors = [g.rgb(EYELINER)]*n + [g.rgb(0x593249)]*n
    g.mesh(name,coords,tris,colors,'Head',g.FACE,False)


def make_eye(side, ref):
    eye = GUIDES[side+'眼']
    rows = sorted(eye['眼睑'])
    xmin, xmax = rows[0][0], rows[-1][0]
    def ball_z(x,y):
        top,bottom = g.profile(rows,x)
        t = g.sat((y-top)/max(.12,bottom-top))
        u = g.sat((x-xmin)/(xmax-xmin))
        return skull_depth(x,y)+.90+4.5*math.sin(math.pi*u)**.65*math.sin(math.pi*t)**.70

    def sclera(u,t):
        x = g.mix(xmin,xmax,u)
        top,bottom = g.profile(rows,x)
        y = g.mix(top,bottom,t)
        return x,y,ball_z(x,y),g.shade(g.rgb(0xfff9f5),g.rgb(0xac88ac),.37*(1-t)**2.5)
    g.patch(side+'眼 · 巩膜',48,19,sclera,'Head',g.FACE)
    cx,cy,rx,ry = eye['虹膜']
    def lens_z(x,y):
        r2 = ((x-cx)/rx)**2 + ((y-cy)/ry)**2
        return ball_z(x,y)+.4+1.45*max(0,1-r2)
    def iris(u,t):
        nx = g.mix(-.999,.999,u)
        x = cx+rx*nx
        h = ry*math.sqrt(1-nx**2)
        top,bottom = g.profile(rows,x)
        y = g.mix(max(top+.1,cy-h),min(bottom-.14,cy+h),t)
        return x,y,lens_z(x,y),ref.sample(x,y)
    g.patch(side+'眼 · 琉璃虹膜',54,43,iris,'Head',g.FACE)

    def inset(name, ellipse, height, tint=None):
        px,py,ax,ay = ellipse
        def shape(u,t):
            a = u*g.TAU
            x = px+ax*t*math.cos(a)
            y = py+ay*t*math.sin(a)
            color = ref.sample(x,y)
            if tint: color = g.shade(color,g.rgb(tint),.30*(1-t*t))
            return x,y,lens_z(x,y)+.08+height*(1-t*t),color
        g.patch(side+'眼 · '+name,36,10,shape,'Head',g.FACE,reverse=True,wrap=True)
    inset('瞳孔',eye['瞳孔'],.24)
    inset('高光',eye['眼神光'],.38,0xfffafb)
    outline = GUIDES['右眼']['睫毛']
    if side=='左': outline = [(431.8-x,y+.55) for x,y in outline]
    solid_lash(side+'眼 · 上睫缘和外眼角',outline,lambda x,y:ball_z(x,y)+.78)

    for name,pts,rad,tint in [('眉弓',eye['眉弓'],1.56,0x725268),('重睑',eye['重睑'],.73,0xc89098)]:
        g.stroke(side+'眼 · '+name,[(x,y,skull_depth(x,y)+.8) for x,y in pts],rad,'Head',tint,g.FACE)
    # 原稿只在虹膜的外下缘收一小截线，眼白的下缘融入面颊。
    out = 1 if side=='右' else -1
    pts = [(cx+out*rx*.90,cy+ry*.50),(cx+out*rx*.71,cy+ry*.75),(cx+out*rx*.36,cy+ry*.92)]
    g.stroke(side+'眼 · 下睑收笔',[(x,y,lens_z(x,y)+.13) for x,y in pts],.49,'Head',0x89678b,g.FACE)


def make_lips():
    seam = GUIDES['唇缝']
    xmin,xmax = seam[0][0],seam[-1][0]
    for upper in (True,False):
        def lip(u,t):
            x = g.mix(xmin,xmax,u)
            mid, = g.profile(seam,x)
            arc = math.sin(math.pi*u)**.65
            y = mid+(-1 if upper else 1)*arc*t*(1.28 if upper else 2.1)
            lift = arc*(.28+.91*math.sin((.21+.79*t)*math.pi))*(1-t)
            color = g.shade(g.rgb(0xe4a7ad) if upper else g.rgb(0xf8c6c5),SKIN,t**.7)
            return x,y,skull_depth(x,y)+lift+.06,color
        g.patch('唇部 · '+('上唇' if upper else '下唇'),42,9,lip,'Head',g.FACE,reverse=upper)
    for start,end in [(xmin,215.2),(217.0,xmax)]:
        pts = []
        for i in range(16):
            x = g.mix(start,end,i/15)
            y, = g.profile(seam,x)
            pts.append((x,y,skull_depth(x,y)+1.12))
        radii = [.10+.46*(math.sin(math.pi*i/15)**.62) for i in range(16)]
        g.tube('唇部 · 微笑线',pts,radii,'Head',0xbb8283,g.FACE)


def make_ear(side, sign):
    def surface(u,t):
        a=u*g.TAU
        depth=-5.5+13.4*t*math.cos(a)-1.9*t*math.sin(a)
        y=168.6+18.6*t*math.sin(a)
        rim=6.6*bell(t,.80,.155)
        x=214+sign*(95.7+rim+.8*math.cos(a)-2.4*t**5)
        color=g.shade(g.rgb(0xe5a9aa),g.rgb(0xffddc9),min(1,.27*t+.76*bell(t,.82,.24)))
        return x,y,depth,color
    g.patch(side+'耳 · 耳甲与外轮',48,20,surface,'Head',g.FACE,reverse=sign<0,wrap=True)
    g.ball(side+'耳 · 耳根',(214+sign*87.7,168.7,-5.5),(8.5,17.8,12.4),'Head',0xf4c6b8,g.FACE)
    path=[(214+sign*(x+10.2),y,z) for x,y,z in [(87,178,1),(88.6,173,-.4),(88.8,167,-4.4),(89.6,162.6,-2.6),(89.4,160.2,.9)]]
    g.stroke(side+'耳 · 对耳轮',path,1.36,'Head',0xf4c0b7,g.FACE)


def fit_face_frame(obj):
    # 正面发型已经对齐。只改遮住侧视外眼角的两束鬓发和一片偏分刘海的前后深度。
    name=obj.name.split('.')[0]
    if name not in ('鬓发','偏分刘海3'):return
    base=obj.data.attributes.get('原始发束深度')
    if base is None:
        base=obj.data.attributes.new('原始发束深度','FLOAT','POINT')
        base.data.foreach_set('value',np.array([v.co.y for v in obj.data.vertices],'f'))
    for v,b in zip(obj.data.vertices,base.data):
        x=214+v.co.x/g.S
        y=564-v.co.z/g.S
        z=-b.value/g.S
        if name=='鬓发':
            shift=25.4*bell(y,171.5,39)
        else:
            shift=22*bell(y,150,20)*bell(x,133,33)
        taper=g.sat((y-90)/19)*g.sat((228-y)/24)
        original=z
        z -= shift*taper*taper*(3-2*taper)
        if 137<y<207 and name=='鬓发':
            depth=skull_depth(x,y)
            if original>depth+1.1: z=max(z,depth+1.1)
        v.co.y=-z*g.S
    obj.data.update()


def create():
    ref = ReferenceColors()
    cranium(ref)
    for side,s in [('左',-1),('右',1)]:
        make_eye(side,ref)
        make_ear(side,s)
    make_lips()
    collection = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(collection)
    for obj in g.parts:
        for owner in list(obj.users_collection): owner.objects.unlink(obj)
        collection.objects.link(obj)
        obj['角色部件']='面部'
    collection['安装骨骼']='Head'
    return collection
