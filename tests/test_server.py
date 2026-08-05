import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from video_compare_viewer.server import create_server


class ServerTests(unittest.TestCase):
    def test_viewer_and_byte_ranges(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "manifest.json").write_text('{"schema_version":1,"clips":{}}')
            (root / "clip.mp4").write_bytes(bytes(range(100)))
            server = create_server(root, port=0, quiet=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                with urllib.request.urlopen(base + "/") as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn(b"SR compare", response.read())
                request = urllib.request.Request(base + "/clip.mp4", headers={"Range": "bytes=10-19"})
                with urllib.request.urlopen(request) as response:
                    self.assertEqual(response.status, 206)
                    self.assertEqual(response.headers["Content-Range"], "bytes 10-19/100")
                    self.assertEqual(response.read(), bytes(range(10, 20)))
                request = urllib.request.Request(base + "/clip.mp4", headers={"Range": "bytes=200-300"})
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request)
                self.assertEqual(caught.exception.code, 416)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
