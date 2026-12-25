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
 void build(double spring)const{
  // Flared, stepped foot and a string course carried off the tower.
  course(0,5,83,22,13,63,0x74757b,-1,1.5);
  const double unit=83./8;
  for(int i=0;i<3;i++){
   double a=max(5.,i*unit),b=min(31.,(i+1)*unit);
   course(a,b-a,80,20-i,12-i,61-i,0x909198,i,1);
  }
  course(31,2,82,20,12,61,0x757680);
  course(33,4,82,20,12,61,0xa09fa1,-1,0,1.4);
  for(int i=3;i<8;i++){
   double a=max(37.,i*unit),b=min(78.,(i+1)*unit),batter=(i-3)*.7;
   course(a,b-a,80,17-batter,10-batter,58-batter,0x959699,i,.7);
  }
  course(78,2,81,16,10,58,0x73757c);
  course(80,3,81,16,10,58,0xaaa8a3,-1,0,1.3);
  // Sandstone respond and stepped impost under the arch.
  course(83,3,78,14,9,56.5,0xe8ae6e);
  course(86,2,78,13,8,56,0xffda95);
  double step=(spring-6-88)/2;
  for(int i=0;i<2;i++)course(88+i*step,step,78,10,6,54.5,0xf2bf7c,i);
  // Two narrow fillets turn the load of the arch into the plinth.
  for(double s:{-2.,4.}){
   box(wall,x+hand*s,54.8,87.4,2.2,2.6,spring-92,0xfbd18c,.48);
  }
  course(spring-6,2,78,11,7,55,0xc8874a);
  course(spring-4,3,78,12,8,56,0xefb673);
  course(spring-1,4,78,14,10,57,0xffdfa0);
  // Carry the shoulder up to the corbel table, set back from the voussoirs.
  double upper=spring+3,dh=(146-upper)/4;
  for(int i=0;i<4;i++)course(upper+dh*i,dh,78,-.5+i*1.45,-3+i*1.45,51,0xf6c588,i);
  course(146,2,80,6,3,53,0xc5874a);
  course(148,5,80,7,4,54,0xf2bf7c);
  box(wall,x+hand*.7,54.1,147.5,6.1,3.3,6,0xffd495);
  course(153,5,80,8,4,55,0xffdaa1);
  for(int i=0;i<2;i++)course(158+i*9.5,9.5,78,4,1,50.5,0xf7cd8f,i);
 }
};
