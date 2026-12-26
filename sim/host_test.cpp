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

// Realistic background sound, in ADC steps (RMS) at the Arduino's input. These are estimates for a
// MAX4466 mic amp at full gain (125x) with a -44 dB microphone: sound at 60 dB gives about 3 steps.
//   air   room noise: every octave equally strong (pink noise), 30 Hz to 8 kHz, through the RC filter
//   hum   mains hum: 60 Hz with its 120 and 180 Hz overtones
//   ring  other guitar strings ringing along, as a share of the played note
struct Room{ const char*name; double air,hum,ring; };
static const Room ROOMS[]={ {"quiet room (40 dB)",1,.5,.01}, {"room with people talking (60 dB)",3,1,.03}, {"noisy room (70 dB)",10,2,.05} };
// Four seconds of pink noise, scaled to 1 RMS. Each note starts at a random place in it.
struct Pink{ static const int FS=48000,LEN=4*FS; vector<float> v;
  Pink():v(LEN){ double sq=0; for(int k=0;k<240;k++){ double f=30*pow(8000/30.,(k+U())/240),a=filt(f),p=U()*2*M_PI,w=2*M_PI*f/FS;
      for(int i=0;i<LEN;i++)v[i]+=a*sin(w*i+p); }
    for(float x:v)sq+=x*x;
    for(float&x:v)x/=sqrt(sq/LEN); }
  double at(double s)const{ double x=fmod(s*FS,LEN-1); int i=(int)x; return v[i]+(x-i)*(v[i+1]-v[i]); } };
static const Pink&pink(){ static Pink p; return p; }

// A note: n overtones, each with its strength, phase, frequency and fading speed.
struct Tone{ bool like=false; double rough=0; const Room*room=0; double where=0,humPh=0; int strings=0; double strF[5],strPh[5];
   double f; int n; double a[24],ph[24],fr[24],dec[24]; double amp,noise,dc; };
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
// Low piano notes like the real recording in sim/recording: strength of overtones 1 to 15 in dB, measured
// from its eight notes A0 to A1 (-40 = too weak to measure). There is almost no fundamental.
static const int REAL_DB[8][15]={
  {-40,-40,-19,-19,-16,-17,-14,-20,-12,-3,0,-12,-11,-18,-40}, {-40,-25,-11,-5,-11,-6,-2,-16,-1,0,-1,-5,-5,-9,-27},
  {-30,-26,-6,-6,-14,-1,-3,-17,-1,-1,0,-13,-3,-6,-24}, {-29,-23,-12,-5,-10,0,-9,-21,-8,-5,-13,-13,-11,-11,-24},
  {-40,-18,0,-16,-8,-1,0,-23,-3,-18,-1,-12,-1,-12,-40}, {-40,-15,-4,-9,-4,-3,0,-22,-13,-14,-7,-11,-3,-3,-21},
  {-40,-18,0,-13,-12,-3,-9,-29,-15,-12,-7,-17,-21,-11,-14}, {-40,-19,-16,-5,-5,-8,-11,-40,-15,-13,-16,-29,-19,0,-24}};
// f is the true pitch. rms is the loudness at the start, in ADC steps; the recording's notes were 18 to 56.
Tone makeReal(double f,double rms){ Tone t; t.f=f; t.n=15; t.noise=3; t.dc=(U()-.5)*20; t.like=true; const int*db=REAL_DB[rand()%8]; double q=0;
  for(int h=1;h<=15;h++){ int i=h-1; t.a[i]=pow(10,db[i]/20.); q+=t.a[i]*t.a[i]/2; t.ph[i]=U()*2*M_PI; t.fr[i]=h*f*sqrt(1+6.8e-5*h*h); t.dec[i]=.8; }
  t.amp=rms/sqrt(q); t.rough=.2*rms; return t; }                              // rough: the leftover sound, 14 dB below the note

