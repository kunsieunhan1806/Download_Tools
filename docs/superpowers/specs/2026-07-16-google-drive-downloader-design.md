# Thiết kế tool tải thư mục Google Drive

## Bối cảnh

Repository hiện có `DownloadYT`, một tool Windows độc lập chạy theo chuỗi
`.bat -> PowerShell -> Python` và đọc cấu hình từ `settings.ini`. Tool thứ hai
sẽ áp dụng cùng cách sử dụng cho một thư mục Google Drive công khai: người dùng
chỉ cần thay `url` trong file cấu hình rồi chạy file `.bat`.

Link ban đầu là:

`https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU`

Tại thời điểm khảo sát ngày 2026-07-16, link truy cập được mà không cần đăng
nhập, có tên `Phàm Nhân Tu Tiên 4K`, chứa sáu thư mục con và tổng cộng 182 file
MKV được nhìn thấy công khai. Thư mục `177-200` hiện chỉ có sáu file, từ tập 177
đến 182. Số lượng và nội dung từ xa có thể thay đổi sau này.

## Mục tiêu

- Tạo một tool độc lập tại `DownloadGoogleDrive/`.
- Cho phép tải đệ quy toàn bộ cây thư mục từ một link Google Drive công khai.
- Chỉ cần sửa `url` trong `settings.ini` để tải một link khác.
- Lưu mỗi thư mục Drive bên trong một thư mục gốc mang tên của nó.
- Giữ nguyên cấu trúc thư mục con.
- Khi chạy lại, bỏ qua file hoàn chỉnh đã tồn tại và tiếp tục file tải dở.
- Hoạt động trên Windows với Python 3.10 trở lên.
- Có thông báo lỗi rõ ràng và test tự động cho logic của tool.

## Ngoài phạm vi

- Đăng nhập OAuth hoặc tải thư mục riêng tư/nội bộ tổ chức.
- Đồng bộ hai chiều, xóa file cục bộ khi file từ xa bị xóa, hoặc theo dõi thay đổi
  theo thời gian thực.
- Xác minh checksum của file hoàn chỉnh đã tồn tại.
- Vượt qua quota, giới hạn lượt tải hoặc chính sách truy cập của Google Drive.
- Tự giải nén hoặc xử lý nội dung sau khi tải.

## Phương án được chọn

Tool sẽ dùng Python API của `gdown==6.1.0`, cụ thể là
`gdown.download_folder()`. Phiên bản 6.x hỗ trợ cây thư mục có hơn 50 phần tử,
chạy trên Windows, theo link thư mục công khai, tiếp tục file `.part`, và bỏ qua
đường dẫn hoàn chỉnh khi bật `resume`.

Các phương án không chọn:

- Gọi trực tiếp CLI `gdown` từ PowerShell: ít mã hơn nhưng khó kiểm tra cấu hình,
  chuẩn hóa đường dẫn và ánh xạ lỗi nhất quán.
- Google Drive API hoặc rclone: hỗ trợ xác thực và đồng bộ mạnh hơn nhưng cần cấu
  hình tài khoản/credentials, không phù hợp với yêu cầu link công khai đơn giản.

## Cấu trúc file

```text
DownloadGoogleDrive/
|-- .gitignore
|-- README.md
|-- download_drive.bat
|-- download_drive.ps1
|-- download_drive.py
|-- requirements.txt
|-- settings.ini
|-- tests/
|   `-- test_download_drive.py
`-- downloads/                 # sinh khi chạy, bị Git bỏ qua
```

`.venv/`, `downloads/`, file `.part`, cache và các artifact cục bộ sẽ bị Git bỏ
qua. Tool không dùng chung môi trường Python hoặc thư mục tải với `DownloadYT`.

## Cấu hình và giao diện dòng lệnh

`settings.ini` mặc định:

```ini
[download]
url = https://drive.google.com/drive/folders/1xuxXqTM9Zc8CFcQJ5Nz5MZszHdTAP8qU
output = downloads
resume = true
```

