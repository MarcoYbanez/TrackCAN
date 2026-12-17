# TCAN-25: Ethanol firmware rebuild check against the shared core

Date: 2026-12-17. Covers ONLY the first TCAN-25 checkbox ("Rebuild the Ethanol firmware"). Build check only: no Ethanol source, safety logic, fault values or CAN content was changed, nothing was flashed.

## Result

The Ethanol Pico build compiles and links clean against the current shared core (`can/common/trackcan_core.c`, `can/generated/trackcan.c`, `can/ethanol.c`) at origin/main. No source change was needed. 0 compiler warnings, 0 errors. The shared-core host tests and the Ethanol safety host tests pass.

## Toolchain

- arm-none-eabi-gcc: Arm GNU Toolchain 15.3.Rel2 (15.3.1 20260627), Homebrew
- CMake 4.4.5, Ninja 1.13.2, Python 3.15.2 (Homebrew), macOS (Darwin 25.5.0, arm64)
- Pico SDK: `~/SDK/pico-sdk`, version 2.1.0 (HEAD 95ea6ac)
- FreeRTOS kernel: `~/SDK/FreeRTOS-Kernel`, V11.1.0 (not a git checkout, so no SHA)
- Board: `adafruit_feather_rp2040` (default in `Ethanol_Node/CMakeLists.txt`), platform rp2040, Release, `ETH_DAC_READBACK` OFF (default)

Caveat: the repo pins submodules `external/pico-sdk` at a1438dff and `external/FreeRTOS-Kernel` at d877cd53. They are not initialised in this worktree, so the build used the `~/SDK` copies instead. The SDK HEAD (95ea6ac) is not the pinned commit. The result therefore proves the shared core compiles, not that the exact pinned SDK does. Initialise the submodules and rebuild with the root `CMakeLists.txt` to prove the pinned versions.

## Commands (from the worktree root)

```
cmake -G Ninja -S Ethanol_Node -B build/ethanol_pico \
  -DPICO_SDK_PATH=$HOME/SDK/pico-sdk \
  -DFREERTOS_KERNEL_PATH=$HOME/SDK/FreeRTOS-Kernel \
  -DTRACKCAN_OUTPUT_DIR=$PWD/build/output
cmake --build build/ethanol_pico --clean-first

cmake -S Ethanol_Node/tests -B build/ethanol_tests && cmake --build build/ethanol_tests \
  && ctest --test-dir build/ethanol_tests --output-on-failure
cmake -S can -B build/can_tests && cmake --build build/can_tests \
  && ctest --test-dir build/can_tests --output-on-failure
```

`build/` is git-ignored. `TRACKCAN_OUTPUT_DIR` is required by the POST_BUILD copy step; it is pointed inside `build/` so nothing lands in the repo.

## Output summary

- 110 ninja steps, clean build about 3 s, `ethanol_node.elf` + `.uf2` produced.
- `arm-none-eabi-size`: text 49692, data 0, bss 138928 (dec 188620). `.bin` 49692 bytes, `.uf2` 99840 bytes.
- Compiler warnings: 0. Errors: 0.
- Host tests: `ethanol_safety` 1/1 passed (ASan+UBSan build, 0 warnings); `trackcan` (shared core) 1/1 passed, 0 warnings.

## Not covered

The other TCAN-25 boxes (power-cut tests, real quota sizes, multi-day logging, TCAN-19/21 re-runs, write-failure timing, not-understood items, owner decisions) are untouched. A successful compile also says nothing about bench behaviour of the Ethanol node; it was not flashed or run.