// Everything that is not the note, as a share of the note's strength (amp), s seconds after the start.
double background(const Tone&t,double s){ const Room&r=*t.room; double h=2*M_PI*60*s+t.humPh;
  double n=r.air*pink().at(t.where+s)+r.hum*1.2*(sin(h)+.5*sin(2*h+1)+.3*sin(3*h+2));
  double v=t.amp>0?n/t.amp:n;
  if(t.amp>0) v+=.2*exp(-s/.02)*pink().at(t.where+1+s);                     // thump of the pluck or hammer, after the filter
  for(int i=0;i<t.strings;i++) v+=r.ring*filt(t.strF[i])*exp(-s)*sin(2*M_PI*t.strF[i]*s+t.strPh[i]);
  return v; }
// How loud the sounds are at the Arduino's input, in ADC steps (RMS).
double noiseRms(const Room&r){ return sqrt(r.air*r.air+r.hum*r.hum); }
double noteRms(const Tone&t){ double q=0; for(int i=0;i<t.n;i++)q+=t.a[i]*t.a[i]/2; return t.amp*sqrt(q); }
// Puts a note in a room. Guitar notes also get the other five strings.
void enter(Tone&t,const Room&r,int kind){ static const int gk[]={20,25,30,35,39,44}; t.room=&r; t.where=U()*2; t.humPh=U()*2*M_PI;
  if(kind==0&&t.amp>0) for(int k:gk){ double f=27.5*pow(2,(k-1)/12.); if(fabs(12*log2(f/t.f))>1.5&&t.strings<5){t.strF[t.strings]=f;t.strPh[t.strings++]=U()*2*M_PI;} } }
// The Arduino's reading, 0 to 1023, s seconds after the note is struck.
int adc(const Tone&t,double s){ double v=0;for(int i=0;i<t.n;i++)v+=t.a[i]*exp(-s*t.dec[i])*sin(2*M_PI*t.fr[i]*s+t.ph[i]);
  if(t.room) v+=background(t,s);
  if(t.like) v+=t.rough*exp(-.8*s)*(U()+U()+U()-1.5)*2/max(t.amp,1.);
  double r=512+t.dc+(t.amp>0?t.amp:1)*v+(U()-.5)*t.noise; return r<0?0:r>1023?1023:(int)r; }

// Same capture steps as main.cpp: 10-bit reading, minus baseline, scaled into 8 bits.
// This is a copy of listen() and ADC_vect: if you change them, change this too.
// The .08 is an allowance, in seconds, for the math and screen between frames.
struct Chain{ Tracker tr; int base=512; uint8_t shift=2; double now=.03; int8_t buf[BUFFER_SIZE];
  float frame(const Tone&t){ double fs=16e6/RANGES[tr.range].ticks; int lo=1023,hi=0; long sum=0;
    for(int i=0;i<BUFFER_SIZE;i++){int r=adc(t,now+i/fs)+(t.like?i%2*3:0);   /* the recording's silence flickers by 3 steps from sample to sample */
      lo=min(lo,r);hi=max(hi,r);sum+=r;int v=(r-base)>>shift;buf[i]=v>127?127:v<-127?-127:v;}
    now+=BUFFER_SIZE/fs+.08; base=sum/BUFFER_SIZE; int p=max(hi-base,base-lo); uint8_t s=p>250?3:p>125?2:p>62?1:0; 
    bool clip=s>shift; shift=s; if(p<QUIET_PEAK/2){tr.reset();return 0;} if(clip)return 0;
    float match, hz=detectPitch(buf,rangeRate(tr.range),&match); return tr.update(hz,match); } };

