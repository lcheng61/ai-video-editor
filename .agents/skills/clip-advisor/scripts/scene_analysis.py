"""Face-based cinematographic signal extraction using cv2.FaceDetectorYN (YuNet).

The YuNet model (~231 KB) is downloaded once to .cache/models/ on first use.
No new pip packages are required beyond the already-installed opencv-python.

Returns a scene_signals dict averaged across sampled frames.  When no face is
detected the face-dependent keys are None; gradient-only signals (lighting
direction, background busyness) are always populated.
"""

import math
import os
import urllib.request
from pathlib import Path

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Model bootstrap
# ---------------------------------------------------------------------------

_MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
_MODEL_SHA = "9e44784b8dc2f92af1e2eb51df6e1b720b0e4f07"  # sha1
_MODEL_FILENAME = "face_detection_yunet_2023mar.onnx"


def _model_path(repo_root: Path) -> Path:
    cache = repo_root / ".cache" / "models"
    cache.mkdir(parents=True, exist_ok=True)
    return cache / _MODEL_FILENAME


def _ensure_model(repo_root: Path) -> Path | None:
    """Return path to the YuNet model, downloading it if needed."""
    if os.environ.get("CLIP_ADVISOR_OFFLINE") == "1":
        return None
    path = _model_path(repo_root)
    if path.exists() and path.stat().st_size > 100_000:
        return path
    try:
        urllib.request.urlretrieve(_MODEL_URL, path)
        if path.stat().st_size > 100_000:
            return path
        path.unlink(missing_ok=True)
        return None
    except Exception:
        path.unlink(missing_ok=True)
        return None


# ---------------------------------------------------------------------------
# Per-frame analysis helpers
# ---------------------------------------------------------------------------

def _luma(rgb: np.ndarray) -> np.ndarray:
    """Return float32 luma array [0, 1] from float32 RGB [0, 1]."""
    return 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]


