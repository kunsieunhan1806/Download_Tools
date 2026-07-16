from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import gdown
import requests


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


class DownloadTests(unittest.TestCase):
    def make_settings(self, output: Path) -> download_drive.DownloadSettings:
        return download_drive.DownloadSettings(
            url=PUBLIC_FOLDER_URL,
            output=output,
            resume=True,
        )

    def test_download_uses_named_root_resume_and_no_cookies(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "downloads"
            settings = self.make_settings(output)

            with patch(
                "download_drive.gdown.download_folder",
                return_value=[str(output / "Phàm Nhân Tu Tiên 4K" / "001.mkv")],
            ) as mocked_download:
                result = download_drive.download_google_drive_folder(settings)

            self.assertEqual(len(result), 1)
            self.assertTrue(output.is_dir())
            kwargs = mocked_download.call_args.kwargs
            self.assertEqual(kwargs["url"], PUBLIC_FOLDER_URL)
            self.assertTrue(kwargs["output"].endswith(os.sep))
            self.assertEqual(Path(kwargs["output"].rstrip("\\/")), output.resolve())
            self.assertIs(kwargs["resume"], True)
            self.assertIs(kwargs["use_cookies"], False)

    def test_main_returns_2_for_settings_error(self) -> None:
        stderr = io.StringIO()

        with redirect_stderr(stderr):
            result = download_drive.main(["not-a-drive-url"])

        self.assertEqual(result, 2)
        self.assertIn("Lỗi cấu hình", stderr.getvalue())

    def test_main_rejects_explicit_empty_url_instead_of_using_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "settings.ini"
            config_path.write_text(
                "[download]\n"
                f"url = {PUBLIC_FOLDER_URL}\n"
                "output = downloads\n"
                "resume = true\n",
                encoding="utf-8-sig",
            )
            stderr = io.StringIO()

            with (
                patch("download_drive.download_google_drive_folder") as mocked_download,
                redirect_stderr(stderr),
            ):
                result = download_drive.main(
                    ["--config", str(config_path), ""]
                )

        self.assertEqual(result, 2)
        self.assertIn("Lỗi cấu hình", stderr.getvalue())
        mocked_download.assert_not_called()

    def test_main_returns_1_for_gdown_error(self) -> None:
        settings = self.make_settings(Path("downloads").resolve())
        stderr = io.StringIO()

        with (
            patch("download_drive.resolve_settings", return_value=settings),
            patch(
                "download_drive.download_google_drive_folder",
                side_effect=gdown.DownloadError("quota exceeded"),
            ),
            redirect_stderr(stderr),
        ):
            result = download_drive.main([])

        self.assertEqual(result, 1)
        self.assertIn("quota exceeded", stderr.getvalue())
        self.assertIn("Anyone with the link", stderr.getvalue())

    def test_main_returns_1_with_drive_guidance_for_requests_error(self) -> None:
        settings = self.make_settings(Path("downloads").resolve())
        stderr = io.StringIO()

        with (
            patch("download_drive.resolve_settings", return_value=settings),
            patch(
                "download_drive.download_google_drive_folder",
                side_effect=requests.ConnectionError("network offline"),
            ),
            redirect_stderr(stderr),
        ):
            result = download_drive.main([])

        self.assertEqual(result, 1)
        self.assertIn("network offline", stderr.getvalue())
        self.assertIn("Anyone with the link", stderr.getvalue())
        self.assertIn("Lỗi tải Google Drive", stderr.getvalue())

    def test_main_returns_130_for_keyboard_interrupt(self) -> None:
        settings = self.make_settings(Path("downloads").resolve())
        stderr = io.StringIO()

        with (
            patch("download_drive.resolve_settings", return_value=settings),
            patch(
                "download_drive.download_google_drive_folder",
                side_effect=KeyboardInterrupt,
            ),
            redirect_stderr(stderr),
        ):
            result = download_drive.main([])

        self.assertEqual(result, 130)
        self.assertIn("file .part", stderr.getvalue().lower())

    def test_main_returns_1_for_unexpected_error(self) -> None:
        settings = self.make_settings(Path("downloads").resolve())
        stderr = io.StringIO()

        with (
            patch("download_drive.resolve_settings", return_value=settings),
            patch(
                "download_drive.download_google_drive_folder",
                side_effect=RuntimeError("boom"),
            ),
            redirect_stderr(stderr),
        ):
            result = download_drive.main([])

        self.assertEqual(result, 1)
        self.assertIn("Lỗi không mong đợi: boom", stderr.getvalue())

    def test_main_reports_processed_path_count_on_success(self) -> None:
        settings = self.make_settings(Path("downloads").resolve())
        stdout = io.StringIO()

        with (
            patch("download_drive.resolve_settings", return_value=settings),
            patch(
                "download_drive.download_google_drive_folder",
                return_value=["one.mkv", "two.mkv"],
            ),
            redirect_stdout(stdout),
        ):
            result = download_drive.main([])

        self.assertEqual(result, 0)
        self.assertIn("Hoàn tất: 2 đường dẫn", stdout.getvalue())


class LauncherTests(unittest.TestCase):
    def launcher_environment(self) -> dict[str, str]:
        environment = os.environ.copy()
        environment["PIP_NO_INDEX"] = "1"
        environment["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
        environment["PYTHONUTF8"] = "1"
        return environment

    @unittest.skipUnless(
        os.name == "nt" and shutil.which("powershell"),
        "Windows PowerShell is required",
    )
    def test_powershell_forwards_url_and_propagates_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as working_dir:
            result = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(TOOL_DIR / "download_drive.ps1"),
                    "not-a-drive-url",
                ],
                cwd=working_dir,
                env=self.launcher_environment(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("Lỗi cấu hình", result.stderr)
        self.assertNotIn("Settings file not found", result.stderr)

    @unittest.skipUnless(os.name == "nt", "Windows cmd.exe is required")
    def test_batch_forwards_help_and_propagates_success(self) -> None:
        with tempfile.TemporaryDirectory() as working_dir:
            result = subprocess.run(
                [
                    "cmd.exe",
                    "/d",
                    "/c",
                    "call",
                    str(TOOL_DIR / "download_drive.bat"),
                    "--help",
                ],
                cwd=working_dir,
                env=self.launcher_environment(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("usage:", result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