// Results for a group of notes. e holds the errors in cents of the right ones.
struct Stat{int n=0,none=0,wrongNote=0,wrongOct=0;vector<double>e;double wait=0;};
// Plays one note until the tuner answers, for at most 14 frames, and files the answer.
// r puts it in a room; db then sets how many decibels louder than the room's noise it is.
void play(double f,int kind,double amp,Stat&s,const Room*r=0,double db=99){ Tone t=kind==2?makeReal(f,amp):make(f,kind,amp);if(db<99)t.amp*=noiseRms(*r)*pow(10,db/20)/noteRms(t);if(r)enter(t,*r,kind);Chain c;s.n++;float g=0;for(int i=0;i<14&&!g;i++)g=c.frame(t);
  if(!g){s.none++;return;} s.wait=max(s.wait,c.now); double ct=1200*log2(g/f),m=ct-1200*round(ct/1200);
  if(fabs(m)>50)s.wrongNote++;else if(fabs(ct)>50)s.wrongOct++;else s.e.push_back(fabs(ct)); }
// Percentile: p = .5 is the median; 95% of the errors are below p = .95.
double pct(vector<double>v,double p){if(v.empty())return 999;sort(v.begin(),v.end());return v[min(v.size()-1,(size_t)(p*v.size()))];}
static const char*NM[]={"A","A#","B","C","C#","D","D#","E","F","F#","G","G#"};
string nm(int k){return string(NM[(k-1)%12])+to_string((k+8)/12);}
int fails=0; void check(bool ok,const string&s){printf("  %s %s\n",ok?"PASS":"FAIL",s.c_str());if(!ok)fails++;}

// ---- Realistic noise. A tuner may show nothing when it cannot hear the note, but it must not show a wrong one.
static const int GK[]={20,25,30,35,39,44}, LO[]={1,13,53}, HI[]={12,52,76};
static const char*GROUP[]={"guitar","piano A0-G#1","piano A1-C5","piano C#5-C7"};
// Plays n notes per string or key of one group: 0 guitar, 1 to 3 parts of the piano.
Stat playGroup(int g,int n,const Room&r,double amp,double db=99){ Stat s;
  if(g==0){ for(int k:GK)for(int i=0;i<n*6;i++)play(27.5*pow(2,(k-1+(U()-.5)*2)/12.),0,amp,s,&r,db); }
  else for(int k=LO[g-1];k<=HI[g-1];k++)for(int i=0;i<n;i++)play(27.5*pow(2,(k-1+(U()-.5)*.6)/12.),1,amp,s,&r,db);
  return s; }
double share(const Stat&s){return 100.*s.e.size()/s.n;} double wrong(const Stat&s){return 100.*(s.wrongNote+s.wrongOct)/s.n;}
string row(const string&what,const Stat&s){ char b[200]; int n=snprintf(b,200,"%-28s right %5.1f%%  no reading %5.1f%%  wrong %3.1f%%",what.c_str(),share(s),100.*s.none/s.n,wrong(s));
  if(s.e.size()>=20)snprintf(b+n,200-n,"  error median %.1f, 95th pct %.1f cents",pct(s.e,.5),pct(s.e,.95));
  return b; }

// Three rooms. Must read 95% of notes, with 95% of errors under 10 cents, at normal volume in the
// first two and when played loudly in the noisy one.
void rooms(){ for(const Room&r:ROOMS){ printf("\nIn a %s\n",r.name); int f=0;
    for(int i=0;i<300;i++){Tone t=make(100,0,0);enter(t,r,0);t.amp=0;Chain c;for(int k=0;k<6;k++)if(c.frame(t))f++;}
    check(f<=9,"nobody playing: false notes in 1800 frames: "+to_string(f));
    for(int loud=0;loud<2;loud++)for(int g=0;g<4;g++){ Stat s=playGroup(g,g==2?10:20,r,(g?150:180)*(loud?2.67:1));
      bool need=loud||&r!=&ROOMS[2];
      check(wrong(s)<=2&&(!need||(share(s)>=95&&pct(s.e,.95)<10)),row(string(GROUP[g])+(loud?", loud":", normal"),s)+(need?"":"  (only wrong notes count)")); } } }

