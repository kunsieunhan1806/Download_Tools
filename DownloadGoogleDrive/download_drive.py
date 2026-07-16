from __future__ import annotations

import argparse
import configparser
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
from urllib.parse import urlparse

import gdown
import requests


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
    url = str(values["url"] if cli_args.url is None else cli_args.url).strip()
    output_value = str(cli_args.output or values["output"]).strip()
    resume = bool(values["resume"]) if cli_args.resume is None else bool(cli_args.resume)

    if not url:
        raise SettingsError("Missing url in settings.ini or on the command line.")
    validate_folder_url(url)

    output = Path(output_value or "downloads")
    if not output.is_absolute():
        output = script_dir / output

    return DownloadSettings(url=url, output=output.resolve(), resume=resume)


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
    except (gdown.DownloadError, requests.RequestException) as exc:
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
