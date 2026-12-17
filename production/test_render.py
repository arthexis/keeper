import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from render import literal, render, segments, timestamp


class ContractTests(unittest.TestCase):
    def test_timestamp_and_escape(self):
        self.assertEqual(timestamp(61.25), "0:01:01.25")
        self.assertNotIn("{", literal(r"{\pos(1,2)}"))
        self.assertEqual(literal("a\nb"), r"a\Nb")

    def test_whisper_and_invalid_segments(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "transcript.json"
            path.write_text(json.dumps({"segments": [{"start": 0, "end": 1, "text": "Hello"}]}))
            self.assertEqual(segments(path, True), [(0.0, 1.0, "Hello")])
            path.write_text(json.dumps([{"start": 2, "end": 1, "text": "Invalid"}]))
            with self.assertRaises(ValueError):
                segments(path)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg not installed")
class RenderTests(unittest.TestCase):
    def test_synthetic_episode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "tone.wav", root / "episode.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=2", str(source)], check=True)
            original = source.read_bytes()
            transcript = root / "transcript.json"
            transcript.write_text(json.dumps({"segments": [{"start": 0, "end": 1, "text": "Test caption"}]}))
            references = root / "references.json"
            references.write_text(json.dumps([{"start": 0.5, "end": 1.5, "text": "Test reference"}]))
            render(source, output, "Fixture", transcript, references)
            probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                       "-of", "json", str(output)], text=True))
            self.assertEqual({s["codec_type"] for s in probe["streams"]}, {"audio", "video"})
            video = next(s for s in probe["streams"] if s["codec_type"] == "video")
            self.assertEqual((video["width"], video["height"]), (1280, 720))
            self.assertEqual(source.read_bytes(), original)
            with self.assertRaises(ValueError):
                render(source, output, "No overwrite")


if __name__ == "__main__":
    unittest.main()
