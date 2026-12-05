"""API checks for saving drawings and the 100 DA cap."""

import base64
import io
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

TMP = tempfile.mkdtemp()
os.environ["DATA_DIR"] = str(Path(TMP) / "data")
os.environ["DATASET_DIR"] = str(Path(TMP) / "dataset")

import store  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402

USER_A = "11111111-1111-4111-8111-111111111111"
USER_B = "22222222-2222-4222-8222-222222222222"


def _png(draw=True) -> str:
    image = Image.new("L", (280, 280), 0)
    if draw:
        pen = ImageDraw.Draw(image)
        pen.ellipse((40, 30, 230, 250), outline=255, width=28)
        pen.line((140, 40, 140, 230), fill=255, width=24)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode()
    return "data:image/png;base64," + encoded


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._client = TestClient(main.app)
        cls.client = cls._client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls._client.__exit__(None, None, None)

    def test_blank_drawing_is_rejected(self):
        response = self.client.post(
            "/api/digits",
            json={"label": 0, "image": _png(draw=False)},
            headers={"X-Contributor-Id": USER_A},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(store.progress("browser:" + USER_A)["user_da"], 0)

    def test_saved_digit_awards_one_da(self):
        response = self.client.post(
            "/api/digits",
            json={"label": 7, "image": _png()},
            headers={"X-Contributor-Id": USER_A},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["da_awarded"], 1)
        saved = list((Path(os.environ["DATASET_DIR"]) / "images" / "7").glob("*.png"))
        self.assertEqual(len(saved), 1)
        metadata = (Path(os.environ["DATASET_DIR"]) / "metadata.jsonl").read_text()
        self.assertIn('"label": 7', metadata)

    def test_cap_is_per_browser_and_digits_still_save(self):
        for _ in range(100):
            response = self.client.post(
                "/api/digits",
                json={"label": 3, "image": _png()},
                headers={"X-Contributor-Id": USER_B},
            )
            self.assertEqual(response.status_code, 200, response.text)
        last = self.client.post(
            "/api/digits",
            json={"label": 3, "image": _png()},
            headers={"X-Contributor-Id": USER_B},
        )

        body = last.json()
        self.assertEqual(body["da_awarded"], 0)
        self.assertEqual(body["user_da"], 100)
        saved = list((Path(os.environ["DATASET_DIR"]) / "images" / "3").glob("*.png"))
        self.assertEqual(len(saved), 101)

    def test_two_browsers_have_separate_caps(self):
        before = self.client.get("/api/progress").json()["global_da"]
        user_c = "33333333-3333-4333-8333-333333333333"
        user_d = "44444444-4444-4444-8444-444444444444"

        first = self.client.post(
            "/api/digits",
            json={"label": 5, "image": _png()},
            headers={"X-Contributor-Id": user_c},
        )
        second = self.client.post(
            "/api/digits",
            json={"label": 6, "image": _png()},
            headers={"X-Contributor-Id": user_d},
        )

        self.assertEqual(first.json()["user_da"], 1)
        self.assertEqual(second.json()["user_da"], 1)
        self.assertEqual(second.json()["global_da"], before + 2)
        self.assertEqual(second.json()["goal"], 10000)


if __name__ == "__main__":
    unittest.main()
