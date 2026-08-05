"""Discover comparison clips and emit the viewer's JSON manifest."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

from PIL import Image

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
NUMBER_RE = re.compile(r"(\d+)")


class ScanError(RuntimeError):
    """Raised when a comparison root cannot produce a valid manifest."""


def _natural_key(path: Path) -> list[Any]:
    return [int(part) if part.isdigit() else part.casefold()
            for part in NUMBER_RE.split(path.name)]


def _image_size(path: Path) -> tuple[int, int]:
    with Image.open(path) as image:
        return image.size


def _probe_with_ffprobe(path: Path) -> Optional[dict[str, Any]]:
    executable = shutil.which("ffprobe")
    if not executable:
        return None
    command = [
        executable, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,nb_frames,duration",
        "-of", "json", str(path),
    ]
    try:
        payload = json.loads(subprocess.check_output(command, text=True))
        stream = payload["streams"][0]
        numerator, denominator = stream.get("avg_frame_rate", "0/1").split("/")
        fps = float(numerator) / float(denominator) if float(denominator) else 0.0
        frames = int(stream.get("nb_frames") or 0)
        if not frames and fps and stream.get("duration"):
            frames = round(float(stream["duration"]) * fps)
        return {"w": int(stream["width"]), "h": int(stream["height"]),
                "fps": round(fps or 25.0, 3), "frame_count": frames}
    except (KeyError, ValueError, subprocess.SubprocessError, json.JSONDecodeError):
        return None


def _probe_with_opencv(path: Path) -> Optional[dict[str, Any]]:
    try:
        import cv2  # type: ignore[import-not-found]
    except ImportError:
        return None
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        return None
    try:
        return {
            "w": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "h": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": round(capture.get(cv2.CAP_PROP_FPS) or 25.0, 3),
            "frame_count": int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        }
    finally:
        capture.release()


def probe_video(path: Path) -> dict[str, Any]:
    """Return video dimensions, rate, and frame count using an available backend."""
    metadata = _probe_with_ffprobe(path) or _probe_with_opencv(path)
    if not metadata or not metadata["w"] or not metadata["h"]:
        raise ScanError(
            f"Could not inspect video {path}. Install ffprobe or use the [opencv] extra."
        )
    return metadata


def _sequence_layer(root: Path, directory: Path) -> Optional[dict[str, Any]]:
    files = sorted(
        (p for p in directory.iterdir()
         if p.is_file() and p.suffix.casefold() in IMAGE_EXTENSIONS),
        key=_natural_key,
    )
    if not files:
        return None
    width, height = _image_size(files[0])
    return {
        "label": directory.name,
        "kind": "sequence",
        "files": [p.relative_to(root).as_posix() for p in files],
        "w": width,
        "h": height,
        "frame_count": len(files),
    }


def _video_layer(root: Path, path: Path) -> dict[str, Any]:
    return {
        "label": path.stem,
        "kind": "video",
        "path": path.relative_to(root).as_posix(),
        **probe_video(path),
    }


def scan_root(root: Path | str, reference: Optional[str] = None) -> dict[str, Any]:
    """Scan ``root/<clip>/<layer>`` sequences and ``root/<clip>/<layer>.<video>``."""
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise ScanError(f"Comparison root is not a directory: {root}")

    clips: dict[str, Any] = {}
    for clip_dir in sorted(
        (p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")),
        key=_natural_key,
    ):
        layers: list[dict[str, Any]] = []
        for directory in sorted(
            (p for p in clip_dir.iterdir() if p.is_dir() and not p.name.startswith(".")),
            key=_natural_key,
        ):
            layer = _sequence_layer(root, directory)
            if layer:
                layers.append(layer)
        for video in sorted(
            (p for p in clip_dir.iterdir()
             if p.is_file() and p.suffix.casefold() in VIDEO_EXTENSIONS),
            key=_natural_key,
        ):
            layers.append(_video_layer(root, video))
        if not layers:
            continue

        labels = [layer["label"] for layer in layers]
        if len(labels) != len(set(labels)):
            raise ScanError(f"{clip_dir.name}: layer names must be unique: {labels}")
        if reference and reference not in labels:
            raise ScanError(f"{clip_dir.name}: reference layer {reference!r} was not found")

        reference_index = labels.index(reference) if reference else 0
        reference_layer = layers[reference_index]
        known_counts = [layer["frame_count"] for layer in layers
                        if layer.get("frame_count", 0) > 0]
        frame_count = min(known_counts) if known_counts else 1
        for index, layer in enumerate(layers):
            layer["is_reference"] = index == reference_index
        clips[clip_dir.name] = {
            "reference": {"w": reference_layer["w"], "h": reference_layer["h"]},
            "frame_count": frame_count,
            "layers": layers,
        }

    if not clips:
        raise ScanError(f"No clips with supported media were found under {root}")
    return {"schema_version": 1, "clips": clips}


def write_manifest(root: Path | str, output: Path | str | None = None,
                   reference: Optional[str] = None) -> Path:
    root = Path(root).expanduser().resolve()
    destination = Path(output).expanduser().resolve() if output else root / "manifest.json"
    destination.write_text(json.dumps(scan_root(root, reference), indent=2) + "\n")
    return destination
