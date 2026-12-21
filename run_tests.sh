#!/bin/sh
# Run before every push. Extra arguments go to the desktop test, e.g.
#   ./run_tests.sh --rc 1000 0.1       (try another filter: ohms, microfarads)
#   ./run_tests.sh -v                  (show every piano key)
set -e
cd "$(dirname "$0")"
mkdir -p build
echo "=== 1. Desktop test: detection accuracy ==="
g++ -O2 -Wall -o build/host_test sim/host_test.cpp -lm
# Three parts side by side: clean sound, three rooms with noise, and notes getting quieter.
for part in clean rooms volume; do
  ( ./build/host_test $part "$@" >build/host-$part.log 2>&1; echo $? >build/host-$part.exit ) &
done
wait
bad=0
for part in clean rooms volume; do
  echo "--- $part"; cat build/host-$part.log
  [ "$(cat build/host-$part.exit)" = 0 ] || bad=1
done
[ $bad = 0 ] || exit 1
echo
echo "=== 2. Firmware test: compiled program on a simulated chip ==="
if ! gcc -O2 -o build/firmware_test sim/firmware_test.c -lsimavr -lelf -lm 2>build/simavr.log; then
  echo "NOT RUN: simavr is missing. On Debian/Ubuntu: sudo apt install libsimavr-dev libelf-dev"; exit 3
fi
# Set FIRMWARE_ELF to test an already built file instead of building with PlatformIO.
if [ -n "$FIRMWARE_ELF" ]; then ./build/firmware_test "$FIRMWARE_ELF"; exit; fi
command -v pio >/dev/null || { echo "NOT RUN: PlatformIO (pio) is missing. Install: pip install platformio"; exit 3; }
pio run
# Six jobs, as many at once as the computer has processors. About a minute and a half in all.
for env in uno nano; do for part in tuner noise metronome; do echo $env $part; done; done |
  xargs -P "$(getconf _NPROCESSORS_ONLN)" -n 2 sh -c \
    './build/firmware_test .pio/build/$0/firmware.elf $1 >build/$0-$1.log 2>&1; echo $? >build/$0-$1.exit'
bad=0
for env in uno nano; do for part in tuner noise metronome; do
  echo "--- $env $part"; cat build/$env-$part.log
  [ "$(cat build/$env-$part.exit)" = 0 ] || bad=1
done; done
exit $bad
