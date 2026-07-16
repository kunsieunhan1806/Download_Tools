# Google Drive Folder Downloader Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Windows-first tool that recursively downloads a public Google Drive folder from a configurable URL into `downloads/<Drive folder name>/`, with safe rerun/resume behavior.

**Architecture:** A minimal batch launcher delegates raw arguments to PowerShell, which bootstraps an isolated Python environment and invokes a focused Python application. The Python application owns configuration, validation, path resolution, `gdown` integration, and exit-code mapping; unit tests mock the network while one final read-only inventory check validates the supplied public folder.

**Tech Stack:** Windows batch, Windows PowerShell 5.1+, Python 3.10+, standard-library `argparse`/`configparser`/`unittest`, and `gdown==6.1.0`.

## Global Constraints

- Create a self-contained sibling tool at `DownloadGoogleDrive/`; do not reuse `DownloadYT/.venv` or `DownloadYT/downloads`.
- Preserve the user-owned unstaged change in `DownloadYT/settings.ini`; never edit, stage, commit, normalize, or restore that file.
- Support Python 3.10 and later on Windows.
- Pin the only runtime dependency to `gdown==6.1.0`.
- Accept public Google Drive **folder** URLs only; no OAuth, private-folder authentication, cached Google cookies, or TLS bypass.
- Resolve the default config and every relative output path from the tool directory, not the caller's working directory.
- The shipped configuration contains the approved folder URL `https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU`.
- The default destination is `DownloadGoogleDrive/downloads/<Drive folder name>/`, preserving remote subdirectories.
- `resume = true` skips existing final paths and reuses partial `.part` files; it does not validate existing files by size or checksum.
- Generated `.venv/`, `downloads/`, cache files, and partial downloads remain ignored by Git.
- Default automated tests must not download the 182 visible MKV files.
- Stage files by explicit path only; never use `git add .` or `git add -A`.

## File Map

- `DownloadGoogleDrive/download_drive.py`: settings model, CLI parser, validation, path resolution, `gdown` adapter, console messages, and exit codes.
- `DownloadGoogleDrive/settings.ini`: user-editable URL, output base, and resume switch.
- `DownloadGoogleDrive/requirements.txt`: exact `gdown` runtime version.
- `DownloadGoogleDrive/download_drive.ps1`: UTF-8 setup, virtual-environment bootstrap, dependency installation, raw argument forwarding, and exit propagation.
- `DownloadGoogleDrive/download_drive.bat`: double-click/cmd entry point.
- `DownloadGoogleDrive/tests/test_download_drive.py`: offline unit tests plus Windows launcher integration tests that use the current test interpreter.
- `DownloadGoogleDrive/README.md`: Vietnamese user guide, rerun semantics, public-access limitations, and the observed remote inventory.
- `DownloadGoogleDrive/.gitignore`: local environments, downloaded data, partial files, and caches.

---

### Task 1: Configuration, CLI Resolution, and URL Validation

**Files:**
- Create: `DownloadGoogleDrive/.gitignore`
- Create: `DownloadGoogleDrive/requirements.txt`
- Create: `DownloadGoogleDrive/settings.ini`
- Create: `DownloadGoogleDrive/tests/test_download_drive.py`
- Create: `DownloadGoogleDrive/download_drive.py`

**Interfaces:**
- Consumes: `settings.ini` section `[download]` with `url: str`, `output: str`, and `resume: bool`; optional CLI arguments supplied as `Sequence[str]`.
- Produces: `SettingsError`, immutable `DownloadSettings(url: str, output: Path, resume: bool)`, `parse_args(argv)`, `load_settings(config_path)`, `validate_folder_url(url)`, and `resolve_settings(cli_args, script_dir)`.

**Authoritative TDD amendment:** Create `download_drive.py` first only as an
empty importable scaffold; this adds no production behavior. Before referencing
the planned API from behavior tests, add a temporary API-surface test that
computes missing names with `hasattr()` and fails through
`self.assertEqual(missing, [])`. Run that focused test and record the assertion
failure, then add neutral stubs solely to satisfy the surface contract. Add each
behavior test below one at a time and replace only its matching stub with the
minimal implementation, so every RED is an assertion failure rather than an
import, `AttributeError`, or `NotImplementedError`. Remove the temporary
surface test and all neutral stubs during the green/refactor phase; the final
test file and production module remain exactly the versions shown below.

