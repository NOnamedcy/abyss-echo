"""从原画初建发束、衣片、四肢、法杖和动作骨架。换脸时跳过本模块。"""
import json
import math
import bpy
from mathutils import Matrix, Quaternion, Vector
from geometry import (HERE, S, TAU, sin, cos, pi, sat, mix, vec, rgb, shade, col, cubic,
                      profile, paint, fabric, hair_ink, patch, shell, ball, tube, stroke, jewel, mesh,
                      CLOTH, FACE, HAIR, METAL, GOLD, LIGHT, IVORY, PLUM, parts, board)

# 保留刘海原绑定形状的内侧支撑面。它不参与脸部求形或导出。
skull=[(24,2,7,-1),(31,34,37,-33),(47,63,60,-56),(73,82,77,-75),(103,90,83,-84),(130,93,83,-87),(151,92,80,-84),(169,88,77,-79),(186,81,79,-64),(200,65,77,-47),(210,46,72,-22),(216,25,65,11),(219,.15,52,51)]
def hair_support(x,y):
    rx,front,back=profile(skull,y);d=abs(x-214);u=d/max(.1,rx);center=(front+back)/2
    def gauss(cx,cy,wx,wy):return math.exp(-((d-cx)/wx)**2-((y-cy)/wy)**2)
    return center+.5*(front-back)*(max(0,1-u**2.45)**.425)+7*gauss(0,180,7.4,13)+7.3*gauss(0,184,6.3,4.8)+4.6*gauss(48,183,18,12)-4.6*gauss(36,164,15,10)
# 头发的横截面封闭。双马尾沿独立的内外轮廓放样，光泽随顶点走向烘入。
guides=json.loads((HERE/'hair-guides.json').read_text('utf-8'))
def cap_span(y):return profile([(20,.1,0,0),(25,30,29,-36),(42,62,52,-65),(66,86,71,-82),(94,99,83,-96),(122,101,87,-99),(151,98,85,-96),(182,87,76,-81),(208,60,60,-53),(221,12,25,-24)],y)
def cap(u,t):
    a=u*TAU;f=cos(a);end=mix(214,89,sat((f+.14)/.91));y=mix(20,end,t)
    rx,front,back=cap_span(y);crease=1+.012*sin(10*a+1.1*t)*sin(pi*t)
    x=214+sin(a)*rx*crease;z=(front+back)/2+f*(front-back)/2*crease
    if f>0 and y>=24:z=max(z,hair_support(x,y)+3.8)
    base=shade(rgb(0xcfb6df),rgb(0x9679ae),.17+.16*cos(12*a+t)*sin(pi*t))
    return x,y,z,hair_ink(x,y,z,f,fabric(x,y,f,base,'hair'))
patch('发髻 · 分缝与后脑',96,46,cap,'Head',HAIR,wrap=True)
for side in (-1,1):
    for k in range(6):
        path=[]
        for i in range(25):
            v=.012+.96*i/24
            y=mix(35+k*29,67+k*3.3,v**1.5);rx,front,back=cap_span(y)
            a=pi-side*math.asin(min(.995,v))
            # 按同一顶点轮廓求深度，让后脑发缝与外壳重合。
            end=mix(214,89,sat((cos(a)+.14)/.91));t=sat((y-20)/(end-20))
            x,yy,z,_=cap(a/TAU,t);path.append((x,yy,z-1.05))
        tube('后脑 · 弧形分缝',path,[.15+.82*sin(pi*i/24)**.60 for i in range(25)],'Head',0xb395c1,HAIR,5)
# 每束的侧视包络由三视图独立描出，二元组分别是前后中心和半厚。
side_curls=[
    [(-35,2),(-69,17),(-97,25),(-101,26),(-83,23),(-94,18),(-124,11),(-137,7),(-130,.2)],
    [(-35,2),(-54,26),(-75,42),(-78,43),(-59,36),(-78,39),(-110,34),(-120,28),(-104,26),(-78,17),(-81,11),(-99,4),(-114,.2)],
    [(-29,1),(-39,18),(-45,27),(-31,28),(-26,24),(-40,23),(-58,16),(-72,7),(-77,.2)],
    [(-58,1),(-71,14),(-79,17),(-76,14),(-58,9),(-48,5),(-52,.2)]]
