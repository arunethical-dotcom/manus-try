const fs=require('fs'),{pieces,ports}=JSON.parse(fs.readFileSync('raw/map.json'))
const list=[],tiles=[],s=640,b=6,n=s+2*b
for(let y=-1920;y<17280;y+=s)for(let x=-5120;x<16000;x+=s){
 let parts=pieces.filter(({box:[l,t,r,d]})=>r>=x-b&&l<=x+s+b&&d>=y-b&&t<=y+s+b)
 if(!parts.length)continue
 let closed=parts.some(p=>p.type==2&&Math.abs(x+s/2-p.x)<s/2+130&&Math.abs(y+s/2-p.y+60)<s/2+145)
 let id=tiles.length;tiles.push({x,y,closed,id})
 list.push([x-b,y-b,n,n,0,'t'+id].join(' '))
 if(closed)list.push([x-b,y-b,n,n,1,'c'+id].join(' '))
}
fs.writeFileSync('raw/tiles.json',JSON.stringify({s,b,n,tiles}));console.log(tiles.length,list.length);
fs.writeFileSync('raw/jobs',list.join('\n')+'\n')