- [ ] **Step 1: Add the dependency, default settings, and ignore rules**

Create `DownloadGoogleDrive/requirements.txt`:

```text
gdown==6.1.0
```

Create `DownloadGoogleDrive/settings.ini`:

```ini
[download]
; Link thu muc Google Drive cong khai can tai.
url = https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU

; Thu muc goc luu ket qua, tinh tu thu muc cua tool.
output = downloads

; true: bo qua file hoan chinh va tiep tuc file .part.
; false: tat co che bo qua/tiep tuc cua gdown.
resume = true
```

Create `DownloadGoogleDrive/.gitignore`:

```gitignore
.venv/
downloads/
__pycache__/
tests/__pycache__/
*.pyc
*.part
.idea/
```

Create the import-only scaffold `DownloadGoogleDrive/download_drive.py`:

```python
"""Download public Google Drive folders."""
```

- [ ] **Step 2: Create the isolated development environment and install the pinned dependency**

Run from the repository root:

```powershell
python -m venv .\DownloadGoogleDrive\.venv
& .\DownloadGoogleDrive\.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r .\DownloadGoogleDrive\requirements.txt
```

Expected: both commands exit `0`, and pip reports `gdown==6.1.0` installed or already satisfied.

- [ ] **Step 3: Write the failing settings and validation tests**

Create `DownloadGoogleDrive/tests/test_download_drive.py`:

```python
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
```

- [ ] **Step 4: Verify the first assertion-based RED and continue in micro-cycles**

Temporarily add this test to `SettingsTests`, then run only it:

```python
    def test_required_public_api_is_present(self) -> None:
        required = {
            "SettingsError",
            "DownloadSettings",
            "parse_args",
            "load_settings",
            "validate_folder_url",
            "resolve_settings",
        }
        missing = sorted(name for name in required if not hasattr(download_drive, name))
        self.assertEqual(missing, [])
```

Run from `DownloadGoogleDrive/tests`:

```powershell
& ..\.venv\Scripts\python.exe -m unittest test_download_drive.SettingsTests.test_required_public_api_is_present -v
```

Expected: FAIL through `AssertionError` with the six missing public names. Add
neutral stubs to make only this surface test green, then add each final behavior
test from Step 3 one at a time and follow RED -> GREEN as described in the TDD
amendment. Do not accept collection/import errors as RED evidence. Remove the
temporary surface test before Step 6 so the final count remains eight.

- [ ] **Step 5: Implement the minimal settings, parser, and validation module**

Create `DownloadGoogleDrive/download_drive.py`:

