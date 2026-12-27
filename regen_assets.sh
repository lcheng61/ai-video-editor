#!/usr/bin/env bash
# regen_assets.sh — regenerate all ai_judges.html assets for a new source clip.
#
# Usage:
#   ./regen_assets.sh <source_video>
#   ./regen_assets.sh <source_video> --look Original/natural.cube
#   ./regen_assets.sh <source_video> --log-mode "D-Log M"
#   ./regen_assets.sh <source_video> --profile rec709   # already Rec.709, skip camera LUT
#
# Options:
#   --look <path>      Base look passed to adaptive-lut (default: auto-detected)
#   --log-mode <mode>  Force log mode: D-Log | D-Log2 | D-Log M
#   --profile <mode>   auto (default) | log | rec709
#   --input-lut <path> Camera LUT to use with --profile log
#   --out <dir>        Output dir for adaptation results (default: auto timestamped)
#   --no-vadb          Skip VADB scoring even if models exist
#   --size <px>        Comparison video height px (default: 540)
#   --lut-size <px>    Creative LUT video height px (default: 360)

set -euo pipefail

# ── helpers ──────────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASSETS="$SCRIPT_DIR/ai_judges_assets"
CUBES="$ASSETS/cubes"
LUT_VIDS="$ASSETS/lut_videos"

step() { echo; echo "▶  $*"; }
ok()   { echo "   ✓ $*"; }
info() { echo "   · $*"; }
fail() { echo "   ✗ $*" >&2; exit 1; }

progress_ffmpeg() {
  # Wrap ffmpeg with a live progress line. Reads duration from first arg.
  local duration="$1"; shift
  local label="$1"; shift
  local tmp
  tmp=$(mktemp)
  # Run ffmpeg, capture stderr, print one-line updates every ~2s
  "$@" -progress "$tmp" -nostats 2>/dev/null &
  local pid=$!
  local last=0
  while kill -0 "$pid" 2>/dev/null; do
    if [[ -f "$tmp" ]]; then
      local us
      us=$(grep '^out_time_us=' "$tmp" 2>/dev/null | tail -1 | cut -d= -f2 || echo 0)
      us="${us//[^0-9]/}"   # strip "N/A" and other non-numeric output
      us="${us:-0}"
      local secs=$(( us / 1000000 ))
      if (( secs != last && duration > 0 )); then
        local pct=$(( secs * 100 / duration ))
        printf "\r   [%-40s] %3d%%  %s" "$(printf '#%.0s' $(seq 1 $((pct * 40 / 100))))" "$pct" "$label"
        last=$secs
      fi
    fi
    sleep 1
  done
  wait "$pid"
  rm -f "$tmp"
  printf "\r   %-60s\r" ""   # clear line
}

require() {
  command -v "$1" >/dev/null 2>&1 || fail "Required tool '$1' not found in PATH"
}

# ── arg parsing ───────────────────────────────────────────────────────────────

SOURCE=""
LOOK_ARG=""
LOG_MODE_ARG=""
PROFILE_ARG="auto"
INPUT_LUT_ARG=""
GRADE_DIR=""
NO_VADB=0
CMP_HEIGHT=540
LUT_HEIGHT=360

while [[ $# -gt 0 ]]; do
  case "$1" in
    --look)       LOOK_ARG="$2";      shift 2 ;;
    --log-mode)   LOG_MODE_ARG="$2";  shift 2 ;;
    --profile)    PROFILE_ARG="$2";   shift 2 ;;
    --input-lut)  INPUT_LUT_ARG="$2"; shift 2 ;;
    --out)        GRADE_DIR="$2";     shift 2 ;;
    --no-vadb)    NO_VADB=1;          shift   ;;
    --size)       CMP_HEIGHT="$2";    shift 2 ;;
    --lut-size)   LUT_HEIGHT="$2";    shift 2 ;;
    -*)           fail "Unknown option: $1" ;;
    *)
      [[ -z "$SOURCE" ]] || fail "Multiple source videos specified"
      SOURCE="$1"; shift ;;
  esac
done

[[ -n "$SOURCE" ]] || { echo "Usage: $0 <source_video> [options]"; exit 1; }
[[ -f "$SOURCE" ]] || fail "Source video not found: $SOURCE"

require ffmpeg
require ffprobe
require python3

