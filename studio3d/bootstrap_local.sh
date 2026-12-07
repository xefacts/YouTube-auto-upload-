#!/usr/bin/env bash
# Idempotent headless Blender (bpy) + FFmpeg + Piper TTS + Whisper bootstrap.
# Works in restricted sandboxes (PyPI + GitHub only) and on standard Ubuntu runners.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PYBIN="${PYTHON:-python3}"

if [ ! -x .venv/bin/python ]; then
  "$PYBIN" -m venv .venv
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet \
  "numpy==1.26.4" "pillow" "opencv-python-headless==4.10.0.84" "imageio-ffmpeg" \
  "requests" "brotli" "meson" "ninja" "piper-tts" "faster-whisper" "bpy==4.5.17"

FFMPEG="$(.venv/bin/python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')"
ln -sf "$FFMPEG" .venv/bin/ffmpeg

OUT="$ROOT/work/blender_libs"
mkdir -p "$OUT" "$OUT/include/X11" work/wheels work/xsrc artifacts/models/piper artifacts/models/whisper-base-en

if LD_LIBRARY_PATH="$OUT" .venv/bin/python -c "import bpy" >/dev/null 2>&1; then
  echo "[bootstrap] bpy already imports cleanly."
else
  echo "[bootstrap] Checking missing shared libraries for bpy..."
  if command -v apt-get >/dev/null 2>&1 && sudo -n apt-get update -qq >/dev/null 2>&1; then
    sudo -n apt-get install -y -qq libxrender1 libxfixes3 libxi6 libxkbcommon0 libsm6 libice6 libgl1 >/dev/null 2>&1 || true
  fi
  if ! .venv/bin/python -c "import bpy" >/dev/null 2>&1; then
    echo "[bootstrap] Building minimal X11/GL libs from GitHub sources + PyPI wheels..."
    export PATH="$ROOT/.venv/bin:$PATH"
    SYS=/usr/lib/x86_64-linux-gnu
    cd work/xsrc
    for spec in "Unilang/xorg-xorgproto" "Unilang/xorg-libICE" "Unilang/xorg-libSM" "Unilang/xorg-libxtrans" "mirror/libX11" "NVIDIA/libglvnd"; do
      name="$(basename "$spec")"
      [ -d "$name-master" ] || { curl -sfL "https://codeload.github.com/$spec/tar.gz/refs/heads/master" -o "$name.tar.gz" && tar -xzf "$name.tar.gz"; }
    done
    [ -d libxrender-master ] || { curl -sfL "https://codeload.github.com/gitlab-freedesktop-mirrors/libxrender/tar.gz/refs/heads/master" -o libxrender.tar.gz && tar -xzf libxrender.tar.gz; }
    cd "$ROOT"
    XS="$ROOT/work/xsrc"
    cp -rn "$XS/xorg-xorgproto-master/include/X11/"* "$OUT/include/X11/" 2>/dev/null || true
    cp -rn "$XS/libX11-master/include/X11/"* "$OUT/include/X11/" 2>/dev/null || true
    cp -rn "$XS/xorg-libICE-master/include/X11/"* "$OUT/include/X11/" 2>/dev/null || true
    cp -rn "$XS/xorg-libSM-master/include/X11/"* "$OUT/include/X11/" 2>/dev/null || true
    cp -rn "$XS/libxrender-master/include/X11/"* "$OUT/include/X11/" 2>/dev/null || true
    mkdir -p "$OUT/include/X11/Xtrans" "$OUT/include/uuid"
    cp -rn "$XS/xorg-libxtrans-master/"*.h "$XS/xorg-libxtrans-master/"*.c "$OUT/include/X11/Xtrans/" 2>/dev/null || true
    [ -f "$OUT/include/X11/Xpoll.h" ] || sed 's/@USE_FDS_BITS@/fds_bits/g' "$OUT/include/X11/Xpoll.h.in" > "$OUT/include/X11/Xpoll.h"
    echo -e "#define XTHREADS 1\n#define XUSE_MTSAFE_API 1" > "$OUT/include/X11/XlibConf.h"
    cat > "$OUT/include/uuid/uuid.h" << 'EOF'