```python
from __future__ import annotations

import argparse
import configparser
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
from urllib.parse import urlparse


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_FILE = "settings.ini"
FOLDER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{10,}$")


class SettingsError(ValueError):
    """Raised when the user-provided configuration is invalid."""


@dataclass(frozen=True)
class DownloadSettings:
    url: str
    output: Path
    resume: bool


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download a public Google Drive folder recursively."
    )
    parser.add_argument(
        "--config",
        default=DEFAULT_CONFIG_FILE,
        help=f"Settings file. Default: {DEFAULT_CONFIG_FILE}",
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="Public Google Drive folder URL. Overrides settings.ini.",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Base output folder. Overrides settings.ini.",
    )
    resume_group = parser.add_mutually_exclusive_group()
    resume_group.add_argument(
        "--resume",
        dest="resume",
        action="store_true",
        help="Resume partial files and skip completed paths.",
    )
    resume_group.add_argument(
        "--no-resume",
        dest="resume",
        action="store_false",
        help="Disable resume/skip behavior for this run.",
    )
    parser.set_defaults(resume=None)
    return parser.parse_args(argv)


def load_settings(config_path: Path) -> dict[str, str | bool]:
    if not config_path.is_file():
        raise SettingsError(f"Settings file not found: {config_path}")

    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(config_path, encoding="utf-8-sig")
    except (configparser.Error, OSError, UnicodeError) as exc:
        raise SettingsError(f"Could not read settings file: {exc}") from exc

    if not parser.has_section("download"):
        raise SettingsError("Settings file must contain a [download] section.")

    section = parser["download"]
    try:
        resume = section.getboolean("resume", fallback=True)
    except ValueError as exc:
        raise SettingsError("Invalid boolean for resume; use true or false.") from exc

    return {
        "url": section.get("url", fallback="").strip(),
        "output": section.get("output", fallback="downloads").strip() or "downloads",
        "resume": resume,
    }


def validate_folder_url(url: str) -> None:
    value = url.strip()
    parsed = urlparse(value)
    parts = [part for part in parsed.path.split("/") if part]

    if parsed.scheme != "https" or parsed.hostname != "drive.google.com":
        raise SettingsError(
            "url must be an HTTPS Google Drive folder link from drive.google.com."
        )

    try:
        folder_index = parts.index("folders")
    except ValueError as exc:
        raise SettingsError("url must point to a Google Drive folder.") from exc

    if folder_index != len(parts) - 2:
        raise SettingsError("url must end with /folders/FOLDER_ID.")

    folder_id = parts[folder_index + 1]
    if FOLDER_ID_PATTERN.fullmatch(folder_id) is None:
        raise SettingsError("url contains an invalid Google Drive folder ID.")


def resolve_settings(
    cli_args: argparse.Namespace,
    script_dir: Path = SCRIPT_DIR,
) -> DownloadSettings:
    config_path = Path(cli_args.config)
    if not config_path.is_absolute():
        config_path = script_dir / config_path

    values = load_settings(config_path.resolve())
    url = str(cli_args.url or values["url"]).strip()
    output_value = str(cli_args.output or values["output"]).strip()
    resume = bool(values["resume"]) if cli_args.resume is None else bool(cli_args.resume)

    if not url:
        raise SettingsError("Missing url in settings.ini or on the command line.")
    validate_folder_url(url)

    output = Path(output_value or "downloads")
    if not output.is_absolute():
        output = script_dir / output

    return DownloadSettings(url=url, output=output.resolve(), resume=resume)
```

- [ ] **Step 6: Run the settings tests and verify that they pass**

Run:

```powershell
& .\DownloadGoogleDrive\.venv\Scripts\python.exe -m unittest discover -s .\DownloadGoogleDrive\tests -v
```

Expected: `Ran 8 tests` and `OK`.

- [ ] **Step 7: Commit the configuration foundation**

```powershell
git add -- DownloadGoogleDrive/.gitignore DownloadGoogleDrive/requirements.txt DownloadGoogleDrive/settings.ini DownloadGoogleDrive/tests/test_download_drive.py DownloadGoogleDrive/download_drive.py
git commit -m "feat: add Google Drive downloader configuration"
```

Expected: the commit contains only the five explicit `DownloadGoogleDrive` paths; `DownloadYT/settings.ini` remains unstaged.

---

### Task 2: Recursive Download Adapter and Exit-Code Handling

**Files:**
- Modify: `DownloadGoogleDrive/tests/test_download_drive.py`
- Modify: `DownloadGoogleDrive/download_drive.py`

**Interfaces:**
- Consumes: `DownloadSettings` from Task 1 and `gdown.download_folder(url, output, resume, use_cookies)`.
- Produces: `gdown_output_path(output: Path) -> str`, `download_google_drive_folder(settings: DownloadSettings) -> list[str]`, `configure_console() -> None`, and `main(argv: Sequence[str] | None = None) -> int`.

**Authoritative TDD amendment:** Before adding the behavior tests, add a
temporary assertion-based API-surface test for `gdown_output_path`,
`download_google_drive_folder`, `configure_console`, and `main`. Run it to see
an `AssertionError`, add neutral stubs that make only the surface test green,
then add the six behavior tests one at a time and minimally replace the
corresponding stub. Remove the temporary surface test and stubs during
refactor. Missing-symbol exceptions are not accepted as RED evidence.