def lock(name,rows,mirror=False,tail=False,wrap=False,layer=0):
    def sample(u,t):
        ax,ay,az,bx,by,bz,d=cubic(rows,t);a=u*TAU;v=(1-cos(a))*.5;f=sin(a)
        x=mix(ax,bx,v);y=mix(ay,by,v);z=mix(az,bz,v)/.00460
        if mirror:x=428-x
        if wrap:
            rx,front,back=cap_span(y);scalp=(front+back)/2+(front-back)/2*math.sqrt(max(0,1-((x-214)/max(1,rx))**2))
            skull_face=hair_support(x,y)+1.2 if y>32 else scalp
            support=mix(skull_face,max(scalp+1.1,skull_face+3.7),sat((134-y)/32))
            z=max(z,support+1.5)
        if tail:
            # 侧视图里的发尾向后绕过肩披。不同发束在内外弯的深度错开，侧面仍能看到卷曲的空隙。
            depth,half=cubic(side_curls[layer],t)
            z=depth+half*(f+.32*(v-.5)*sin(t*pi*2))
        else:z+=d/.00460*f*.91
        base=shade(rgb(0xe1cce9),rgb(0x9574a7),.17+.42*(1-abs(f))+.11*(1-cos(v*9+.6*t)))
        glint=math.exp(-((y-83-5*sin(v*6)-4*sin(x*.06))/8)**2)
        if tail:glint+=.72*math.exp(-((y-225-9*sin(v*4)-4*cos(x*.13))/9)**2)
        base=shade(base,rgb(0xffefff),min(.86,glint)*sat((abs(f)-.14)*1.5))
        base=hair_ink(x,y,z,f,fabric(x,y,f,base,'hair'))
        base=shade(base,rgb(0x745882),.41*(1-min(1,abs(f)*4)))
        return x,y,z,base
    bone=('Tail.R' if mirror else 'Tail.L') if tail else 'Head'
    obj=patch(name,40 if tail else 44,(len(rows)-1)*5,sample,bone,HAIR,wrap=True)
    return obj
for side in (False,True):
    lock('鬓发',guides['side'],side,wrap=True)
    lock('耳后细束',guides['front'][0],side)
    for i,t in enumerate(guides['tails']):lock('双马尾 · 卷束'+str(i+1),t,side,True,layer=i)
for x,rows in enumerate(guides['front'][1:]):lock('偏分刘海'+str(x+1),rows,wrap=True)
for side in (False,True):
    bone='Tail.R' if side else 'Tail.L'
    for i,rows in enumerate(guides['bows']):
        def bow(u,t):
            ax,ay,az,bx,by,bz=cubic(rows,t);a=TAU*u;v=(1-cos(a))*.5;f=sin(a)
            x=mix(ax,bx,v);x=428-x if side else x;y=mix(ay,by,v)
            z=mix(az,bz,v)/.0046-15+24*f*sin(pi*t)
            base=shade(rgb(IVORY),rgb(0xb799ae),.25*(1-abs(f))+.19*(1+sin(5*v+3*t)))
            return x,y,z,fabric(x,y,f,base,'silk')
        patch('蝴蝶结 · 折缎',32,30,bow,bone,CLOTH,wrap=True)
    ball('缎结',(306 if side else 122,67,-13),(8,8,18),bone,IVORY)
jewel('四芒金发夹',275,97,80,22,27,7,'Head',GOLD,True)

# 衬裙、裙褶和披风分别裁片，正面开衩、后领倒尖、卷边均保留厚度。
shell('脖颈',[(207,214,18,12,22),(222,214,16,16,13),(247,214,18,16,7)],'Chest',FACE,0xffdfcf)
shell('上衣 · 收腰',[(227,214,17,14,8),(237,214,36,24,3),(255,214,46,32,2),(274,214,42,32,3),
    (296,214,37,28,4),(315,214,43,32,5),(325,214,41,29,6)],'Chest',CLOTH,PLUM,64,
    lambda x,y,f,u,t:fabric(x,y,f,rgb(PLUM),'cloth'))
