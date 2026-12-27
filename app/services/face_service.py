"""
Face recognition service wrapping InsightFace (buffalo_l) with:
- Strict image validation (MIME, size, decode, dimensions)
- Bounded threadpool execution helper so inference never blocks the event loop
- Minimum 3 good frames requirement for enrolment
- Basic passive liveness / anti-spoofing heuristics (blur, brightness, texture, inter-frame motion)
  NOTE: Passive heuristics cannot defeat high-resolution replay attacks, 3D masks, or determined
  spoofing. Always combine with teacher visual verification in class.
- One-to-one greedy bipartite matching so one student cannot match multiple faces in a frame.
"""
import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile

from app.core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_MIMES = {"image/jpeg", "image/png"}
_inference_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="face-infer")

LIVENESS_LIMITATION_NOTE = (
    "Basic liveness and texture checks detect obvious static photos or blurry frames, "
    "but cannot guarantee protection against high-resolution screen replays or masks. "
    "Teachers should visually verify unclear matches."
)


class FaceRecognitionError(Exception):
    """Custom exception for face recognition errors."""


async def validate_uploaded_image(file: UploadFile) -> bytes:
    """Validate uploaded image: MIME type, size limit, actual decode, and max dimensions."""
    if file.content_type not in ALLOWED_MIMES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Only JPEG and PNG images are allowed.",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty file uploaded.")

    if len(file_bytes) > settings.FACE_MAX_UPLOAD_BYTES:
        mb = settings.FACE_MAX_UPLOAD_BYTES // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"Image size exceeds the {mb} MB limit.")

    nparr = np.frombuffer(file_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=422, detail="File could not be decoded as a valid image.")

    height, width = img.shape[:2]
    if width < 64 or height < 64:
        raise HTTPException(status_code=422, detail="Image resolution is too small (minimum 64x64).")
    if width > settings.FACE_MAX_IMAGE_DIMENSION or height > settings.FACE_MAX_IMAGE_DIMENSION:
        raise HTTPException(
            status_code=422,
            detail=f"Image dimensions exceed the {settings.FACE_MAX_IMAGE_DIMENSION}px maximum.",
        )

    return file_bytes


def match_faces_one_to_one(
    detected_embeddings: List[List[float]],
    candidate_matrix: List[Tuple[int, float]],
    per_face_scores: List[Dict[int, float]],
    threshold: float,
    uncertain_threshold: float,
) -> List[Dict]:
    """
    One-to-one assignment: each detected face maps to at most one student,
    and each student maps to at most one detected face (highest similarity wins).
    """
    edges: List[Tuple[float, int, int]] = []
    for face_idx, score_map in enumerate(per_face_scores):
        for student_id, score in score_map.items():
            if score >= uncertain_threshold:
                edges.append((score, face_idx, student_id))

    edges.sort(key=lambda item: item[0], reverse=True)

    assigned_faces: set[int] = set()
    assigned_students: set[int] = set()
    results: List[Dict] = [
        {"student_id": None, "score": None, "status": "unknown"}
        for _ in range(len(detected_embeddings))
    ]

    for score, face_idx, student_id in edges:
        if face_idx in assigned_faces or student_id in assigned_students:
            continue
        assigned_faces.add(face_idx)
        assigned_students.add(student_id)
        status_label = "recognized" if score >= threshold else "uncertain"
        results[face_idx] = {
            "student_id": student_id,
            "score": round(float(score), 4),
            "status": status_label,
        }

    return results


