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
