// Offline tile quantizer. A single replacement for every use of the same
// pattern within a band keeps still walls from sparkling while turning.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <vector>
#include <map>
#include <cmath>
using namespace std;
using Tile=array<unsigned char,16>;
struct Bits {
    uint64_t lo=0,hi=0;
    explicit Bits(const Tile& t){
        for(int i=0;i<8;i++){
            lo=(lo<<8)|t[i*2];
            hi=(hi<<8)|t[i*2+1];
        }
    }
    int cost(Bits other) const {
        auto x=lo^other.lo,y=hi^other.hi;
        // Penalize large jumps across the four color ramp more than dither.
        return __builtin_popcountll(x|y)+3*__builtin_popcountll(y&~x)
               +8*__builtin_popcountll(x&y&~(lo^hi));
    }
};
struct Pattern {
    int n=0, to=-1, cost=1024;
    Tile tile;
    Bits bits;
    Pattern(const Tile& t): tile(t),bits(t) {}
};
int main(int argc,char **argv){
    if(argc!=4)return 1;
    vector<Tile> pages;Tile tile;
    while(cin.read((char*)tile.data(),16))pages.push_back(tile);
    if(pages.size()%1024||pages.empty())return 2;
    for(int band=0;band<3;band++){
        int goal=atoi(argv[band+1])*1024;
        vector<Pattern> patterns;
        map<Tile,int> index;
        vector<pair<int,int>> refs;
        for(int i=0;i<(int)pages.size();i++){
            int pos=i%1024;
            if(pos>=960 || (pos%12)/4!=band)continue;
            auto r=index.emplace(pages[i],int(patterns.size()));
            int id=r.first->second;
            if(r.second)patterns.emplace_back(pages[i]);
            patterns[id].n++;
            refs.emplace_back(i,id);
        }
        vector<int> ids;
        for(int i=0;i<(int)patterns.size();++i)ids.push_back(i);
        auto rank=[&](int i){return patterns[i].cost*sqrt(double(patterns[i].n));};
        vector<Bits> added;
        int made=0;
        while(made<goal && ids.size()){
            stable_sort(ids.begin(),ids.end(),[&](int a,int b){return rank(a)>rank(b);});
            int take=min(int(ids.size()),min(goal-made,made?max(1,goal/18):goal/4));
            added.clear();
            for(int j=0;j<take;j++){
                auto& p=patterns[ids[j]];
                added.push_back(p.bits);p.to=ids[j];p.cost=0;
            }
            for(int j=take;j<(int)ids.size();j++){
                auto &p=patterns[ids[j]];
                for(int k=0;k<take;k++){
                    int d=p.bits.cost(added[k]);
                    if(d<p.cost){p.cost=d;p.to=ids[k];if(d==1)break;}
                }
            }
            ids.erase(ids.begin(),ids.begin()+take);
            made+=take;
        }
        long changed=0,cost=0;
        for(auto [i,k]:refs){
            auto& p=patterns[k];auto& target=patterns[p.to];
            changed+=__builtin_popcountll((p.bits.lo^target.bits.lo)|(p.bits.hi^target.bits.hi));
            cost+=p.cost;
            pages[i]=target.tile;
        }
        cerr<<"Band "<<band<<" "<<patterns.size()<<" -> "<<made<<" tiles, changed "<<100.0*changed/(64*refs.size())<<"% pixels, MSE "<<cost/(64.0*refs.size())<<"\n";
    }
    cout.write((char*)pages.data(),pages.size()*16);
}
