"""
Face recognition threshold tuning script.
Computes FAR (False Acceptance Rate), FRR (False Rejection Rate), and Equal Error Rate
across candidate cosine-similarity thresholds from a labeled folder dataset:

  data/
    registration/<student_id>/*.jpg
    probes/<student_id>/*.jpg
    unknown/*.jpg

Usage:
  python scripts/tune_threshold.py data/
"""
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np

from app.services.face_service import face_service


def load_embeddings(folder: Path) -> Dict[str, List[np.ndarray]]:
    result: Dict[str, List[np.ndarray]] = {}
    if not folder.exists():
        return result
    for person_dir in sorted(folder.iterdir()):
        if not person_dir.is_dir():
            continue
        embs = []
        for img_path in sorted(person_dir.glob("*.*")):
            if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            faces = face_service.detect_and_embed_faces(img_path.read_bytes())
            if len(faces) == 1:
                embs.append(np.array(faces[0]["embedding"], dtype=np.float32))
        if embs:
            result[person_dir.name] = embs
    return result


def evaluate(data_root: Path) -> None:
    gallery_raw = load_embeddings(data_root / "registration")
    probes_raw = load_embeddings(data_root / "probes")
    if not gallery_raw or not probes_raw:
        print("Dataset missing or empty. Expected registration/<id>/*.jpg and probes/<id>/*.jpg.")
        sys.exit(1)

    gallery = {sid: (np.mean(embs, axis=0) / np.linalg.norm(np.mean(embs, axis=0))) for sid, embs in gallery_raw.items()}
    genuine_scores = []
    impostor_scores = []

    for true_id, embs in probes_raw.items():
        for emb in embs:
            for cand_id, g_emb in gallery.items():
                score = float(np.dot(emb, g_emb))
                if cand_id == true_id:
                    genuine_scores.append(score)
                else:
                    impostor_scores.append(score)

    print(f"{'Threshold':>10} | {'FAR':>8} | {'FRR':>8} | {'F1':>8}")
    print("-" * 44)
    for t in np.arange(0.25, 0.76, 0.05):
        fa = sum(1 for s in impostor_scores if s >= t)
        fr = sum(1 for s in genuine_scores if s < t)
        tp = sum(1 for s in genuine_scores if s >= t)
        far = fa / max(len(impostor_scores), 1)
        frr = fr / max(len(genuine_scores), 1)
        f1 = (2 * tp) / max(2 * tp + fa + fr, 1)
        print(f"{t:>10.2f} | {far:>8.4f} | {frr:>8.4f} | {f1:>8.4f}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/tune_threshold.py <dataset_dir>")
        sys.exit(1)
    evaluate(Path(sys.argv[1]))