Quy tắc:

- File cấu hình mặc định được tìm tương đối với thư mục chứa script, không phụ
  thuộc thư mục làm việc hiện tại.
- `output` tương đối cũng được tính từ thư mục chứa script.
- `ConfigParser(interpolation=None)` được dùng để URL có ký tự `%` không bị nội
  suy ngoài ý muốn.
- URL truyền trên dòng lệnh ghi đè `url` trong settings cho đúng lần chạy đó.
- Các cờ CLI `--config`, `--output`, `--resume` và `--no-resume` ghi đè giá trị
  tương ứng trong settings.
- Không có URL mặc định ẩn trong mã Python. URL rỗng hoặc thiếu phải dừng với
  thông báo rõ ràng để tránh tải nhầm dữ liệu.

Các cách chạy chính:

```powershell
.\download_drive.bat
.\download_drive.bat "https://drive.google.com/drive/folders/FOLDER_ID"
.\download_drive.bat --output "D:\DriveDownloads"
```

## Kiến trúc và trách nhiệm

### `download_drive.bat`

Điểm chạy nhanh hoặc double-click trên Windows. File chỉ chuyển toàn bộ đối số
cho PowerShell và không chứa logic tải.

### `download_drive.ps1`

- Xác định thư mục tool từ chính đường dẫn script.
- Tạo `.venv` riêng nếu chưa tồn tại.
- Cài dependency từ `requirements.txt` bằng Python trong `.venv`.
- Thiết lập UTF-8 và gọi `download_drive.py` với các đối số nhận được.
- Không tự diễn giải lại tham số CLI; chuyển nguyên `$args` để các cờ dạng
  `--output` đến đúng `argparse` của Python.
- Trả lại đúng exit code của Python.

### `download_drive.py`

File Python được chia thành các hàm nhỏ có trách nhiệm rõ ràng:

- phân tích đối số;
- đọc và hợp nhất settings với CLI;
- kiểm tra URL/cấu hình;
- chuẩn hóa thư mục đầu ra;
- gọi adapter tải dựa trên `gdown`;
- ánh xạ lỗi thành thông báo và exit code.

Mã truyền thư mục đầu ra cho `gdown` với dấu phân cách cuối đường dẫn. Điều này
yêu cầu `gdown` tạo thư mục gốc theo tên thư mục Drive, thay vì dùng chính
`output` làm tên thư mục gốc.

## Luồng dữ liệu

1. Người dùng sửa `settings.ini` hoặc truyền URL tạm thời trên dòng lệnh.
2. Launcher bảo đảm `.venv` và dependency đã sẵn sàng.
3. Python đọc settings, áp dụng giá trị CLI và kiểm tra URL là link thư mục
   Google Drive hợp lệ.
4. Python tạo thư mục `output` nếu cần và gọi `gdown.download_folder()` với
   `resume` theo cấu hình và `use_cookies=False` để lần tải công khai không âm
   thầm dùng cookie Google đã lưu trên máy.
5. `gdown` đọc tên/cây thư mục từ xa, tạo
   `output/<tên thư mục Drive>/...`, rồi tải từng file.
6. Tool in vị trí kết quả và trả exit code `0` khi hoàn tất.

Với cấu hình mặc định, link ban đầu được lưu tại:

```text
DownloadGoogleDrive/downloads/Phàm Nhân Tu Tiên 4K/
```

Nếu một link khác có cùng tên thư mục Drive và dùng cùng `output`, nó sẽ dùng
chung đường dẫn gốc. Người dùng có thể đổi `output` để tách hai trường hợp đó.

## Hành vi tiếp tục và file đã tồn tại

`resume = true` là mặc định:

- file `.part` được tiếp tục nếu máy chủ hỗ trợ byte range;
- đường dẫn file hoàn chỉnh đã tồn tại được bỏ qua;
- file hoàn chỉnh không được kiểm tra kích thước hoặc checksum với bản từ xa.