- [ ] **Step 1: Add failing tests for the gdown call and all exit-code branches**

Add these imports near the top of `DownloadGoogleDrive/tests/test_download_drive.py`:

```python
import io
import os
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import gdown
```

Add this class before the existing `if __name__ == "__main__":` block:

```python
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
        self.assertIn("file .part", stderr.getvalue())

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
```

- [ ] **Step 2: Verify assertion-based RED before each downloader behavior**

First add and run this temporary surface test from
`DownloadGoogleDrive/tests`:

```python
    def test_downloader_public_api_is_present(self) -> None:
        required = {
            "gdown_output_path",
            "download_google_drive_folder",
            "configure_console",
            "main",
        }
        missing = sorted(name for name in required if not hasattr(download_drive, name))
        self.assertEqual(missing, [])
```

Run:

```powershell
& ..\.venv\Scripts\python.exe -m unittest test_download_drive.DownloadTests.test_downloader_public_api_is_present -v
```

Expected: FAIL through `AssertionError` listing the four missing names. Add
neutral stubs to make the surface test pass, then add each behavior test from
Step 1 individually and record its assertion-based RED before implementing the
matching behavior. Remove the temporary test before Step 4; the eight Task 1
tests must stay green throughout.

- [ ] **Step 3: Add the gdown adapter, console setup, and main function**

Add these imports to `DownloadGoogleDrive/download_drive.py`:

```python
import os
import sys

import gdown
```

Append these functions and the entry point after `resolve_settings()`:

```python
def configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def gdown_output_path(output: Path) -> str:
    value = str(output.resolve())
    if value.endswith(os.sep):
        return value
    return value + os.sep


def download_google_drive_folder(settings: DownloadSettings) -> list[str]:
    settings.output.mkdir(parents=True, exist_ok=True)
    files = gdown.download_folder(
        url=settings.url,
        output=gdown_output_path(settings.output),
        resume=settings.resume,
        use_cookies=False,
    )
    return [str(path) for path in files]


def main(argv: Sequence[str] | None = None) -> int:
    configure_console()
    try:
        settings = resolve_settings(parse_args(argv))
        print(f"URL: {settings.url}")
        print(f"Thư mục gốc: {settings.output}")
        print(f"Tiếp tục/bỏ qua file đã có: {'có' if settings.resume else 'không'}")
        files = download_google_drive_folder(settings)
    except SettingsError as exc:
        print(f"Lỗi cấu hình: {exc}", file=sys.stderr)
        return 2
    except gdown.DownloadError as exc:
        print(f"Lỗi tải Google Drive: {exc}", file=sys.stderr)
        print(
            "Hãy kiểm tra quyền 'Anyone with the link', kết nối mạng và quota Drive.",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        print(
            "Đã dừng. File .part được giữ lại để tiếp tục ở lần chạy sau.",
            file=sys.stderr,
        )
        return 130
    except Exception as exc:
        print(f"Lỗi không mong đợi: {exc}", file=sys.stderr)
        return 1

    print(f"Hoàn tất: {len(files)} đường dẫn được xử lý.")
    print(f"Kết quả nằm trong: {settings.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run the complete Python suite and verify all branches pass**

Run from the repository root:

```powershell
& .\DownloadGoogleDrive\.venv\Scripts\python.exe -m unittest discover -s .\DownloadGoogleDrive\tests -v
```

Expected: `Ran 14 tests` and `OK`. No network request occurs because the only call to `gdown.download_folder` is mocked.

- [ ] **Step 5: Commit the downloader core**

```powershell
git add -- DownloadGoogleDrive/download_drive.py DownloadGoogleDrive/tests/test_download_drive.py
git commit -m "feat: download public Google Drive folders"
```

Expected: only the Python module and its test file are committed.

---

### Task 3: Windows Launchers and Exit Propagation

**Files:**
- Create: `DownloadGoogleDrive/download_drive.ps1`
- Create: `DownloadGoogleDrive/download_drive.bat`
- Modify: `DownloadGoogleDrive/tests/test_download_drive.py`

**Interfaces:**
- Consumes: raw launcher arguments, `DownloadGoogleDrive/download_drive.py`, `requirements.txt`, and the default `.venv` interpreter.
- Produces: `.bat -> .ps1 -> Python` invocation with unchanged arguments and the Python process exit code. Launcher tests set standard pip environment flags so dependency verification stays offline when the pinned package is already installed.

- [ ] **Step 1: Add failing launcher integration tests**

Add these imports to `DownloadGoogleDrive/tests/test_download_drive.py`:

```python
import shutil
import subprocess
```

Add this class before the `if __name__ == "__main__":` block:

```python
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
```

- [ ] **Step 2: Run the launcher tests and verify that both launcher files are missing**

Run from `DownloadGoogleDrive/tests`:

```powershell
& ..\.venv\Scripts\python.exe -m unittest test_download_drive.LauncherTests -v
```

Expected: FAIL because `download_drive.ps1` and `download_drive.bat` do not exist.

- [ ] **Step 3: Implement the PowerShell bootstrapper with raw argument forwarding**

Create `DownloadGoogleDrive/download_drive.ps1`:

```powershell
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$DefaultPython = Join-Path $Root ".venv\Scripts\python.exe"
$Script = Join-Path $Root "download_drive.py"
$Requirements = Join-Path $Root "requirements.txt"
$env:PYTHONUTF8 = "1"

