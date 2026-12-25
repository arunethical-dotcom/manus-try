// Dressed masonry returns, modelled in the horizontal plan of the two solids.
// The local coordinate s increases from the octagon toward the first arch.
// Every course turns its corner in 3D, including the back of a projecting lip.
struct Abutment {
 Axis wall,tower;
 double x; int hand;
 V point(double s,double depth,double z)const{
  return wall.p(x+hand*s,depth,z);
 }
 double joint(double depth,double radius)const{
  Axis a=hand>0?wall:wall.at(0,0,pi);
  return tower_edge(a,tower,hand*depth,radius)-hand*x;
 }
 // A polygonal ledge with two different splays. Carry the sloping face
 // into the tower shell so that even the sharpest bend has no open edge.
 void course(double z,double height,double radius,double reach,double shoulder,
             double depth,int color,int bond=-1,double flare=0,double slope=.45)const{
  double edge=joint(depth+3,radius);
  double neck=min(shoulder-4.,max(edge+1.,-12.));
  double arris=min(1.,height*.22);
  auto row=[&](double level,double outset){
   return array<V,5>{point(edge-1.5,depth+3+outset,level),point(neck,depth+outset,level),
    point(shoulder+outset,depth+outset,level),point(reach+outset,48.05,level),
    point(reach+outset,44,level)};
  };
  auto A=row(z,flare),B=row(z+arris,flare),C=row(z+height-arris,0),D=row(z+height,-slope);
  for(int j=0;j<4;j++){
   V side=C[j+1]-C[j];
   double width=hypot(side.x,side.y);
   if(width<.01)continue;
   V normal={-side.y*hand/width,side.x*hand/width,0};
   double light=.828+.17*normal.y-.079*normal.x;
   if(normal.y*view>0){
    quad(A[j],A[j+1],B[j+1],B[j],color,light*.61);
    // Alternating headers and stretchers on the main face.
    double cut=bond<0?1:(bond%2?.27:.74);
    int count=(j==1&&width>13&&bond>=0)?2:1;
    for(int i=0;i<count;i++){
     double lo=i?cut:0,hi=i+1<count?cut:1;
     auto P=[&](const auto& line,double u){return line[j]+(line[j+1]-line[j])*u;};
     auto facet=[&](double l,double r,Mat m,double lum){
      quad(P(B,l),P(B,r),P(C,r),P(C,l),m,light*lum);
     };
     double edgeWidth=min(.18,.66/width);
     double value=1.+.08*noise(int(z),i+hand*31);
     facet(lo,hi,{color,TRIM,width*(hi-lo),height,x+z},value);
     if(i>0||j>1)facet(lo,lo+edgeWidth,color,hand>0?1.14:.72);
     if(j>0)facet(hi-edgeWidth,hi,color,hand>0?.70:1.12);
    }
   }
   quad(C[j],C[j+1],D[j+1],D[j],color,light*1.23);
   quad(D[j],D[j+1],point(-6,42,z+height),point(-6,42,z+height),color,1.12);
  }
 }
 // One unbroken face per plane. Sample world elevation, never a local
 // row count. A continuous lateral coordinate wraps around the bevels.
 void masonry(double z0,double z1,double radius,double reach,double shoulder,
              double depth,int tint,int kind,double offset)const{
  double edge=joint(depth+3,radius);
  double neck=min(shoulder-4.,max(edge+1.,-12.));
  double station[5]={edge-1.5,neck,shoulder,reach,reach};
  double d[5]={depth+3,depth,depth,48,44};
  double u=offset;
  for(int i=0;i<4;i++){
   V a=point(station[i],d[i],z0),b=point(station[i+1],d[i+1],z0);
   V v=b-a;double length=hypot(v.x,v.y);
   double nx=-v.y*hand/length,ny=v.x*hand/length;
   if(ny*view>0){
    V up={0,0,z1-z0};
    Mat m(tint,kind,hand*length,z1-z0,u);
    m.level=z0;
    quad(a,b,b+up,a+up,m,.89+.11*ny-.066*nx);
    quad(a+up,b+up,point(-12,43,z1),point(-12,43,z1),tint,1.09);
   }
   u+=hand*length;
  }
 }
 void build(double spring)const{
  // Keep the pier plumb beneath the springing of the end arch. Return
  // the backing into the octagon; only the narrow pier comes forward.
  masonry(0,83,80,9,6,48.35,0x7e8084,ASHLAR,hand*4);
  course(0,5,83,10,8,49.5,0x68686b);
  course(31,3,81,9,7,49,0x555557);
  course(34,3,82,9,7,49.6,0x75767b);
  course(37,6,82,9.5,7,49.8,0x86878b);
  course(43,3,81.5,9,7,49.2,0x87888b);
  course(81,2,80,9,7,49,0x747579);
  box(wall,x,50.2,0,20,7.5,5,0x6f7074);
  for(int j=0;j<3;j++){
   box(wall,x,50,5+9*j,18,7,9,j==1?0x808185:0x85868b);
   if(j!=1)box(wall,x+hand*(j?3.6:-2.5),53.5,5+9*j,.8,.2,9,0x505154,.1);
  }
  box(wall,x,50.2,32,19,7.8,3,0x626266);
  box(wall,x,50.4,35,19,8,6,0x8a8b8e);
  box(wall,x,50.2,41,17,7,4,0x898a8e);
  for(int j=0;j<4;j++)box(wall,x,50,45+j*9.5,13.5,6,9.5,j%2?0x909195:0x8b8c91);
  for(double s:{-6.,6.})box(wall,x+hand*s,53,45,2,1.3,36,0x818286,.32);
  box(wall,x,50,80.7,15.8,7,2.3,0x797a7e);
  box(wall,x,49,83,13.8,6,spring-83,0xeab574);
  bonded(wall,x-6.9,x+6.9,52.03,83,spring,0xeab574,FREESTONE,-x);
  for(int j:{-1,1})box(wall,x+j*4,52,84,1.7,2,spring-88,0xfac888);
  box(wall,x,49,spring-5,15,7,3,0xd9945e);
  box(wall,x,49,spring-2,19,8,5,0xffdfa0);
  course(146,2,80,6,3,53,0xc5874a);
  course(148,5,80,7,4,54,0xf2bf7c);
  box(wall,x+hand*.7,54.1,147.5,6.1,3.3,6,0xffd495);
  course(153,5,80,8,4,55,0xffdaa1);
 }
};
