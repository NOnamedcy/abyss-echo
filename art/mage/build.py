"""在 Blender 4.5 中分别制作面部、装配现有角色，并导出原生骨骼 GLB。"""
import base64
import gzip
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import geometry
import face

args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
out = Path(next((a for a in args if not a.startswith('--')),HERE/'导出')).resolve()
out.mkdir(parents=True,exist_ok=True)
battle = '--battle' in args
name = '星屑女法师' + ('-战斗' if battle else '')
character = out/(name+'.blend')
face_file = out/(name+'-面部.blend')


def studio_view(center, distance):
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.shading.color_type='VERTEX'
            view.region_3d.view_perspective='ORTHO'
            view.region_3d.view_location=center
            view.region_3d.view_distance=distance
            view.region_3d.view_rotation=Quaternion((1,0,0),geometry.pi/2)


def save_face():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    geometry.initialize(battle)
    group=face.create()
    ref=bpy.data.objects.new('原画 · 正面五官',None)
    bpy.context.scene.collection.objects.link(ref)
    ref.empty_display_type='IMAGE'
    ref.data=bpy.data.images['正面五官.png']
    ref.empty_display_size=(280*1140/1536)*geometry.S
    ref.rotation_euler=(geometry.pi/2,0,0)
    ref.location=(.44,.055,.737)
    ref.hide_render=True
    bpy.context.scene.view_settings.view_transform='Standard'
    studio_view((0,-.055,.755),.64)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(face_file),compress=True)
    print('独立脸模',len(group.objects),'个网格',flush=True)


def is_face(obj):
    if obj.type!='MESH': return False
    if obj.get('角色部件')=='面部': return True
    # 兼容首次替换之前的工程，头发和颈部也有蒙皮，因此同时核对材质与骨骼。
    return bool(obj.vertex_groups.get('Head') and obj.data.materials and
                obj.data.materials[0].name=='肤色与琉璃瞳')


def install_face(rig):
    for obj in list(bpy.context.scene.objects):
        if is_face(obj):
            data=obj.data
            bpy.data.objects.remove(obj,do_unlink=True)
            if not data.users: bpy.data.meshes.remove(data)
        elif obj.type=='MESH':
            face.fit_face_frame(obj)
    old=bpy.data.collections.get(face.COLLECTION)
    if old: bpy.data.collections.remove(old)
    with bpy.data.libraries.load(str(face_file),link=False) as (source,selected):
        if face.COLLECTION not in source.collections: raise ValueError('文件中缺少面部集合')
        selected.collections=[face.COLLECTION]
    group=selected.collections[0]
    bpy.context.scene.collection.children.link(group)
    skin=bpy.data.materials.get('肤色与琉璃瞳')
    for obj in group.objects:
        if skin: obj.data.materials[0]=skin
        if not obj.vertex_groups.get('Head'): raise ValueError(obj.name+' 缺少头骨权重')
        obj.parent=rig
        modifier=obj.modifiers.new('骨骼变形','ARMATURE')
        modifier.object=rig
    return list(group.objects)


def export_game(rig,parts):
    # 编辑源文件保留每个零件。游戏版保留可单独选取的脸、身体和武器。
    groups={'StardustFace':[], 'StardustBody':[], 'StardustStaff':[]}
    for item in parts:
        key='StardustFace' if is_face(item) else ('StardustStaff' if item.vertex_groups.get('Wand') else 'StardustBody')
        groups[key].append(item)
    for key,selection in groups.items():
        if not selection: raise ValueError('缺少导出部件 '+key)
        bpy.ops.object.select_all(action='DESELECT')
        for item in selection: item.select_set(True)
        bpy.context.view_layer.objects.active=selection[0]
        bpy.ops.object.join()
        joined=bpy.context.object
        joined.name=key
        joined.data.name=key
    bpy.ops.object.select_all(action='DESELECT')
    for key in groups: bpy.data.objects[key].select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    for track in rig.animation_data.nla_tracks: track.mute=False
    file=out/(name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(file),export_format='GLB',use_selection=True,
        export_animations=True,export_animation_mode='NLA_TRACKS',export_force_sampling=True,
        export_def_bones=False,export_skins=True,export_yup=True,export_cameras=False,
        export_lights=False,export_texcoords=False,export_vertex_color='ACTIVE',
        export_all_vertex_colors=False,export_unused_images=False)
    payload=base64.b64encode(gzip.compress(file.read_bytes(),compresslevel=9,mtime=0)).decode('ascii')
    variable='stardustBattleGLB' if battle else 'stardustStudioGLB'
    script=HERE.parent.parent/('mage-battle.js' if battle else 'mage-asset.js')
    script.write_text('/* 从 Blender 导出的游戏角色。 */\nconst '+variable+'="'+payload+'";\n','utf-8',newline='\n')


def assemble():
    if character.exists() and '--full' not in args:
        bpy.ops.wm.open_mainfile(filepath=str(character))
        rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    else:
        if '--assemble' in args or '--face-only' in args:
            raise SystemExit('请将现有的 '+character.name+' 与独立脸模放在同一导出目录。')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        geometry.initialize(battle)
        import body
        rig=body.rig
    installed=install_face(rig)
    parts=[o for o in bpy.context.scene.objects if o.type=='MESH']
    bpy.context.preferences.filepaths.save_version=0
    studio_view((0,0,.49),2.15)
    bpy.ops.wm.save_as_mainfile(filepath=str(character),compress=True)
    print('已装配',len(installed),'个面部网格，其余角色网格',len(parts)-len(installed),flush=True)
    export_game(rig,parts)


if '--assemble' not in args: save_face()
if '--face' not in args: assemble()