class FaceService:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _initialize_model(self):
        try:
            from insightface.app import FaceAnalysis

            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
            self._model = FaceAnalysis(name="buffalo_l", providers=providers)
            self._model.prepare(ctx_id=0, det_size=(640, 640))
            logger.info("InsightFace model 'buffalo_l' loaded.")
        except Exception as exc:
            logger.error(f"Failed to initialize face model: {type(exc).__name__}")
            raise FaceRecognitionError("Face recognition model is unavailable.")

    def _get_model(self):
        if self._model is None:
            self._initialize_model()
        return self._model

    def _decode_image(self, image_bytes: bytes) -> np.ndarray:
        try:
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                raise ValueError("decode_failed")
            return img
        except Exception:
            raise FaceRecognitionError("Invalid image format.")

    def assess_frame_quality(self, img: np.ndarray, bbox: List[float]) -> Dict:
        """
        Compute passive sharpness (Laplacian variance), brightness, and simple texture
        anti-spoofing score on the face crop.
        """
        h, w = img.shape[:2]
        x1 = max(0, int(bbox[0]))
        y1 = max(0, int(bbox[1]))
        x2 = min(w, int(bbox[2]))
        y2 = min(h, int(bbox[3]))
        crop = img[y1:y2, x1:x2]
        if crop.size == 0:
            return {"ok": False, "reason": "empty_crop", "blur": 0.0, "brightness": 0.0}

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        brightness = float(np.mean(gray))
        # High-frequency energy ratio heuristic (printed/glare screens often clip or blur)
        high_freq_std = float(np.std(gray))

        ok = blur_score >= 35.0 and 35.0 <= brightness <= 230.0 and high_freq_std >= 18.0
        reason = "ok"
        if blur_score < 35.0:
            reason = "blurry"
        elif brightness < 35.0:
            reason = "too_dark"
        elif brightness > 230.0:
            reason = "overexposed"
        elif high_freq_std < 18.0:
            reason = "low_texture_possible_spoof"
        return {
            "ok": ok,
            "reason": reason,
            "blur": round(blur_score, 2),
            "brightness": round(brightness, 2),
            "texture_std": round(high_freq_std, 2),
        }

    def check_liveness_sequence(self, crops_gray: List[np.ndarray]) -> Tuple[bool, str]:
        """
        Verifies subtle inter-frame movement across enrolment frames to reject identical
        still-photo submissions. Honest limitation: does not stop video replay attacks.
        """
        if len(crops_gray) < 2:
            return False, "At least 2 frames are needed for liveness check."

        diffs = []
        base = cv2.resize(crops_gray[0], (96, 96))
        for other in crops_gray[1:]:
            resized = cv2.resize(other, (96, 96))
            diff = float(np.mean(cv2.absdiff(base, resized)))
            diffs.append(diff)

        max_diff = max(diffs)
        if max_diff < 1.2:
            return False, "Frames appear identical. Please blink or turn your head slightly during capture."
        return True, "ok"

    def detect_and_embed_faces(self, image_bytes: bytes) -> List[Dict]:
        img = self._decode_image(image_bytes)
        try:
            faces = self._get_model().get(img)
            results = []
            for face in faces:
                bbox = face.bbox.tolist()
                quality = self.assess_frame_quality(img, bbox)
                results.append(
                    {
                        "bbox": bbox,
                        "det_score": float(face.det_score),
                        "embedding": face.normed_embedding.tolist(),
                        "quality": quality,
                    }
                )
            return results
        except FaceRecognitionError:
            raise
        except Exception as exc:
            logger.error(f"Face detection failure: {type(exc).__name__}")
            raise FaceRecognitionError("Face detection failed.")

    async def detect_and_embed_faces_async(self, image_bytes: bytes) -> List[Dict]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(_inference_executor, self.detect_and_embed_faces, image_bytes)

    def process_registration_frames(
        self, frames_bytes: List[bytes], min_good_frames: Optional[int] = None
    ) -> Tuple[List[float], int]:
        """
        Processes multiple frames to produce a normalized mean embedding.
        Requires at least `min_good_frames` (default 3) clear single-face frames
        and checks basic inter-frame liveness motion.
        """
        required = min_good_frames if min_good_frames is not None else settings.FACE_MIN_REG_FRAMES
        if not frames_bytes:
            raise FaceRecognitionError("No frames provided for registration.")

        valid_embeddings: List[np.ndarray] = []
        valid_crops_gray: List[np.ndarray] = []

        for idx, frame in enumerate(frames_bytes):
            img = self._decode_image(frame)
            faces = self.detect_and_embed_faces(frame)
            if len(faces) == 0:
                logger.warning(f"Registration frame {idx}: no face detected.")
                continue
            if len(faces) > 1:
                logger.warning(f"Registration frame {idx}: multiple faces detected.")
                continue

            face = faces[0]
            if face["det_score"] < 0.6:
                continue

            x1, y1, x2, y2 = face["bbox"]
            if (x2 - x1) < 80 or (y2 - y1) < 80:
                continue

            quality = face.get("quality", {"ok": True})
            if not quality.get("ok", True):
                logger.warning(f"Registration frame {idx}: rejected quality={quality.get('reason')}")
                continue

            valid_embeddings.append(np.array(face["embedding"], dtype=np.float32))
            cx1, cy1 = max(0, int(x1)), max(0, int(y1))
            cx2, cy2 = min(img.shape[1], int(x2)), min(img.shape[0], int(y2))
            crop = img[cy1:cy2, cx1:cx2]
            if crop.size > 0:
                valid_crops_gray.append(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))

        if len(valid_embeddings) < required:
            if not valid_embeddings:
                raise FaceRecognitionError("Could not extract a valid face from the provided frames.")
            raise FaceRecognitionError(
                f"Only {len(valid_embeddings)} clear frame(s) captured. At least {required} good frames are required."
            )

        liveness_ok, liveness_msg = self.check_liveness_sequence(valid_crops_gray)
        if not liveness_ok:
            raise FaceRecognitionError(liveness_msg)

        mean_embedding = np.mean(valid_embeddings, axis=0)
        norm = float(np.linalg.norm(mean_embedding))
        if norm == 0:
            raise FaceRecognitionError("Invalid mean embedding generated.")

        return (mean_embedding / norm).tolist(), len(valid_embeddings)

    async def process_registration_frames_async(
        self, frames_bytes: List[bytes], min_good_frames: Optional[int] = None
    ) -> Tuple[List[float], int]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            _inference_executor, self.process_registration_frames, frames_bytes, min_good_frames
        )

    def compute_similarity(self, emb1: List[float], emb2: List[float]) -> float:
        vec1 = np.array(emb1, dtype=np.float32)
        vec2 = np.array(emb2, dtype=np.float32)
        n1 = float(np.linalg.norm(vec1))
        n2 = float(np.linalg.norm(vec2))
        if n1 == 0 or n2 == 0:
            return 0.0
        return float(np.dot(vec1 / n1, vec2 / n2))


face_service = FaceService()
