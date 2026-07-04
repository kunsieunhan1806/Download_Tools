# DownloadYT

Tool này dùng `yt-dlp` để tải video hoặc toàn bộ playlist YouTube theo cấu hình trong `settings.ini`.

Chỉ dùng để tải nội dung bạn sở hữu, được phép tải, hoặc nội dung có giấy phép phù hợp.

## Yêu cầu

- Windows có PowerShell
- Python 3.10 trở lên
- FFmpeg nếu muốn dùng `mode = best` hoặc `mode = mp3`

File `download_playlist.bat` sẽ tự tạo môi trường `.venv` và cài thư viện trong `requirements.txt` ở lần chạy đầu tiên.

## Cấu trúc thư mục

```text
DownloadYT/
├── download_playlist.bat
├── download_playlist.ps1
├── download_playlist.py
├── requirements.txt
├── settings.ini
├── README.md
└── downloads/          # file tải về, đã được bỏ qua bởi Git
```

## Cách chạy nhanh

Mở PowerShell trong thư mục này rồi chạy:

```powershell
.\download_playlist.bat
```

Video sẽ được lưu vào thư mục `downloads`.

Bạn có thể đổi playlist/video trong file `settings.ini`:

```ini
[download]
url = https://www.youtube.com/playlist?list=...
skip_downloaded = true
```

`skip_downloaded = true` sẽ bỏ qua video đã tải bằng file `downloads\.downloaded.txt`.

`skip_downloaded = false` sẽ tải lại và ghi đè file trùng tên.

Sau mỗi lần chạy, tool tạo file `downloads\status.csv` để xem từng video đã thành công hay chưa.

## Xem danh sách trước khi tải

```powershell
.\download_playlist.bat -DryRun
```

## Xem trạng thái tải

```powershell
.\download_playlist.bat -StatusOnly
```

Mở file `downloads\status.csv`. Các trạng thái thường gặp:

- `downloaded`: đã tải thành công và có trong archive
- `partial`: đang tải dở, chạy lại để tiếp tục
- `missing`: chưa tải hoặc lần trước lỗi trước khi hoàn tất
- `error`: lỗi trong lần chạy hiện tại
- `file_exists_not_archived`: có file nhưng chưa có dấu xác nhận thành công

Nếu có file lỗi/tải dở, chỉ cần chạy lại:

```powershell
.\download_playlist.bat
```

Với `skip_downloaded = true`, video đã thành công sẽ được bỏ qua; video lỗi/chưa xong sẽ được tải tiếp hoặc tải lại.

Muốn ép tải lại toàn bộ:

```powershell
.\download_playlist.bat -Redownload
```

## Tải chất lượng cao hơn

Chế độ mặc định là `mp4`, dễ chạy trên Windows vì máy chưa cần FFmpeg.

Nếu đã cài FFmpeg, có thể tải chất lượng cao nhất bằng:

```powershell
.\download_playlist.bat -Mode best
```

## Tải MP3

Sửa `settings.ini`:

```ini
mode = mp3
audio_quality = 192
```

Hoặc chạy tạm bằng lệnh:

```powershell
.\download_playlist.bat -Mode mp3
```

MP3 cần FFmpeg. Nếu chưa có FFmpeg, dùng `mode = audio` để tải audio gốc, hoặc cài FFmpeg rồi chạy lại `mode = mp3`.

## Nếu YouTube yêu cầu đăng nhập

Dùng cookie từ trình duyệt đang đăng nhập YouTube:

```powershell
.\download_playlist.bat -CookiesFromBrowser chrome
```

Hoặc dùng Edge:

```powershell
.\download_playlist.bat -CookiesFromBrowser edge
```

## Tải một đoạn trong playlist

Ví dụ tải từ video số 5 đến số 10:

```powershell
.\download_playlist.bat -PlaylistStart 5 -PlaylistEnd 10
```

## Giới hạn tốc độ tải

Ví dụ giới hạn 2 MB/s:

```powershell
.\download_playlist.bat -LimitRate 2M
```

Tool có file `downloads\.downloaded.txt`, nên nếu chạy lại thì các video đã tải xong sẽ được bỏ qua.

## Ghi đè setting bằng lệnh

Tải link khác mà không sửa `settings.ini`:

```powershell
.\download_playlist.bat "https://www.youtube.com/playlist?list=..."
```

Bắt tải lại dù setting đang bỏ qua video đã tải:

```powershell
.\download_playlist.bat -Redownload
```