SOURCE="$(realpath "$SOURCE")"
BASENAME="$(basename "$SOURCE" | sed 's/\.[^.]*$//')"

# ── probe source ──────────────────────────────────────────────────────────────

step "Probing source: $(basename "$SOURCE")"
DURATION_RAW=$(ffprobe -v quiet -show_entries format=duration \
  -of default=noprint_wrappers=1:nokey=1 "$SOURCE")
DURATION=$(printf "%.1f" "$DURATION_RAW")
DURATION_INT=$(printf "%.0f" "$DURATION_RAW")
WIDTH=$(ffprobe -v quiet -show_entries stream=width \
  -of default=noprint_wrappers=1:nokey=1 "$SOURCE" | head -1)
HEIGHT_SRC=$(ffprobe -v quiet -show_entries stream=height \
  -of default=noprint_wrappers=1:nokey=1 "$SOURCE" | head -1)
ok "Duration: ${DURATION}s  Resolution: ${WIDTH}×${HEIGHT_SRC}"

# ── run adaptive-lut ──────────────────────────────────────────────────────────

step "Running adaptive-lut (this may take 1-3 minutes)…"

if [[ -z "$GRADE_DIR" ]]; then
  GRADE_DIR="/tmp/grade_${BASENAME}_$(date +%Y%m%d_%H%M%S)"
fi

ALUT_ARGS=("$SOURCE" "--out" "$GRADE_DIR")
[[ -n "$LOOK_ARG" ]]      && ALUT_ARGS+=("--look"      "$LOOK_ARG")
[[ -n "$LOG_MODE_ARG" ]]  && ALUT_ARGS+=("--log-mode"  "$LOG_MODE_ARG")
[[ "$PROFILE_ARG" != "auto" ]] && ALUT_ARGS+=("--profile" "$PROFILE_ARG")
[[ -n "$INPUT_LUT_ARG" ]] && ALUT_ARGS+=("--input-lut" "$INPUT_LUT_ARG")

echo "   adaptive-lut ${ALUT_ARGS[*]}"
(cd "$SCRIPT_DIR" && python3 -m color_engine.cli adaptive-lut "${ALUT_ARGS[@]}") \
  || fail "adaptive-lut failed — check the error above"
ok "Grade written to: $GRADE_DIR"

# ── parse adaptation.json ─────────────────────────────────────────────────────

ADAPTATION="$GRADE_DIR/adaptation.json"
GRADE_CUBE="$GRADE_DIR/grade.cube"

