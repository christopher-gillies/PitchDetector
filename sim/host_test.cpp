// Desktop test: synthesizes notes, runs the REAL pitch.h, fails (exit 1) if accuracy drops.
//
// make() invents a note, adc() turns it into 10-bit readings, Chain copies what main.cpp does with
// them, play() compares the result with the true pitch, and main() sets the pass marks.
// The random numbers always start from the same seed, so every run on one computer gives the same result.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <vector>
#include <string>
#include "../src/pitch.h"
using namespace std;
static double R1=650, C1=2.2e-7;   // measured filter values, change with --rc
static unsigned seed=1; static double U(){return rand()/(double)RAND_MAX;}
// How much of a tone gets through the two-stage RC filter (R1, R2, C1, C2): 1 = all of it.
static double filt(double f){double x=2*M_PI*f*R1*C1;return 1/sqrt(pow(1-x*x,2)+9*x*x);}

// A note: n overtones, each with its strength, phase, frequency and fading speed.
struct Tone{ double f; int n; double a[24],ph[24],fr[24],dec[24]; double amp,noise,dc; };
// kind: 0 guitar, 1 piano (stiff strings: overtones slightly sharp; bass has a weak fundamental)
Tone make(double f,int kind,double amp){
  Tone t; t.f=f; t.n=0; t.amp=amp; t.noise=3; t.dc=(U()-.5)*20; double sum=0;
  double key=49+12*log2(f/440), B=kind?1e-4*pow(2,fabs(key-30)/10.):3e-5;
  double top=kind? (key<20?.25+.02*key:.65) : .8;
  for(int h=1;h<=20;h++){ double fh=h*f*sqrt(1+B*h*h)/sqrt(1+B); if(fh>15000)break;
    double g=pow(top,h-1)*(.5+U()); if(kind&&f<70&&h==1)g*=.35; if(kind&&key>50)g=pow(.35,h-1)*(.6+.8*U());
    if(h==1&&!(kind&&f<70)) g=max(g,.7);
    g*=filt(fh); t.a[t.n]=g;t.ph[t.n]=U()*2*M_PI;t.fr[t.n]=fh;t.dec[t.n]=(kind?.4+f/500:.8)*(1+.2*h);t.n++; }
  double f0=filt(f); for(int i=0;i<t.n;i++)sum+=t.a[i]; for(int i=0;i<t.n;i++)t.a[i]*=(f0)/sum; return t; }
// The Arduino's reading, 0 to 1023, s seconds after the note is struck.
int adc(const Tone&t,double s){ double v=0;for(int i=0;i<t.n;i++)v+=t.a[i]*exp(-s*t.dec[i])*sin(2*M_PI*t.fr[i]*s+t.ph[i]);
  double r=512+t.dc+t.amp*v+(U()-.5)*t.noise; return r<0?0:r>1023?1023:(int)r; }

// Same capture steps as main.cpp: 10-bit reading, minus baseline, scaled into 8 bits.
// This is a copy of listen() and ADC_vect: if you change them, change this too.
// The .16 is an allowance, in seconds, for the math and screen between frames.
struct Chain{ Tracker tr; int base=512; uint8_t shift=2; double now=.03; int8_t buf[BUFFER_SIZE];
  float frame(const Tone&t){ double fs=16e6/RANGES[tr.range].ticks; int lo=1023,hi=0; long sum=0;
    for(int i=0;i<BUFFER_SIZE;i++){int r=adc(t,now+i/fs);lo=min(lo,r);hi=max(hi,r);sum+=r;int v=(r-base)>>shift;buf[i]=v>127?127:v<-127?-127:v;}
    now+=BUFFER_SIZE/fs+.16; base=sum/BUFFER_SIZE; int p=max(hi-base,base-lo); uint8_t s=p>250?3:p>125?2:p>62?1:0; 
    bool clip=s>shift; shift=s; if(p<QUIET_PEAK/2){tr.reset();return 0;} if(clip)return 0;
    return tr.update(detectPitch(buf,rangeRate(tr.range))); } };

// Results for a group of notes. e holds the errors in cents of the right ones.
struct Stat{int n=0,none=0,wrongNote=0,wrongOct=0;vector<double>e;double wait=0;};
// Plays one note until the tuner answers, for at most 14 frames, and files the answer.
void play(double f,int kind,double amp,Stat&s){ Tone t=make(f,kind,amp);Chain c;s.n++;float g=0;for(int i=0;i<14&&!g;i++)g=c.frame(t);
  if(!g){s.none++;return;} s.wait=max(s.wait,c.now); double ct=1200*log2(g/f),m=ct-1200*round(ct/1200);
  if(fabs(m)>50)s.wrongNote++;else if(fabs(ct)>50)s.wrongOct++;else s.e.push_back(fabs(ct)); }
