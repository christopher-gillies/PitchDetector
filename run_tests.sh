#!/bin/sh
# Run before every push. Extra arguments go to the desktop test, e.g.
#   ./run_tests.sh --rc 1000 0.1       (try another filter: ohms, microfarads)
#   ./run_tests.sh -v                  (show every piano key)
set -e
cd "$(dirname "$0")"
mkdir -p build
echo "=== 1. Desktop test: detection accuracy ==="
g++ -O2 -Wall -o build/host_test sim/host_test.cpp -lm
./build/host_test "$@"
echo
echo "=== 2. Firmware test: compiled program on a simulated chip ==="
if ! gcc -O2 -o build/firmware_test sim/firmware_test.c -lsimavr -lelf -lm 2>build/simavr.log; then
  echo "NOT RUN: simavr is missing. On Debian/Ubuntu: sudo apt install libsimavr-dev libelf-dev"; exit 3
fi
# Set FIRMWARE_ELF to test an already built file instead of building with PlatformIO.
if [ -n "$FIRMWARE_ELF" ]; then ./build/firmware_test "$FIRMWARE_ELF"; exit; fi
command -v pio >/dev/null || { echo "NOT RUN: PlatformIO (pio) is missing. Install: pip install platformio"; exit 3; }
pio run
for env in uno nano; do echo "--- $env"; ./build/firmware_test .pio/build/$env/firmware.elf; done
