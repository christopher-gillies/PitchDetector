// Runs the REAL pitch.h over a real piano recording and compares it with the labels.
//   g++ -O2 -Wall -o build/recording_test sim/recording_test.cpp -lm
//   ./build/recording_test sim/recording > sim/recording/classification.csv
// Writes one line per frame. The summary goes to stderr.
// Exit 1 if any note is wrong, silence shows a note, or a labeled note is never read. As in
// host_test.cpp, showing nothing for a frame is allowed; showing a wrong note is not.
//
// The recording has one sample rate, so only the slowest range of pitch.h can be tested: there is no
// range search and no automatic volume here.
#include <cstdio>
#include <algorithm>
#include <string>
#include <vector>
#include "../src/pitch.h"
using namespace std;

static const float RATE = 16e6f / 7808;   // Timer1 of the recorder: 976 counts of 8 clocks = 2049.2 Hz
static const int HOP = 256;               // samples from one frame to the next
static const char *NM[] = {"A","A#","B","C","C#","D","D#","E","F","F#","G","G#"};
struct Label { int start, end, key; int right = 0; };

int main(int ac, char **av) {
  string dir = ac > 1 ? av[1] : "sim/recording";
  vector<int> x; vector<Label> labels;
  FILE *f = fopen((dir + "/piano-a0-a1.txt").c_str(), "r");
  if (!f) { fprintf(stderr, "no recording in %s\n", dir.c_str()); return 2; }
  for (int v; fscanf(f, "%d", &v) == 1;) x.push_back(v);
  fclose(f);
  f = fopen((dir + "/labels.csv").c_str(), "r");
  if (!f) { fprintf(stderr, "no labels in %s\n", dir.c_str()); return 2; }
  char line[200];
  while (fgets(line, sizeof line, f)) { Label l; if (sscanf(line, "%d,%d,%*[^,],%d", &l.start, &l.end, &l.key) == 3) labels.push_back(l); }
  fclose(f);
  if (labels.empty() || x.size() < BUFFER_SIZE) { fprintf(stderr, "empty recording or labels\n"); return 2; }

  int right = 0, wrong = 0, none = 0, edge = 0, silent = 0, falseNotes = 0;
  puts("start,end,label,detected,hz,cents,result");
  for (int s = 0; s + BUFFER_SIZE <= (int)x.size(); s += HOP) {
    int e = s + BUFFER_SIZE;
    // Label the frame: inside one note, touching a note's edge, or silence.
    int key = 0; bool touches = false; Label *in = nullptr;
    for (Label &l : labels) {
      if (s >= l.start && e <= l.end) { key = l.key; in = &l; }
      else if (s < l.end && e > l.start) touches = true;
    }
    // Same steps as listen() in main.cpp. Samples are 8-bit, so 1 step here is 4 ADC steps.
    long sum = 0; int lo = 255, hi = 0;
    for (int i = s; i < e; i++) { sum += x[i]; lo = min(lo, x[i]); hi = max(hi, x[i]); }
    int base = sum / BUFFER_SIZE;
    int8_t buf[BUFFER_SIZE];
    for (int i = 0; i < BUFFER_SIZE; i++) buf[i] = max(-127, min(127, x[s + i] - base));
    float hz = 4 * max(hi - base, base - lo) < QUIET_PEAK / 2 ? 0 : detectPitch(buf, RATE);
    if (hz < RANGES[0].lo || hz > RANGES[0].hi) hz = 0;    // the Tracker would not trust it
    Note n = noteFor(hz, false);

    const char *result;
    if (key) {
      if (!n.key) { result = "no reading"; none++; }
      else if (n.key == key) { result = "right"; right++; in->right++; }
      else { result = "wrong"; wrong++; }
    } else if (touches) { result = "edge"; edge++; }        // part note, part something else: not scored
    else if (n.key) { result = "false note"; falseNotes++; }
    else { result = "silent"; silent++; }

    auto name = [](int k) { return string(NM[(k - 1) % 12]) + to_string((k + 8) / 12); };
    printf("%d,%d,%s,%s,", s, e, key ? name(key).c_str() : touches ? "edge" : "silence", n.key ? name(n.key).c_str() : "");
    if (n.key) printf("%.2f,%+.1f,%s\n", hz, n.cents, result); else printf(",,%s\n", result);
  }
  fprintf(stderr, "Inside a note: %d right, %d wrong, %d no reading. Silence: %d silent, %d false notes. Edges, not scored: %d\n",
          right, wrong, none, silent, falseNotes, edge);
  int missed = 0;
  for (const Label &l : labels) if (!l.right) missed++;
  fprintf(stderr, "Notes read at least once: %d of %d\n", (int)labels.size() - missed, (int)labels.size());
  return wrong || falseNotes || missed;
}
