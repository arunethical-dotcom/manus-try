#include<bits/stdc++.h>
using namespace std;
const double pi=M_PI;
const int S=2;
double sat(double x){return max(0.,min(1.,x));}
double sq(double x){return x*x;}
double frac(double x){return x-floor(x);}
double lerp(double a,double b,double r){return a+(b-a)*r;}
unsigned int mixh(unsigned int a){a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;a^=a>>16;return a;}
inline double noise(int i,int j){return mixh(i*1327217885u+j*19349663u)/4294967296.-.5;}
double per(double u,double v){double x=frac(u),y=frac(v);int i=floor(u),j=floor(v);return lerp(lerp(noise(i,j),noise(i+1,j),x),lerp(noise(i,j+1),noise(i+1,j+1),x),y);}
struct Col{
 double r,g,b;
 Col(int c=0):r(c>>16&255),g(c>>8&255),b(c&255){}
 Col(double R,double G,double B):r(R),g(G),b(B){}
 Col operator*(double k)const{return {r*k,g*k,b*k};}
 Col operator+(Col a)const{return {r+a.r,g+a.g,b+a.b};}
 int pack()const{return (int(clamp(r+.5,0.,255.))<<16)|(int(clamp(g+.5,0.,255.))<<8)|int(clamp(b+.5,0.,255.));}
};
Col blend(Col a,Col b,double k){return a*(1-k)+b*k;}
struct V{double x,y,z;V operator+(V p)const{return{x+p.x,y+p.y,z+p.z};}V operator-(V p)const{return{x-p.x,y-p.y,z-p.z};}V operator*(double k)const{return{x*k,y*k,z*k};}};
struct Axis{
 V o,u,n;
 Axis(V p={0,0,0},double a=0):o(p),u{cos(a),sin(a),0},n{-sin(a),cos(a),0}{}
 V p(double x,double y,double z)const{return o+u*x+n*y+V{0,0,z};}
 double dir()const{return atan2(u.y,u.x);}
 Axis at(double x,double y,double a=0,double z=0)const{return Axis(p(x,y,z),dir()+a);}
};
unsigned char field[768*768*3];
enum Mode {PLAIN,STONE,GREY,RUBBLE,DECK,ROOF,WOOD,TRIM,ASHLAR,FREESTONE};
struct Mat{
 Col c;int m;double w,h,bias=0,gain=1,level=0;bool single=false;double span=0;int count=0;
 Mat(int color=0,int mode=0,double width=1,double height=1,double B=0,double G=1):c(color),m(mode),w(width),h(height),bias(B),gain(G){}
 Col paint(double U,double V)const{
  double u=U*w+bias,v=V*h;
  if(m==PLAIN)return c;
  if(m==ASHLAR||m==FREESTONE){
   bool base=m==ASHLAR;
   double z=v+level;
   double rise=base?(z<32?9.:7.):9.;
   double zero=base?(z<32?5.:46.):83.;
   if(!base&&z>=146){
    // Continue up through the string course, then fit two whole courses
    // from the top of the corbel table to the walk. No sliver at the cap.
    if(z<158){zero=146;rise=12;}
    else if(z<177){zero=158;rise=9.5;}
    else{zero=177;rise=67./7;}
   }
   double pitch=(base?160.:156.)*tan(pi/8)/(base&&z<32?2.:3.);
   double row=(z-zero)/rise;
   int j=floor(row);
   double col=u/pitch+(j&1)*.5;
   if(span>0){
    // Set out full and half stones between the visible edges of the piers.
    // The end supports are wider, so their exposed bays have their own length.
    int k=clamp(int(floor(u/span)),0,count-1);
    double a=span*k+(k==0?17:9.5),b=span*(k+1)-(k==count-1?17:9.5);
    if(base){
     pitch=(b-a)*.5;
     col=(u-a)/pitch+2*k+.5*(j&1);
    }else{
     pitch=span/3;
     col=u/pitch+.5*(j&1);
    }
   }
   if(single)col=.5;
   int i=floor(col);
   double x=frac(col)*pitch,y=frac(row)*rise;
   double a=min(x,pitch-x),b=min(y,rise-y);
   double edge=min({a,b,(a+b-.87)*.707})+.09*noise(floor(u),floor(z));
   double variation=noise(i+33,j+14);
   double grain=.115*per(u*.64,z*.64)+.092*per(u*.131,z*.165)+.076*noise(floor(u*4),floor(z*4));
   if(base){
    double q=per(u*.27+2,z*.34)+.72*per(u*.54,z*.47);
    grain+=q*.092;
   }
   Col rock=c*(.998+grain+.117*variation);
   if(edge<.39)return rock*(base?.55:.57);
   if(edge<1.24){
    bool lit=(b<a?y>rise*.5:x<pitch*.5);
    return lit?rock*1.13+Col(15,16,16):rock*.855;
   }
   return rock*(.998+.018*sat(edge/2));
  }
  if(m==RUBBLE){
   int x=clamp(int(frac(U*.39+.082)*767),0,767),y=clamp(int(((1.-V)*.49+.26)*767),0,767);
   unsigned char *p=field+3*(y*768+x);
   return Col(p[0]*1.02+22,p[1]*1.0+21,p[2]*.86+15)*(.91+.22*noise(int(u*3),int(v*3))+.15*per(u*.5,v*.5)+.09*sat(min({V*10,(1-V)*6,U*19,(1-U)*19})));
  }
  if(m==ROOF){
   double t=1.-V, rows=h, j=floor(t*rows),y=frac(t*rows);
   double count=round(w*(1.-.76*(j+.5)/rows)); count=max(count,1.);
   double fu=U*count+(int(j)%2)*.5;
   double x=frac(fu),edge=abs(x-.5)*2;
   double dy=.133*pow(edge,4);
   y-=dy;
   if(y<0){j--;y+=1;x=frac(fu+.5);}
   double val=.63+.54*pow(1.-y,1.25)+.115*noise(int(U*count),int(j))+.09*(1-x);
   Col q=blend(c,0x5697ff,.145*t)*val;
   if(min(x,1.-x)*w*6/count<.40)q=q*.70;
   if(x>.04&&x<.13)q=q+Col(11,17,22)*(1-y);
   if(y<.07)q=q*.46;else if(y<.16)q=q+Col(12,30,49);
   if(y>.90)q=q*.81;
   if(j<0)q=0x142e52;
   return q;
  }
  double grain=per(u*.64,v*.64)*.126+per(u*.131,v*.165)*.09+noise(int(u*4),int(v*4))*.078;
  if(m==WOOD){
   double x=frac(u/5.2);double k=.99+grain+.35*noise(floor(u/5.2),29)+.17*per(u*1.4+sin(v*.23)*.6,v*.079)+.07*cos(u*13+.8*sin(v*.1));
   return c*(k*(x<.105?.39:x<.204?1.25:1.)*(.78+.22*sat(v/14)));
  }
  if(m==TRIM)return c*(.97+grain+V*.08);
  bool dark=m==GREY||m==DECK;double bh=m==DECK?1./3.:1./max(1.,round(h/(dark?10.5:9.2)));
  double row=V/bh;
  int j=floor(row);
  double bw=w/max(1.,round(w/(m==DECK?28:dark?23:21)));
  double x=frac(u/bw+(j%2)*.5)*bw,y=frac(row)*bh*h;
  int i=floor(u/bw+(j%2)*.5);
  double a=noise(i,j),n=grain+.115*a;
  double d=min(x,bw-x),e=min(y,bh*h-y),l=min(d,e);
  l=min(l,(d+e-.88)*.71);
  l+=.15*noise(int(u),int(v));
  Col rock=c*(1+n);
  if(m==STONE)rock=rock*(1.-.16*sat((V-.86)/.14));
  if(l<.4)return rock*(m==DECK?.43:dark?.58:.58);
  if(l<1.23){
   double f=(e<d?y>bh*h*.5:x<bw*.5)?1.13:.86;
   return rock*f+Col(16,17,16)*(f>1?1.:0);
  }
  return rock*(.991+.025*sat(l/2));
 }
};
int part_id;
struct Pixel{int owner=-1;double d=-1e5;int c=0;};
struct Target{int w,h,x,y;vector<Pixel> buf;Target(int W,int H,int X,int Y):w(W*S),h(H*S),x(X*S),y(Y*S),buf(w*h){}};
Target* canvas;int view=1;
struct Vertex{V p;double u,v;};
Vertex vertex(V p,double u,double v){return {{round(p.x*view*S*4096+.000001)/4096+canvas->x,round((p.y*view*.55-p.z)*S*4096+.000001)/4096+canvas->y,round((p.y*view+.55*p.z)*65536+.000001)/65536},u,v};}
void tri(Vertex A,Vertex B,Vertex C,const Mat &mat,double light){
 V x=A.p,y=B.p-x,z=C.p-x;double det=y.x*z.y-z.x*y.y;
 if(abs(det)<.00001)return;
 int xlo=max(0,int(floor(min({x.x,B.p.x,C.p.x})))),xhi=min(canvas->w-1,int(ceil(max({x.x,B.p.x,C.p.x}))));
 int ylo=max(0,int(floor(min({x.y,B.p.y,C.p.y})))),yhi=min(canvas->h-1,int(ceil(max({x.y,B.p.y,C.p.y}))));
 double ia=1/det;
 for(int j=ylo;j<=yhi;j++)for(int i=xlo;i<=xhi;i++){
   double a=(i+.5-x.x),b=(j+.5-x.y);
   double s=(a*z.y-b*z.x)*ia,t=(y.x*b-y.y*a)*ia;
   if(s< -1e-8||t< -1e-8||s+t>1.00000001)continue;
   auto& pix=canvas->buf[j*canvas->w+i];double depth=x.z+y.z*s+z.z*t;
   if(depth<pix.d-.00004)continue;
   double u=A.u+(B.u-A.u)*s+(C.u-A.u)*t,v=A.v+(B.v-A.v)*s+(C.v-A.v)*t;
   pix={part_id,round(depth*65536+.000001)/65536,(mat.paint(round(u*1e7)/1e7,round(v*1e7)/1e7)*(light*mat.gain)).pack()};
 }
}
void quad(V a,V b,V c,V d,Mat mat,double light=1,double v0=0,double v1=1){
 Vertex A=vertex(a,0,v0),B=vertex(b,1,v0),C=vertex(c,1,v1),D=vertex(d,0,v1);
 tri(A,B,C,mat,light);tri(A,C,D,mat,light);
}
double facing(Axis F){double x=F.n.x*view,y=F.n.y*view;return .898+.102*abs(y)-.052*x;}
void panel(Axis F,double l,double r,double y,double z,double t,Mat m,double val=1){
 if(F.n.y*view<.000001)return;
 quad(F.p(l,y,z),F.p(r,y,z),F.p(r,y,t),F.p(l,y,t),m,val*facing(F));
}
void bonded(Axis g,double l,double r,double d,double low,double high,int color,int kind,double origin=0,double bay=0,int count=0){
 Mat m(color,kind,r-l,high-low,l+origin);
 m.level=low;m.span=bay;m.count=count;m.single=r-l<18;
 panel(g,l,r,d,low,high,m);
}
void cap(Axis F,double l,double r,double a,double b,double z,Mat m){quad(F.p(l,a,z),F.p(r,a,z),F.p(r,b,z),F.p(l,b,z),m);}
void box(Axis F,double x,double y,double z,double w,double d,double h,int C,double bevel=.75){
 Axis G=F.at(x,y);double b=min({bevel,h*.3,w*.25,d*.25});
 for(int j=0;j<4;j++){Axis f=G.at(0,0,j*pi*.5);double L=(j%2?d:w)*.5,Y=(j%2?w:d)*.5;
 if(f.n.y*view<=0)continue;
 panel(f,-L,L,Y,z,z+h,{C,TRIM,L*2,h},.96);
 panel(f,-L,L,Y+.008,z,z+b,C,.57);panel(f,-L,L,Y+.009,z+h-b,z+h,C,1.19);
 panel(f,-L,-L+b,Y+.01,z,z+h,C,j%2?.75:1.14);panel(f,L-b,L,Y+.01,z,z+h,C,.69);
 }
 cap(G,-w/2,w/2,-d/2,d/2,z+h,{C,TRIM,w,d,0,1.13});
}
void rod(V a,V b,double r,int color){
 double dx=(b.x-a.x)*view,dy=(b.y-a.y)*view*.55-b.z+a.z,L=hypot(dx,dy);
 if(L<.00001)return;
 V s={-dy/L*view,0,-dx/L};
 for(int i=0;i<6;i++){
  double f=-1.+i/3.,g=f+1./3.;V off={0,.18*view,0};
  quad(a+s*(r*f)+off,b+s*(r*f)+off,b+s*(r*g)+off,a+s*(r*g)+off,{color,PLAIN,1,1,0,array<double,6>{.46,.79,1.24,1.07,.83,.46}[i]});
 }
}
void ball(V p,double r,int color){
 for(int i=0;i<12;i++){double a=pi*i/12.,b=pi*(i+1)/12.;
 for(int j=0;j<16;j++){double d=2*pi*j/16.,e=2*pi*(j+1)/16.;
 auto P=[&](double u,double v){return p+V{r*cos(u)*sin(v),r*sin(u)*sin(v),r*cos(v)};};
 double l=.88+.32*cos(a)-.17*view*cos(d)*sin(a);
 quad(P(d,a),P(e,a),P(e,b),P(d,b),{color,PLAIN,1,1,0,l});}}
}
int sand=0xfacc8d,cream=0xf7d9a1,trim=0xeeb876,grey=0x85868b,blue=0x245acb,gold=0xffb944;
void arch(Axis f,double x,double y,double bottom,double spring,double r,double ring,bool deep,bool door=false,int bars=0,bool shut=false){
 if(f.n.y*view<1e-5)return;
 int n=r>40?25:13;
 auto P=[&](double a,double rad,double k){return f.p(x+cos(a)*rad,y+k,spring+sin(a)*rad);};
 int ink=0x814c2a;
 if(deep){
  panel(f,x-r,x+r,y+.02,bottom,spring+.01,0x1e1419);
  for(int i=0;i<n;i++){
   double a=pi*i/n,b=pi*(i+1)/n;
   quad(f.p(x,y+.02,spring),P(a,r+.4,.02),P(b,r+.4,.02),f.p(x,y+.02,spring),0x20151a);
  }
  if(door||shut){
   double h=spring-bottom+r;
   int m=int(r*2.2);
   for(int i=0;i<m;i++){
    double a=-r+2*r*i/m,b=-r+2*r*(i+1)/m;
    double top=spring+sqrt(max(0.,r*r-sq((a+b)*.5)))-1.;
    panel(f,x+a,x+b,y+.11,bottom+.25,top,{0x965122,WOOD,b-a,top-bottom,a});
   }
   double k=door?.67:1.3;
   panel(f,x-1.2,x+1.2,y+.3,bottom,spring+r-1,0x573216);
   for(int side:{-1,1}){
    for(double hh:{.16,.47,.74}){
     double len=(hh>.7?.79:.96)*r;
     box(f,x+side*len*.51,y+.5,bottom+h*hh,len,.8,2.7*k,0x453a35,.42);
     for(double u:{.16,.48,.86})ball(f.p(x+side*len*u,y+1.2,bottom+h*hh+1.4*k),k*.79,0xe6b55f);
    }
    double z=bottom+h*.40;
    ball(f.p(x+side*r*.21,y+1.4,z),1.52*k,0x47392d);
    for(int i=0;i<14;i++){
     auto Q=[&](int j){return f.p(x+side*r*.21+cos(j*pi/7)*k*2.5,y+2,z+(sin(j*pi/7)-1)*2.7*k);};
     rod(Q(i),Q(i+1),.88*k,0xe6ab4b);
    }
   }
   panel(f,x-.51*k,x+.51*k,y+1.26,bottom,spring+r,0x372016);
  }
  if(bars){
   for(double u=-r+4;u<r-1;u+=8){
    double z=spring+sqrt(r*r-u*u);box(f,x+u,y+.6,bottom+bars,2.4,1.4,z-bottom-bars,0x48444a);
    quad(f.p(x+u-1.6,y+1.6,bottom+bars),f.p(x+u+1.6,y+1.6,bottom+bars),f.p(x+u,y+1.6,bottom+bars-6),f.p(x+u,y+1.6,bottom+bars-6),0x544d48);
   }
   for(double z=bottom+bars+5;z<spring+r-3;z+=9){
    double len=sqrt(max(0.,r*r-sq(max(0.,z-spring))));
    box(f,x,y+1.7,z,2*len,1,2.4,0x615858,.63);
    for(double u=-r+4;u<len;u+=8)if(u>-len)ball(f.p(x+u,y+2.4,z+1.2),.73,0xe7c282);
   }
  }
 }
 for(int i=0;i<n;i++){
  double a=pi*i/n,b=pi*(i+1)/n,R=r+ring+(i==n/2?ring*.26:0),near=3+(i==n/2?1:0);
  quad(P(a,r,-.12),P(b,r,-.12),P(b,r,near),P(a,r,near),0x975d33,.81);
  auto strip=[&](double u,double v,double d,double e,int col,double gain=1){quad(P(u,d,near),P(v,d,near),P(v,e,near),P(u,e,near),col,gain*facing(f));};
  strip(a,b,r-.3,R+.1,ink);strip(a+.33/r,b-.28/r,r+.47,R-.42,i==n/2?0xffda8b:0xf4c88b,.98+.09*noise(i,40));
  strip(a+.38/r,b-.35/r,R-1.26,R-.51,0xffedb5);
  strip(a+.4/r,b-.41/r,r+.48,r+1.2,0xd08d51);
 }
 if(deep){
 for(int sign:{-1,1}){
  double X=x+sign*(r+ring*.5),H=spring-bottom;int m=max(1,int(round(H/10)));
  for(int j=0;j<m;j++)box(f,X,y+1.5,bottom+j*H/m,ring+.4,3,H/m+.01,j%2?0xf0bd7e:0xe9b47a,.6);
  box(f,X,y+1.7,spring-2,ring+3,4.5,3.5,cream);
 }
 }
}
void merlon(Axis f,double x,double y,double z){
 box(f,x,y,z,16,14,13.8,0xf4c17d,1.);
 box(f,x,y,z+.2,16.9,14.8,1.9,0xeeb575,.5);
 box(f,x,y,z+12.45,17,14.7,1.65,0xc58950);
 box(f,x,y,z+14,18,15.8,4.7,0xffe4a5,1.);
}
// Return the exposed edge of the octagon on a line parallel to the wall.
// "side" is the signed offset from the centreline in the wall's local frame.
double tower_edge(Axis wall,Axis tower,double side,double radius){
 V delta=wall.p(0,side,0)-tower.o;
 double edge=1e9;
 for(int i=0;i<8;i++){
  V normal=tower.at(0,0,i*pi/4).n;
  double toward=normal.x*wall.u.x+normal.y*wall.u.y;
  if(toward>1e-8)edge=min(edge,(radius-normal.x*delta.x-normal.y*delta.y)/toward);
 }
 return edge;
}
#include "abutment.inc"
void wall(Axis f,double length,int N,Axis first,Axis last){
 auto back=f.at(length,0,pi);
 auto start=[&](int sign){return tower_edge(f,first,sign*48,78)+16.0;};
 auto finish=[&](int sign){return length-tower_edge(back,last,-sign*48,78)-16.0;};
 for(int k:{0,1}){
  Axis g=k?back:f;
  if(g.n.y*view<=.0001)continue;
  double left=k?length-finish(-1):start(1);
  double right=k?length-start(-1):finish(1);
  double b=(right-left)/N,spring=144-b*.5;
  // Both ends are dimensioned in the same local frame as the arches.
  Abutment{g,k?last:first,left,1}.build(spring);
  Abutment{g,k?first:last,right,-1}.build(spring);
  for(double l:{left-32,right})
   panel(g,l,l+32,48,0,83,{0x818286,ASHLAR,32,83,l});
  bonded(g,left-32,right+32,48,81,177,0xf6c485,FREESTONE,-left,b,N);
  for(int i=0;i<N;i++){
   Axis t=g.at(left+i*b,0);double x=b/2.,r=x-8,h=spring;
   panel(t,0,b,48,0,81,{0,RUBBLE,b,81});
   for(int j=0;j<24;j++){
    double a=pi*j/24.,d=pi*(j+1)/24.;
    auto Q=[&](double u,double R){double X=x+R*cos(u),Z=h+R*sin(u);return vertex(t.p(X,48.028,Z),X/b,(Z-83)/94.);};
    Mat stone(0xf6c485,FREESTONE,b,94,i*b);stone.level=83;stone.span=b;stone.count=N;
    for(int m=0;m<8;m++){double r1=r-8+m,r2=r1+1;double br=facing(t)*(1-.34*pow((m+.5)/8.,2));tri(Q(a,r1),Q(d,r1),Q(d,r2),stone,br);tri(Q(a,r1),Q(d,r2),Q(a,r2),stone,br);}
   }
   arch(t,x,48,83,h,r,7,false);

   box(t,x,48.3,79.8,b,2,3.5,0x8b8a87,.46);
   box(t,x,48.6,144,b,2,3.5,0xc3834a,.7);
   for(int j=0;j<7;j++)box(t,(j+.5)*b/7,49.5,147,6,4,6,0xf3c589);
   box(t,x,49,153,b,6,5,cream,1);
   bonded(t,0,b,48.12,158,177,0xfacd91,FREESTONE,i*b,b,N);
  }
  for(int i=1;i<N;i++){
   Axis t=g.at(left+i*b,0);double h=spring;
   for(int j=0;j<8;j++)box(t,0,49,j*10,16,6,10,j%2?0x89898b:0x7e8081,.72);
   box(t,0,49,0,20,8,8,0x6b6c6e); box(t,0,49,34,18,7,4,0x8b8d8f);
   box(t,0,49,78,18,6,5,grey);
   box(t,0,49,83,13.8,6,h-83,0xeab574);
   bonded(t,-6.9,6.9,52.03,83,h,0xeab574,FREESTONE,0);
   for(int j:{-1,1})box(t,j*4,52,84,1.7,2,h-88,0xfac888);
   box(t,0,49,h-5,15,7,3,0xd9945e);
   box(t,0,49,h-2,19,8,5,cream);
  }
 }
 double b=length/N;
 for(int i=0;i<N;i++)cap(f,b*i,b*(i+1),-48,48,177,{0x838286,DECK,b,96});
 for(int sign:{-1,1}){
  // Clear the tower at the inner corners of the two merlon caps.
  double l=tower_edge(f,first,sign*33.1,78)+10;
  double r=length-tower_edge(back,last,-sign*33.1,78)-10;
  int n=max(1,int(round((r-l)/28)));
  double pitch=(r-l)/n;
  int lo=floor((start(sign)-18-l)/pitch),hi=ceil((finish(sign)+18-l)/pitch);
  for(int i=lo;i<hi;i++){
   double x=l+(i+.5)*pitch;
   box(f,x,sign*41,176.9,pitch,14,10.5,0xf4c385,.65);
   box(f,x,sign*41,187.4,pitch,15,3.3,0xf9cc91,.77);
  }
  for(int i=0;i<=n;i++)merlon(f,l+i*pitch,sign*41,190.7);
 }
}
void band(Axis f,double r,double z,double h,int col,int mode=TRIM,double brightness=1){
 double w=r*tan(pi/8);
 for(int j=0;j<8;j++){Axis g=f.at(0,0,j*pi/4);
 if(mode==ASHLAR||mode==FREESTONE)bonded(g,-w,w,r,z,z+h,col,mode,w);
 else panel(g,-w,w,r,z,z+h,{col,mode,w*2,h,0,brightness});
 quad(g.p(-w,r,z+h),g.p(w,r,z+h),g.p(w*.82,r*.82,z+h),g.p(-w*.82,r*.82,z+h),col,1.14);
 }
}
void crown(Axis f,double r,double z,double h,int col){
 band(f,r-1,z-2,2,z<82?0x605b60:0x895937,PLAIN,.89);
 band(f,r,z,h,col);
 band(f,r+.1,z,h*.18,col,PLAIN,.68);band(f,r+.15,z+h-1.1,1.2,col,PLAIN,1.22);
}
// Octagonal foundations. The fine courses above the ledge and heavy
// foot stones below it each wrap the full circumference in running bond.
void tower_foot(Axis f){
 band(f,80,0,83,0x898a8e,ASHLAR);
 crown(f,83,0,5,0x737579);
 band(f,81,31,3,0x49484b);
 band(f,82,34,3,0x737479);
 band(f,82.4,37,5,0x8a8b8f);
 band(f,82.5,42,1,0xa7a8aa);
 band(f,81.6,43,2.5,0x898a8e);
 band(f,81.7,45.5,.65,0xadaeb0);
 band(f,80.2,81,2,0x757579);
}
void tower(Axis f,int passage,int gateSide=0,bool river=false){
 if(river){band(f,100,-11,13,0x77777a);crown(f,101,-4,5,0x9c9b99);for(int j=0;j<8;j++){Axis a=f.at(0,0,j*pi/4);cap(a,-40,40,69,98,1.2,{0x8a8988,GREY,80,29});}}
 tower_foot(f);
 band(f,78,83,183,sand,FREESTONE);
 crown(f,80,146,6,0xf1c185);crown(f,80,244,6,0xf5c58a);
 for(int i=0;i<8;i++){
  Axis g=f.at(0,0,i*pi/4);
  if(g.n.y*view<1e-6)continue;
  for(double sign:{-1.,1.}){
    double u=sign*(78*tan(pi/8)-1.75);
    for(int row=0;row<7;row++)box(g,u,78.24,83+row*9,3.1,1.35,9,0xffd99a,.32);
    double levels[]={152,158,167.5,177,177+67./7,177+134./7,177+201./7,177+268./7,177+335./7,177+402./7,244};
    for(int row=0;row<10;row++)box(g,u,78.24,levels[row],3.1,1.35,levels[row+1]-levels[row],0xffd69b,.32);
    for(int row=0;row<5;row++)box(g,sign*(80*tan(pi/8)-1.65),80.15,46+row*7,3,1.2,7,0x909196,.32);
   }
  if(i==0){
   double offset=0;
   arch(g,offset,83.4,0,35,14.5,5.5,true,true);
   box(g,offset,85,0,42,6,2.2,0x999497);
   box(g,offset,83,56,43,6,4.6,cream);
  }
  bool hole=passage&(1<<i);
  if(hole){
   arch(g,0,78.7,177,211,19,5.8,true);
   box(g,0,79,177,50,6,2.2,0xebe0c2);
   box(g,0,78.6,237,56,4,4,0xf1bf7b);
  }
  if(!(i%2)&&!hole&&(gateSide||river||i!=4)){
   for(int z:{96,181}){
    if(gateSide&&i!=0&&i!=4)continue;
    if(i==4&&passage!=0&&(passage==72||passage==36))continue;
    box(g,0,78.2,z,11,2,33,0xffda98,.8);
    panel(g,-2.45,2.45,79.26,z+3,z+32,0x351f19);box(g,0,79,z,13,2,3,0xe8b26b);
   }
  }
  for(int i=-2;i<=2;i++)box(g,i*12.7,79,253,8.4,5,10,0xf3c485);
 }
 crown(f,80,249,4,0xffd799);crown(f,83,262,6,0xe9b174);
 band(f,82.6,268,4,0x41343c);
 double R[]={87,76,62,49,36,25,15,8,3},Z[]={272,281,295,310,327,345,364,382,396};
 for(int j=0;j<8;j++){
  Axis g=f.at(0,0,j*pi/4);
  auto Q=[&](int m,int k,double lift=0.){return g.p(k*R[m]*tan(pi/8),R[m],Z[m]+lift);};
  double val=.94+.09*(g.n.y*view)+.09*(-g.n.x*view);
  for(int i=0;i<8;i++){
   int n=max(1,int(round((R[i]+R[i+1])*.067)));
   int m=i<6?2:1;
   for(int j=0;j<m;j++){auto A=[&](int r,int k){double t=r/double(m);return Q(i,k)*(1-t)+Q(i+1,k)*t;};
   quad(A(j,-1),A(j,1),A(j+1,1),A(j+1,-1),{blue,ROOF,double(n),1.03,0,val*(j?.98:1.)});}
   rod(Q(i,-1,1.4),Q(i+1,-1,1.4),1.85,gold);
  }
  rod(Q(0,-1),Q(0,1),1.55,0x233960);ball(Q(0,-1,1),3.5,gold);
 }
 ball(f.p(0,0,395),6,0xd58730);ball(f.p(0,0,401),5.6,gold);
 rod(f.p(0,0,402),f.p(0,0,416),1.45,gold);
}
void gate(Axis f,bool closed,bool side,double extent){
 for(int j=0;j<2;j++){
  Axis g=f.at(0,0,j*pi);if(g.n.y*view<.001)continue;
  double y=51;
  for(int k:{-1,1}){
   double extra=side?(extent-160)*.5:0;double x=k*(104+extra);
   panel(g,x-46-extra,x+46+extra,y,0,83,{grey,GREY,92,83});bonded(g,x-46-extra,x+46+extra,y,83,167,sand,FREESTONE);
   box(g,x,y,79,92+2*extra,4,5,0xaba3a0);
   Axis inset=g.at(k*58,0,k*pi/2);
   panel(inset,-51,51,0,0,93,{0x726d72,GREY,102,93,0,.89});
  }
  double r=58,h=92;
  for(int i=0;i<32;i++){
   double t=pi*i/32,s=pi*(i+1)/32;
   double a=r*cos(s),b=r*cos(t),z=h+r*sin(s),Z=h+r*sin(t);
   auto Q=[&](double x,double k){return vertex(g.p(x,y,k),(x+58)/116.,(k-83)/84.);};
   Mat stone(sand,FREESTONE,116,84,-58);stone.level=83;
   tri(Q(a,z),Q(b,Z),Q(b,167),stone,facing(g));tri(Q(a,z),Q(b,167),Q(a,167),stone,facing(g));
   quad(g.p(a,-y,z),g.p(b,-y,Z),g.p(b,y,Z),g.p(a,y,z),0x826850);
  }
  arch(g,0,51.1,0,92,58,11,false);
  for(int k:{-1,1}){
   for(int i=0;i<9;i++)box(g,k*63.5,52.5,i*92./9,11.1,4,92./9,0xf4c98b);
   box(g,63.5*k,53,89,14,6,5,cream);
  }
  if(closed){
   arch(g,0,51.15,0,92,58,11,true,false,0,true);
  }else{
   for(double x=-54;x<57;x+=9){
    double z=92+sqrt(58*58-x*x);
    box(g,x,41,86,3.2,3,z-80,0x494344);
    quad(g.p(x-2.5,43,87),g.p(x+2.5,43,87),g.p(x,43,78),g.p(x,43,78),0x554945);
   }
   for(int i=0;i<6;i++){
    double z=90+i*10,X=sqrt(58*58-sq(z-92));box(g,0,43,z,2*X,2,3,0x605958,.76);
    for(int j=-6;j<=6;j++)if(abs(j*9)<X)ball(g.p(j*9,44.4,z+1.6),1.05,0xb6976b);
   }
  }
  if(side){box(g,0,51.2,156,extent*2-40,4,5,0xdfaa68);continue;}
  bonded(g,-120,120,51,167,237,sand,FREESTONE);
  box(g,0,52,164,240,6,6,0xf8cf92);box(g,0,52,225,240,6,6,cream);
  for(int i=-2;i<=2;i++){
   double x=i*30;
   arch(g,x,51.3,179,201,8.5,4,true);
   box(g,x,54,177,26,5,3.3,cream);
  }
  for(int i=-6;i<=6;i++)box(g,12*i,53,216,7,5,8,0xe8ae68);
  auto sh=[&](double w,double H,int col,double y){
   quad(g.p(-w,y,170),g.p(w,y,170),g.p(w,y,170+H*.44),g.p(-w,y,170+H*.44),col);
   quad(g.p(-w,y,170),g.p(0,y,170-H*.56),g.p(0,y,170-H*.56),g.p(w,y,170),col);
  };
  sh(17,42,0x6c3519,57);sh(16,40,0xfbc465,57.2);sh(13.6,34,0xab2621,57.4);
  rod(g.p(-9,58,174),g.p(0,58,165),1.7,gold);rod(g.p(0,58,165),g.p(9,58,174),1.7,gold);ball(g.p(0,58.5,178),3.1,gold);
  for(int i=0;i<6;i++){
   double t=i/6.,e=(i+1)/6.;
   auto p=[&](double x,double u){return g.p(x,58*(1.-u),232+64*u);};
   quad(p(-110,t),p(110,t),p(110,e),p(-110,e),{blue,ROOF,32,1.,0,1+i*.017});
   rod(p(-110,t),p(110,t),.95,0x182e68);
  }
  rod(g.p(-110,0,296),g.p(110,0,296),2.65,0xf2ad46);
 }
}
#include "river.inc"
void output(Target& t,string file){
 int W=t.w,H=t.h;vector<unsigned char>a(W*H); vector<unsigned short> ids(W*H/4);
 #pragma omp parallel for
 for(int y=0;y<H-1;y+=2)for(int x=0;x<W-1;x+=2){
  Col sum;int n=0;
  for(int i=0;i<2;i++)for(int j=0;j<2;j++){
    int X=x+i,Y=y+j,k=Y*W+X;Pixel p=t.buf[k];if(p.d< -1e4)continue;
    double f=1.;if(X>=2&&X<W-2&&Y>=2&&Y<H-2){
      double front=0,back=0;
      for(int d:{-2,2,-2*W,2*W}){
       auto q=t.buf[k+d];front=max(front,sat((p.d-q.d-4)*.045));back=max(back,sat((q.d-p.d-5)*.04));
      }f=1.-.34*front-.11*back;
    }
    sum=sum+Col(p.c)*f;n++;ids[(y*W+x*2)/4]=p.owner+1;
  }
  int off=y*W+x*2;
  if(n){int u=(sum*(1./n)).pack();a[off]=u>>16;a[off+1]=u>>8;a[off+2]=u;a[off+3]=round(n*255./4);}
 }
 ofstream out(file+".rgba",ios::binary);out.write((char*)a.data(),a.size());
 ofstream idFile(file+".ids",ios::binary);idFile.write((char*)ids.data(),ids.size()*2);
}
struct Part{int type,id;double x,y,a,l;int b,c;double x1,y1,x2,y2;};
int main(int argc,char**argv){
 ifstream in("stone.raw",ios::binary);in.read((char*)field,sizeof(field));if(!in)return 1;
 ifstream loc("map.txt");vector<Part> parts;Part t;
 while(loc>>t.type>>t.id>>t.x>>t.y>>t.a>>t.l>>t.b>>t.c>>t.x1>>t.y1>>t.x2>>t.y2)parts.push_back(t);
 if(argc>1){int gid=atoi(argv[1]);Part center;for(auto p:parts)if(p.id==gid&&p.type==3)center=p;center.x+=center.l*.5*cos(center.a);center.y+=center.l*.275*sin(center.a);double a=(atoi(argv[2])?0:pi)-center.a;for(auto& p:parts){double x=p.x-center.x,y=(p.y-center.y)/.55;p.x=x*cos(a)-y*sin(a);p.y=(x*sin(a)+y*cos(a))*.55;p.a+=a;double dx=p.type?0:p.l*cos(p.a),dy=p.type?0:p.l*sin(p.a)*.55;p.x1=p.x+min(dx,0.)-300;p.y1=p.y+min(dy,0.)-440;p.x2=p.x+max(dx,0.)+300;p.y2=p.y+max(dy,0.)+140;}}
 int X,Y,w,h,closed;string name;
 while(cin>>X>>Y>>w>>h>>closed>>name){
  Target scene(w,h,-X,-Y);canvas=&scene;
  for(int idx=0;idx<(int)parts.size();idx++){auto p=parts[idx];part_id=idx;
   if(p.x2<X||p.x1>X+w||p.y2<Y||p.y1>Y+h)continue;
   Axis f({p.x,p.y/.55,0},p.a);
   if(p.type==0){
    // plan.cjs starts and stops each straight run 60 units from each tower centre.
    auto anchor=[&](double along){
     V pos=f.p(along,0,0);
     for(auto& t:parts)if(t.type==1&&hypot(pos.x-t.x,pos.y-t.y/.55)<.01)
       return Axis({t.x,t.y/.55,0},t.a);
     throw runtime_error("Missing end tower on wall "+to_string(p.id));
    };
    wall(f,p.l,p.b,anchor(-60),anchor(p.l+60));
   }
   if(p.type==1)tower(f,int(p.l),p.b,p.c);
   if(p.type==2){
    gate(f,closed,p.b,p.l);
    if(p.b){
     double L=p.l-55;cap(f,-L,L,-50,50,177,{0x8d8b88,DECK,268,100});
     for(int j:{0,1}){
      Axis g=f.at(0,0,j*pi);
      panel(g,-L,L,51,166,177,{sand,STONE,258,11});
      box(g,0,52,164,2*L,6,6,cream);
      for(int sg:{-1,1})box(g,sg*(p.l-64),42,177,41,16,14,0xf3c385);int n=round((p.l-83)*2/27);double pitch=(2*p.l-166)/n;for(int i=0;i<n;i++){double u=(i+.5-n*.5)*pitch;
       box(g,u,42,177,pitch,16,14,0xffcb86);
       merlon(g,u,42,191);
      }
     }
    }
   }
   if(p.type==3)water_gate(f,p.l);
  }
  output(scene,name);cout<<name<<endl;
 }
}
