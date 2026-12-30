"""The two small neural networks that find faces: where they come from, and proof that they are the right ones.

They are fetched only when asked for (``python -m demos.living_room_demo models``), over HTTPS, and are kept
only if their size and SHA-256 match. After that no program here needs the internet.
"""

from __future__ import annotations

import hashlib
import os
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Model:
    name: str
    url: str
    size: int
    sha256: str
    licence: str
    use: str


ZOO = "48b10fa505aeb51fbd127fc60a5c660040e823b7"  # the commit of opencv/opencv_zoo the file is taken from
MODELS = {
    "yunet": Model(
        "face_detection_yunet_2026may.onnx",
        f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{ZOO}/models/face_detection_yunet/"
        "face_detection_yunet_2026may.onnx",
        229_738, "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0", "MIT",
        "eyes, nose and mouth of faces across a room"),
    "mediapipe": Model(
        "face_landmarker.task",
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        3_758_596, "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff", "Apache-2.0",
        "marks and irises of faces up to 2 m away"),
}


def folder() -> Path:
    """Beside other programs' caches, or where ``TECHNOSTAFF_MODELS`` says."""
    named = os.environ.get("TECHNOSTAFF_MODELS")
    return Path(named) if named else Path.home() / ".cache" / "technostaff" / "models"


def right(model: Model, data: bytes) -> bool:
    return len(data) == model.size and hashlib.sha256(data).hexdigest() == model.sha256


def path(which: str, where: Path | None = None) -> Path:
    """The file of a model that has been fetched. A file that was changed since is refused."""
    model = MODELS[which]
    file = (where or folder()) / model.name
    if not file.exists():
        raise FileNotFoundError(f"{model.name} is missing. Fetch it once with: python -m demos.living_room_demo models")
    if not right(model, file.read_bytes()):
        raise ValueError(f"{file} is not the file it should be. Delete it and fetch it again")
    return file


def _get(url: str, most: int) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python"}), timeout=60) as r:
        return r.read(most + 1)


def fetch(which: str, where: Path | None = None, get: Callable[[str, int], bytes] = _get) -> Path:
    """Fetch a model if it is not there yet."""
    model, place = MODELS[which], where or folder()
    file = place / model.name
    if file.exists() and right(model, file.read_bytes()):
        return file
    data = get(model.url, model.size)
    if not right(model, data):
        raise ValueError(f"what came from {model.url} is not {model.name}: it was not kept")
    place.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(".part")
    part.write_bytes(data)
    part.replace(file)
    return file