$Python = $DefaultPython
if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host "Creating Python virtual environment..."
    python -m venv (Join-Path $Root ".venv")
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

Write-Host "Installing/verifying dependencies..."
& $Python -m pip install --disable-pip-version-check -r $Requirements
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python $Script @args
exit $LASTEXITCODE
```

The script deliberately has no `param(...)` block. PowerShell's automatic `$args` array is splatted unchanged into Python, so `--output`, `--no-resume`, and a quoted URL reach `argparse` exactly once.

- [ ] **Step 4: Implement the batch entry point and preserve PowerShell's exit code**

Create `DownloadGoogleDrive/download_drive.bat`:

```bat
@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0download_drive.ps1" %*
exit /b %ERRORLEVEL%
```

- [ ] **Step 5: Run the launcher tests and the full offline suite**

Run:

```powershell
& .\DownloadGoogleDrive\.venv\Scripts\python.exe -m unittest discover -s .\DownloadGoogleDrive\tests -v
```

Expected on Windows: `Ran 16 tests` and `OK`; the invalid URL exits `2`, `--help` exits `0`, and no network download starts.

- [ ] **Step 6: Commit both launchers and their integration tests**

```powershell
git add -- DownloadGoogleDrive/download_drive.ps1 DownloadGoogleDrive/download_drive.bat DownloadGoogleDrive/tests/test_download_drive.py
git commit -m "feat: add Windows launcher for Drive downloader"
```

Expected: the commit contains exactly the two launchers and the modified test file.

---

### Task 4: Vietnamese User Documentation

**Files:**
- Create: `DownloadGoogleDrive/README.md`

**Interfaces:**
- Consumes: final settings keys and CLI behavior from Tasks 1-3.
- Produces: one complete user-facing guide for installation, changing only the URL, output layout, reruns, error recovery, testing, permissions, quotas, and the observed 182-file inventory.

- [ ] **Step 1: Write the complete README**

Create `DownloadGoogleDrive/README.md`:

````markdown
# DownloadGoogleDrive

Tool này tải đệ quy một thư mục Google Drive công khai và giữ nguyên cấu trúc
thư mục con. Mỗi link được lưu dưới tên thư mục trên Drive.

Chỉ tải nội dung bạn sở hữu, được phép tải hoặc có giấy phép phù hợp.

## Yêu cầu

- Windows có PowerShell 5.1 trở lên
- Python 3.10 trở lên
- Kết nối Internet và đủ dung lượng ổ đĩa
- Link Drive được chia sẻ ở chế độ `Anyone with the link`

`download_drive.bat` tự tạo `.venv` riêng và cài đúng phiên bản thư viện trong
`requirements.txt`. Mỗi lần chạy, launcher kiểm tra/cài lại dependency đã ghim
trước khi bắt đầu tải.

## Cấu trúc

```text
DownloadGoogleDrive/
|-- download_drive.bat
|-- download_drive.ps1
|-- download_drive.py
|-- requirements.txt
|-- settings.ini
|-- README.md
`-- downloads/
    `-- <tên thư mục trên Google Drive>/
