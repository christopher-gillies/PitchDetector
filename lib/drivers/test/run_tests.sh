#!/bin/sh
# Tests the drivers alone. The main ./run_tests.sh runs this too.
set -e
cd "$(dirname "$0")/../../.."
D=lib/drivers; mkdir -p build
echo "--- drivers on your computer, with a pretend chip"
# Once for each screen option, side by side.
OPTIONS="NORMAL SCREEN_UPSIDE_DOWN SCREEN_GREEN_TAB SCREEN_SWAP_RED_BLUE"
for option in $OPTIONS; do
  ( g++ -std=c++17 -O1 -g -Wall -Wextra -fsanitize=address,undefined -D$option -I$D/test/fake_chip \
      -o build/driver_test_$option $D/test/driver_test.cpp $D/src/*.cpp &&
    ./build/driver_test_$option; echo $? >build/driver_$option.exit ) >build/driver_$option.log 2>&1 &
done
wait
for option in $OPTIONS; do
  # Print the whole list once; for the other options only problems and the result.
  echo "option: $option"
  if [ $option = NORMAL ] || [ "$(cat build/driver_$option.exit)" != 0 ]; then cat build/driver_$option.log
  else tail -1 build/driver_$option.log; fi
  [ "$(cat build/driver_$option.exit)" = 0 ] || exit 1
done
echo "--- drivers on a simulated chip"
if ! gcc -O2 -o build/chip_test $D/test/chip_test.c -lsimavr -lelf -lm 2>build/simavr.log; then
  echo "NOT RUN: simavr is missing. On Debian/Ubuntu: sudo apt install libsimavr-dev libelf-dev"; exit 3
fi
command -v pio >/dev/null || { echo "NOT RUN: PlatformIO (pio) is missing. Install: pip install platformio"; exit 3; }
pio run -s -e hello
./build/chip_test .pio/build/hello/firmware.elf
