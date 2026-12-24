// Partition the shared geometry by depth for Godot. The two passes assign every
// visible sample to a single sprite, including antialiased tower/wall seams.
const fs=require('fs'),sharp=require('sharp'),assert=require('assert')
const {pieces,ports}=JSON.parse(fs.readFileSync('raw/map.json')),{tiles,s,b,n}=JSON.parse(fs.readFileSync('raw/tiles.json'))
const dir=__dirname+'/../../city_wall/v7/',parts=new Map()
const read=(name,ext)=>fs.readFileSync('raw/'+name+'.'+ext)
function visit(write){
 for(let t of tiles){
  let img=read('t'+t.id,'rgba'),ids=read('t'+t.id,'ids')
  let shut=t.closed?read('c'+t.id,'rgba'):null
  let gateId=t.closed?pieces.findIndex(p=>p.type===2&&Math.abs(t.x+s/2-p.x)<s/2+130&&Math.abs(t.y+s/2-p.y+60)<s/2+145):-1
  for(let j=0;j<s;j++)for(let i=0;i<s;i++){
   let k=(j+b)*n+i+b,x=t.x+i,y=t.y+j
   let model=ids.readUInt16LE(k*2)-1,rgba=img.readUInt32LE(k*4),alt=shut?shut.readUInt32LE(k*4):rgba
   if((rgba|alt)===0)continue
   if(rgba!==alt){assert(gateId>=0);model=gateId}
   let p=pieces[model],split=p.type===0||p.type===3
   let seg=0,depth=p.y+(p.type===1?42:22),cx=p.x
   if(split){
    let dx=p.l*Math.cos(p.a),dy=p.l*.55*Math.sin(p.a),steps=Math.ceil(Math.hypot(dx,dy)/140)
    let u=Math.abs(dx)>Math.abs(dy)?(x-p.x)/dx:(y+100-p.y)/dy
    seg=Math.max(0,Math.min(steps-1,Math.floor(u*steps)))
    depth=p.y+dy*(seg+.5)/steps+26*Math.abs(Math.cos(p.a))
    cx=p.x+dx*(seg+.5)/steps
   }
   let key=model*64+seg,r=parts.get(key)
   if(!write){
    if(!r){r={model,seg,x,y,r:x,d:y,z:Math.round(depth),cx:Math.round(cx),gate:p.type===2};parts.set(key,r)}
    r.x=Math.min(r.x,x);r.y=Math.min(r.y,y);r.r=Math.max(x,r.r);r.d=Math.max(y,r.d)
    if(alt!==rgba)r.variant=true
   }else{
    let offset=((y-r.y)*r.w+x-r.x)*4
    r.img.writeUInt32LE(rgba,offset)
    if(r.alt)r.alt.writeUInt32LE(alt,offset)
   }
  }
 }
}
async function pack(){
 fs.mkdirSync(dir,{recursive:true})
 visit(false)
 for(let r of parts.values()){
  r.w=r.r-r.x+1;r.h=r.d-r.y+1
  r.img=Buffer.alloc(4*r.w*r.h)
  if(r.variant)r.alt=Buffer.alloc(r.img.length)
 }
 visit(true)
 const groups=new Map(),order=new Map()
 let idx=0
 for(let p of pieces.filter(t=>t.type===1))if(!order.has(p.id))order.set(p.id,idx++)
 for(let r of parts.values()){
  const key=Math.floor(order.get(pieces[r.model].id)/4)
  if(!groups.has(key))groups.set(key,[])
  groups.get(key).push(r)
 }
 const pages=[]
 for(let [g,rows] of [...groups].sort((a,b)=>a[0]-b[0])){
  let list=[],X=2,Y=2,height=0,width=0,entries=[]
  for(let r of rows.sort((a,b)=>b.h-a.h)){
   for(let alt of r.variant?[false,true]:[false]){
    if(X+r.w+2>1536){Y+=height+4;X=2;height=0}
    list.push({input:alt?r.alt:r.img,raw:{width:r.w,height:r.h,channels:4},left:X,top:Y})
    if(!alt)entries.push([r.cx,r.z,r.x,r.y,X,Y,r.w,r.h,r.gate?1:0])
    else entries.at(-1).push(X,Y)
    X+=r.w+4;width=Math.max(width,X);height=Math.max(r.h,height)
   }
  }
  let h=Y+height+2
  assert(h<=4096&&width<=2048)
  let src=await sharp({create:{width,height:h,channels:4,background:'#00000000'}}).composite(list).raw().toBuffer()
  let name='ring_'+g+'.webp'
  let info=await sharp(src,{raw:{width,height:h,channels:4}}).webp({quality:94,alphaQuality:100,smartSubsample:true,effort:3}).toFile(dir+name)
  console.log(name,width,h,entries.length,info.size)
  pages.push({name,entries})
 }
 fs.writeFileSync(dir+'ring.json',JSON.stringify({pages,gates:ports.map(g=>[g.x,g.y,g.a]),river:pieces.filter(t=>t.type===3).map(t=>[t.x,t.y,t.a,t.l])})+'\n')
}
pack()
