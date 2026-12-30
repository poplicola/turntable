// Turntable • Skyway. World-space scene renderer and CGB page compiler.
// Input is a list of orthonormal camera poses. No art, emulator or libraries required.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <map>
#include <random>
using namespace std;
using U=uint8_t;
struct V{
 double x,y,z;
 V operator+(V a)const{return{x+a.x,y+a.y,z+a.z};}
 V operator-(V a)const{return{x-a.x,y-a.y,z-a.z};}
 V operator*(double k)const{return{x*k,y*k,z*k};}
 double dot(V a)const{return x*a.x+y*a.y+z*a.z;}
};
struct Pose{V pos,r,u,f;};
static_assert(sizeof(Pose)==96);
const V Y={0,1,0};
struct Face{V a,b,c; int color;};
struct Group{V p; double radius;vector<Face> faces;};
vector<Group> world;
void group(V v,double radius){world.push_back({v,radius,{}});}
void tri(V a,V b,V c,int col){world.back().faces.push_back({a,b,c,col});}
void quad(V a,V b,V c,V d,int k){tri(a,b,c,k);tri(c,d,a,k);}
double tau=6.283185307179586;
mt19937 rng;
double random01(){return rng()/4294967296.;}
double span(double a,double b){return a+(b-a)*random01();}
V radial(double t){return{sin(t),0,cos(t)};}
void solid(V origin,double r1,double r2,double h,int a,int b,int cap,int sides=8,double wide=1){
 V roof=origin+Y*h;
 for(int i=0;i<sides;i++){
  V u=radial(i*tau/sides),v=radial((i+1)*tau/sides);
  u.x*=wide;v.x*=wide;
  quad(origin+u*r1,origin+v*r1,roof+v*r2,roof+u*r2,(i*2>=sides)?a:b);
  if(r2)tri(roof,roof+u*r2,roof+v*r2,cap);
 }
}
void tower(V p,double h){
 double r=h*.128;
 solid(p,r*1.55,r*1.55,h*.09,17,16,17);
 const int a[]={23,21,23,21,23};
 for(int i=0;i<5;i++)
  solid(p+Y*(h*(.09+.14*i)), r*(1.2-i*.09), r*(1.11-i*.09),h*.14,a[i],a[i]-1,a[i]);
 solid(p+Y*(h*.79),r*1.15,r*1.15,h*.04,16,16,20);
 solid(p+Y*(h*.83),r*.62,r*.62,h*.13,31,30,30);
 for(int i=0;i<4;i++)solid(p+Y*(h*.83)+radial(i*tau/4)*r*.69,r*.085,r*.085,h*.13,16,16,16,4);
 solid(p+Y*(h*.96),r*1.1,0,h*.108,21,20,20);
 solid(p+Y*(h*1.05),r*.052,r*.052,.14*h,16,16,16,4);
 V tip=p+Y*(h*1.19);
 tri(tip,tip+V{r*1.68,-r*.26,0},tip-Y*r*.58,21);
}
void island(V c,double r,double h, bool light, double towerH=0){
 group(c+Y*(h/2),r*2+h+towerH+10);
 solid(c,r*1.46,r*1.46,.12,10,10,10,10);
 solid(c,r*1.21,r*1.21,.21,11,11,11,10);
 solid(c,r*1.15,r,.6*h,17,16,18,10);
 solid(c+Y*(h*.6),r,.91*r,h*.32,18,17,18,10);
 solid(c+Y*(h*.92),.94*r,.88*r,h*.08,14,13,15,10);
 V top=c+Y*h;
 if(light)tower(top,towerH);
 for(int i=0;i<r*1.05;i++){
  V p=top+radial(random01()*tau)*span(.36*r,.83*r);
  double s=span(1.4,4.4);
  solid(p,s*.38,0,s,13,12,12,5);
  solid(p+Y*(s*.35),s*.31,0,s*.93,14,13,12,5);
 }
}
void cloud(V p,double k){
 group(p,k*6);
 for(int n=-2;n<3;n++){
  double h=k*(1.4-.39*abs(n))*span(.82,1.22);
  V b=p+V{1.33*k*n,0,.42*k*sin(n)};
  solid(b,k,k*.85,h*.33,6,5,6,7,1.4);
  solid(b+Y*(h*.33),k*.85,k*.58,h*.67,7,6,7,7,1.4);
 }
}
void scene(const vector<Pose>& poses){
 // Build a chain of headlands, lighthouses and pine islands along the path.
 for(int n=32;n<int(poses.size())+110;n+=32){
  const auto &v=poses[min(n,int(poses.size())-1)];
  V d=v.f;d.y=0;
  if(d.dot(d)<.17)continue;
  d=d*(1/sqrt(d.dot(d)));V right={d.z,0,-d.x};
  for(int sign:{-1,1}){
   V p=v.pos+right*(sign*span(21,43))+d*(span(-7,7)+max(0,n-int(poses.size())));
   p.y=0;double radius=span(6,15),h=span(2,12);
   double dist=9999;
   for(const auto&q:poses)dist=min(dist,hypot(q.pos.x-p.x,q.pos.z-p.z));
   if(dist<radius+6)continue;
   bool beacon=(sign==((n/64)%2?-1:1)) && n%64==0;
   island(p,radius,h,beacon,beacon?span(20,37):0);
  }
 }
 for(int n=0;n<int(poses.size());n+=40){
  V p=poses[n].pos;
  for(int sign:{-1,1}){
   double r=span(25,49),h=span(32,78);
   V c={p.x+sign*span(88,152),0,p.z+span(-45,45)};
   group(c,r+h);
   solid(c,r,.34*r,h*.7,25,24,26,6);
   solid(c+Y*(h*.7),r*.34,0,.3*h,27,26,27,6);
   if((n/40)%2==(sign==1))cloud({p.x+sign*span(5,130),span(88,118),p.z+span(-66,66)},span(6,13));
  }
 }
 // Far bank at the end of the passage.
 for(int i=-6;i<7;i++){
  V c=poses.back().pos+V{double(i*24),0,135+span(0,20)};c.y=0;
  group(c,100);solid(c,38,0,span(26,68),25,24,25,6);
 }
}
const int W=160,H=144;
const int pal[32]={
 0x2755a1,0x348ece,0x65cae6,0xffe5b1, // sky
 0x65cae6,0x91bde4,0xffdcbd,0xfff7d8,
 0x184574,0x137ea0,0x26c8c6,0xc5f6dd,
 0x142f4d,0x176158,0x3bab75,0xbcdc69,
 0x202449,0x473955,0xb55f56,0xffba6e,
 0x4d294a,0xe23c38,0xff9265,0xfff5c9,
 0x414988,0x687aba,0xb4c1e6,0xffede4,
 0x301932,0xd86734,0xffbf35,0xffffa6
};
struct Canvas{
 Pose cam;double f;
 U pix[H][W];float iz[H][W];
 V view(V p){V a=p-cam.pos;return{a.dot(cam.r),a.dot(cam.u),a.dot(cam.f)};}
 V screen(V a){return {80+f*a.x/a.z,72-f*a.y/a.z,1/a.z};}
 void raster(V a,V b,V c,int color){
  V v=b-a,w=c-a;double det=v.x*w.y-v.y*w.x;if(abs(det)<.1)return;
  int xa=max(0,int(ceil(min({a.x,b.x,c.x})))), xb=min(W-1,int(floor(max({a.x,b.x,c.x}))));
  int ya=max(0,int(ceil(min({a.y,b.y,c.y})))), yb=min(H-1,int(floor(max({a.y,b.y,c.y}))));
  double d=1/det;
  for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){
   double u=((x-a.x)*w.y-(y-a.y)*w.x)*d, k=((y-a.y)*v.x-(x-a.x)*v.y)*d;
   if(u<-.00001||k<-.00001||u+k>1.00001)continue;
   double z=a.z+u*v.z+k*w.z;
   if(z>iz[y][x]){iz[y][x]=z;pix[y][x]=color;}
  }
 }
 void face(const Face& a){
  V p[]={view(a.a),view(a.b),view(a.c)},poly[5]; int n=0;
  for(int i=0;i<3;i++){
   V x=p[i],y=p[(i+1)%3];
   if(x.z>=1)poly[n++]=screen(x);
   if((x.z>=1)!=(y.z>=1))poly[n++]=screen(x+(y-x)*((1-x.z)/(y.z-x.z)));
  }
  for(int i=1;i+1<n;i++)raster(poly[0],poly[i],poly[i+1],a.color);
 }
 void draw(){
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){
   V d=cam.f+cam.r*((x-80)/f)+cam.u*((72-y)/f);
   double alt=d.y/sqrt(d.dot(d));
   iz[y][x]=0;
   if(d.y>=0){
    double dot=(d.y*.308+d.z*.912-d.x*.272)/sqrt(d.dot(d));
    pix[y][x]=dot>.994?31:dot>.989?30:alt>.49?0:alt>.187?1:alt>.045?2:3;
   }else{
    double z=-cam.pos.y/d.y;
    V p=cam.pos+d*z;
    double wave=sin(p.z*.64+sin(p.x*.46)*.74)+sin(p.x*.25-p.z*.44);
    int col=alt>-.12?8:9;
    if(z<95&&wave>1.38)col=10;
    if(z<65&&wave>1.9)col=11;
    if(z<85&&wave< -1.78)col=8;
    if(abs(d.x+.30*d.z)<.11&&wave>.8&&alt>-.36)col=11;
    pix[y][x]=col;iz[y][x]=1/z;
   }
  }
  for(const auto& g:world){
   V p=view(g.p);double r=g.radius;
   if(p.z+r<1 || p.z-r>210 || abs(p.x)>p.z*80/f+2*r || abs(p.y)>p.z*72/f+2*r) continue;
   for(const Face& face_:g.faces)face(face_);
  }
 }
};
// Select palette in weighted RGB, then retain the most costly missing shapes.
int cost[32][8],idx[32][8];
void init(){
 for(int i=0;i<32;i++)for(int p=0;p<8;p++){
  int best=999999;
  for(int k=0;k<4;k++){
   int a=pal[i],b=pal[p*4+k],r=(a>>16)-(b>>16),g=((a>>8)&255)-((b>>8)&255),bl=(a&255)-(b&255);
   int s=2*r*r+3*g*g+bl*bl;
   if(s<best){best=s;idx[i][p]=k;}
  }cost[i][p]=best;
 }
}
using Tile=array<U,16>;
struct Item{Tile t;int id,p,err=0;};
int diff(const Tile&a,const Tile&b){
 int n=0;
 for(int i=0;i<16;i+=2){
  int d=a[i]^b[i],e=a[i+1]^b[i+1];n+=__builtin_popcount(d|e)+__builtin_popcount(e);
 }return n;
}
void pack(const Canvas& c,U* page,int parity){
 Item cells[360];vector<Tile>pool;
 for(int k=0;k<360;k++){
  int x=(k%20)*8,y=(k/20)*8;
  int price[8]={};
  for(int j=0;j<8;j++)for(int i=0;i<8;i++){
   int a=c.pix[y+j][x+i];for(int p=0;p<8;p++)price[p]+=cost[a][p];
  }
  int p=min_element(price,price+8)-price;
  Tile a={};
  for(int j=0;j<8;j++)for(int i=0;i<8;i++){
   int v=idx[c.pix[y+j][x+i]][p];a[2*j]|=(v&1)<<(7-i);a[2*j+1]|=(v>>1)<<(7-i);
  }
  cells[k]={a,-1,p,1000};
 }
 auto push=[&](Tile a){
  int id=pool.size();pool.push_back(a);
  for(auto &s:cells)if(s.err){int e=diff(a,s.t);if(e<s.err){s.err=e;s.id=id;}}
 };
 for(int v=0;v<4;v++){Tile a;for(int j=0;j<16;j++)a[j]=((v>>(j&1))&1)?255:0;push(a);}
 while(pool.size()<176){
  int best=0,q=-1;
  for(int k=0;k<360;k++){
   int score=cells[k].err*(k%20>=4&&k%20<=15&&k/20>=4&&k/20<=14?3:2);
   if(score>best){q=k;best=score;}
  }
  if(q<0)break;
  push(cells[q].t);
 }
 for(size_t i=0;i<pool.size();i++)copy(pool[i].begin(),pool[i].end(),page+16*i);
 for(int k=0;k<360;k++){
  int pos=k%20+k/20*32;
  page[2816+pos]=(cells[k].id+128)&255;
  page[3392+pos]=cells[k].p+parity*8;
 }
}
#ifndef SKYWAY_RENDER_ONLY
int main(int argc,char**argv){
 if(argc!=6)return 1;
 vector<Pose> v; Pose p;
 FILE *in=fopen(argv[1],"rb");if(!in)return 2;
 while(fread(&p,sizeof p,1,in)==1)v.push_back(p);fclose(in);
 if(v.size()<2)return 3;
 rng.seed(static_cast<uint32_t>(strtoul(argv[4],nullptr,10)));init();scene(v);
 FILE *out=fopen(argv[2],"wb");if(!out)return 4;
 for(int c:pal){int value=((c&248)<<7)|((c>>6)&992)|(c>>19);fputc(value&255,out);fputc(value>>8,out);}
 int step=atoi(argv[5]);if(step<1)return 5;
 for(size_t i=0;i+1<v.size();i+=step){
  Canvas buf;buf.cam=v[i];buf.f=atof(argv[3]);buf.draw();
  U page[4096]={};pack(buf,page,i&1);fwrite(page,1,4096,out);
 }
 return fclose(out)!=0;
}
#endif