CAMERA_LUT=$(python3 -c "
import json, sys
d = json.load(open('$ADAPTATION'))
cam = d.get('camera') or {}
print(cam.get('path',''))
")
LOOK_PATH=$(python3 -c "
import json
d = json.load(open('$ADAPTATION'))
lk = d.get('look') or {}
print(lk.get('path',''))
")
LOG_INPUT=$(python3 -c "
import json
d = json.load(open('$ADAPTATION'))
print(d.get('input','D-Log'))
")

info "Camera LUT : ${CAMERA_LUT:-none}"
info "Look       : $LOOK_PATH"
info "Input      : $LOG_INPUT"

# ── render comparison videos ──────────────────────────────────────────────────

step "Rendering comparison videos (${CMP_HEIGHT}p)…"
mkdir -p "$ASSETS"

CMP_W=$(python3 -c "print(int(${CMP_HEIGHT} * 16 / 9 // 2 * 2))")
FFMPEG_COMMON=(-c:v libx264 -crf 20 -preset fast -profile:v high -pix_fmt yuv420p -movflags +faststart -an)
SCALE_CMP="scale=${CMP_W}:${CMP_HEIGHT}:flags=lanczos"

# 1. Raw log
info "Rendering clip_dlog.mp4…"
progress_ffmpeg "$DURATION_INT" "clip_dlog.mp4" \
  ffmpeg -y -i "$SOURCE" \
  -vf "$SCALE_CMP" \
  "${FFMPEG_COMMON[@]}" "$ASSETS/clip_dlog.mp4"
ok "clip_dlog.mp4"

# 2. With vendor + neutral base (or just vendor if no base look)
info "Rendering clip_orig.mp4…"
if [[ -n "$CAMERA_LUT" && -f "$CAMERA_LUT" ]]; then
  ORIG_VF="${SCALE_CMP},lut3d='${CAMERA_LUT}':interp=tetrahedral"
  if [[ -n "$LOOK_PATH" && -f "$LOOK_PATH" ]]; then
    ORIG_VF="${ORIG_VF},lut3d='${LOOK_PATH}':interp=tetrahedral"
  fi
else
  # No camera LUT detected — just scale (Rec.709 source)
  ORIG_VF="$SCALE_CMP"
fi
progress_ffmpeg "$DURATION_INT" "clip_orig.mp4" \
  ffmpeg -y -i "$SOURCE" -vf "$ORIG_VF" "${FFMPEG_COMMON[@]}" "$ASSETS/clip_orig.mp4"
ok "clip_orig.mp4"

# 3. With grade.cube (combined)
info "Rendering clip_cand.mp4…"
progress_ffmpeg "$DURATION_INT" "clip_cand.mp4" \
  ffmpeg -y -i "$SOURCE" \
  -vf "${SCALE_CMP},lut3d='${GRADE_CUBE}':interp=tetrahedral" \
  "${FFMPEG_COMMON[@]}" "$ASSETS/clip_cand.mp4"
ok "clip_cand.mp4"

# ── render LUT videos ─────────────────────────────────────────────────────────

step "Rendering 15 creative LUT videos (${LUT_HEIGHT}p)…"
mkdir -p "$LUT_VIDS"

LUT_W=$(python3 -c "print(int(${LUT_HEIGHT} * 16 / 9 // 2 * 2))")
SCALE_LUT="scale=${LUT_W}:${LUT_HEIGHT}:flags=lanczos"
LUTS_DIR="$HOME/LUTs"

P4P_LUTS=(
  "neutral:Codebater-P4P/P4P_01_Neutral_size65.cube"
  "flatbase:Codebater-P4P/P4P_02_FlatBase_size65.cube"
  "natural:Codebater-P4P/P4P_03_Natural_size65.cube"
  "printfilm:Codebater-P4P/P4P_04_PrintFilm_size65.cube"
  "tealamber:Codebater-P4P/P4P_05_TealAmber_size65.cube"
  "bleach:Codebater-P4P/P4P_06_Bleach_size65.cube"
  "nightneon:Codebater-P4P/P4P_07_NightNeon_size65.cube"
  "golden:Codebater-P4P/P4P_08_Golden_size65.cube"
  "nordic:Codebater-P4P/P4P_09_Nordic_size65.cube"
  "mono:Codebater-P4P/P4P_10_Mono_size65.cube"
  "retrofade:Codebater-P4P/P4P_11_RetroFade_size65.cube"
  "punch:Codebater-P4P/P4P_12_Punch_size65.cube"
)

ORIG_LUTS=(
  "orig_documentary:Original/documentary.cube"
  "orig_natural:Original/natural.cube"
  "orig_nordic:Original/nordic.cube"
)

total=15; n=0
for entry in "${P4P_LUTS[@]}"; do
  slug="${entry%%:*}"; rel="${entry#*:}"
  lut_path="$LUTS_DIR/$rel"
  n=$((n+1))
  printf "   [%2d/%d] %s…" "$n" "$total" "$slug"
  if [[ -f "$lut_path" ]]; then
    ffmpeg -y -i "$SOURCE" \
      -vf "${SCALE_LUT},lut3d='${lut_path}':interp=tetrahedral" \
      "${FFMPEG_COMMON[@]}" "$LUT_VIDS/${slug}.mp4" 2>/dev/null
    echo " ✓"
  else
    echo " ✗ LUT not found: $lut_path"
  fi
done

# Original pack LUTs use Rec.709 base (apply after camera conversion)
ORIG_BASE="$ASSETS/clip_orig.mp4"
for entry in "${ORIG_LUTS[@]}"; do
  slug="${entry%%:*}"; rel="${entry#*:}"
  lut_path="$LUTS_DIR/$rel"
  n=$((n+1))
  printf "   [%2d/%d] %s…" "$n" "$total" "$slug"
  if [[ -f "$lut_path" ]]; then
    if [[ -n "$CAMERA_LUT" && -f "$CAMERA_LUT" ]]; then
      # Chain: source → camera LUT → orig look
      VF_ORIG="${SCALE_LUT},lut3d='${CAMERA_LUT}':interp=tetrahedral,lut3d='${lut_path}':interp=tetrahedral"
      ffmpeg -y -i "$SOURCE" -vf "$VF_ORIG" "${FFMPEG_COMMON[@]}" "$LUT_VIDS/${slug}.mp4" 2>/dev/null
    else
      ffmpeg -y -i "$ORIG_BASE" \
        -vf "${SCALE_LUT},lut3d='${lut_path}':interp=tetrahedral" \
        "${FFMPEG_COMMON[@]}" "$LUT_VIDS/${slug}.mp4" 2>/dev/null
    fi
    echo " ✓"
  else
    echo " ✗ LUT not found: $lut_path"
  fi
done

# ── generate cube files ───────────────────────────────────────────────────────

step "Generating cube files…"
mkdir -p "$CUBES/creative"

cp "$GRADE_CUBE" "$CUBES/vendor_adaptive.cube"
ok "vendor_adaptive.cube"

python3 "$SCRIPT_DIR/gen_cubes.py" "$ADAPTATION" "$CUBES" "$LUTS_DIR"

# Copy creative LUT cubes (static, don't change per clip)
for entry in "${P4P_LUTS[@]}"; do
  slug="${entry%%:*}"; rel="${entry#*:}"
  src="$LUTS_DIR/$rel"
  [[ -f "$src" ]] && cp "$src" "$CUBES/creative/${slug}.cube"
done
for entry in "${ORIG_LUTS[@]}"; do
  slug="${entry%%:*}"; rel="${entry#*:}"
  src="$LUTS_DIR/$rel"
  [[ -f "$src" ]] && cp "$src" "$CUBES/creative/${slug}.cube"
done
ok "creative/*.cube"

# ── write clip_data.json ──────────────────────────────────────────────────────

step "Writing clip_data.json…"

python3 << PYEOF
import json, os
from pathlib import Path

adaptation = json.load(open('$ADAPTATION'))
dec = adaptation['decision']

# before/after are lists: [total_loss, {term_dict}, clipping_penalty, style_penalty]
before_loss  = dec['before'][0]
after_loss   = dec['after'][0]
before_terms = dec['before'][1]
after_terms  = dec['after'][1]

# held_out losses use same list structure
hob = dec.get('held_out_before', [None])[0]
hoa = dec.get('held_out_after',  [None])[0]

data = {
    "clip": {
        "source":   os.path.basename('$SOURCE'),
        "duration": float('$DURATION_RAW'),
        "width":    int('$WIDTH'),
        "height":   int('$HEIGHT_SRC'),
        "input":    adaptation.get('input', 'D-Log'),
    },
    "videos": {
        "dlog": "ai_judges_assets/clip_dlog.mp4",
        "orig": "ai_judges_assets/clip_orig.mp4",
        "cand": "ai_judges_assets/clip_cand.mp4",
    },
    "cubes": {
        "vendor_adaptive": "ai_judges_assets/cubes/vendor_adaptive.cube",
        "adaptive_only":   "ai_judges_assets/cubes/adaptive_only.cube",
    },
    "adaptation": {
        "evaluations":      dec['evaluations'],
        "loss_before":      before_loss,
        "loss_after":       after_loss,
        "loss_terms_before": before_terms,
        "loss_terms_after":  after_terms,
        "held_out_before":  hob,
        "held_out_after":   hoa,
        "parameters":       dec['parameters'],
        "optimizer_message": dec.get("optimizer_message", ""),
        "accepted":         dec.get("accepted", True),
        "reason":           dec.get("reason", ""),
    },
    "vadb": None,
    "qwen": None,
}

out = Path('$ASSETS/clip_data.json')
out.write_text(json.dumps(data, indent=2))
print("   Written:", out)
PYEOF

ok "clip_data.json"

# ── summary ───────────────────────────────────────────────────────────────────

step "Done!"
echo
echo "   Source  : $(basename "$SOURCE")"
echo "   Grade   : $GRADE_DIR"
echo "   Assets  : $ASSETS"
echo
echo "   Open ai_judges.html in a browser to see the updated page."
echo "   VADB and Qwen scores can be added to $ASSETS/clip_data.json manually"
echo "   or by running the quality engine separately."
echo