def skirt(u,t):
    a=u*TAU;angle=a*14+.28+.16*t;fold=.5+.5*math.tanh(2.35*sin(angle))
    r=mix(40,76,t)*(1+.073*t*(2*fold-1))
    x=214+r*sin(a);y=mix(300,391,t)+2.6*t*cos(angle);z=5+cos(a)*r*.72
    base=shade(rgb(0x84548e),rgb(0x48304f),.26+.46*(1-fold)+.13*t)
    return x,y,z,fabric(x,y,cos(a),base,'cloth')
patch('过膝上裙 · 十四道活褶',140,22,skirt,'Chest',CLOTH,wrap=True)
def flounce(u,t):
    a=u*TAU;wave=.5+.5*cos(19*a+.75*t)
    r=mix(64,75,t)+5*wave; x=214+r*sin(a);y=384+19*t-(1-wave)*4.3;z=5+cos(a)*r*.71
    return x,y,z,fabric(x,y,cos(a),shade(rgb(IVORY),rgb(0xcbadc6),.37*(1-wave)),'silk')
patch('衬裙 · 荷叶花边',128,9,flounce,'Chest',CLOTH,wrap=True)
def hem(name,path,width,bone,c):
    tube(name,path,width,bone,c,METAL,7)
for s in (-1,1):
    def tab(u,t):
        x=214+s*mix(mix(9,34,u),mix(30,53,u),t)
        y=290+t*(45+14*(1-abs(2*u-1)))
        z=31+18*t-6*u+3*sin(pi*u)
        return x,y,z,paint(x,y,shade(rgb(0x81588c),rgb(PLUM),u*.48),'cloth',.75)
    patch('双开襟 · 刺绣垂片',16,16,tab,'Chest',CLOTH,reverse=s>0)
    for u in (0,1):hem('衣襟包边',[tab(u,i/16)[:3] for i in range(17)],1.1,'Chest',LIGHT)
    hem('尖襟包边',[tab(i/18,1)[:3] for i in range(19)],1.45,'Chest',GOLD)
    p=tab(.5,.78);jewel('绣片菱纹',p[0],p[1],p[2]+.8,3.8,6,1.05,'Chest',LIGHT)
    for k in range(3):jewel('黄铜扣',214+s*(12+.7*k),274+10*k,35,2,2.4,1.4,'Chest',GOLD)
    stroke('胸前金线',[(214+s*27,253,27),(214+s*17,271,34),(214+s*9,292,34),(214+s*19,306,32)],1.6,'Chest',LIGHT,METAL)
shell('腰带',[(297,214,39,31,5),(299,214,41,33,5),(306,214,42,33,5),(308,214,39,30,5)],'Chest',CLOTH,0x573b58)
jewel('腰封星纹',214,322,48,8,10,2.3,'Chest',GOLD,True)
def cape(u,t,inside=False):
    a=mix(mix(.56,1.12,t),TAU-mix(.56,1.12,t),u);b=(1-cos(a))*.5
    tail=48*math.exp(-((abs(a-pi)-.99)/.35)**2);split=79*math.exp(-((a-pi)/.52)**2)
    wave=cos(a*7+.53*t);rx=mix(43,130,t**.83)+7*wave*t;rz=mix(24,76,t**.81)+9*wave*t
    if inside:rx-=2.2;rz-=2.8
    x=214+sin(a)*rx;y=243+t*(143+18*b+tail-split);z=-13+cos(a)*rz-10*t*b
    z+=b*b*(13+33*t)*(1-sat((y-315)/63))
    base=shade(rgb(0xb899c8 if not inside else 0x947396),rgb(0x6a527c),.14+.31*(1-wave)*.5+.17*(1-t))
    return x,y,z,fabric(x,y,cos(a),base,'cloth') if not inside else base
for inside in (True,False):patch('大披风 · '+('内衬' if inside else '外层'),84,20,lambda u,t:cape(u,t,inside),'Cape',CLOTH,reverse=inside)
hem('外披下缘', [cape(i/84,1)[:3] for i in range(85)],1.8,'Cape',GOLD)
for side in (0,1):hem('外披前襟',[cape(side,i/24)[:3] for i in range(25)],1.8,'Cape',LIGHT)
def mantle(u,t):
    a=mix(.52,TAU-.52,u);back=(1-cos(a))*.5
    rx=mix(27,82,t);rz=mix(18,61,t);x=214+sin(a)*rx
    y=231+t*(44+back*(12+30*max(0,1-abs(a-pi)/1.36)));z=-7+cos(a)*rz-4*back*t
    return x,y,z,fabric(x,y,cos(a),shade(rgb(0xb593c8),rgb(0x846094),.18*(1-t)),'cloth')
