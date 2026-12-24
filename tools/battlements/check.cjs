// Check the exported images, not just the high resolution render buffers.
const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const ring=require('../../city_wall/v7/ring.json'),{tiles,s,b,n}=JSON.parse(fs.readFileSync('raw/tiles.json'))
const grid=new Map(tiles.map(t=>[[t.x,t.y].join(),t]))
async function main(){
 for(const page of ring.pages){
  const {data,info}=await sharp(__dirname+'/../../city_wall/v7/'+page.name).ensureAlpha().raw().toBuffer({resolveWithObject:true})
  page.data=data;page.width=info.width
 }
 let solid=0,edges=0,changed=0
 for(const t of tiles){
  let ref=fs.readFileSync('raw/t'+t.id+'.rgba')
  for(const [dx,dy] of [[s,0],[0,s]]){
   const adj=grid.get([t.x+dx,t.y+dy].join())
   if(!adj)continue
   const other=fs.readFileSync('raw/t'+adj.id+'.rgba')
   for(let j=0;j<s;j++)for(let i=2;i<2*b-2;i++){
    const k=dx?i+(j+b)*n:(j+b)+i*n
    if(other.readUInt32LE(k*4)!==ref.readUInt32LE((k+dx+dy*n)*4))throw Error('Seam at '+t.id)
    edges++
   }
  }
  for(const closed of t.closed?[0,1]:[0]){
   let output=Buffer.alloc(s*s)
   let src=closed?fs.readFileSync('raw/c'+t.id+'.rgba'):ref
   for(let page of ring.pages)for(let row of page.entries){
    let [,,x,y,u,v,w,h]=row
    if(closed&&row.length===11)[u,v]=row.slice(-2)
    x-=t.x;y-=t.y
    if(x>=s||y>=s||x+w<=0||y+h<=0)continue
    for(let j=Math.max(0,-y);j<Math.min(h,s-y);j++)for(let i=Math.max(0,-x);i<Math.min(w,s-x);i++){
     let a=page.data[4*((j+v)*page.width+i+u)+3]
     if(!a)continue
     let offset=(j+y)*s+i+x
     if(output[offset])throw Error('Overlap at '+t.id)
     output[offset]=a
    }
   }
   for(let j=0;j<s;j++)for(let i=0;i<s;i++){
    let a=src[4*((j+b)*n+i+b)+3]
    if(output[j*s+i]!==a)changed++
    if(a)solid++
   }
  }
 }
 console.log({solid,edges,changed})
 assert.equal(changed,0)
}
main()
