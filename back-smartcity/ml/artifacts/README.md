# ML artifacts

Place the deployment model artifacts here (not committed as normal blobs):

- `model.onnx` (Git LFS) — MobileNetV3/EfficientNetLite ONNX export
- `labels.json` — ImageNet labels array
- `sha256.txt` — checksum of `model.onnx`

Expected env (back-smartcity/.env):
- `ML_ENABLED=true`
- `ML_MODEL_PATH=ml/artifacts/model.onnx`
- `ML_LABELS_PATH=ml/artifacts/labels.json`
- `ML_CONFIDENCE_THRESHOLD=0.60`
- `ML_TIMEOUT_SECONDS=2.0`
- `ML_MODEL_VERSION=mobilenetv3small-imagenet-v1`

Model source/licence must be recorded before deployment.
