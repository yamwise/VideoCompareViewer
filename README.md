# VideoCompareViewer

A lightweight local web viewer for frame-aware visual comparisons. It mixes numbered image sequences and videos, then inspects them in a grid, with an A/B wipe, flicker, or amplified pixel difference.

The tool is project-agnostic: layer names, clip names, filenames, resolutions, and model conventions are discovered from the filesystem or selected by CLI.

## Install

```bash
python -m pip install -e .
```

Video metadata uses `ffprobe` when available. Otherwise install the OpenCV fallback with `python -m pip install -e '.[opencv]'`.

## Arrange results

Each directory beneath the comparison root is a clip. A subdirectory of images is an image-sequence layer; a video file is a video layer.

```text
comparisons/
├── clip-a/
│   ├── baseline/
│   │   ├── image-0001.png
│   │   └── image-0002.png
│   ├── candidate/
│   │   ├── 0001.webp
│   │   └── 0002.webp
│   └── reference.mp4
└── clip-b/
    ├── baseline.mov
    └── candidate.mkv
```

Images may be PNG, JPEG, WebP, TIFF, or BMP and are naturally sorted. Videos may be MP4, MOV, MKV, WebM, AVI, or M4V. The comparison length is the shortest known layer length, preventing seeks past a layer's end.

## Use

```bash
vcv scan comparisons
vcv scan comparisons --reference reference
vcv serve comparisons --port 8000
```

Open <http://127.0.0.1:8000/>. In Lightning AI Studio, bind to all interfaces:

```bash
vcv serve comparisons --host 0.0.0.0 --port 8000
```

Use `--no-scan` to serve a hand-edited or externally generated manifest.

The viewer provides grid, wipe, flicker and difference modes; synchronized zoom and pan; frame stepping and playback; nearest-neighbor display; and per-layer spatial or temporal alignment saved in browser local storage.

## Development

```bash
python -m pip install -e '.[opencv]'
python -m unittest discover -s tests
```