patch('短肩披 · 倒尖后领',76,13,mantle,'Chest',CLOTH)
hem('肩披黄铜滚边',[mantle(i/76,1)[:3] for i in range(77)],2.2,'Chest',LIGHT)
for u in (0,1):hem('肩披前缘',[mantle(u,i/16)[:3] for i in range(17)],1.45,'Chest',GOLD)
for s in (-1,1):
    def lapel(u,t):
        x=214+s*mix(mix(9,42,u),mix(5,10,u),t);y=mix(246+8*u,281-4*u,t)
        z=39+6*sin(pi*u)+t*1.6-12*u*(1-t);return x,y,z,paint(x,y,rgb(0xb58fc7),'cloth',.78)
    patch('披肩 · 前片',14,13,lapel,'Chest',CLOTH,reverse=s>0)
    hem('披肩刺绣',[lapel(1,i/16)[:3] for i in range(17)],1.6,'Chest',LIGHT)
jewel('背领菱扣',214,299,-67,6,12,2.3,'Chest',GOLD)
shell('立领',[(222,214,27,18,10),(226,214,31,24,6),(235,214,29,23,6),(239,214,23,17,7)],'Chest',CLOTH,0x4a304e)
shell('褶领内座',[(212,214,20,16,7),(218,214,24,19,7),(225,214,28,22,7),(230,214,25,19,7)],'Chest',CLOTH,0xdec2c9)
def ruff(u,t):
    a=u*TAU;f=cos(13*a+.6*t);r=mix(36,27,t)+3.4*f*(1-t);x=214+r*sin(a);y=220+12*t+2*f*(1-t)
    return x,y,9+r*.72*cos(a),fabric(x,y,cos(a),shade(rgb(IVORY),rgb(0xc4a7b7),.23*(1-f)),'silk')
patch('领口 · 立体车褶',100,8,ruff,'Chest',CLOTH,wrap=True)
jewel('胸针 · 四芒金托',214,259,45,22,23,6,'Chest',LIGHT,True)
jewel('胸针 · 碧玺',214,259,50,11,15,4.8,'Chest',0x49d5df)
hem('胸针 · 包镶棱框',[(214,243,52),(225.8,259,52),(214,275,52),(202.2,259,52),(214,243,52)],1.15,'Chest',LIGHT)
for side in (-1,1):
    hem('胸针 · 流苏',[(214+side*12,258,46),(214+side*23,254,40),(214+side*34,251,34)],1.25,'Chest',GOLD)
    jewel('胸针 · 侧芒',214+side*29,256,38,4,7,2,'Chest',GOLD,True)
