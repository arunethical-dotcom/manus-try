// A single three-bay water gate fitted to either pair of existing bank towers.
// Local X follows the rampart, Y goes across the deck, Z is the height above water.
void water_gate(Axis f,double length){
 double span=length-120;
 int bays=round(span/70.);
 for(int i=0;i<bays;i++)cap(f,60+i*span/bays,60+(i+1)*span/bays,-48,48,177,{0x838286,DECK,span/bays,96});
 const double pitch=span/3;
 for(int side:{0,1}){
  Axis g=side?f.at(length-60,0,pi):f.at(60,0);
  int count=round((span-44)/28.);
  for(int j=0;j<count;j++){
   double w=(span-44)/count,x=22+(j+.5)*w;
   merlon(g,x,41,190.7);
  }
  for(int j=0;j<count+2;j++){
   double w=span/(count+2),x=(j+.5)*w;
   box(g,x,41,176.9,w,14,10.5,0xf4c385);
   box(g,x,41,187.4,w,15,3.3,0xf9cc91);
  }
  for(int j=0;j<3;j++){
   double mid=(j+.5)*pitch,r=pitch*.5-(j==1?26:45),height=j==1?145:129;
   Axis a=g.at(mid,0);
   for(int sign:{-1,1}){
    double x=sign*(pitch/2+r)/2,w=pitch/2-r;
    panel(a,x-w/2,x+w/2,48,0,54,{grey,GREY,w,54});
    panel(a,x-w/2,x+w/2,48,54,177,{sand,STONE,w,123});
    Axis pier=a.at(sign*r,0,sign*pi/2);
    panel(pier,-48,48,0,0,53,{0x615f62,GREY,96,53});
    panel(pier,-48,48,0,53,63,{0xa1784d,STONE,96,10});
    for(int k=0;k<6;k++) box(a,sign*(r+6),49,k*10,12,5,10,k<4?grey:cream);
   }
   auto roof=[&](double x){double t=abs(x/r);return 60+(height-60)*sqrt(max(0.,1-.68*t-.32*t*t));};
   for(int k=0;k<48;k++){
    double x=r*(k/24.-1),u=r*((k+1)/24.-1),z=roof(x),v=roof(u);
    auto Q=[&](double l,double h){return vertex(a.p(l,48,h),(l+pitch/2)/pitch,(h-54)/123);};
    Mat stone(sand,STONE,pitch,123);
    tri(Q(x,z),Q(u,v),Q(u,177),stone,facing(a));tri(Q(x,z),Q(u,177),Q(x,177),stone,facing(a));
    quad(a.p(x,-48,z),a.p(u,-48,v),a.p(u,48,v),a.p(x,48,z),0x694a36);
    auto ring=[&](double l,double h,double y,int color){
     auto P=[&](double b,double e,double d){return a.p(b*(1+d/r),y,e+d*(e-60)/(height-60));};
     quad(P(x,z,l),P(u,v,l),P(u,v,h),P(x,z,h),color,facing(a));};
    ring(-1,14,49,0x784923);ring(0,12,50,k%2?0xffcf91:0xf1ba73);ring(1,3,51,cream);ring(10,12,51,cream);
   }
   for(int k=-int((r-4)/14);k<=int((r-4)/14);k++){
    double x=k*14,h=roof(x);
    box(a,x,30,44,4,4,h-40,0x414049);
    quad(a.p(x-3,33,45),a.p(x+3,33,45),a.p(x,33,36),a.p(x,33,36),0x28272a);
   }
   for(int h=50;h<height;h+=14){
    double w=r;
    while(w>0&&roof(w)<h)w--;
    if(w>1)box(a,0,33,h,2*w,3,4,0x47454a);
   }
   box(a,0,51, height-4,15,7,18,cream);
  }
  for(int j:{1,2}){
   Axis pier=g.at(pitch*j,0);
   for(int sign:{-1,1}){
    Axis tip=pier.at(sign*15,68,-sign*.93);
    panel(tip,-25,25,0,-2,49,{0x797a80,GREY,50,51});
    box(tip,0,0,44,52,5,5,grey);
    quad(pier.p(-31,47,49),pier.p(31,47,49),pier.p(0,89,49),pier.p(0,89,49),0xa7a5a0);
   }
   for(int k=0;k<10;k++) box(pier,0,51,49+k*10.6,41,10,10.6,k%2?0xf1c384:0xeebf80);
   for(int z:{50,107,151})box(pier,0,53,z,46,12,5,cream);
  }
  box(g,span/2,49,156,span,6,6,cream);
  for(int j=0;j<count;j++)box(g,(j+.5)*span/count,50,150,10,8,7,0xe7b375);
  Axis a=g.at(span/2,0);
  for(int j=0;j<2;j++){
   double w=j?14:17,y=57+j;
   quad(a.p(-w,y,171),a.p(0,y,151+j*3),a.p(w,y,171),a.p(w,y,188-j*3),j?0xa31922:gold);
   quad(a.p(-w,y,171),a.p(w,y,188-j*3),a.p(-w,y,188-j*3),a.p(-w,y,171),j?0xa31922:gold);
  }
  for(int s:{-1,1})rod(a.p(0,60,179),a.p(s*10,60,170),1.7,gold);
 }
}
