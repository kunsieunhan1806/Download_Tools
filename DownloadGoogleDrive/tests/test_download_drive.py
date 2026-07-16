from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


TOOL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL_DIR))

import download_drive


PUBLIC_FOLDER_URL = (
    "https://drive.google.com/drive/folders/"
    "1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU"
)


class SettingsTests(unittest.TestCase):
    def write_config(self, root: Path, body: str, name: str = "settings.ini") -> Path:
        path = root / name
        path.write_text(body, encoding="utf-8-sig")
        return path

    def test_load_settings_accepts_bom_and_percent_encoded_url(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            url = f"{PUBLIC_FOLDER_URL}?resourcekey=a%2Fb"
            path = self.write_config(
                root,
                f"[download]\nurl = {url}\noutput = saved\nresume = true\n",
            )

            values = download_drive.load_settings(path)

            self.assertEqual(values["url"], url)
            self.assertEqual(values["output"], "saved")
            self.assertIs(values["resume"], True)

    def test_load_settings_requires_download_section(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = self.write_config(Path(temp_dir), "[other]\nurl = value\n")

            with self.assertRaisesRegex(download_drive.SettingsError, r"\[download\]"):
                download_drive.load_settings(path)

    def test_load_settings_requires_existing_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.ini"

            with self.assertRaisesRegex(download_drive.SettingsError, "not found"):
                download_drive.load_settings(missing)

    def test_load_settings_rejects_invalid_boolean(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = self.write_config(
                Path(temp_dir),
                f"[download]\nurl = {PUBLIC_FOLDER_URL}\nresume = perhaps\n",
            )

            with self.assertRaisesRegex(download_drive.SettingsError, "resume"):
                download_drive.load_settings(path)

    def test_cli_overrides_url_output_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_config(
                root,
                "[download]\n"
                f"url = {PUBLIC_FOLDER_URL}\n"
                "output = configured\n"
                "resume = true\n",
                name="custom.ini",
            )
            override_url = (
                "https://drive.google.com/drive/u/0/folders/"
                "1AbcdefghijkLMNOPQRSTuvwxYZ_123"
            )
            args = download_drive.parse_args(
                [
                    "--config",
                    "custom.ini",
                    "--output",
                    "chosen",
                    "--no-resume",
                    override_url,
                ]
            )

            settings = download_drive.resolve_settings(args, script_dir=root)

            self.assertEqual(settings.url, override_url)
            self.assertEqual(settings.output, (root / "chosen").resolve())
            self.assertIs(settings.resume, False)

    def test_validate_folder_url_accepts_supported_drive_paths(self) -> None:
        valid_urls = [
            PUBLIC_FOLDER_URL,
            (
                "https://drive.google.com/drive/u/0/folders/"
                "1AbcdefghijkLMNOPQRSTuvwxYZ_123?usp=sharing"
            ),
        ]

        for url in valid_urls:
            with self.subTest(url=url):
                download_drive.validate_folder_url(url)

    def test_validate_folder_url_rejects_non_folder_urls(self) -> None:
        invalid_urls = [
            "not-a-url",
            "http://drive.google.com/drive/folders/1AbcdefghijkLMNOPQRSTuvwxYZ_123",
            "https://example.com/drive/folders/1AbcdefghijkLMNOPQRSTuvwxYZ_123",
            "https://drive.google.com/file/d/1AbcdefghijkLMNOPQRSTuvwxYZ_123/view",
            "https://drive.google.com/drive/folders/short",
        ]

        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(download_drive.SettingsError):
                    download_drive.validate_folder_url(url)

    def test_resolve_settings_rejects_missing_url(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_config(root, "[download]\nurl =\noutput = downloads\nresume = true\n")
            args = download_drive.parse_args([])

            with self.assertRaisesRegex(download_drive.SettingsError, "url"):
                download_drive.resolve_settings(args, script_dir=root)


if __name__ == "__main__":
    unittest.main()
