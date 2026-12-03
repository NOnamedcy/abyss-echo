/* 模型来自 Blender 的 GLB。这里解包、实例化骨架，并混合已制作的姿态。 */
const mageLibraries={};
let studioDownload;
async function loadMageAsset(quality='battle') {
  if(mageLibraries[quality])return;
  if(quality==='studio' && typeof stardustStudioGLB==='undefined'){
    studioDownload??=new Promise((resolve,reject)=>{
      const script=document.createElement('script');script.src='mage-asset.js';
      script.onload=resolve;script.onerror=()=>{studioDownload=null;script.remove();reject(new Error('鉴赏模型下载失败'));};
      document.head.append(script);
    });
    await studioDownload;
  }
  const encoded=quality==='battle'?stardustBattleGLB:stardustStudioGLB;
  const raw=atob(encoded),bytes=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
  const glb=AbyssGLTF.gunzipSync(bytes);
  const asset=await new AbyssGLTF.GLTFLoader().parseAsync(glb.buffer.slice(glb.byteOffset,glb.byteOffset+glb.byteLength),'');
  const clips=Object.fromEntries(asset.animations.map(clip=>[clip.name,clip]));
  for(const pose of ['Hold','Lift','Strike','Sweep']) {
    if(!clips['Pose_'+pose])throw new Error('模型缺少施法姿态 '+pose);
  }
  // 顶点色在 Blender 按材质分别绘制。保留几何法线的转折和金属高光。
  const materials=new Set();
  asset.scene.traverse(part=>{
    if(!part.isMesh)return;
    part.frustumCulled=false;
    materials.add(part.material);
  });
  for(const material of materials){
    const metal=material.metalness>.1;
    const skin=material.name.startsWith('肤色与琉璃瞳');
    material.toneMapped=false;
    material.onBeforeCompile=shader=>{
      shader.fragmentShader=shader.fragmentShader.replace('#include <output_fragment>',`
        vec3 keyDir=normalize(vec3(-.42,.65,.63));
        #if NUM_DIR_LIGHTS > 0
          keyDir=directionalLights[0].direction;
        #endif
        float l=dot(normal,keyDir);
        float shade=${skin?'.91+.06*smoothstep(-.48,.14,l)+.03*smoothstep(.03,.76,l)':'.76+.13*smoothstep(-.30,.02,l)+.11*smoothstep(-.01,.57,l)'};
        float grazing=abs(dot(normal,normalize(vViewPosition)));
        float rim=1.-smoothstep(.004,.066+min(.12,.65*fwidth(grazing)),grazing);
        outgoingLight=diffuseColor.rgb*mix(vec3(.89,.81,.95),vec3(1.),shade)*shade;
        outgoingLight*=mix(vec3(1.),vec3(.39,.30,.47),rim*${skin?'.38':'.83'});
        `+(metal?'outgoingLight+=vec3(.13,.10,.065)*pow(max(0.,dot(normal,normalize(keyDir+normalize(vViewPosition)))),27.);':'')+`
        #include <output_fragment>`);
    };
    material.customProgramCacheKey=()=>metal?'星屑金属':skin?'肤色与琉璃瞳':'星屑绘色';
  }
  mageLibraries[quality]={scene:asset.scene,clips};
}
function newSculptedMage(quality='studio'){
  const mageLibrary=mageLibraries[quality]||mageLibraries.battle;
  const model=AbyssGLTF.clone(mageLibrary.scene);
  const nodes=new Map();
  model.traverse(o=>{nodes.set(o.userData.name||o.name,o);nodes.set(o.name,o);});
  const bone=n=>nodes.get(n)||nodes.get(n.replaceAll('.',''));
  const staff=bone('StardustStaff'), muzzle=bone('Muzzle'), wand=bone('Wand');
  const rig={muzzle,staff:wand,grip:wand,head:bone('Head'),cape:bone('Cape'),torso:bone('Chest'),
    legs:[bone('Leg.L'),bone('Leg.R')],tails:[bone('Tail.L'),bone('Tail.R')]};
  const mixer=new THREE.AnimationMixer(model),poses={};
  for(const name of ['Hold','Lift','Strike','Sweep']){
    const clip=mageLibrary.clips['Pose_'+name],action=mixer.clipAction(clip);
    action.play();action.paused=true;action.time=clip.duration*.5;action.weight=0;poses[name]=action;
  }
  const rest=new Map([rig.head,rig.cape,rig.torso,...rig.legs,...rig.tails].map(b=>[b,b.quaternion.clone()]));
  const delta=new THREE.Quaternion(),angles=new THREE.Euler();
  const rotate=(b,x,y,z)=>b.quaternion.copy(rest.get(b)).multiply(delta.setFromEuler(angles.set(x,y,z)));
  function pose({reference=false,time=0,stride=0,motion=0,dash=0,lift=0,thrust=0,sweep=0,ready=0}={}){
    const weight=Math.max(1,lift+thrust+sweep+ready*.37);
    poses.Lift.weight=reference?0:(lift+ready*.37)/weight;
    poses.Strike.weight=reference?0:thrust/weight;
    poses.Sweep.weight=reference?0:sweep/weight;
    poses.Hold.weight=reference?0:Math.max(0,1-poses.Lift.weight-poses.Strike.weight-poses.Sweep.weight);
    mixer.update(0);staff.visible=!reference;
    const gait=reference?0:Math.sin(stride)*motion;
    rotate(rig.head,reference?0:-.028*thrust,0,reference?0:Math.sin(time*1.5)*.022);
    rotate(rig.cape,reference?0:.08*motion+.13*dash+Math.sin(time*2.8)*.022,0,0);
    for(let i=0;i<2;i++){const side=i?1:-1;
      rotate(rig.legs[i],side*gait*.36,0,0);
      rotate(rig.tails[i],reference?0:.036*Math.sin(time*2.4+side)+.10*dash,0,reference?0:.025*Math.sin(time*2+side)+side*.045*lift);
    }
  }
  Object.defineProperties(model.userData,{rig:{value:rig},pose:{value:pose}});
  pose();return model;
}
