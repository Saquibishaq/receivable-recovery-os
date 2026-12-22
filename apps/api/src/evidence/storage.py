import re
from pathlib import Path
from typing import Protocol

from src.core.config import get_settings
from src.core.security import sha256_hex


class StorageAdapter(Protocol):
    def put_bytes(self, *, key: str, data: bytes) -> str: ...
    def get_bytes(self, *, key: str) -> bytes: ...
    def delete(self, *, key: str) -> None: ...


class LocalPrivateStorageAdapter:
    """Private local-disk storage outside web root. Never exposed via static serving."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = (base_dir or get_settings().local_storage_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        normalized = key.lstrip("/").replace("..", "")
        target = (self.base_dir / normalized).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage key path traversal attempt.")
        return target

    def put_bytes(self, *, key: str, data: bytes) -> str:
        target = self._safe_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return sha256_hex(data)

    def get_bytes(self, *, key: str) -> bytes:
        target = self._safe_path(key)
        if not target.exists():
            raise FileNotFoundError(f"Stored object not found: {key}")
        return target.read_bytes()

    def delete(self, *, key: str) -> None:
        target = self._safe_path(key)
        if target.exists():
            target.unlink()


_storage_singleton: LocalPrivateStorageAdapter | None = None


def get_storage() -> LocalPrivateStorageAdapter:
    global _storage_singleton
    if _storage_singleton is None:
        _storage_singleton = LocalPrivateStorageAdapter()
    return _storage_singleton


ALLOWED_UPLOAD_TYPES: dict[str, set[str]] = {
    "application/pdf": {".pdf"},
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
    "text/csv": {".csv"},
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {".xlsx"},
}


def sanitize_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:180] or "document"


def validate_upload_bytes(*, filename: str, content_type: str, data: bytes) -> tuple[str, str]:
    """Validate size, extension, and magic bytes. Returns (validated_mime, scan_state)."""
    settings = get_settings()
    if len(data) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise ValueError(
            f"File exceeds maximum allowed size ({settings.max_upload_bytes // (1024 * 1024)} MB)."
        )

    ext = Path(filename).suffix.lower()
    if data[:4] == b"%PDF":
        detected = "application/pdf"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        detected = "image/png"
    elif data[:3] == b"\xff\xd8\xff":
        detected = "image/jpeg"
    elif data[:4] == b"PK\x03\x04" and ext == ".xlsx":
        detected = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif ext == ".csv" and content_type in {"text/csv", "application/csv", "text/plain", ""}:
        detected = "text/csv"
    else:
        raise ValueError(
            "Unsupported file type. Upload a valid PDF, PNG, JPEG, CSV, or XLSX file."
        )

    allowed_exts = ALLOWED_UPLOAD_TYPES.get(detected, set())
    if ext not in allowed_exts:
        raise ValueError(f"File extension '{ext}' does not match detected content type.")

    # Honest local status: ClamAV is not installed in local dev.
    return detected, "basic_validated"
