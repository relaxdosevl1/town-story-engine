#!/usr/bin/env bash
# One-command render for this repo (Kaggle / Colab GPU or any Linux box with an NVIDIA GPU).
#
#   bash runner.sh [clip] [target_seconds]        clip default: my_video, target default: 50
#
# Installs missing system + Python packages, sets up the NVIDIA EGL vendor file for headless EEVEE,
# installs Blender 5.3.0 if it is missing, then runs the real make_video.py commands:
#     python3 make_video.py voice <clip> --target <sec>
#     python3 make_video.py check <clip>
#     python3 make_video.py final <clip>
# Outputs: /kaggle/working/out.mp4 + preview_start.png / preview_mid.png / preview_end.png (+ contact sheets).
set -euo pipefail

CLIP="${1:-my_video}"
TARGET="${2:-50}"
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${OUT_DIR:-/kaggle/working}"
mkdir -p "$OUT_DIR"

echo "==> [1/8] Sistem paketleri kontrol ediliyor..."
need=0
for b in ffmpeg xz; do command -v "$b" >/dev/null 2>&1 || need=1; done
if [ "$need" -eq 1 ] || [ ! -f /usr/lib/x86_64-linux-gnu/libEGL.so.1 ]; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ffmpeg xz-utils libegl1 libgl1 libglib2.0-0 \
    libsm6 libxext6 libxrender1 libxi6 libxxf86vm1 libxfixes3
fi

echo "==> [2/8] Python paketleri kontrol ediliyor..."
if ! python3 -c "import numpy, scipy, PIL, cv2, soundfile, pocketsphinx, edge_tts" >/dev/null 2>&1; then
  python3 -m pip install -q --upgrade pip >/dev/null 2>&1 || true
  python3 -m pip install -q -r "$REPO_DIR/requirements.txt"
fi
python3 -c "import numpy, scipy, PIL, cv2, soundfile, pocketsphinx, edge_tts; print('python paketleri tamam')"

echo "==> [3/8] NVIDIA EGL GPU kilidi ayarlaniyor..."
mkdir -p /usr/share/glvnd/egl_vendor.d
cat <<'JSON' > /usr/share/glvnd/egl_vendor.d/10_nvidia.json
{"file_format_version":"1.0.0","ICD":{"library_path":"libEGL_nvidia.so.0"}}
JSON
export __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json
unset DISPLAY || true
# Blender 5.3 defaults to Vulkan on Linux; headless Kaggle/Colab GPUs are stable with the OpenGL (EGL) backend.
export BLENDER_GPU_BACKEND="${BLENDER_GPU_BACKEND:-opengl}"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || echo "UYARI: GPU gorunmedi!"
echo "GPU backend: $BLENDER_GPU_BACKEND"

echo "==> [4/8] Blender 5.3.0 kontrol ediliyor..."
if [ ! -x /opt/blender/blender ]; then
  wget -q "https://download.blender.org/release/Blender5.3/blender-5.3.0-linux-x64.tar.xz" -O /tmp/blender.tar.xz
  mkdir -p /opt/blender
  tar -xf /tmp/blender.tar.xz -C /opt/blender --strip-components=1
  rm -f /tmp/blender.tar.xz
fi
ln -sf /opt/blender/blender /usr/local/bin/blender
export BLENDER=/opt/blender/blender
blender --version | head -n 1

echo "==> [5/8] Proje dosyalari bulunuyor: $CLIP"
if [ -f "$REPO_DIR/bounce/make_video.py" ]; then
  SCRIPT="$REPO_DIR/bounce/make_video.py"
  CLIP_DIR="$REPO_DIR/bounce/clips/$CLIP"
elif [ -f "$REPO_DIR/make_video.py" ]; then
  SCRIPT="$REPO_DIR/make_video.py"
  CLIP_DIR="$REPO_DIR/bounce/clips/$CLIP"
else
  echo "HATA: make_video.py bulunamadi!"
  exit 1
fi
if [ ! -f "$CLIP_DIR/plan.json" ] || [ ! -f "$CLIP_DIR/story.py" ]; then
  echo "HATA: $CLIP_DIR icinde plan.json / story.py yok!"
  exit 1
fi
cd "$REPO_DIR"

echo "==> [6/8] Ses ve kontrol basliyor..."
VOICE_OK=0
for attempt in 1 2 3; do
  if python3 "$SCRIPT" voice "$CLIP" --target "$TARGET"; then VOICE_OK=1; break; fi
  echo "Ses denemesi $attempt basarisiz, tekrar deneniyor..."
  rm -f "$CLIP_DIR/audio/vo_raw.mp3" "$CLIP_DIR/audio/vo_raw.wav"
  sleep 3
done
if [ "$VOICE_OK" -ne 1 ]; then
  echo "HATA: ses uretilemedi (internet baglantisini kontrol edin)."
  exit 1
fi

python3 "$SCRIPT" check "$CLIP" 2>&1 | tee "$OUT_DIR/check.log"
if ! grep -q "^0 problem(s)$" "$OUT_DIR/check.log"; then
  echo "HATA: check problem bildirdi, render iptal edildi. Ayrintilar: $OUT_DIR/check.log"
  exit 1
fi

echo "==> [7/8] 1080x1920 final render basliyor (bu adim birkac dakika surebilir)..."
python3 "$SCRIPT" final "$CLIP"

echo "==> [8/8] Cikti dosyalari hazirlaniyor..."
if [ ! -f "$CLIP_DIR/out.mp4" ]; then
  echo "HATA: $CLIP_DIR/out.mp4 uretilmedi!"
  exit 1
fi
cp -f "$CLIP_DIR/out.mp4" "$OUT_DIR/out.mp4"

FRAMES_DIR="$CLIP_DIR/frames"
mapfile -t PNGS < <(find "$FRAMES_DIR" -maxdepth 1 -name '*.png' | sort)
COUNT="${#PNGS[@]}"
if [ "$COUNT" -lt 3 ]; then
  echo "HATA: $FRAMES_DIR icinde yeterli PNG bulunamadi ($COUNT)!"
  exit 1
fi
MID=$((COUNT / 2))
LAST=$((COUNT - 1))
cp -f "${PNGS[0]}" "$OUT_DIR/preview_start.png"
cp -f "${PNGS[$MID]}" "$OUT_DIR/preview_mid.png"
cp -f "${PNGS[$LAST]}" "$OUT_DIR/preview_end.png"
cp -f "$CLIP_DIR"/sheet_*.jpg "$OUT_DIR/" 2>/dev/null || true

# If out.mp4 was missing the step above already stopped; this is only a loud safety net for flat frames.
python3 - "$OUT_DIR/out.mp4" <<'PY' || true
import sys, subprocess, os, glob
mp4 = sys.argv[1]
try:
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                   "-show_entries", "stream=width,height,r_frame_rate",
                                   "-of", "csv=p=0", mp4], text=True).strip()
    aud = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                   "-show_entries", "stream=codec_name", "-of", "csv=p=0", mp4], text=True).strip()
    print("out.mp4 video: %s | ses: %s" % (out, aud or "YOK"))
except Exception as e:
    print("ffprobe uyarisi:", e)
PY

ls -lh "$OUT_DIR/out.mp4" "$OUT_DIR"/preview_*.png
echo "==> BITTI! Dosyalar $OUT_DIR icinde (Kaggle Output)."
