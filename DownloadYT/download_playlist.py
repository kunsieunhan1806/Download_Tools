from __future__ import annotations

import argparse
import configparser
import csv
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from yt_dlp import YoutubeDL
from yt_dlp.utils import parse_bytes


DEFAULT_PLAYLIST_URL = "https://www.youtube.com/playlist?list=PLOcZWWQwS_v3SjGuBN-XGRn5OqvyQdb2g"
DEFAULT_CONFIG_FILE = "settings.ini"
SCRIPT_DIR = Path(__file__).resolve().parent
VALID_BROWSERS = {"chrome", "edge", "firefox", "brave", "opera", "vivaldi"}
VALID_MODES = {"mp4", "best", "audio", "mp3"}
DEFAULT_SETTINGS: dict[str, Any] = {
    "url": DEFAULT_PLAYLIST_URL,
    "output": "downloads",
    "mode": "mp4",
    "audio_quality": "192",
    "cookies_from_browser": None,
    "playlist_start": None,
    "playlist_end": None,
    "limit_rate": None,
    "dry_run": False,
    "status_only": False,
    "status_file": "status.csv",
    "skip_downloaded": True,
}
DOWNLOAD_ERRORS: dict[str, str] = {}


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download all videos from a YouTube playlist with yt-dlp."
    )
    parser.add_argument(
        "--config",
        default=DEFAULT_CONFIG_FILE,
        help=f"Settings file to read. Default: {DEFAULT_CONFIG_FILE}",
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="YouTube playlist/video URL. Overrides url in settings.ini.",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Folder to save downloaded videos. Overrides output in settings.ini.",
    )
    parser.add_argument(
        "--mode",
        choices=("mp4", "best", "audio", "mp3"),
        help=(
            "mp4 = easiest Windows-compatible video; "
            "best = highest quality, usually needs FFmpeg; "
            "audio = audio-only original format; "
            "mp3 = convert audio to MP3, needs FFmpeg."
        ),
    )
    parser.add_argument(
        "--audio-quality",
        help="MP3 bitrate in kbps when --mode mp3 is used. Default: 192",
    )
    parser.add_argument(
        "--cookies-from-browser",
        choices=("chrome", "edge", "firefox", "brave", "opera", "vivaldi"),
        help="Use browser cookies if YouTube asks you to sign in.",
    )
    parser.add_argument(
        "--playlist-start",
        type=int,
        help="Start at this playlist item number.",
    )
    parser.add_argument(
        "--playlist-end",
        type=int,
        help="Stop at this playlist item number.",
    )
    parser.add_argument(
        "--limit-rate",
        help="Limit download rate, for example 2M or 800K.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List videos without downloading.",
    )
    parser.add_argument(
        "--no-dry-run",
        dest="dry_run",
        action="store_false",
        help="Disable dry_run from settings.ini.",
    )
    parser.add_argument(
        "--status-only",
        action="store_true",
        help="Write status CSV without downloading.",
    )
    parser.add_argument(
        "--status-file",
        help="Status CSV filename or path. Relative paths are saved in the output folder.",
    )
    parser.add_argument(
        "--skip-downloaded",
        dest="skip_downloaded",
        action="store_true",
        help="Skip videos recorded in the download archive.",
    )
    parser.add_argument(
        "--redownload",
        dest="skip_downloaded",
        action="store_false",
        help="Download again and overwrite files with the same output name.",
    )
    parser.set_defaults(dry_run=None, status_only=None, skip_downloaded=None)
    cli_args = parser.parse_args()
    return resolve_settings(cli_args)


def read_optional_int(section: configparser.SectionProxy, key: str) -> int | None:
    raw_value = section.get(key, fallback="").strip()
    if not raw_value:
        return None

    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"Invalid integer in settings: {key} = {raw_value}") from exc

    if value <= 0:
        return None
    return value


def load_settings(config_path: Path) -> dict[str, Any]:
    settings = DEFAULT_SETTINGS.copy()
    if not config_path.exists():
        return settings

    config = configparser.ConfigParser()
    config.read(config_path, encoding="utf-8-sig")
    if not config.has_section("download"):
        return settings

    section = config["download"]
    for key in (
        "url",
        "output",
        "mode",
        "audio_quality",
        "cookies_from_browser",
        "limit_rate",
        "status_file",
    ):
        value = section.get(key, fallback="").strip()
        if value:
            settings[key] = value
        elif key == "cookies_from_browser":
            settings[key] = None

    for key in ("playlist_start", "playlist_end"):
        value = read_optional_int(section, key)
        if value is not None:
            settings[key] = value

    for key in ("dry_run", "status_only", "skip_downloaded"):
        if key in section:
            settings[key] = section.getboolean(key)

    return settings


def resolve_settings(cli_args: argparse.Namespace) -> argparse.Namespace:
    config_path = Path(cli_args.config)
    if not config_path.is_absolute():
        config_path = SCRIPT_DIR / config_path
    settings = load_settings(config_path)

    for key in DEFAULT_SETTINGS:
        value = getattr(cli_args, key, None)
        if value is not None and value != "":
            settings[key] = value

    validate_settings(settings)
    return argparse.Namespace(**settings, config=config_path)


