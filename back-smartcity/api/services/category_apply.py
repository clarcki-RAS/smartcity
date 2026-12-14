import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from django.conf import settings

from api.models import MlModel, Prediction
from api.services.classifier import CATEGORY_TO_CODE, classifier

logger = logging.getLogger(__name__)


def _get_ml_settings():
    return {
        "enabled": bool(getattr(settings, "ML_ENABLED", False)),
        "model_path": str(getattr(settings, "ML_MODEL_PATH", "ml/artifacts/model.onnx")),
        "labels_path": str(getattr(settings, "ML_LABELS_PATH", "ml/artifacts/labels.json")),
        "threshold": float(getattr(settings, "ML_CONFIDENCE_THRESHOLD", 0.60)),
        "timeout_seconds": float(getattr(settings, "ML_TIMEOUT_SECONDS", 2.0)),
        "model_version": str(getattr(settings, "ML_MODEL_VERSION", "mobilenetv3small-imagenet-v1")),
    }


def _fallback_result(reason: str, model_version: str = ""):
    return {
        "category": "Autre",
        "category_code": "AUTRE",
        "confidence": 0.0,
        "needs_review": True,
        "reason": reason,
        "raw_label": "",
        "model_version": model_version,
        "latency_ms": 0,
    }


def decide_category(image_file):
    cfg = _get_ml_settings()
    if not cfg["enabled"]:
        return _fallback_result("ml_disabled", cfg["model_version"])
    if image_file is None:
        return _fallback_result("no_image", cfg["model_version"])

    def run():
        res = classifier.classify(
            image_file=image_file,
            model_path=cfg["model_path"],
            labels_path=cfg["labels_path"],
            threshold=cfg["threshold"],
            model_version=cfg["model_version"],
        )
        return {
            "category": res.category,
            "category_code": res.category_code,
            "confidence": res.confidence,
            "needs_review": res.needs_review,
            "reason": res.reason,
            "raw_label": res.raw_label,
            "model_version": res.model_version,
            "latency_ms": res.latency_ms,
        }

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(run)
    try:
        result = future.result(timeout=cfg["timeout_seconds"])
        return result
    except FuturesTimeoutError:
        logger.warning("ML classification timed out")
        return _fallback_result("timeout", cfg["model_version"])
    except Exception:
        logger.exception("ML classification failed")
        return _fallback_result("inference_error", cfg["model_version"])
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def apply_category_to_signalement(signalement, image_instance, result):
    cfg = _get_ml_settings()
    category_code = result.get("category_code") or CATEGORY_TO_CODE.get(result.get("category"), "AUTRE")
    confidence = result.get("confidence")
    needs_review = bool(result.get("needs_review", True))
    reason = result.get("reason", "")
    source = "ML" if reason in ("ok", "low_confidence", "unmapped_label") and result.get("model_version") else "FALLBACK"
    if reason in ("low_confidence", "unmapped_label", "timeout", "inference_error", "model_missing", "labels_missing", "model_load_error", "model_unavailable", "no_image", "ml_disabled"):
        source = "FALLBACK" if reason != "low_confidence" and reason != "unmapped_label" else "ML"

    signalement.category = category_code
    signalement.category_confidence = confidence
    signalement.category_needs_review = needs_review
    signalement.category_source = source
    signalement.save(update_fields=["category", "category_confidence", "category_needs_review", "category_source"])

    model_obj = None
    model_version = result.get("model_version") or cfg["model_version"]
    if model_version:
        model_obj, _ = MlModel.objects.get_or_create(
            version=model_version,
            defaults={
                "labels": "imagenet-mapped",
                "is_active": source == "ML",
            },
        )

    Prediction.objects.create(
        model=model_obj,
        signalement=signalement,
        image=image_instance,
        label=result.get("category"),
        raw_label=result.get("raw_label") or "",
        confidence=confidence,
        needs_review=needs_review,
        error="" if reason == "ok" else str(reason),
    )

    return signalement