```

`.venv` và `downloads` là dữ liệu cục bộ, không được đưa vào Git.

## Chạy nhanh

Mở PowerShell trong thư mục này rồi chạy:

```powershell
.\download_drive.bat
```

Với cấu hình ban đầu, dữ liệu được lưu tại:

```text
downloads\Phàm Nhân Tu Tiên 4K\
```

## Tải link khác

Chỉ cần mở `settings.ini` và thay dòng `url`:

```ini
[download]
url = https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU
output = downloads
resume = true
```

Sau đó chạy lại `download_drive.bat`. Link mới có tên Drive khác sẽ tạo một
thư mục riêng bên trong `downloads`.

Nếu hai link khác nhau có cùng tên thư mục Drive và cùng `output`, chúng dùng
chung đường dẫn đích. Hãy đổi `output` nếu cần tách riêng hai trường hợp này.

## Ghi đè tạm thời bằng dòng lệnh

Tải một link mà không sửa settings:

```powershell
.\download_drive.bat "https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU"
```

Đổi thư mục gốc cho một lần chạy:

```powershell
.\download_drive.bat --output "D:\DriveDownloads"
```

Dùng file cấu hình khác:

```powershell
.\download_drive.bat --config "D:\DriveConfigs\settings.ini"
```

## Chạy lại và tiếp tục file dở

Mặc định:

```ini
resume = true
```

Ở chế độ này:

- file hoàn chỉnh có cùng đường dẫn sẽ được bỏ qua;
- file `.part` được tiếp tục nếu Google Drive hỗ trợ byte range;
- tool không so sánh kích thước hoặc checksum của file hoàn chỉnh đã có.

Tắt cơ chế tiếp tục/bỏ qua cho một lần chạy:

```powershell
.\download_drive.bat --no-resume
```

Tool không tự xóa file hoàn chỉnh hoặc file `.part`.

## Link hiện tại

Ngày 2026-07-16, link mặc định truy cập công khai được và hiện ra 182 file MKV
trong sáu nhóm. Thư mục `177-200` mới có sáu file, từ tập 177 đến 182. Nội dung
từ xa có thể thay đổi sau thời điểm này.

## Lỗi thường gặp

- `Lỗi cấu hình`: kiểm tra section `[download]`, dòng `url`, `output` và giá trị
  `resume = true` hoặc `resume = false`.
- Không có quyền: mở link bằng cửa sổ ẩn danh và xác nhận chế độ chia sẻ là
  `Anyone with the link`. Các shortcut con cũng phải trỏ tới thư mục công khai.
- Quota hoặc quá nhiều lượt tải: chờ rồi chạy lại; tool không thể vượt giới hạn
  do Google Drive đặt ra.
- Bị dừng giữa chừng: giữ nguyên file `.part` và chạy lại với `resume = true`.
- File có sẵn nhưng không đầy đủ: vì chế độ resume bỏ qua theo đường dẫn, hãy tự
  xóa file hoàn chỉnh nghi ngờ bị hỏng rồi chạy lại.

Tool chỉ tải link công khai, không dùng OAuth, cookie Google đã lưu, token hoặc
chế độ bỏ qua kiểm tra TLS.

## Chạy test

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s .\tests -v
```

Unit test và launcher test không tải bộ MKV thật.
````

- [ ] **Step 2: Check the README against the approved user workflow and limitations**

Run:

```powershell
rg -n -- "settings.ini|resume = true|Anyone with the link|182 file MKV|--output|--no-resume|không dùng OAuth" .\DownloadGoogleDrive\README.md
```

Expected: every search term appears at least once, and the command exits `0`.

- [ ] **Step 3: Run the full offline suite after the documentation addition**

Run:

```powershell
& .\DownloadGoogleDrive\.venv\Scripts\python.exe -m unittest discover -s .\DownloadGoogleDrive\tests -v
```

