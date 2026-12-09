#!/usr/bin/bash
# Builds whisper.cpp's CPU library (libggml-cpu) in three versions, so Kan-chan can listen on
# any PC. Fedora's python3-pywhispercpp builds it with -march=native on the build server,
# which needs a Haswell-or-newer processor (AVX2 + FMA) and crashes (SIGILL) on older ones.
#   v3     AVX2 + FMA + F16C (2013 and newer): replaces Fedora's copy
#   avx    AVX only (Sandy Bridge / Ivy Bridge, e.g. Xeon E5-1620 in an HP Z420)
#   sse42  no AVX at all (older still)
# Same whisper.cpp source and version as Fedora's package, so only the CPU instructions differ.
# Output: /out/<variant>/libggml-cpu.so.0
set -euo pipefail
VER=1.8.4
SHA=b26f30e52c095ccb75da40b168437736605eb280de57381887bf9e2b65f31e66
dnf5 -y -q install gcc-c++ cmake curl >/dev/null
cd /tmp
curl -fsSL -o w.tar.gz "https://github.com/ggml-org/whisper.cpp/archive/refs/tags/v$VER.tar.gz"
echo "$SHA  w.tar.gz" | sha256sum -c -
tar -xzf w.tar.gz
cd "whisper.cpp-$VER"
build() {   # name, extra cmake flags
    cmake -S . -B "b-$1" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON -DGGML_NATIVE=OFF \
        -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON "-DCMAKE_INSTALL_RPATH=\$ORIGIN" \
        -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=OFF -DWHISPER_BUILD_SERVER=OFF "${@:2}" >/dev/null
    cmake --build "b-$1" --target ggml-cpu -j"$(nproc)" >/dev/null
    mkdir -p "/out/$1"
    cp -L "$(find "b-$1" -name 'libggml-cpu.so.0' | head -1)" "/out/$1/libggml-cpu.so.0"
    strip --strip-unneeded "/out/$1/libggml-cpu.so.0"
    # ggml's own version (libggml-cpu.so.0.9.8 -> 0.9.8): the image checks it matches Fedora's
    basename "$(find "b-$1" -name 'libggml-cpu.so.0.*' | head -1)" | sed 's/^libggml-cpu\.so\.//' > /out/VERSION
}
build v3
build avx   -DGGML_AVX2=OFF -DGGML_BMI2=OFF -DGGML_FMA=OFF -DGGML_F16C=OFF
build sse42 -DGGML_AVX=OFF -DGGML_AVX2=OFF -DGGML_BMI2=OFF -DGGML_FMA=OFF -DGGML_F16C=OFF
ls -l /out/*/