`resume = false` tắt cơ chế bỏ qua/tiếp tục của `gdown` cho lần chạy đó. Tool
không tự xóa file hoàn chỉnh hay file `.part` trong cả hai chế độ.

## Xử lý lỗi

- Cấu hình thiếu, boolean sai định dạng hoặc URL không phải link thư mục Drive:
  in lỗi ngắn, hướng dẫn sửa `settings.ini`, exit code `2`.
- Mất quyền truy cập, target của shortcut không công khai, quota, lỗi mạng hoặc
  Google thay đổi cấu trúc trang: in thông báo từ `gdown` kèm gợi ý kiểm tra chế
  độ `Anyone with the link`, exit code `1`.
- Người dùng nhấn Ctrl+C: in trạng thái đã dừng, giữ file `.part` để chạy lại,
  exit code `130`.
- Lỗi không được dự đoán: không báo thành công; in lỗi ra stderr và trả exit code
  khác `0`.

Tool không tự vô hiệu hóa kiểm tra TLS và không ghi cookie, token hoặc
credentials vào repository.

## Kiểm thử

Test dùng thư viện chuẩn `unittest` và `unittest.mock`, không tải 182 file thật.
Các trường hợp bắt buộc:

- đọc settings UTF-8/UTF-8 BOM và tắt interpolation;
- báo lỗi khi thiếu section, thiếu URL hoặc boolean không hợp lệ;
- CLI ghi đè đúng URL, output và resume;
- đường dẫn `output` tương đối được neo vào thư mục tool;
- URL folder hợp lệ được chấp nhận, URL sai hoặc link file đơn lẻ bị từ chối;
- adapter truyền output có dấu phân cách cuối để giữ tên thư mục Drive;
- `resume` được chuyển đúng vào `gdown.download_folder()`;
- lỗi `gdown.DownloadError`, Ctrl+C và lỗi cấu hình tạo đúng exit code;
- launcher PowerShell trả lại exit code của Python.

Khi xác minh tích hợp, dùng `gdown.download_folder(skip_download=True)` trực tiếp
trong lệnh kiểm tra để liệt kê link hiện tại mà không tải dữ liệu. Test mạng này
không nằm trong bộ unit test mặc định vì quyền truy cập và nội dung từ xa có thể
thay đổi.

## Tài liệu người dùng

`README.md` bằng tiếng Việt sẽ mô tả:

- yêu cầu Python 3.10+ và kết nối Internet;
- cách chạy `.bat`;
- cách chỉ đổi URL trong `settings.ini`;
- cách ghi đè URL/output trên dòng lệnh;
- cấu trúc thư mục kết quả;
- cách chạy lại để tiếp tục;
- giới hạn của việc bỏ qua theo tên đường dẫn, quyền công khai và quota Drive;
- link ban đầu hiện có 182 file nhìn thấy được, không phải đủ 200 file.

## Tiêu chí chấp nhận

- Chạy `download_drive.bat` từ bất kỳ thư mục làm việc nào vẫn đọc đúng settings.
- Chỉ thay `url` trong `settings.ini` là đủ để tải một thư mục công khai khác.
- Kết quả nằm trong `downloads/<tên thư mục Drive>/` và giữ nguyên cây con.
- Chạy lại với `resume = true` không tải lại file hoàn chỉnh và tiếp tục file dở.
- Link/cấu hình lỗi tạo thông báo hữu ích và exit code khác `0`.
- Unit test vượt qua mà không cần tải dữ liệu thật.
- Kiểm tra chỉ-liệt-kê xác nhận link ban đầu vẫn truy cập được tại thời điểm bàn
  giao.
- Không sửa hoặc stage thay đổi hiện có trong `DownloadYT/settings.ini`.

## Nguồn kỹ thuật

- `gdown` README: <https://github.com/wkentaro/gdown>
- `gdown` v6.0 release notes: <https://github.com/wkentaro/gdown/releases/tag/v6.0.0>
- `gdown` v6.1.0 source: <https://github.com/wkentaro/gdown/tree/v6.1.0>
