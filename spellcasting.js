/* 三枚法印各有直线和落点两种施法。伤害、瞄准与画面共用同一条施法记录。 */
const spellBook = {
  thunder:{
    line:{name:'奔雷枪',art:'storm',range:14,min:1.6,radius:.75,wind:.10,travel:.16,hold:.46,cd:5.8,power:1.55},
    zone:{name:'伏雷牢',art:'snare',range:11,min:0,radius:2.75,wind:.15,travel:.22,hold:1.12,cd:10,power:1.62}
  },
  frost:{
    line:{name:'裂冰枪',art:'lance',range:12.8,min:1.4,radius:.87,wind:.12,travel:.36,hold:.70,cd:6.3,power:1.48},
    zone:{name:'冰棘冠',art:'crown',range:10.8,min:0,radius:2.95,wind:.15,travel:.27,hold:1.00,cd:10,power:1.65}
  },
  ember:{
    line:{name:'星核光束',art:'beam',range:13.5,min:1.8,radius:.72,wind:.40,travel:.13,hold:.86,cd:7.4,power:2.34},
    zone:{name:'坠星陨火',art:'meteor',range:12.2,min:2,radius:2.85,wind:.18,travel:.64,hold:.72,cd:10.8,power:2.08}
  }
};
const spellSlots=['line','zone'];
const casting={armed:null,line:null,zone:null,view:null};
const spellPlane=new THREE.Plane(new THREE.Vector3(0,1,0),0);
const spellPoint=new THREE.Vector3();
const targetPreview={};
function spellHandsBusy() {
  const pose=player?.castPose;
  return !!pose && worldTime-pose.start<pose.spec.wind+(pose.spec.art==='beam'?pose.spec.travel+.65:0);
}
function cancelSpellAim() {
  if(!casting.armed)return;
  casting.armed=null;
  casting.view?.preview(null);
  dom['cast-hint'].hidden=true;
  for(const slot of spellSlots)dom[slot+'-button'].setAttribute('aria-pressed','false');
}
function clearSpells() {
  cancelSpellAim();
  for(const slot of spellSlots){casting[slot]=null;casting.view?.hide(slot);}
}
function armSpell(slot) {
  if(mode!=='play')return;
  if(casting.armed===slot){cancelSpellAim();return;}
  if(run.skillCd[slot]>.001||spellHandsBusy())return;
  cancelSpellAim();casting.armed=slot;input.fire=false;
  casting.lookX=view.x-player.root.position.x;casting.lookZ=view.z-player.root.position.z;
  dom[slot+'-button'].setAttribute('aria-pressed','true');
  dom['cast-hint'].hidden=false;
  refreshSpellAim();
}
// 地面指向与弹着点先裁到地牢边界。直线技和沿地传导的法术还要裁到第一个障碍。
function resolveSpellTarget(slot,tx,tz,out) {
  const p=player.root.position,element=run.element,spec=spellBook[element][slot];
  const vx=tx-p.x,vz=tz-p.z,raw=Math.hypot(vx,vz);
  const dx=raw>.001?vx/raw:aim.x,dz=raw>.001?vz/raw:aim.z;
  const requested=Math.min(spec.range,raw);
  let length=Math.min(requested,rayLength(p.x,p.z,dx,dz,.10,spec.range)),block=null;
  const before=length;
  if(spec.art!=='meteor' && length>.001){
    const ex=p.x+dx*length,ez=p.z+dz*length;
    for(const o of obstacleList){
      const t=segmentHit(p.x,p.z,ex,ez,o.x,o.z,o.r+(slot==='line'?spec.radius*.32:.10));
      if(t!==Infinity && before*t<=length){length=before*t;block=o;}
    }
  }
  // 陨星可以越过石柱，落点本身须是可见地面。
  const x=p.x+dx*length,z=p.z+dz*length;
  const buried=spec.art==='meteor' && obstacleList.some(o=>squared(o.x-x,o.z-z)<(o.r+.12)**2);
  return Object.assign(out,{slot,spec,element,x:p.x,z:p.z,dx,dz,tx:x,tz:z,length,radius:spec.radius,block,
    blocked:!!block || length+.01<requested,valid:length+.0001>=spec.min && !buried,buried});
}
function refreshSpellAim(){
  const slot=casting.armed;if(!slot)return null;
  const p=player.root.position,spec=spellBook[run.element][slot];
  let x=p.x+aim.x*spec.range,z=p.z+aim.z*spec.range;
  if(input.pointer){
    pointerNDC.set(input.x/innerWidth*2-1,1-input.y/innerHeight*2);
    raycaster.setFromCamera(pointerNDC,camera);
    if(raycaster.ray.intersectPlane(spellPlane,spellPoint)){x=spellPoint.x;z=spellPoint.z;}
  }else if(touch.enabled||input.auto){
    let nearest=Infinity;
    for(const e of mobList){
      if(e.dead||e.spawnTime>.18)continue;
      const ep=e.root.position,d=distance(p,ep);
      if(d<nearest){nearest=d;x=ep.x;z=ep.z;}
    }
  }
  const t=resolveSpellTarget(slot,x,z,targetPreview);
  casting.view??=createSpellVfx(scene,touch.enabled);
  casting.view.preview(t,worldTime);
  aim.x=t.dx;aim.z=t.dz;
  const hint=!t.valid?(t.buried?'落点被石柱占据':'目标太近'):
    touch.enabled?'拖动战场瞄准，松手施放':'左键施放 · 右键取消';
  textIf(dom['cast-hint'],spec.name+' · '+hint);
  return t;
}
function releaseSpell() {
  if(!casting.armed||mode!=='play')return false;
  const target=refreshSpellAim();
  if(!target.valid)return false;
  const slot=casting.armed,spec=target.spec;
  player.root.rotation.y=Math.atan2(target.dx,target.dz);
  const t=worldTime;
  player.castPose={start:t,spec,slot};
  animateMage(t,player.stride,0,0);
  player.avatar.userData.rig.muzzle.getWorldPosition(castMuzzle);
  const cast={...target,hand:castMuzzle.clone(),age:0,duration:spec.wind+spec.travel+spec.hold+.42,
    power:(player.stats.novaHit*.53+player.stats.damage*.47)*spec.power,seen:new Set(),pulses:0,landed:false};
  run.skillCd[slot]=spec.cd;casting[slot]=cast;
  cancelSpellAim();casting.view.update(cast,camera);
  sound('gather');return true;
}
function spellContact(c,e,amount) {
  const first=!c.seen.has(e);c.seen.add(e);
  const extra=first?reactToNova(e,c.element,amount):0;
  markElement(e,c.element);
  if(c.spec.art==='snare' && e.kind!=='boss')e.snare=Math.max(e.snare||0,.48);
  if(c.spec.art==='crown')e.slow=Math.max(e.slow,2.2);
  damageEnemy(e,amount+extra,'spell');
}
function spellLineHits(c,lo,hi,repeat=false) {
  for(const e of mobList){
    if(e.dead||e.spawnTime>.18||(!repeat&&c.seen.has(e)))continue;
    const p=e.root.position,along=(p.x-c.x)*c.dx+(p.z-c.z)*c.dz;
    if(along<0||(c.blocked && along>c.length+.015))continue;
    if(segmentHit(c.x+c.dx*lo,c.z+c.dz*lo,c.x+c.dx*hi,c.z+c.dz*hi,p.x,p.z,e.r+c.radius)!==Infinity)
      spellContact(c,e,repeat?c.power/4:c.power);
  }
}
function updateSpells(dt){
  for(const slot of spellSlots){
    run.skillCd[slot]=Math.max(0,run.skillCd[slot]-dt);
    const c=casting[slot];if(!c)continue;
    const prev=c.age;c.age+=dt;
    const spec=c.spec,impactAt=spec.wind+spec.travel;
    if(player.castPose?.slot===slot && (prev<=spec.wind || spec.art==='beam' && spellHandsBusy()))
      player.avatar.userData.rig.muzzle.getWorldPosition(c.hand);
    const front=t=>clamp((t-spec.wind)/spec.travel,0,1)*c.length;
    if(slot==='line' && spec.art!=='beam' && c.age>=spec.wind && prev<impactAt)
      spellLineHits(c,front(prev),front(c.age));
    if(c.age>=impactAt){
      if(!c.landed){
        c.landed=true;sound(c.element+'Cast',c.tx);
        if(c.block?.vine && slot==='line')damageVine(c.block.vine,c.power*(c.block.center?2:1));
        sparks(c.tx,.48,c.tz,arcana[c.element].color,slot==='zone'?20:10,3.7,.21,.49);
      }
      const ticks=spec.art==='beam'?4:spec.art==='snare'?3:slot==='zone'?1:0;
      const interval=spec.art==='beam'?.205:.34;
      while(c.pulses<ticks && c.age+.00001>=impactAt+c.pulses*interval){
        c.pulses++;
        if(slot==='line')spellLineHits(c,0,c.length,true);
        else for(const e of mobList){
          if(e.dead||e.spawnTime>.18)continue;
          const p=e.root.position;
          if(Math.hypot(p.x-c.tx,p.z-c.tz)<=c.radius+e.r)spellContact(c,e,c.power/ticks);
        }
      }
    }
    if(c.age>=c.duration){casting[slot]=null;casting.view.hide(slot);}
    else casting.view.update(c,camera);
  }
}
