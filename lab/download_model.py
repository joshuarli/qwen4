from pathlib import Path

from huggingface_hub import snapshot_download

from lab import MODEL_DIR

snapshot_download(
    repo_id="mlx-community/Qwen4-35B-A3B-oQ4e-mtp",
    revision="1818a053e7a73515b84be7661dd628c4db7e375f",
    local_dir=Path(MODEL_DIR),
    max_workers=8,
)
