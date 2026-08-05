import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from video_compare_viewer import manifest


def image(path: Path, size=(12, 8)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, "navy").save(path)


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_natural_sequence_order(self):
        for name in ("render-10.png", "render-2.png", "render-1.png"):
            image(self.root / "shot" / "candidate" / name)
        result = manifest.scan_root(self.root)
        clip = result["clips"]["shot"]
        layer = clip["layers"][0]
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(clip["frame_count"], 3)
        self.assertEqual(clip["reference"], {"w": 12, "h": 8})
        self.assertEqual([Path(name).name for name in layer["files"]], [
            "render-1.png", "render-2.png", "render-10.png"
        ])

    def test_mixed_layers_use_shortest_length(self):
        for number in range(5):
            image(self.root / "clip" / "frames" / f"{number}.jpg")
        (self.root / "clip" / "result.webm").write_bytes(b"mock")
        metadata = {"w": 1920, "h": 1080, "fps": 24.0, "frame_count": 3}
        with patch.object(manifest, "probe_video", return_value=metadata):
            clip = manifest.scan_root(self.root, reference="result")["clips"]["clip"]
        self.assertEqual(clip["frame_count"], 3)
        self.assertEqual(clip["reference"], {"w": 1920, "h": 1080})
        self.assertEqual([layer["label"] for layer in clip["layers"]], ["frames", "result"])
        self.assertTrue(clip["layers"][1]["is_reference"])

    def test_missing_reference_is_rejected(self):
        image(self.root / "clip" / "only-layer" / "frame.png")
        with self.assertRaisesRegex(manifest.ScanError, "was not found"):
            manifest.scan_root(self.root, reference="missing")

    def test_writes_json(self):
        image(self.root / "clip" / "layer" / "frame.png")
        output = manifest.write_manifest(self.root)
        self.assertEqual(json.loads(output.read_text())["clips"]["clip"]["frame_count"], 1)


if __name__ == "__main__":
    unittest.main()
