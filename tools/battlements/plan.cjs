// Run from the project root. Use the original fitted anchors and road centres.
const fs=require('fs'),D=require('../../city_wall/city_wall.json');
const indices=[...D.towers.keys()].sort((a,b)=>{
 const order=i=>i<62?i:[56.2,56.4,56.6,14.2,14.4,14.6,38.6,38.4,38.2][i-62];
 return order(a)-order(b)
});
const gates=D.gates,A=indices.map(i=>{
 const t=D.towers[i],gate=t.gate
 return {i,gate,p:gate?gates.find(g=>g.name===gate).pos:[t.pos[0],t.pos[1]-30],kind:t.sprite==='tower_river'?'river':'tower'}
})
let pieces=[],ports=[],P=A.map(t=>({...t,x:t.p[0],y:t.p[1]}));
const add=(type,id,x,y,a,l=0,b=0,c=0)=>{let s={type,id,x,y,a,l,b,c};pieces.push(s);return s}
let ang=(p,q)=>Math.atan2((q.y-p.y)/.55,q.x-p.x),length=(p,q)=>Math.hypot((p.y-q.y)/.55,p.x-q.x)
function step(p,a,L){return {x:p.x+L*Math.cos(a),y:p.y+L*Math.sin(a)*.55}}
for(let [j,p] of P.entries()){
 let q=P[(j+1)%71],o=P[(j+70)%71],a=ang(o,p),b=ang(p,q),d=Math.atan2(Math.sin(a)+Math.sin(b),Math.cos(a)+Math.cos(b));
 let name=p.gate
 if(p.gate){
 let u=step(p,d,-160),v=step(p,d,160);
 p.head=u;p.tail=v;
 add(1,p.i,u.x,u.y,d,4,1);add(1,p.i,v.x,v.y,d,64,1)
 add(2,p.i,p.x,p.y,d,0,0)
 ports.push({name,x:p.x,y:p.y,a:d,i:p.i});}
 else{
 p.head=p.tail={x:p.x,y:p.y}
 let river=p.kind==='river',id=p.i;
 if([8,15,47,55].includes(id)){
 let g=gates.find(g=>g.name===({8:'North-East',15:'East',47:'West',55:'North-West'})[id])
 d=b;add(2,id,...g.pos,d,length(p,q)/2,1)
 ports.push({name:g.name,x:g.pos[0],y:g.pos[1],a:d,i:id})
 }
 if([9,16,48,56].includes(id))d=a
 add(1,id,p.x,p.y,d,68,0,+river)
 }
}
for(let [j,p] of P.entries()){
 let q=P[(j+1)%71],u=p.tail,v=q.head,a=ang(u,v),L=length(u,v)
 if([19,42].includes(p.i)){add(3,p.i,u.x,u.y,a,L);continue}
 if([8,15,47,55].includes(p.i))continue
 let s=step(u,a,60),n=Math.round((L-120)/70)
 add(0,p.i,s.x,s.y,a,L-120,n)
}
for(let p of pieces){
 let {type,x,y,a,l}=p,t=step(p,a,type===0||type===3?l:0),dx=[70,113,245,110][type],dy=[260,440,420,280][type]
 p.box=[Math.min(x,t.x)-dx,Math.min(y,t.y)-dy,Math.max(x,t.x)+dx,Math.max(y,t.y)+[50,86,150,75][type]]
}
fs.writeFileSync('raw/map.txt',pieces.map(t=>[t.type,t.id,t.x,t.y,t.a,t.l,t.b,t.c,...t.box].join(' ')).join('\n'))
fs.writeFileSync('raw/map.json',JSON.stringify({pieces,ports}))
