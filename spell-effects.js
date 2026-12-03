/* 法印瞄准与施法表现。所有坐标和时间由战斗判定传入，特效不自行寻找目标。 */
function createSpellVfx(scene, mobile) {
  const T = THREE;
  const turn = Math.PI * 2;
  const clamp01 = x => Math.max(0, Math.min(1, x));
  const smooth = (a, b, x) => T.MathUtils.smoothstep(x, a, b);
  const plane = new T.PlaneGeometry(1, 1);
  const dummy = new T.Object3D();
  const tint = new T.Color();
  const palettes = {
    thunder: [0x9a70ff, 0xf2eaff], frost: [0x4bc5e6, 0xe4fbff], ember: [0xff773a, 0xffedac]
  };
  const flatVertex = `varying vec2 vUv;
    void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }`;
  const ink = (fragment, extra = {}, vertex = flatVertex) => new T.ShaderMaterial({
    uniforms: Object.assign({uTime:{value:0},uColor:{value:new T.Color()},uLight:{value:new T.Color()},
      uWidth:{value:1},uLength:{value:1},uPhase:{value:0},uFade:{value:1},uKind:{value:0}}, extra),
    vertexShader:vertex, fragmentShader:fragment, transparent:true, side:T.DoubleSide,
    depthTest:true, depthWrite:false, toneMapped:false, blending:T.AdditiveBlending
  });
  function shaderMesh(parent, geometry, material, order) {
    const mesh = new T.Mesh(geometry,material);
    mesh.frustumCulled=false; mesh.renderOrder=order; parent.add(mesh); return mesh;
  }
  function quad(parent, mat, order) {
    const mesh=shaderMesh(parent,plane,mat,order);
    mesh.rotation.x=-Math.PI/2; return mesh;
  }
  function colors(mat, element) {
    const [a,b]=palettes[element];
    mat.uniforms.uColor.value.setHex(a); mat.uniforms.uLight.value.setHex(b);
  }
  const shaderVars=`varying vec2 vUv;
    uniform float uTime,uWidth,uLength,uPhase,uKind,uFade;
    uniform vec3 uColor,uLight;
    float inkline(float d,float w){return 1.0-smoothstep(w,w+.025,abs(d));}
    float hash(vec2 p){return fract(sin(dot(p,vec2(17.13,91.7)))*4375.31);}
    float noise2(vec2 p){vec2 i=floor(p),f=fract(p); f=f*f*(3.0-2.0*f);
      return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);}
    float segment(vec2 p,vec2 a,vec2 b){vec2 v=b-a;return length(p-a-v*clamp(dot(p-a,v)/max(.0001,dot(v,v)),0.,1.));}`;
  // 箭头宽度与命中带共用世界单位。刻度沿箭杆移动，粗圈标示落点技能的实际半径。
  const markerMat=ink(shaderVars+`
    void main(){float edge,fill,detail; vec2 p;
      if(uKind<.5){
        p=vec2(vUv.x*uLength,(vUv.y-.5)*2.*uWidth);
        float y=abs(p.y), shoulder=max(.01,uLength-min(1.15,uLength*.36));
        edge=min(segment(vec2(p.x,y),vec2(.05,uWidth*.72),vec2(shoulder,uWidth*.72)),
                 segment(vec2(p.x,y),vec2(shoulder,uWidth*.96),vec2(uLength,0.)));
        edge=min(edge,segment(vec2(p.x,y),vec2(shoulder,uWidth*.72),vec2(shoulder,uWidth*.96)));
        float inside=mix(uWidth*.72,uWidth*.96*(uLength-p.x)/max(.01,uLength-shoulder),step(shoulder,p.x));
        fill=step(y,inside); detail=step(.09,p.x)*step(p.x,shoulder)*inkline(fract((p.x-y*.85)*.78-uTime*.82)-.48,.047)*fill;
      }else{
        p=(vUv-.5)*2.*uWidth;float r=length(p),a=atan(p.y,p.x);
        edge=abs(r-uLength+.09);fill=1.-smoothstep(uLength-.14,uLength,r);
        detail=inkline(r-uLength+.34,.02)*smoothstep(.66,.96,cos(28.*a))+
          max(inkline(p.x,.023)*step(abs(p.y),.40),inkline(p.y,.023)*step(abs(p.x),.40));
      }
      float stroke=inkline(edge,.048);
      float alpha=fill*.14+.33*detail+.58*exp(-edge*11.)+stroke*.66;
      if(alpha<.008)discard;
      gl_FragColor=vec4(mix(uColor,uLight,.68*stroke+.22*detail),min(1.,alpha)*uFade);
    }`);
  const markerGroup=new T.Group();scene.add(markerGroup);markerGroup.visible=false;
  const marker=quad(markerGroup,markerMat,7);
  const reach=new T.Mesh(new T.RingGeometry(.993,1,96),new T.MeshBasicMaterial({
    transparent:true,opacity:.26,depthWrite:false,toneMapped:false,side:T.DoubleSide}));
  reach.rotation.x=-Math.PI/2;markerGroup.add(reach);
  function preview(p,time) {
    markerGroup.visible=!!p;if(!p)return;
    const m=markerMat.uniforms,line=p.slot==='line',w=line?p.radius/.72:p.radius+.09;
    colors(markerMat,p.element);
    if(!p.valid){m.uColor.value.setHex(0xff574e);m.uLight.value.setHex(0xffc9a2);}
    m.uKind.value=line?0:1; m.uLength.value=line?Math.max(.04,p.length):p.radius;
    m.uWidth.value=w;m.uTime.value=time;
    markerGroup.position.set(p.x,.095,p.z);
    markerGroup.rotation.y=-Math.atan2(p.dz,p.dx);
    marker.position.set(line?p.length*.5:p.length,0,0);
    marker.scale.set(line?Math.max(.04,p.length):2*w,2*w,1);
    reach.visible=!line;
    if(!line){reach.material.color.copy(m.uColor.value);reach.scale.setScalar(p.spec.range);}
  }

  // 裂痕使用局部扭曲的胞元边缘，行进中的地表痕迹与落点圆盘共用这一张四边形。
  const groundFragment=shaderVars+`
    float fissures(vec2 p){
      vec2 cell=floor(p),part=fract(p);float first=8.,second=8.;
      for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
        vec2 c=vec2(float(i),float(j)),delta=c+vec2(hash(cell+c),hash(cell+c+23.1))-part;
        float d=dot(delta,delta); if(d<first){second=first;first=d;}else{second=min(second,d);}
      }return sqrt(second)-sqrt(first);
    }
    void main(){
      vec2 p=(vUv-.5)*2.;bool line=uKind<.5;
      float bound=line?max(abs(p.y),abs(p.x)):length(p);
      if(bound>1.)discard;
      float front=line?vUv.x:length(p);
      float reveal=1.-smoothstep(uPhase,uPhase+.06,front);
      vec2 world=vec2(vUv.x*uLength,(vUv.y-.5)*uWidth);
      vec2 warped=world*1.16+vec2(noise2(world*1.7),noise2(world*1.2+6.))*.62;
      float vein=fissures(warped),crack=1.-smoothstep(.012,.092,vein);
      float border=(1.-smoothstep(.012,.068,abs(bound-.89)))*(.5+.5*noise2(world*4.));
      float mask=(1.-smoothstep(.73,1.,bound));
      float strength=(crack*(.34+.56*noise2(world*1.4))*mask+border*.44+.10*mask)*uFade*reveal;
      if(strength<.008)discard;
      gl_FragColor=vec4(mix(uColor,uLight,.55*crack),strength);
    }`;
  function crystalGeometry(){
    const positions=[], shades=[], ring=[];
    for(let i=0;i<5;i++){
      const a=i*turn/5;ring.push([Math.cos(a),Math.sin(a)]);
    }
    function tri(a,b,c,color){positions.push(...a,...b,...c);const col=new T.Color(color);for(let k=0;k<3;k++)shades.push(col.r,col.g,col.b);}
    const faces=[0xb5f4ff,0x467ea8,0x75c5e5,0xcdf7ff,0x659bbd];
    for(let i=0;i<5;i++){
      const a=ring[i],b=ring[(i+1)%5],h=.61+.067*Math.sin(i*2.13);
      const k=.61+.067*Math.sin(((i+1)%5)*2.13);
      const low=[a[0]*.71,0,a[1]*.71],next=[b[0]*.71,0,b[1]*.71];
      const high=[a[0]+.19,h,a[1]],upper=[b[0]+.19,k,b[1]];
      tri(low,high,next,faces[i]);tri(high,upper,next,faces[i]);
      tri(high,[.43,1,.11],upper,i%2?0xb5e5fa:0xf0ffff);
    }
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(positions,3));
    g.setAttribute('color',new T.Float32BufferAttribute(shades,3));g.computeVertexNormals();return g;
  }
  const iceGeometry=crystalGeometry();
  const iceMaterial=new T.ShaderMaterial({vertexColors:true,side:T.DoubleSide,toneMapped:false,
    vertexShader:`varying vec3 vCut,vBase,vNormalView;void main(){
      vCut=position;vBase=color;vNormalView=normalize(normalMatrix*mat3(instanceMatrix)*normal);
      gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);
    }`,
    fragmentShader:`varying vec3 vCut,vBase,vNormalView;void main(){
      float split=abs(sin(vCut.y*11.+vCut.x*3.9+sin(vCut.z*8.)*.62));
      float vein=(1.-smoothstep(.014,.08,split))*.33;
      float gleam=pow(1.-abs(normalize(vNormalView).z),3.);
      vec3 ice=mix(vBase*vec3(.36,.66,.86),vBase*1.18,smoothstep(.04,.91,vCut.y));
      gl_FragColor=vec4(mix(ice,vec3(.83,.97,1.),min(.92,.57*gleam+vein)),1.);
    }`});
  // 每条电丝共用带状网格；用顶点着色器放置分叉、电笼、光柱螺线和杖尖导引光。
  function ribbonGeometry(strands,samples){
    const p=[],uv=[],lanes=[],idx=[];
    for(let k=0;k<strands;k++){
      const start=p.length/3;
      for(let j=0;j<=samples;j++)for(const side of [0,1]){
        p.push(0,0,0);uv.push(j/samples,side);lanes.push(k);
        if(j<samples && side===0){const a=start+j*2;idx.push(a,a+1,a+2,a+2,a+1,a+3);}
      }
    }
    const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(p,3));
    geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setAttribute('lane',new T.Float32BufferAttribute(lanes,1));
    geo.setIndex(idx);return geo;
  }
  const ribbons=ribbonGeometry(18,mobile?32:52);
  const ribbonVertex=`attribute float lane;
    varying vec2 vUv;varying float vLane;
    uniform float uTime,uWidth,uLength,uPhase,uKind,uFade;uniform vec3 uHand;
    float h(float n){return fract(sin(n*93.71+7.1)*7391.55);}
    float jag(float p,float seed){float i=floor(p);return mix(h(i+seed),h(i+1.+seed),fract(p))-.5;}
    vec3 path(float t){
      float seed=lane*13.37,angle=lane*2.4;
      float age=floor(uTime*12.);
      vec3 hand=uHand;
      if(uKind<.5){
        float curve=sin(t*3.14159);
        vec3 pos=mix(hand,vec3(uLength,.55,0.),t);
        float w=lane<1.?.09:(.25+.48*fract(lane*.31));
        pos.y+=curve*w*(2.8*jag(t*17.,seed+age)+sin(t*12.+seed));
        pos.z+=curve*w*(3.2*jag(t*19.,seed+age+4.)+sin(t*7.+angle));
        return pos;
      }
      if(uKind<1.5){
        float shake=jag(t*14.,seed+age)*.19;
        if(lane<6.){
          float a=angle+t*4.+uTime*(1.+.03*lane);
          float radius=(.13+.39*t)*(.68+.32*sin(6.*t+angle));
          return vec3(uLength+cos(a)*radius+shake,t*(4.0+.44*sin(angle)),sin(a)*radius+shake);
        }else if(lane<12.){
          float a=angle+t*.63+shake;
          return vec3(uLength+cos(a)*t*uWidth,.10+(.27+shake)*sin(t*3.14159),sin(a)*t*uWidth);
        }else{
          float a=angle+6.283*t+shake*.12;
          return vec3(uLength+cos(a)*uWidth,.14+.18*abs(sin(a*3.+uTime*6.)),sin(a)*uWidth);
        }
      }
      if(uKind<2.5){
        vec3 pos=mix(hand,vec3(uLength,.71,0.),t);
        float a=t*26.-uTime*10.+lane*2.4,rad=lane<2.?0.:lane<6.?.26:.39;
        pos.y+=cos(a)*rad;pos.z+=sin(a)*rad; return pos;
      }
      return mix(hand,vec3(uLength,.10,0.),t)+vec3(0.,.35*sin(t*3.14159),.13*sin(t*23.+uTime*6.)*sin(t*3.14159));
    }
    void main(){
      vUv=uv;vLane=lane;float front=max(.003,uPhase), t=uv.x*front;
      vec4 pos=modelViewMatrix*vec4(path(t),1.);
      vec3 along=(modelViewMatrix*vec4(path(t+.002)-path(t-.002),0.)).xyz;
      vec2 side=normalize(vec2(-along.y,along.x)+vec2(.00001));
      float w=uKind>1.5&&uKind<2.5?(lane<1.?.30:lane<2.?.52:lane<6.?.066:.029):(lane<1.?.14:lane<6.?.076:.043);
      pos.xy+=side*(uv.y-.5)*w*min(1.,uFade*2.);
      gl_Position=projectionMatrix*pos;
    }`;
  const ribbonFragment=shaderVars+`varying float vLane;
    void main(){float band=1.-abs(2.*vUv.y-1.),core=smoothstep(.38,.86,band);
      float shimmer=.80+.20*sin(vUv.x*36.-uTime*18.+vLane);
      vec3 col=mix(uColor,uLight,core*.85);
      if(uKind>1.5&&uKind<2.5){
        col=vLane<1.?vec3(.94,1.,1.):vLane<2.?vec3(.14,.83,1.):mix(vec3(1.,.43,.10),vec3(1.,.88,.43),core);
      }
      float alpha=band*shimmer*uFade*(vLane<1.?1.:.84);
      if(alpha<.014)discard;gl_FragColor=vec4(col,alpha);
    }`;
  const meteorGeometry=new T.IcosahedronGeometry(1,2);
  const rockMaterial=new T.ShaderMaterial({
    vertexShader:`varying vec3 vP,vN;void main(){vP=position;vN=normalMatrix*normal;
      float r=1.+.08*sin(position.x*9.)*sin(position.y*7.+position.z*6.);
      gl_Position=projectionMatrix*modelViewMatrix*vec4(position*r,1.);}`,
    fragmentShader:`varying vec3 vP,vN;void main(){float seam=abs(sin(vP.x*7.+sin(vP.z*6.))+sin(vP.y*6.-vP.z*4.));
      float crack=1.-smoothstep(.027,.16,seam);
      vec3 crust=mix(vec3(.14,.041,.065),vec3(.41,.135,.054),.5+.5*dot(normalize(vN),normalize(vec3(.3,.7,1.))));
      gl_FragColor=vec4(mix(crust,vec3(1.,.65,.11),crack),1.);}`
  });
  const ball=new T.SphereGeometry(1,16,10);
  const annulus=new T.TorusGeometry(1,.029,5,42);
  const shardMat=new T.MeshBasicMaterial({toneMapped:false});
  const glowMat=ink(shaderVars+`void main(){vec2 p=(vUv-.5)*2.;float r=dot(p,p);
    float a=exp(-r*5.)*(1.-smoothstep(.57,.98,r))*uFade;
    gl_FragColor=vec4(mix(uColor,uLight,exp(-r*12.)),a); }`);
  // 一次粒子绘制覆盖陨星的弧形焰迹、蓄力时向杖心收束的星尘，以及冰雷的逸散碎屑。
  const moteGeo=new T.BufferGeometry(),moteCount=mobile?48:94,moteData=new Float32Array(moteCount*3);
  for(let i=0;i<moteCount;i++){moteData[i*3]=(i+.5)/moteCount;moteData[i*3+1]=(i*.618034)%1;moteData[i*3+2]=(i*.381966+i*i*.031)%1;}
  moteGeo.setAttribute('position',new T.BufferAttribute(moteData,3));
  const moteVertex=`varying float vHeat,vOpacity;
    uniform float uTime,uKind,uPhase,uFade,uLength,uWidth,uPixels;uniform vec3 uHand;
    void main(){
      float id=position.x,seed=position.y,lag=position.z,a=seed*6.283,age=fract(id+uTime*.84);
      float heat=1.-lag; vec3 p;float size,opacity;
      if(uKind<.5){
        float t=clamp(uPhase-lag*.39,0.,1.);
        p=mix(uHand,vec3(uLength,.19,0.),t);
        p.y+=sin(t*3.14159)*3.6;
        p+=vec3(sin(13.*seed+uTime),cos(18.*seed-uTime)*.63,sin(25.*seed+lag*8.))*(.12+lag*.44);
        size=(.27+.52*(1.-lag))*(.55+seed*.6);opacity=(1.-lag)*.76;
      }else if(uKind<1.5){
        float radius=(1.-age)*1.48;
        p=uHand+vec3(cos(a+age*3.)*radius,sin(a*3.+age*4.)*radius*.62,sin(a+age*3.)*radius);
        size=.06+.10*heat;opacity=sin(age*3.14159);
      }else{
        float span=min(id,uPhase);
        p=vec3(uLength*span,.15+age*(.55+lag*1.6),sin(a+age)*uWidth*(.23+.77*lag));
        if(uKind>2.5)p=vec3(uLength+cos(a)*uWidth*lag,p.y,sin(a)*uWidth*lag);
        size=.07+lag*.13;opacity=(id<=uPhase?1.:0.)*sin(age*3.14159);
      }
      vec4 cameraPos=modelViewMatrix*vec4(p,1.);
      gl_Position=projectionMatrix*cameraPos;gl_PointSize=clamp(uPixels*size/max(.5,-cameraPos.z),1.,64.);
      vHeat=heat;vOpacity=opacity*uFade;
    }`;
  const moteFragment=`uniform vec3 uColor,uLight;varying float vHeat,vOpacity;
    void main(){vec2 p=(gl_PointCoord-.5)*2.;float d=dot(p,p);if(d>1.)discard;
      float glow=exp(-d*3.8)*(1.-smoothstep(.69,1.,d));
      gl_FragColor=vec4(mix(uColor,uLight,vHeat*.58+glow*.27),glow*vOpacity);
    }`;
  function makeSlot(){
    const root=new T.Group();scene.add(root);root.visible=false;
    const groundMat=ink(groundFragment),floor=quad(root,groundMat,3);
    const ribbonMat=ink(ribbonFragment,{uHand:{value:new T.Vector3()}},ribbonVertex);
    const ribbon=shaderMesh(root,ribbons,ribbonMat,6);
    const ice=new T.InstancedMesh(iceGeometry,iceMaterial,mobile?40:65);
    const debris=new T.InstancedMesh(new T.IcosahedronGeometry(1,0),shardMat,mobile?15:24);
    for(const m of [ice,debris]){m.frustumCulled=false;m.instanceMatrix.setUsage(T.DynamicDrawUsage);root.add(m);}
    const meteor=new T.Mesh(meteorGeometry,rockMaterial);root.add(meteor);
    const orb=new T.Mesh(ball,new T.MeshBasicMaterial({color:0xf7ffef,toneMapped:false}));root.add(orb);
    const flare=shaderMesh(root,plane,glowMat.clone(),6);
    const mistMat=ink(moteFragment,{uHand:{value:new T.Vector3()},uPixels:{value:700}},moteVertex);
    const motes=new T.Points(moteGeo,mistMat);motes.frustumCulled=false;motes.renderOrder=5;root.add(motes);
    const rings=new T.InstancedMesh(annulus,new T.MeshBasicMaterial({transparent:true,opacity:.85,depthWrite:false,toneMapped:false}),5);
    rings.frustumCulled=false;root.add(rings);
    return {root,groundMat,floor,ribbonMat,ribbon,ice,debris,meteor,orb,flare,rings,motes,mistMat,
      poses:[],seeds:[],hand:new T.Vector3(),camLocal:new T.Quaternion()};
  }
  const slots={};
  function arrange(fx,c){
    for(const m of [fx.ice,fx.debris,fx.rings])m.count=0;
    fx.root.visible=true;fx.root.position.set(c.x,0,c.z);
    fx.root.rotation.y=-Math.atan2(c.dz,c.dx);
    fx.hand.set(c.hand.x-c.x,c.hand.y,c.hand.z-c.z).applyAxisAngle(up,-fx.root.rotation.y);
    fx.ribbonMat.uniforms.uHand.value.copy(fx.hand);
    const line=c.slot==='line',frost=c.element==='frost';
    for(const m of [fx.groundMat,fx.ribbonMat,fx.flare.material,fx.mistMat])colors(m,c.element);
    fx.rings.material.color.setHex(palettes[c.element][0]);
    fx.floor.position.set(line?c.length*.5:c.length,.08,0);
    fx.floor.scale.set(line?c.length:c.radius*2,line?c.radius*2:c.radius*2,1);
    const u=fx.groundMat.uniforms;u.uKind.value=line?0:1;u.uLength.value=fx.floor.scale.x;u.uWidth.value=fx.floor.scale.y;
    const ru=fx.ribbonMat.uniforms;ru.uKind.value=c.spec.art==='storm'?0:c.spec.art==='snare'?1:c.spec.art==='beam'?2:3;
    ru.uLength.value=c.length;ru.uWidth.value=c.radius;
    fx.poses.length=fx.seeds.length=0;
    let seed=43+Math.round((c.x+24)*37+(c.z+20)*71);
    const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
    if(frost){
      const n=fx.ice.instanceMatrix.count;
      for(let i=0;i<n;i++){
        const t=(i+.4)/n, a=rand()*turn;
        let x,z,h,at,lean;
        if(line){
          x=c.length*Math.min(1,t*1.16);
          z=(rand()-.5)*c.radius*1.55*(.38+.62*t);
          if(t>.86){x=c.length-Math.abs(Math.cos(a))*.42;z=Math.sin(a)*c.radius*.67;}
          h=(.38+1.8*t*t)*(.66+.52*rand());at=Math.max(0,x/c.length)*c.spec.travel;lean=.12+.48*t;
        }else{
          const theta=t*turn,rad=c.radius*(.78+.18*rand());
          x=c.length-rad*Math.cos(theta);z=rad*Math.sin(theta);
          h=(i%3===0?.62:1.3)+rand()*.84;at=c.spec.travel+.21*Math.min(t,1-t)*2;lean=.25;
        }
        fx.poses.push({x,z,h,at,ry:a,rx:(rand()-.5)*.68,rz:-lean+(rand()-.5)*.42,w:(.12+.15*rand())*(.86+.26*h)});
      }
    }
    for(let i=0;i<fx.debris.instanceMatrix.count;i++){
      const a=rand()*turn;fx.seeds.push({dx:Math.cos(a),dz:Math.sin(a),speed:1.4+rand()*4.2,up:1.7+rand()*4.7,size:.045+rand()*.14});
      tint.setHex(c.element==='ember'?(i%3?0xa44e37:0xffb548):palettes[c.element][i%2]);
      fx.debris.setColorAt(i,tint);
    }
    fx.debris.instanceColor.needsUpdate=true;
  }
  const up=new T.Vector3(0,1,0);
  function setInstance(mesh,i,x,y,z,sx,sy,sz,rx,ry,rz){
    dummy.position.set(x,y,z);dummy.rotation.set(rx,ry,rz);dummy.scale.set(sx,sy,sz);
    dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);
  }
  function update(c, camera){
    const fx=slots[c.slot]??=makeSlot();
    if(fx.cast!==c){fx.cast=c;arrange(fx,c);}
    const art=c.spec.art,line=c.slot==='line',age=c.age,travel=c.spec.travel;
    const since=age-c.spec.wind,front=clamp01(since/travel),elapsed=since-travel;
    const fade=1-smooth(c.duration-.46,c.duration,age);
    const electric=art==='storm'||art==='snare',beam=art==='beam',meteor=art==='meteor',frost=c.element==='frost';
    fx.hand.set(c.hand.x-c.x,c.hand.y,c.hand.z-c.z).applyAxisAngle(up,-fx.root.rotation.y);
    fx.ribbonMat.uniforms.uHand.value.copy(fx.hand);
    const mu=fx.mistMat.uniforms;
    mu.uKind.value=since<0?1:meteor&&elapsed<0?0:line?2:3;
    mu.uTime.value=age;mu.uPhase.value=front;mu.uFade.value=fade;mu.uWidth.value=c.radius;mu.uLength.value=c.length;
    mu.uPixels.value=camera.projectionMatrix.elements[5]*innerHeight*.45;mu.uHand.value.copy(fx.hand);
    fx.motes.visible=since<0||line||meteor||elapsed>=0;
    const groundFront=line?front:clamp01(elapsed/.17);
    fx.groundMat.uniforms.uPhase.value=groundFront;
    fx.groundMat.uniforms.uFade.value=fade*(meteor?.95:.74);
    fx.floor.visible=groundFront>0;
    const ru=fx.ribbonMat.uniforms;ru.uTime.value=age;
    const guide=!line&&!meteor&&elapsed<0;
    ru.uKind.value=guide?3:art==='storm'?0:art==='snare'?1:beam?2:3;
    ru.uPhase.value=guide||line?front:clamp01(elapsed/.1);
    ru.uFade.value=fade*(electric||beam?1:.77);
    if(art==='storm')ru.uFade.value*=.63+.37*Math.abs(Math.cos(Math.max(0,elapsed)*20.));
    fx.ribbon.visible=(electric||beam||guide)&&since>=0&&(!frost||guide);
    fx.ice.visible=frost;fx.ice.count=frost?fx.poses.length:0;
    if(frost){
      for(let i=0;i<fx.poses.length;i++){
        const p=fx.poses[i], growth=smooth(p.at,p.at+.14,since),scale=Math.max(.0001,growth*fade);
        setInstance(fx.ice,i,p.x,-.10*(1-fade),p.z,p.w*scale,p.h*scale,p.w*.69*scale,p.rx,p.ry,p.rz);
      }
      fx.ice.instanceMatrix.needsUpdate=true;
    }
    fx.meteor.visible=meteor&&since>=0&&elapsed<0;
    if(fx.meteor.visible){
      fx.meteor.position.set(T.MathUtils.lerp(fx.hand.x,c.length,front),T.MathUtils.lerp(fx.hand.y,.19,front)+Math.sin(Math.PI*front)*3.6,fx.hand.z*(1-front));
      fx.meteor.scale.setScalar(.24+.49*front);fx.meteor.rotation.set(age*4,age*3,age);
    }
    const current=fx.orb.position;
    fx.orb.visible=since<0||beam||electric&&elapsed>=0;
    if(since<0||beam){current.copy(fx.hand);fx.orb.scale.setScalar((.11+.13*smooth(0,c.spec.wind,age))*fade);}
    else {current.set(c.length,art==='snare'?.25:.64,0);fx.orb.scale.setScalar(.19*fade);}
    fx.flare.visible=fx.orb.visible||fx.meteor.visible;
    if(fx.flare.visible){
      fx.flare.position.copy(fx.meteor.visible?fx.meteor.position:current);
      fx.camLocal.copy(fx.root.quaternion).invert();fx.flare.quaternion.multiplyQuaternions(fx.camLocal,camera.quaternion);
      fx.flare.scale.setScalar((fx.meteor.visible?2.2:beam?1.8:1.16)*fade);fx.flare.material.uniforms.uFade.value=fade*.68;
    }
    fx.debris.count=0;
    if(elapsed>=0&&elapsed<.82){
      fx.debris.count=fx.seeds.length;
      for(let i=0;i<fx.seeds.length;i++){
        const d=fx.seeds[i],flight=elapsed*d.speed,s=d.size*(1-smooth(.38,.82,elapsed));
        setInstance(fx.debris,i,c.length+d.dx*flight,Math.max(.04,.15+d.up*elapsed-6*elapsed*elapsed),d.dz*flight,s,s*1.15,s*.74,elapsed*4+i,i,elapsed*5);
      }
      fx.debris.instanceMatrix.needsUpdate=true;
    }
    fx.rings.count=0;
    if(beam&&since>0){
      fx.rings.count=4;for(let i=0;i<4;i++){
        const f=((Math.max(since,0)*1.7+i/4)%1)*front,r=(.25+.16*f)*fade;
        setInstance(fx.rings,i,T.MathUtils.lerp(fx.hand.x,c.length,f),T.MathUtils.lerp(fx.hand.y,.71,f),fx.hand.z*(1-f),r,r,r,0,Math.PI/2,0);
      }
    }else if(elapsed>=0&&elapsed<.38){
      fx.rings.count=1;const radius=(line?1.12:c.radius)*smooth(-.035,.34,elapsed);
      setInstance(fx.rings,0,c.length,.12,0,radius,radius,radius,Math.PI/2,0,0);
    }
    fx.rings.material.opacity=beam?.76*fade:Math.max(0,1-elapsed/.38)*.85;
    if(fx.rings.count)fx.rings.instanceMatrix.needsUpdate=true;
  }
  function hide(slot){const fx=slots[slot];if(fx){fx.root.visible=false;fx.cast=null;}}
  return {preview,update,hide};
}