def validate_settings(settings: dict[str, Any]) -> None:
    if not settings["url"]:
        raise ValueError("Missing YouTube URL. Set url in settings.ini or pass it on the command line.")

    if settings["mode"] not in VALID_MODES:
        valid_modes = ", ".join(sorted(VALID_MODES))
        raise ValueError(f"Invalid mode: {settings['mode']}. Use one of: {valid_modes}")

    if settings["mode"] == "mp3" and not str(settings.get("audio_quality", "")).isdigit():
        raise ValueError("audio_quality must be a number, for example 192.")

    browser = settings.get("cookies_from_browser")
    if browser and browser not in VALID_BROWSERS:
        valid_browsers = ", ".join(sorted(VALID_BROWSERS))
        raise ValueError(f"Invalid cookies_from_browser: {browser}. Use one of: {valid_browsers}")

    playlist_start = settings.get("playlist_start")
    playlist_end = settings.get("playlist_end")
    if playlist_start and playlist_end and playlist_start > playlist_end:
        raise ValueError("playlist_start cannot be greater than playlist_end.")


def progress_hook(status: dict[str, Any]) -> None:
    info = status.get("info_dict") or {}
    video_id = info.get("id")

    if status.get("status") == "downloading":
        filename = Path(status.get("filename", "")).name
        percent = status.get("_percent_str", "").strip()
        speed = status.get("_speed_str", "").strip()
        eta = status.get("_eta_str", "").strip()
        line = f"\rDownloading: {filename} {percent} {speed} ETA {eta}".rstrip()
        print(line, end="", flush=True)
    elif status.get("status") == "finished":
        print()
        print(f"Finished: {Path(status.get('filename', '')).name}")
    elif status.get("status") == "error" and video_id:
        DOWNLOAD_ERRORS[video_id] = "download error"


def get_archive_file(args: argparse.Namespace) -> Path:
    output_dir = Path(args.output)
    if args.mode == "mp3":
        return output_dir / ".downloaded_mp3.txt"
    if args.mode == "audio":
        return output_dir / ".downloaded_audio.txt"
    return output_dir / ".downloaded.txt"


def get_status_file(args: argparse.Namespace) -> Path:
    status_file = Path(args.status_file)
    if status_file.is_absolute():
        return status_file
    return Path(args.output) / status_file


def build_ydl_options(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output)
    archive_file = get_archive_file(args)

    if args.mode == "best":
        download_format = "bv*+ba/best"
    elif args.mode in {"audio", "mp3"}:
        download_format = "bestaudio/best"
    else:
        download_format = (
            "best[ext=mp4][vcodec!=none][acodec!=none]/"
            "best[vcodec!=none][acodec!=none]/best"
        )

    options: dict[str, Any] = {
        "format": download_format,
        "outtmpl": str(output_dir / "%(playlist_index)03d - %(title).180B [%(id)s].%(ext)s"),
        "ignoreerrors": True,
        "continuedl": bool(args.skip_downloaded),
        "retries": 10,
        "fragment_retries": 10,
        "windowsfilenames": True,
        "trim_file_name": 220,
        "progress_hooks": [progress_hook],
    }

    if args.skip_downloaded:
        options["download_archive"] = str(archive_file)
        options["overwrites"] = True
    else:
        options["overwrites"] = True

    if args.mode == "best":
        options["merge_output_format"] = "mp4"

    if args.mode == "mp3":
        options["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(args.audio_quality),
            }
        ]

    if args.cookies_from_browser:
        options["cookiesfrombrowser"] = (args.cookies_from_browser,)

    if args.playlist_start:
        options["playliststart"] = args.playlist_start

    if args.playlist_end:
        options["playlistend"] = args.playlist_end

    if args.limit_rate:
        rate_limit = parse_bytes(args.limit_rate)
        if rate_limit is None:
            raise ValueError(f"Invalid --limit-rate value: {args.limit_rate}")
        options["ratelimit"] = rate_limit

    return options


def warn_about_ffmpeg(args: argparse.Namespace) -> None:
    if args.mode in {"best", "mp3"} and shutil.which("ffmpeg") is None:
        if args.mode == "mp3":
            raise RuntimeError(
                "Mode 'mp3' needs FFmpeg to convert audio. Install FFmpeg, or use mode = audio "
                "to download the original audio format."
            )
        print(
            "Warning: FFmpeg was not found. Mode 'best' may fail when video and audio "
            "need to be merged. Use --mode mp4 or install FFmpeg.",
            file=sys.stderr,
        )


def list_playlist(args: argparse.Namespace) -> int:
    info = extract_playlist_info(args)
    if not info:
        print("Could not read playlist information.", file=sys.stderr)
        return 1

    entries = get_playlist_entries(info)
    title = info.get("title") or "playlist"
    print(f"Playlist: {title}")
    print(f"Videos: {len(entries)}")
    for index, entry in enumerate(entries, start=1):
        video_title = entry.get("title") or "(untitled)"
        video_id = entry.get("id") or ""
        print(f"{index:03d}. {video_title} [{video_id}]")
    return 0