def _gradient_lighting(gray: np.ndarray) -> dict:
    """Estimate light-source direction from Sobel orientation histogram."""
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)
    # Bin gradient orientations 0–360° weighted by magnitude
    angle = (np.degrees(np.arctan2(gy, gx)) % 360).astype(np.float32)
    bins = np.zeros(8, dtype=np.float32)
    for i in range(8):
        lo, hi = i * 45.0, (i + 1) * 45.0
        mask = (angle >= lo) & (angle < hi)
        bins[i] = float(mag[mask].sum())
    dominant_bin = int(np.argmax(bins))
    # Map bin to cardinal label; gradient points AWAY from light source
    # Bin 0=right, 2=down, 4=left, 6=up → light from opposite direction
    directions = ["left", "lower-left", "below", "lower-right",
                  "right", "upper-right", "above", "upper-left"]
    # Light source is roughly opposite to dominant gradient direction
    light_dir = directions[(dominant_bin + 4) % 8]

    # Quadrant brightness: simple proxy for 3-point lighting state
    h, w = gray.shape
    top = float(gray[:h // 3].mean())
    bottom = float(gray[2 * h // 3:].mean())
    left_half = float(gray[:, :w // 2].mean())
    right_half = float(gray[:, w // 2:].mean())
    return {
        "gradient_light_dir": light_dir,
        "frame_top_brightness": top,
        "frame_bottom_brightness": bottom,
        "frame_left_brightness": left_half,
        "frame_right_brightness": right_half,
    }


def _face_signals(rgb: np.ndarray, faces: np.ndarray | None) -> dict:
    """Derive per-frame face signals from YuNet detection results.

    faces: array of shape (N, 15) — x,y,w,h then 10 landmark coords then score.
    YuNet landmark order: right_eye(2), left_eye(2), nose(2),
                          right_mouth(2), left_mouth(2).
    """
    h, w = rgb.shape[:2]
    gray = _luma(rgb)

    if faces is None or len(faces) == 0:
        return {k: None for k in (
            "face_x", "face_y", "face_w", "face_h", "face_coverage",
            "headroom", "head_tilt_deg", "face_brightness", "frame_brightness",
            "lighting_ratio", "overhead_ratio", "face_luma_cv", "rim_separation",
            "catch_light",
        )}

    # Pick the most confident (largest) face
    best = max(faces, key=lambda f: float(f[2]) * float(f[3]))
    fx, fy, fw, fh = int(best[0]), int(best[1]), int(best[2]), int(best[3])
    # Clamp to frame
    fx, fy = max(0, fx), max(0, fy)
    fw = min(fw, w - fx)
    fh = min(fh, h - fy)
    if fw <= 0 or fh <= 0:
        return {k: None for k in (
            "face_x", "face_y", "face_w", "face_h", "face_coverage",
            "headroom", "head_tilt_deg", "face_brightness", "frame_brightness",
            "lighting_ratio", "overhead_ratio", "face_luma_cv", "rim_separation",
            "catch_light",
        )}

    # Landmarks: best[4:14] = rx,ry, lx,ly, nx,ny, rmx,rmy, lmx,lmy
    rx, ry = float(best[4]), float(best[5])   # right eye (from camera POV = left side of face)
    lx, ly = float(best[6]), float(best[7])   # left eye

    # Normalised face centre
    face_cx = (fx + fw / 2) / w
    face_cy = (fy + fh / 2) / h

    # Head tilt: angle of eye line
    dx = lx - rx
    dy = ly - ry
    head_tilt_deg = math.degrees(math.atan2(dy, dx)) if abs(dx) > 1 else 0.0

    # Headroom: space above top of face bbox
    headroom = fy / h

    # Face region brightness
    face_patch = gray[fy:fy + fh, fx:fx + fw]
    face_brightness = float(face_patch.mean()) if face_patch.size > 0 else None
    frame_brightness = float(gray.mean())

    # Lighting ratio: left-half vs right-half of face region.
    # Use median (not mean) to be robust to specular highlights on one side.
    if fw > 4:
        half = fw // 2
        left_luma = float(np.median(gray[fy:fy + fh, fx:fx + half]))
        right_luma = float(np.median(gray[fy:fy + fh, fx + half:fx + fw]))
        lighting_ratio = (left_luma / right_luma) if right_luma > 0.01 else None
    else:
        lighting_ratio = None

    # Overhead ratio: top-third vs bottom-third of face.
    # Median avoids single-pixel hotspots (foreheads with reflections) skewing the ratio.
    third = max(1, fh // 3)
    top_patch = gray[fy:fy + third, fx:fx + fw]
    bot_patch = gray[fy + 2 * third:fy + fh, fx:fx + fw]
    top_luma = float(np.median(top_patch)) if top_patch.size > 0 else None
    bot_luma = float(np.median(bot_patch)) if bot_patch.size > 0 else None
    overhead_ratio = (top_luma / bot_luma) if (top_luma and bot_luma and bot_luma > 0.01) else None

    # Face luma coefficient of variation: std/mean within the face patch.
    # High value → hard, directional light (sharp shadow transitions on face).
    # Low value  → soft, diffused light (even illumination across face).
    face_luma_cv = None
    if face_patch.size > 0:
        face_mean = float(face_patch.mean())
        if face_mean > 0.01:
            face_luma_cv = float(face_patch.std()) / face_mean

    # Rim separation: average |face_brightness - background| in a border strip
    pad = max(2, fh // 8)
    bgy1 = max(0, fy - pad)
    bgy2 = min(h, fy + fh + pad)
    bgx1 = max(0, fx - pad)
    bgx2 = min(w, fx + fw + pad)
    bg_patch = gray[bgy1:bgy2, bgx1:bgx2].copy()
    # Zero out the face itself to get only the surrounding strip
    inner_y1 = fy - bgy1
    inner_y2 = inner_y1 + fh
    inner_x1 = fx - bgx1
    inner_x2 = inner_x1 + fw
    bg_patch[inner_y1:inner_y2, inner_x1:inner_x2] = float(face_brightness or 0)
    rim_separation = float(abs(face_brightness - bg_patch.mean())) if face_brightness else None

    # Catch lights: bright spot (>0.9) in eye regions
    eye_r = max(1, int(fh * 0.08))
    catch = False
    for ex, ey in [(int(rx), int(ry)), (int(lx), int(ly))]:
        if 0 <= ey - eye_r < h and 0 <= ex - eye_r < w:
            eye_patch = gray[max(0, ey - eye_r):min(h, ey + eye_r),
                             max(0, ex - eye_r):min(w, ex + eye_r)]
            if eye_patch.size > 0 and float(eye_patch.max()) > 0.9:
                catch = True

    # Background busyness: Sobel edge energy outside face vs inside
    gx = cv2.Sobel(gray.astype(np.float32), cv2.CV_32F, 1, 0)
    gy_s = cv2.Sobel(gray.astype(np.float32), cv2.CV_32F, 0, 1)
    edge = np.hypot(gx, gy_s)
    face_energy = float(edge[fy:fy + fh, fx:fx + fw].mean()) if fw > 0 and fh > 0 else 0.001
    full_energy = float(edge.mean())
    # background energy is total minus face contribution (approximation)
    face_pixels = fw * fh
    total_pixels = h * w
    if total_pixels > face_pixels and face_energy > 0:
        bg_energy = (full_energy * total_pixels - face_energy * face_pixels) / (total_pixels - face_pixels)
        background_busyness = bg_energy / max(face_energy, 0.001)
    else:
        background_busyness = None

    return {
        "face_x": face_cx,
        "face_y": face_cy,
        "face_w": float(fw) / w,
        "face_h": float(fh) / h,
        "face_coverage": float(fw * fh) / (w * h),
        "headroom": headroom,
        "head_tilt_deg": head_tilt_deg,
        "face_brightness": face_brightness,
        "frame_brightness": frame_brightness,
        "lighting_ratio": lighting_ratio,
        "overhead_ratio": overhead_ratio,
        "face_luma_cv": face_luma_cv,
        "rim_separation": rim_separation,
        "catch_light": catch,
        "background_busyness": background_busyness,
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze(frames: list[np.ndarray], repo_root: Path) -> dict:
    """Analyse face and lighting signals across sampled frames.

    Parameters
    ----------
    frames:    list of float32 RGB arrays [0,1], shape (H,W,3)
    repo_root: project root (used to locate .cache/models/)

    Returns
    -------
    dict with averaged scene signals; face-dependent keys are None
    when no face was detected.  Always includes gradient lighting signals.
    """
    if not frames:
        return {}

    model_path = _ensure_model(repo_root)

    # Per-frame accumulator
    face_signal_keys = [
        "face_x", "face_y", "face_w", "face_h", "face_coverage",
        "headroom", "head_tilt_deg", "face_brightness", "frame_brightness",
        "lighting_ratio", "overhead_ratio", "face_luma_cv",
        "rim_separation", "catch_light", "background_busyness",
    ]
    grad_signal_keys = [
        "gradient_light_dir", "frame_top_brightness", "frame_bottom_brightness",
        "frame_left_brightness", "frame_right_brightness",
    ]

    all_face = []
    all_grad = []
    faces_found_count = 0

    detector = None
    if model_path:
        try:
            H, W = frames[0].shape[:2]
            detector = cv2.FaceDetectorYN.create(
                str(model_path), "", (W, H),
                score_threshold=0.5, nms_threshold=0.3, top_k=5,
            )
        except Exception:
            detector = None

    for frame in frames:
        H, W = frame.shape[:2]
        gray = _luma(frame)

        # Gradient signals (always)
        all_grad.append(_gradient_lighting(gray))

        # Face signals
        faces_arr = None
        if detector is not None:
            # YuNet expects uint8 BGR
            bgr = cv2.cvtColor((frame * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
            if bgr.shape[:2] != (H, W):
                detector.setInputSize((W, H))
            _, faces_arr = detector.detect(bgr)

        if faces_arr is not None and len(faces_arr) > 0:
            faces_found_count += 1
        all_face.append(_face_signals(frame, faces_arr))

    # Average numeric signals across frames
    def _avg_numeric(dicts, key):
        vals = [d[key] for d in dicts if d.get(key) is not None and isinstance(d[key], (int, float))]
        return float(np.mean(vals)) if vals else None

    def _majority_bool(dicts, key):
        vals = [d[key] for d in dicts if d.get(key) is not None and isinstance(d[key], bool)]
        return (sum(vals) >= len(vals) / 2) if vals else None

    def _most_common_str(dicts, key):
        vals = [d[key] for d in dicts if d.get(key) is not None and isinstance(d[key], str)]
        if not vals:
            return None
        return max(set(vals), key=vals.count)

    result = {"faces_detected": faces_found_count}

    for key in face_signal_keys:
        if key == "catch_light":
            result[key] = _majority_bool(all_face, key)
        else:
            result[key] = _avg_numeric(all_face, key)

    for key in grad_signal_keys:
        if key == "gradient_light_dir":
            result[key] = _most_common_str(all_grad, key)
        else:
            result[key] = _avg_numeric(all_grad, key)

    return result