#ifndef _STUB_UUID_H
#define _STUB_UUID_H
typedef unsigned char uuid_t[16];
#ifdef __cplusplus
extern "C" {
#endif
void uuid_generate(uuid_t out);
void uuid_unparse(const uuid_t uu, char *out);
#ifdef __cplusplus
}
#endif
#endif
EOF
    cat > "$OUT/config.h" << 'EOF'
#define HAVE_UNISTD_H 1
#define HAVE_STDINT_H 1
#define HAVE_STDLIB_H 1
#define HAVE_STRING_H 1
#define HAVE_SYS_TYPES_H 1
#define HAVE_SYS_SOCKET_H 1
#define HAVE_ARC4RANDOM_BUF 1
#define STDC_HEADERS 1
EOF
    ln -sf "$SYS/libX11.so.6" "$OUT/libX11.so"
    ln -sf "$SYS/libXext.so.6" "$OUT/libXext.so"
    ln -sf "$SYS/libuuid.so.1" "$OUT/libuuid.so"
    INC="-I$OUT -I$OUT/include -I$OUT/include/X11/extensions -include $OUT/config.h"
    gcc -shared -fPIC -O2 -Wl,-soname,libICE.so.6 $INC -DICE_t -DTRANS_CLIENT -DTRANS_SERVER -DUNIXCONN -DTCPCONN \
      "$XS"/xorg-libICE-master/src/*.c -o "$OUT/libICE.so.6"
    ln -sf "$OUT/libICE.so.6" "$OUT/libICE.so"
    gcc -shared -fPIC -O2 -Wl,-soname,libSM.so.6 $INC \
      "$XS"/xorg-libSM-master/src/*.c -L"$OUT" -lICE -luuid -Wl,-rpath,'$ORIGIN' -o "$OUT/libSM.so.6"
    gcc -shared -fPIC -O2 -Wl,-soname,libXrender.so.1 $INC \
      "$XS"/libxrender-master/src/*.c -L"$OUT" -lX11 -lXext -o "$OUT/libXrender.so.1"

    cd "$XS/libglvnd-master"
    rm -rf build
    meson setup build -Dx11=disabled -Dglx=disabled -Degl=false -Dgles1=false -Dgles2=false -Dheaders=false > "$OUT/meson.log" 2>&1
    ninja -C build >> "$OUT/meson.log" 2>&1
    find build -name "libGLdispatch.so*" -exec cp -P {} "$OUT/" \; 2>/dev/null || true
    find build -name "libOpenGL.so*" -exec cp -P {} "$OUT/" \; 2>/dev/null || true
    cd "$ROOT"

    .venv/bin/pip download --quiet --no-deps -d work/wheels sfml opencv-python
    .venv/bin/python - << 'EOF'
import zipfile, glob, os, shutil
out = "work/blender_libs"
for pat in ("work/wheels/sfml*.whl", "work/wheels/opencv_python*.whl"):
    for w in glob.glob(pat):
        with zipfile.ZipFile(w) as z:
            for n in z.namelist():
                if any(k in n for k in ("libXfixes-", "libXi-", "libxkbcommon-")) and "xkbcommon-x11" not in n:
                    with z.open(n) as src, open(os.path.join(out, os.path.basename(n)), "wb") as f:
                        shutil.copyfileobj(src, f)
for target, pat in [("libXfixes.so.3", "libXfixes-*.so.3*"), ("libXi.so.6", "libXi-*.so.6*"), ("libxkbcommon.so.0", "libxkbcommon-*.so.0*")]:
    m = glob.glob(os.path.join(out, pat))
    if m and not os.path.exists(os.path.join(out, target)):
        os.symlink(os.path.basename(m[0]), os.path.join(out, target))
EOF
    cat > "$OUT/glx_shim.c" << 'EOF'
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stddef.h>
typedef void (*__GLXextFuncPtr)(void);
__GLXextFuncPtr glXGetProcAddress(const unsigned char *procName) {
    void *h = dlopen("libOpenGL.so.0", RTLD_LAZY | RTLD_GLOBAL);
    void *p = h ? dlsym(h, (const char *)procName) : NULL;
    if (!p) p = dlsym(RTLD_DEFAULT, (const char *)procName);
    return (__GLXextFuncPtr)p;
}
__GLXextFuncPtr glXGetProcAddressARB(const unsigned char *p) { return glXGetProcAddress(p); }
void *glXChooseFBConfig(void) { return NULL; }
void *glXCreateContext(void) { return NULL; }
void *glXCreateNewContext(void) { return NULL; }
void *glXCreateWindow(void) { return NULL; }
void glXDestroyContext(void) {}
void *glXGetCurrentContext(void) { return NULL; }
void *glXGetCurrentDisplay(void) { return NULL; }
void *glXGetCurrentDrawable(void) { return NULL; }
void *glXGetVisualFromFBConfig(void) { return NULL; }
int glXMakeContextCurrent(void) { return 0; }
int glXMakeCurrent(void) { return 0; }
int glXQueryContext(void) { return 0; }
void glXSwapBuffers(void) {}
unsigned int vkGetPhysicalDeviceXlibPresentationSupportKHR(void *a, unsigned int b, void *c, unsigned long d) { return 0; }
int vkCreateXlibSurfaceKHR(void *a, const void *b, const void *c, void **d) { return -3; }
unsigned int vkGetPhysicalDeviceXcbPresentationSupportKHR(void *a, unsigned int b, void *c, unsigned int d) { return 0; }
int vkCreateXcbSurfaceKHR(void *a, const void *b, const void *c, void **d) { return -3; }
int vkCreateWaylandSurfaceKHR(void *a, const void *b, const void *c, void **d) { return -3; }
unsigned int vkGetPhysicalDeviceWaylandPresentationSupportKHR(void *a, unsigned int b, void *c) { return 0; }
EOF
    gcc -shared -fPIC -O2 "$OUT/glx_shim.c" -Wl,-soname,libGL.so.1 -Wl,--no-as-needed -L"$OUT" -lOpenGL -ldl -Wl,-rpath,'$ORIGIN' -o "$OUT/libGL.so.1"
  fi
fi

# Models (stored under gitignored artifacts/models)
AUTH=()
if [ -n "${GH_TOKEN:-}" ]; then AUTH=(-H "Authorization: Bearer $GH_TOKEN"); fi
if [ ! -s artifacts/models/piper/en_US-lessac-medium.onnx ]; then
  curl -sfL "${AUTH[@]}" -H "Accept: application/vnd.github.raw+json" \
    "https://api.github.com/repos/gaurav082507-lang/AI_Voice_Assistant/contents/en_US-lessac-medium.onnx" \
    -o artifacts/models/piper/en_US-lessac-medium.onnx
  curl -sfL "${AUTH[@]}" -H "Accept: application/vnd.github.raw+json" \
    "https://api.github.com/repos/gaurav082507-lang/AI_Voice_Assistant/contents/en_US-lessac-medium.onnx.json" \
    -o artifacts/models/piper/en_US-lessac-medium.onnx.json
fi
if [ ! -s artifacts/models/whisper-base-en/model.bin ]; then
  for f in model.bin.part0 model.bin.part1 config.json tokenizer.json vocabulary.txt; do
    curl -sfL "${AUTH[@]}" -H "Accept: application/vnd.github.raw+json" \
      "https://api.github.com/repos/oafcontrols-byte/farm-models/contents/speech-base-en-v1/$f" \
      -o "artifacts/models/whisper-base-en/$f"
  done
  cat artifacts/models/whisper-base-en/model.bin.part0 artifacts/models/whisper-base-en/model.bin.part1 > artifacts/models/whisper-base-en/model.bin
  rm -f artifacts/models/whisper-base-en/model.bin.part*
fi

cat > work/env.sh << EOF
export LD_LIBRARY_PATH="$OUT:\${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$ROOT:\${PYTHONPATH:-}"
export PATH="$ROOT/.venv/bin:\$PATH"
export STUDIO3D_MODELS="$ROOT/artifacts/models"
EOF
source work/env.sh
python -c "import bpy; print('[bootstrap] READY — Blender', bpy.app.version_string)"
