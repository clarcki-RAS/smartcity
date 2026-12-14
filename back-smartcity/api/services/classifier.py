import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Optional

CATEGORIES = [
    "Voirie",
    "Éclairage public",
    "Déchets / Propreté",
    "Sécurité",
    "Eau / Assainissement",
    "Autre",
]

CATEGORY_TO_CODE = {
    "Voirie": "VOIRIE",
    "Éclairage public": "ECLAIRAGE",
    "Déchets / Propreté": "DECHETS",
    "Sécurité": "SECURITE",
    "Eau / Assainissement": "EAU",
    "Autre": "AUTRE",
}

KEYWORD_MAP = [
    ("Voirie", [
        "pothole", "manhole", "street_sign", "traffic_light", "parking_meter", "barrier",
        "road", "street", "curb", "grille", "guardrail",
    ]),
    ("Éclairage public", [
        "streetlight", "lamp", "lampshade", "spotlight", "torch", "beacon", "lighthouse",
        "lantern", "candle",
    ]),
    ("Déchets / Propreté", [
        "trash", "garbage", "waste", "bin", "ashcan", "bucket", "carton", "broom",
        "plastic_bag", "paper_towel", "toilet_tissue", "bottle", "can", "litter",
    ]),
    ("Sécurité", [
        "fire", "smoke", "gun", "rifle", "revolver", "knife", "mask", "crash",
        "ambulance", "police", "fire_engine", "padlock", "chain",
    ]),
    ("Eau / Assainissement", [
        "water", "fountain", "pipe", "plunger", "sewer", "drain", "bathtub", "toilet",
        "washbasin", "bucket", "water_jug",
    ]),
]


@dataclass
class ClassificationResult:
    category: str
    category_code: str
    confidence: float
    needs_review: bool
    reason: str
    raw_label: str
    model_version: str
    latency_ms: int


class ImageClassifier:
    def __init__(self):
        self._lock = threading.Lock()
        self._session = None
        self._labels = None
        self._model_path = None
        self._labels_path = None
        self._load_error = None

    def _resolve_path(self, path: str) -> str:
        if not path:
            return path
        if os.path.isabs(path):
            return path
        from django.conf import settings

        return os.path.join(settings.BASE_DIR, path)

    def _ensure_loaded(self, model_path: str, labels_path: str):
        model_path = self._resolve_path(model_path)
        labels_path = self._resolve_path(labels_path)
        with self._lock:
            if self._session is not None and self._model_path == model_path and self._labels_path == labels_path:
                return
            self._session = None
            self._labels = None
            self._load_error = None
            self._model_path = model_path
            self._labels_path = labels_path

            if not model_path or not os.path.exists(model_path):
                self._load_error = "model_missing"
                return
            if not labels_path or not os.path.exists(labels_path):
                self._load_error = "labels_missing"
                return
            try:
                import onnxruntime as ort  # type: ignore

                self._session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
                with open(labels_path, "r", encoding="utf-8") as f:
                    labels = json.load(f)
                if isinstance(labels, dict):
                    # allow {"0": "label"} or {"labels": [...]}
                    if "labels" in labels and isinstance(labels["labels"], list):
                        labels = labels["labels"]
                    else:
                        labels = [labels[str(i)] for i in range(len(labels))]
                self._labels = list(labels)
            except Exception:
                self._load_error = "model_load_error"
                self._session = None
                self._labels = None

    def _preprocess(self, image_file):
        from PIL import Image  # type: ignore
        import numpy as np  # type: ignore

        image_file.seek(0)
        image = Image.open(image_file).convert("RGB").resize((224, 224))
        arr = np.asarray(image).astype("float32") / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype="float32")
        std = np.array([0.229, 0.224, 0.225], dtype="float32")
        arr = (arr - mean) / std
        arr = np.transpose(arr, (2, 0, 1))
        arr = np.expand_dims(arr, axis=0).astype("float32")
        return arr

    def _map_label(self, raw_label: str):
        label = (raw_label or "").lower().replace("-", " ").replace("_", " ")
        for category, keywords in KEYWORD_MAP:
            for kw in keywords:
                if kw.replace("_", " ") in label:
                    return category
        return "Autre"

    def _softmax(self, values):
        import numpy as np  # type: ignore

        values = values.astype("float32")
        values = values - np.max(values)
        exp = np.exp(values)
        denom = float(np.sum(exp))
        if denom == 0:
            return np.zeros_like(values)
        return exp / denom

    def classify(self, image_file, model_path: str, labels_path: str, threshold: float, model_version: str) -> ClassificationResult:
        started = time.time()
        self._ensure_loaded(model_path, labels_path)
        latency_ms = int((time.time() - started) * 1000)

        if self._session is None or not self._labels:
            reason = self._load_error or "model_unavailable"
            return ClassificationResult(
                category="Autre",
                category_code="AUTRE",
                confidence=0.0,
                needs_review=True,
                reason=reason,
                raw_label="",
                model_version=model_version or "",
                latency_ms=latency_ms,
            )

        try:
            inp = self._preprocess(image_file)
            input_name = self._session.get_inputs()[0].name
            outputs = self._session.run(None, {input_name: inp})
            scores = outputs[0][0]
            probs = self._softmax(scores)
            top_idx = int(probs.argmax())
            confidence = float(probs[top_idx])
            raw_label = self._labels[top_idx] if top_idx < len(self._labels) else str(top_idx)
            category = self._map_label(raw_label)
            needs_review = confidence < float(threshold) or category == "Autre"
            reason = "ok" if not needs_review else ("low_confidence" if confidence < float(threshold) else "unmapped_label")
            return ClassificationResult(
                category=category,
                category_code=CATEGORY_TO_CODE[category],
                confidence=confidence,
                needs_review=needs_review,
                reason=reason,
                raw_label=raw_label,
                model_version=model_version or "",
                latency_ms=int((time.time() - started) * 1000),
            )
        except Exception:
            return ClassificationResult(
                category="Autre",
                category_code="AUTRE",
                confidence=0.0,
                needs_review=True,
                reason="inference_error",
                raw_label="",
                model_version=model_version or "",
                latency_ms=int((time.time() - started) * 1000),
            )


classifier = ImageClassifier()