def put_leg(x,s):
    side='.L' if s<0 else '.R';bn='Leg'+side
    shell('大腿'+side,[(391,x,17,16,2),(401,x,22,21,1),(426,x,19,19,2),(451,x,15,15,3),(458,x,13,14,3)],bn,FACE,0xffdccf,42,
        lambda x,y,f,u,t:paint(x,y,rgb(0xffddcf),'skin',.83*max(0,f)))
    shell('长袜'+side,[(440,x,16,16,2),(445,x,17,17,2),(461,x,19,18,3),(478,x,18,16,2),(501,x,14,14,1),(511,x,13,13,1)],bn,CLOTH,IVORY,46,
          lambda x,y,f,u,t:fabric(x,y,f,rgb(0xffefea),'silk'))
    hem('袜口刺绣'+side,[(x+17*sin(i*TAU/48),445+3*cos(4*i*TAU/48),2+16*cos(i*TAU/48)) for i in range(49)],.8,bn,GOLD)
    def leather(x,y,f,u,t):return fabric(x,y,f,shade(rgb(0x684774),rgb(0x432e50),.16+.17*cos(u*TAU)),'cloth')
    shell('皮靴 · 鞋楦'+side,[(491,x,16,14,0),(494,x,20,17,0),(510,x,19,17,1),(525,x,17,16,1),
      (534,x,19,22,5),(541,x,21,30,12),(548,x,23,36,15),(555,x,23,37,15),(558,x,22,36,15)],bn,CLOTH,PLUM,46,leather)
    shell('皮靴 · 鞋底'+side,[(552,x,22,35,15),(554,x,23,37.5,15),(561,x,23,37.5,15),(563,x,21,36,15)],bn,CLOTH,0x45334d,40)
    shell('皮靴 · 皮带'+side,[(502,x,20,18,2),(505,x,21,19,2),(515,x,20,19,2),(518,x,19,17,1)],bn,CLOTH,0x69466e,38)
    bx=x+s*15
    path=[(bx+s*v,yy,16-v*.49) for v,yy in [(-5,505),(5,505),(6,507),(6,517),(4,519),(-5,519),(-6,517),(-6,507),(-5,505)]]
    hem('黄铜方鞋扣'+side,path,1.7,bn,LIGHT)
    stroke('靴面压缝'+side,[(x+s*9,526,14),(x+s*6,534,23),(x,541,31)],1.0,bn,0x9f7399)
for s in (-1,1):put_leg(214+s*29,s)
# 肩、肘、腕在同一条袖管内渐变加权，弯臂时褶皱会随手臂共同变形。
for s in (-1,1):
    side='.L' if s<0 else '.R';upper='Arm'+side;fore='Fore'+side;hand='Hand'+side
    def sleeve_weights(p):
        f=sat((p[1]-303)/19)
        return [(upper,1-f),(fore,f)]
    def sleeve(u,t):
        a=u*TAU;y=mix(268,344,t);cx=214+s*mix(44,82,t);wave=(1+cos(7*a+.9*t))*.5
        r=9+17.6*sin(pi*t)**.80+4.0*wave*sin(pi*t)
        x=cx+sin(a)*r;z=11+17*t+cos(a)*r*.87
        return x,y,z,fabric(x,y,cos(a),shade(rgb(IVORY),rgb(0xc8adba),.35*(1-wave)*sin(pi*t)),'silk')
    patch('灯笼袖'+side,54,30,sleeve,sleeve_weights,CLOTH,wrap=True)
    wr=214+s*83
    shell('袖箍'+side,[(336,wr-s*3,12,12,27),(340,wr-s*2,13,13,27),(345,wr,12,12,27)],fore,METAL,GOLD,32)
    def cuff(u,t):
        a=u*TAU;r=11+5*t+t*1.8*cos(7*a);x=wr+s*4*t+r*sin(a);y=342+15*t+2*cos(7*a)*t
        return x,y,28+r*.85*cos(a),fabric(x,y,cos(a),rgb(IVORY),'silk')
    patch('外翻袖口'+side,42,9,cuff,fore,CLOTH,wrap=True)
    px=214+s*91
    ball('掌心'+side,(px,363,28),(9,13,7),hand,0xffdaca,FACE,-s*.24)
    for k in range(4):
        dx=(k-1.5)*3.3;length=[12,15,14,10][k]
        control=[(px+dx,367,30),(px+dx+s*3,373,32),(px+dx+s*(4+k),367+length,32),(px+dx+s*(5+k),369+length,31)]
        tube('手指'+side+str(k),[cubic(control,i/9) for i in range(10)],[2.3,2.4,2.45,2.4,2.25,2.15,2.0,1.8,1.5,.65],hand,0xffddcf,FACE)
    stroke('拇指'+side,[(px-s*6,360,29),(px-s*10,366,33),(px-s*12,372,32)],3.4,hand,0xffd9c9,FACE)
# 法杖有独立骨骼。晶核双锥、铜环与四颗芒星保留各自的截面。
PIV=Vector((214,305,56));AX=Vector((.72,-.68,.12)).normalized();AC=Vector((-AX.y,AX.x,0)).normalized();AN=AX.cross(AC).normalized()
def wand(x,y,z):return tuple(PIV+AC*x+AX*y+AN*z)
def wand_profile(rows,name,c):
    def p(u,t):
        length,r=cubic(rows,t);a=u*TAU;return (*wand(cos(a)*r,length,sin(a)*r),c)
    patch(name,24,(len(rows)-1)*3,p,'Wand',METAL,wrap=True)