// Quieter and quieter against the same noise. 20 dB = the note is 10 times stronger than the noise, 0 dB = equal.
// Must read 95% of notes down to 18 dB (guitar at 18 dB: 80%), and show at most 5% wrong notes down to 0 dB.
// The tuner would rather show nothing than a wrong note. Below 0 dB the noise is stronger than the note, so
// the result is only reported.
void volume(){ const Room&r=ROOMS[2]; printf("\nNotes getting quieter, against the noise of a %s\n",r.name);
  for(int db:{24,18,15,12,9,6,3,0,-6}){ printf(" Note %+d dB compared with the noise\n",db);
    for(int g=0;g<4;g++){ Stat s=playGroup(g,g==2?6:12,r,100,db); double need=db<18?0:db==18&&!g?80:95;
      if(db<0)printf("  INFO %s\n",row(GROUP[g],s).c_str()); else check(wrong(s)<=5&&share(s)>=need,row(GROUP[g],s)); } } }

// Data for performance_report.py: one group, as comma-separated lines.
// ratio = by decibels above the noise of the noisy room; grid = every noise level against every volume.
void report(int g){ static const Room LEVELS[]={{"none",0,0,0},ROOMS[0],ROOMS[1],ROOMS[2],{"80 dB",30,4,.05}};
  auto line=[&](const char*kind,double x,double y,const Stat&s){ printf("%s,%s,%g,%g,%d,%.2f,%.2f,%.2f,%.2f\n",kind,GROUP[g],x,y,s.n,share(s),wrong(s),
    s.e.size()>=20?pct(s.e,.5):-1,s.e.size()>=20?pct(s.e,.95):-1); fflush(stdout); };
  int n=g==0?8:g==1?24:g==2?7:12;                                           // about 290 notes per result
  for(int db:{30,24,21,18,15,12,9,6,3,0,-6}) line("ratio",db,0,playGroup(g,n,ROOMS[2],100,db));
  int i=0; for(const Room&r:LEVELS){ for(int v:{5,10,20,40,80}) line("grid",i,v,playGroup(g,n,r,v*5.12)); i++; } }

// Low piano notes with the overtones, fading and noise measured in the real recording.
void real(){ puts("\nLow piano notes like the real recording, A0 to A1");
  int f=0; for(int i=0;i<300;i++){Tone t=makeReal(100,0);t.amp=0;Chain c;for(int k=0;k<6;k++)if(c.frame(t))f++;}
  check(f<=9,"silence with the recording's noise: false notes in 1800 frames: "+to_string(f));
  for(int rms:{56,28,14}){ Stat s; for(int k=1;k<=13;k++)for(int i=0;i<40;i++)play(27.5*pow(2,(k-1+(U()-.5)*.6)/12.),2,rms,s);
    char w[60]; snprintf(w,60,"loudness %d steps",rms); check(share(s)>=95&&wrong(s)<=2&&pct(s.e,.95)<13,row(w,s)); } }

int main(int ac,char**av){ int N=100;bool verbose=false; string part="all";
  for(int i=1;i<ac;i++){ if(!strcmp(av[i],"--rc")&&i+2<ac){R1=atof(av[i+1]);C1=atof(av[i+2])*1e-6;i+=2;} else if(!strcmp(av[i],"-v"))verbose=true; else if(!strcmp(av[i],"clean")||!strcmp(av[i],"real")||!strcmp(av[i],"rooms")||!strcmp(av[i],"volume"))part=av[i]; else if(!strcmp(av[i],"report")&&i+1<ac){srand(seed);report(atoi(av[i+1])&3);return 0;} else {puts("usage: host_test [clean|real|rooms|volume|report 0..3] [-v] [--rc OHMS MICROFARADS]");return 2;} }
  srand(seed); printf("Filter: two stages of %.0f ohm, %.3g uF\n",R1,C1*1e6);
  if(part=="all"||part=="clean"){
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
  }
  if(part=="all"||part=="real")real();
  if(part=="all"||part=="rooms")rooms();
  if(part=="all"||part=="volume")volume();
  printf("\n%s\n",fails?"FAILED":"ALL PASSED");return fails?1:0; }