// Percentile: p = .5 is the median; 95% of the errors are below p = .95.
double pct(vector<double>v,double p){if(v.empty())return 999;sort(v.begin(),v.end());return v[min(v.size()-1,(size_t)(p*v.size()))];}
static const char*NM[]={"A","A#","B","C","C#","D","D#","E","F","F#","G","G#"};
string nm(int k){return string(NM[(k-1)%12])+to_string((k+8)/12);}
int fails=0; void check(bool ok,const string&s){printf("  %s %s\n",ok?"PASS":"FAIL",s.c_str());if(!ok)fails++;}

int main(int ac,char**av){ int N=100;bool verbose=false;
  for(int i=1;i<ac;i++){ if(!strcmp(av[i],"--rc")&&i+2<ac){R1=atof(av[i+1]);C1=atof(av[i+2])*1e-6;i+=2;} else if(!strcmp(av[i],"-v"))verbose=true; else {puts("usage: host_test [-v] [--rc OHMS MICROFARADS]");return 2;} }
  srand(seed); printf("Filter: two stages of %.0f ohm, %.3g uF\n",R1,C1*1e6);
  puts("\nNote math"); { Note a=noteFor(440,false),e=noteFor(82.41,true),x=noteFor(1000,true); check(a.key==49&&fabs(a.cents)<.1,"440 Hz is A4"); check(e.key==20&&fabs(e.cents)<1,"82.41 Hz is guitar E2"); check(x.key==0,"1000 Hz is not a guitar string"); check(noteLed(49)==0&&noteLed(48)==11,"LED order A to G#"); }
  puts("\nSilence and noise"); { int bad=0; for(int i=0;i<300;i++){Tone t=make(100,0,0);t.noise=i%2?8:60;Chain c;for(int k=0;k<6;k++)if(c.frame(t))bad++;} check(bad<=9,"false notes in 1800 noise frames: "+to_string(bad)); }
  puts("\nGuitar, each string up to 1 semitone out of tune"); int gk[]={20,25,30,35,39,44};
  for(int k:gk){Stat s;for(int i=0;i<N*3;i++)play(27.5*pow(2,(k-1+(U()-.5)*2)/12.),0,(i%3==0?60:i%3==1?180:480),s);
    char b[160];snprintf(b,160,"%-3s ok %5.1f%%  error median %.1f, 95th pct %.1f cents, slowest %.1f s",nm(k).c_str(),100.*s.e.size()/s.n,pct(s.e,.5),pct(s.e,.95),s.wait);check(s.e.size()>=.98*s.n&&pct(s.e,.95)<5,b);}
  puts("\nPiano, all 88 keys up to 30 cents out of tune"); vector<int>bad; Stat z[4];
  for(int k=1;k<=88;k++){Stat s;for(int i=0;i<N;i++)play(27.5*pow(2,(k-1+(U()-.5)*.6)/12.),1,(i%2?150:400),s);
    double ok=(double)s.e.size()/s.n; if(verbose)printf("   %-4s ok %5.1f%% none %d wrong-note %d wrong-octave %d  median %.1f p95 %.1f  %.1fs\n",nm(k).c_str(),ok*100,s.none,s.wrongNote,s.wrongOct,pct(s.e,.5),pct(s.e,.95),s.wait);
    Stat&q=z[k<=12?0:k<=52?1:k<=76?2:3];q.n+=s.n;q.none+=s.none;q.wrongNote+=s.wrongNote;q.wrongOct+=s.wrongOct;q.e.insert(q.e.end(),s.e.begin(),s.e.end());q.wait=max(q.wait,s.wait);}
  // Pass marks: the share of notes read correctly in each part of the piano. The top is only reported.
  const char*zn[]={"A0-G#1","A1-C5","C#5-C7","C#7-C8"};double need[]={.90,.97,.95,0};
  for(int i=0;i<4;i++){char b[200];snprintf(b,200,"%-8s ok %5.1f%%  no-reading %.1f%% wrong %.1f%%  error median %.1f, 95th pct %.1f cents, slowest %.1f s",zn[i],100.*z[i].e.size()/z[i].n,100.*z[i].none/z[i].n,100.*(z[i].wrongNote+z[i].wrongOct)/z[i].n,pct(z[i].e,.5),pct(z[i].e,.95),z[i].wait);
    if(i<3)check(z[i].e.size()>=need[i]*z[i].n&&pct(z[i].e,.95)<10,b);else printf("  INFO %s (not a pass/fail target)\n",b);}
  printf("\n%s\n",fails?"FAILED":"ALL PASSED");return fails?1:0; }