wand_profile([(-133,.1),(-127,5),(-117,5),(-110,3.2),(93,3.3),(101,5),(108,4)],'杖杆 · 紫檀',0x684574)
for i in [-119,-111,-28,92,98,105]:wand_profile([(i-1.8,4.6),(i-.7,5.5),(i+.7,5.5),(i+1.8,4.6)],'法杖铜箍',GOLD)
tube('杖冠 · 黄铜环',[wand(cos(i*TAU/64)*26,133+sin(i*TAU/64)*26,0) for i in range(65)],2.15,'Wand',LIGHT,METAL,8)
def staff_gem(name,ox,oy,rx,ry,depth,c):
    p0=wand(ox,oy,depth);p1=wand(ox,oy,-depth)
    ring=[wand(ox+rx*cos(i*pi/2),oy+ry*sin(i*pi/2),0) for i in range(4)]
    pts=[];faces=[];cs=[]
    for i in range(4):
        for j,p in enumerate([p0,p1]):
            tri=[p,ring[i],ring[(i+1)%4]];base=len(pts)
            pts+=tri;faces.append((base,base+1,base+2) if j else (base,base+2,base+1))
            cs+=[shade(rgb(c),rgb(0xf2ffe9 if (i+j)%3==0 else 0x456280),.39 if (i+j)%3==0 else .23)]*3
    mesh(name,pts,faces,cs,'Wand',METAL,False)
staff_gem('杖冠 · 浮空碧晶',0,133,13,23,11,0x4cd9e0)
for x,y in [(26,133),(-26,133),(0,159),(0,107)]:staff_gem('杖冠 · 四向金芒',x,y,4.1,8.7,3.6,LIGHT)
staff_gem('杖尾 · 青晶',0,-135,5.8,9,5.6,0x56cbd6)

# 骨架采用原画站姿作绑定姿态，法杖的两个握点和出光点随杖骨一同移动。
skeleton=bpy.data.armatures.new('星屑女法师骨架')
rig=bpy.data.objects.new('Stardust',skeleton);bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
def bone(name,a,b,parent=None,deform=True):
    e=skeleton.edit_bones.new(name);e.head=vec(a);e.tail=vec(b);e.use_deform=deform
    if parent:e.parent=skeleton.edit_bones[parent]
bone('Root',(214,545,0),(214,397,0),None,False)
bone('Chest',(214,384,0),(214,244,0),'Root')
bone('Head',(214,227,0),(214,56,0),'Chest')
bone('Cape',(214,243,-24),(214,407,-42),'Chest')
bone('Wand',PIV,wand(0,70,0),'Chest')
for key,offset in [('GripLow',-29),('GripHigh',28),('Muzzle',141)]:
    bone(key,wand(0,offset,0),wand(0,offset+5,0),'Wand',False)
for s in (-1,1):
    side='.L' if s<0 else '.R'
    bone('Tail'+side,(214+s*94,69,-26),(214+s*132,229,-25),'Head')
    shoulder=(214+s*43,268,14);elbow=(214+s*68,310,19);wrist=(214+s*87,354,28)
    bone('Arm'+side,shoulder,elbow,'Chest');bone('Fore'+side,elbow,wrist,'Arm'+side)
    bone('Hand'+side,wrist,(214+s*98,385,31),'Fore'+side)
    bone('Leg'+side,(214+s*29,394,0),(214+s*29,548,3),'Root')
bpy.ops.object.mode_set(mode='OBJECT');rig.show_in_front=True
for obj in parts:
    obj.parent=rig
    mod=obj.modifiers.new('骨骼变形','ARMATURE');mod.object=rig
rest={b.name:b.matrix_local.copy() for b in skeleton.bones}
def set_transform(name,q,pt=None):
    r=rest[name];pb=rig.pose.bones[name]
    pb.matrix=Matrix.Translation(pt if pt is not None else r.translation)@q.to_matrix().to_4x4()
    bpy.context.view_layer.update()