def extract_playlist_info(args: argparse.Namespace) -> dict[str, Any] | None:
    options = {
        "extract_flat": "in_playlist",
        "ignoreerrors": True,
        "quiet": True,
        "skip_download": True,
    }
    if args.cookies_from_browser:
        options["cookiesfrombrowser"] = (args.cookies_from_browser,)
    if args.playlist_start:
        options["playliststart"] = args.playlist_start
    if args.playlist_end:
        options["playlistend"] = args.playlist_end

    with YoutubeDL(options) as ydl:
        return ydl.extract_info(args.url, download=False)


def get_playlist_entries(info: dict[str, Any]) -> list[dict[str, Any]]:
    entries = info.get("entries")
    if entries is None:
        return [info]
    return [entry for entry in entries if entry]


def load_archive_ids(archive_file: Path) -> set[str]:
    if not archive_file.exists():
        return set()

    archive_ids: set[str] = set()
    for line in archive_file.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2:
            archive_ids.add(parts[-1])
    return archive_ids


def find_files_for_video(output_dir: Path, video_id: str) -> tuple[list[Path], list[Path]]:
    final_files: list[Path] = []
    partial_files: list[Path] = []
    if not output_dir.exists() or not video_id:
        return final_files, partial_files

    for file_path in output_dir.iterdir():
        if not file_path.is_file() or f"[{video_id}]" not in file_path.name:
            continue

        if file_path.suffix.lower() in {".part", ".ytdl", ".temp"}:
            partial_files.append(file_path)
        else:
            final_files.append(file_path)

    return final_files, partial_files


def entry_watch_url(entry: dict[str, Any]) -> str:
    url = str(entry.get("url") or "")
    if url.startswith("http://") or url.startswith("https://"):
        return url

    video_id = entry.get("id") or url
    if video_id:
        return f"https://www.youtube.com/watch?v={video_id}"
    return ""


def write_status_report(args: argparse.Namespace, current_errors: dict[str, str] | None = None) -> int:
    info = extract_playlist_info(args)
    if not info:
        print("Could not write status because playlist information could not be read.", file=sys.stderr)
        return 1

    output_dir = Path(args.output)
    status_file = get_status_file(args)
    status_file.parent.mkdir(parents=True, exist_ok=True)
    archive_ids = load_archive_ids(get_archive_file(args))
    errors = current_errors or {}

    rows: list[dict[str, str]] = []
    entries = get_playlist_entries(info)
    for index, entry in enumerate(entries, start=1):
        video_id = str(entry.get("id") or "")
        final_files, partial_files = find_files_for_video(output_dir, video_id)
        file_names = "; ".join(file_path.name for file_path in final_files)
        partial_names = "; ".join(file_path.name for file_path in partial_files)

        if video_id in archive_ids and final_files:
            status = "downloaded"
            note = "recorded in archive and file exists"
        elif video_id in archive_ids:
            status = "downloaded_missing_file"
            note = "recorded in archive but file was not found"
        elif video_id in errors:
            status = "error"
            note = errors[video_id]
        elif partial_files:
            status = "partial"
            note = "partial download exists; run again to continue"
        elif final_files:
            status = "file_exists_not_archived"
            note = "file exists but archive has no success record"
        else:
            status = "missing"
            note = "not downloaded yet or previous attempt failed before completion"

        rows.append(
            {
                "index": f"{index:03d}",
                "status": status,
                "id": video_id,
                "title": str(entry.get("title") or "(untitled)"),
                "file": file_names,
                "partial_file": partial_names,
                "url": entry_watch_url(entry),
                "note": note,
            }
        )

    with status_file.open("w", newline="", encoding="utf-8-sig") as csv_file:
        fieldnames = ["index", "status", "id", "title", "file", "partial_file", "url", "note"]
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    counts = Counter(row["status"] for row in rows)
    summary = " | ".join(f"{status}: {count}" for status, count in sorted(counts.items()))
    print(f"Status report: {status_file.resolve()}")
    print(summary or "No playlist entries found.")
    return 0


def main() -> int:
    args = parse_args()

    if args.dry_run:
        return list_playlist(args)

    Path(args.output).mkdir(parents=True, exist_ok=True)

    if args.status_only:
        return write_status_report(args)

    warn_about_ffmpeg(args)

    print(f"URL: {args.url}")
    print(f"Output: {Path(args.output).resolve()}")
    print(f"Mode: {args.mode}")
    print(f"Archive: {get_archive_file(args).resolve()}")
    print(f"Skip downloaded: {'yes' if args.skip_downloaded else 'no, redownload/overwrite'}")

    try:
        with YoutubeDL(build_ydl_options(args)) as ydl:
            result = ydl.download([args.url])
    finally:
        write_status_report(args, DOWNLOAD_ERRORS)

    print(f"\nDone. Files are in: {Path(args.output).resolve()}")
    return int(result or 0)


if __name__ == "__main__":
    raise SystemExit(main())