Expected on Windows: `Ran 16 tests` and `OK`.

- [ ] **Step 4: Commit the README by explicit path**

```powershell
git add -- DownloadGoogleDrive/README.md
git commit -m "docs: explain Google Drive downloader usage"
```

Expected: only `DownloadGoogleDrive/README.md` is committed.

---

### Task 5: End-to-End Verification Without Downloading the Media Set

**Files:**
- Verify only; no planned file changes.

**Interfaces:**
- Consumes: the complete tool, the supplied public folder, and the pinned environment.
- Produces: fresh evidence for offline tests, real launcher bootstrap, exit propagation, public recursive enumeration, output-root naming, Git cleanliness, and preservation of the existing user change.

- [ ] **Step 1: Run the complete automated test suite from the repository root**

```powershell
& .\DownloadGoogleDrive\.venv\Scripts\python.exe -m unittest discover -s .\DownloadGoogleDrive\tests -v
```

Expected on Windows: `Ran 16 tests` and `OK`.

- [ ] **Step 2: Exercise the real batch bootstrap with a non-downloading help command**

```powershell
& .\DownloadGoogleDrive\download_drive.bat --help
if ($LASTEXITCODE -ne 0) { throw "Expected --help exit code 0, got $LASTEXITCODE" }
```

Expected: pip confirms `gdown==6.1.0`, argparse prints usage, and the batch process returns `0`.

- [ ] **Step 3: Verify real batch/PowerShell/Python error propagation**

```powershell
& .\DownloadGoogleDrive\download_drive.bat "not-a-drive-url"
if ($LASTEXITCODE -ne 2) { throw "Expected invalid-URL exit code 2, got $LASTEXITCODE" }
```

Expected: stderr contains `Lỗi cấu hình`, no Drive request starts, and the batch process returns `2`.

- [ ] **Step 4: Enumerate the supplied folder anonymously without downloading files**

Run from the repository root:

```powershell
@'
from __future__ import annotations

import os
from pathlib import Path

import gdown

url = "https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU"
base = (Path("DownloadGoogleDrive") / "downloads").resolve()
items = gdown.download_folder(
    url=url,
    output=str(base) + os.sep,
    use_cookies=False,
    skip_download=True,
    quiet=True,
)
if not items:
    raise SystemExit("Remote folder returned no public files")
expected_root = base / "Phàm Nhân Tu Tiên 4K"
if not all(Path(item.local_path).is_relative_to(expected_root) for item in items):
    raise SystemExit("Remote paths do not use the expected Drive folder root")
print(f"Public files visible: {len(items)}")
print(f"Expected local root: {expected_root}")
'@ | & .\DownloadGoogleDrive\.venv\Scripts\python.exe -
```

Expected as of 2026-07-16: exit `0`, `Public files visible: 182`, and an expected local root ending in `DownloadGoogleDrive\downloads\Phàm Nhân Tu Tiên 4K`. If the count changes but remains positive, inspect the live folder and update only the dated inventory statement if the remote source genuinely changed.

- [ ] **Step 5: Confirm generated artifacts are ignored and the user's settings change remains untouched**

```powershell
git status --short
git diff --cached -- DownloadYT/settings.ini
git diff -- DownloadYT/settings.ini
git status --short -- DownloadGoogleDrive docs/superpowers
```

Expected:

- `DownloadYT/settings.ini` may still appear as unstaged (` M`) because it belongs to the user.
- `git diff --cached -- DownloadYT/settings.ini` prints nothing.
- The unstaged diff for `DownloadYT/settings.ini` still contains only the user's URL change that existed before implementation.
- There are no uncommitted files under `DownloadGoogleDrive` or `docs/superpowers`; `.venv` and `downloads` do not appear.

- [ ] **Step 6: Review the four implementation commits and hand off**

```powershell
git log --oneline -5
git show --stat --oneline HEAD~4..HEAD
```

Expected: separate commits for configuration, downloader core, Windows launchers, and README; no commit includes `DownloadYT/settings.ini` or downloaded media.