def align(name,start,end):
    direction=(skeleton.bones[name].tail_local-skeleton.bones[name].head_local).normalized()
    quat=direction.rotation_difference((end-start).normalized())@rest[name].to_quaternion()
    set_transform(name,quat,start)
def rest_pos(name):return rest[name].translation.copy()
def pose(kind):
    for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    if kind=='Rest':return
    center,angles={
      'Hold':((215,306,60),(-.08,.04,-.05)), 'Lift':((219,278,60),(-.27,-.38,.23)),
      'Strike':((213,302,91),(.29,.38,-.82)), 'Sweep':((202,292,74),(.06,.66,-.56))
    }[kind]
    pivot=vec(center);rot=Quaternion((0,0,1),angles[2])@Quaternion((0,1,0),angles[1])@Quaternion((1,0,0),angles[0])
    set_transform('Wand',rot@rest['Wand'].to_quaternion(),pivot)
    for s in (-1,1):
        side='.L' if s<0 else '.R';upper='Arm'+side;fore='Fore'+side;hand='Hand'+side
        a=rest_pos(upper);target=pivot+rot@(rest_pos('GripLow' if s<0 else 'GripHigh')-rest_pos('Wand'))
        # 让掌心（腕骨尾端之前）贴住杖杆，肘部沿角色两侧自然弯曲。
        wrist=target-vec_offset((s*3,6,1))
        l1=(rest_pos(fore)-a).length;l2=(rest_pos(hand)-rest_pos(fore)).length
        delta=wrist-a;d=min(l1+l2-.0001,max(abs(l1-l2)+.0001,delta.length));axis=delta.normalized()
        reach=(d*d+l1*l1-l2*l2)/(2*d)
        bend=vec_offset((s*18,32,-3));bend=(bend-axis*axis.dot(bend)).normalized()
        elbow=a+axis*reach+bend*math.sqrt(max(0,l1*l1-reach*reach));wrist=a+axis*d
        align(upper,a,elbow);align(fore,elbow,wrist)
        palm=vec_offset((s*4,10,9));align(hand,wrist,wrist+palm)
def vec_offset(p):return Vector((p[0]*S,-p[2]*S,-p[1]*S))
rig.animation_data_create()
clips=[]
def animate(name,sequence):
    action=bpy.data.actions.new(name);rig.animation_data.action=action;previous={}
    for frame,kind in sequence:
        bpy.context.scene.frame_set(frame);pose(kind)
        for pb in rig.pose.bones:
            if not pb.name.startswith(('Wand','Arm','Fore','Hand')):continue
            q=pb.rotation_quaternion
            if pb.name in previous and q.dot(previous[pb.name])<0:q.negate()
            previous[pb.name]=q.copy()
            for field in ('location','rotation_quaternion','scale'):pb.keyframe_insert(field,frame=frame,group=pb.name)
    rig.animation_data.action=None
    track=rig.animation_data.nla_tracks.new();track.name=name;track.strips.new(name,1,action);track.mute=True
    clips.append(name)
for kind in ('Hold','Lift','Strike','Sweep'):animate('Pose_'+kind,[(1,'Rest'),(12,kind),(23,'Rest')])
animate('Cast',[(1,'Hold'),(7,'Lift'),(10,'Strike'),(16,'Sweep'),(24,'Hold')])
pose('Rest');bpy.context.scene.frame_set(1)
# 原画参考留在工程内，模型本身使用每件物体自己的色彩数据。
reference=bpy.data.objects.new('原画 · 三视图',None);bpy.context.collection.objects.link(reference)
reference.empty_display_type='IMAGE';reference.data=board;reference.empty_display_size=1.9
reference.rotation_euler=(pi/2,0,0);reference.location=(1.38,.72,.53);reference.hide_render=True
bpy.context.scene.render.fps=24;bpy.context.scene.frame_end=24
bpy.context.scene.view_settings.view_transform='Standard'
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.shading.color_type='VERTEX'
        area.spaces.active.region_3d.view_distance=2.15
        area.spaces.active.region_3d.view_location=(0,0,.49)
        area.spaces.active.region_3d.view_rotation=Quaternion((1,0,0),pi/2)
for o in bpy.context.selected_objects:o.select_set(False)
rig.select_set(True);bpy.context.view_layer.objects.active=rig
