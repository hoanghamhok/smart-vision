# Smart Vision

Ứng dụng phát hiện đồ vật có khả năng bị bỏ quên trong video hoặc trước một webcam cố định. Mỗi cảnh báo có ảnh, một đoạn video có đánh dấu, thời điểm, loại đồ vật, mã người từng ở gần và trạng thái đánh giá. Giao diện dùng tiếng Việt.

![Bảng giám sát sau khi chạy video mẫu: túi xách trên bàn nằm trong khung đỏ, trong phòng không có ai, mục Cảnh báo ghi 1](docs/dashboard.webp)

Ảnh chụp lúc chạy xong video mẫu. Hệ thống báo khi đã 30 giây không có ai ở gần túi. Khung đỏ ghi 45 giây vì bộ đếm chạy tiếp tới hết video.

*Cảnh quay là video 9 của bộ dữ liệu [ABODA](https://github.com/kevinlin311tw/ABODA), [Lin và cộng sự, 2015](https://doi.org/10.1109/TIFS.2015.2408263).*

## Cài đặt nhanh

Dùng Windows, Python 3.12 bản 64-bit và Git. Chạy trong PowerShell.

```powershell
git clone https://github.com/hoanghamhok/smart-vision.git
cd smart-vision
.\setup.bat
.\run.bat
```

Trình cài đặt tự tải model và video kiểm thử từ nguồn của tác giả, kiểm tra SHA-256 rồi lưu trên máy. Cần mạng khi cài. GPU NVIDIA dùng bản PyTorch CUDA 12.6. Có thể chọn `setup.bat cpu` khi cài mới để chạy CPU.

## Ba cách tìm đồ vật

| Phương pháp | Cách dùng |
|---|---|
| YOLO11s | Mở **Đồ vật có sẵn** để chọn trong 24 lớp, gồm ba lô, điện thoại, sách, chai nước và ô. |
| [YOLO-World](https://docs.ultralytics.com/models/yolo-world/) | Nhập tối đa 12 cụm từ, cách nhau bằng dấu phẩy. Ví dụ `ví tiền, chìa khóa, tai nghe, purple bag`. [CLIP](https://github.com/openai/CLIP) mã hóa tên ngay trên máy. Một số tên tiếng Việt được ánh xạ sang tiếng Anh trong `smartvision/world.py`. Dùng tiếng Anh cho tên ngoài danh sách gợi ý. Để ô trống để tắt nhánh này. |
| Trừ nền | Bật **Tìm cả vật chưa xác định**. Camera cần cố định và nhìn thấy mặt bàn trống trước khi đặt đồ. Vùng thay đổi mới có thể tạo cảnh báo dù chưa có nhãn. Nhánh này không có điểm tin cậy phân loại. |

Ba nhánh chạy cùng lúc theo mặc định. Khi các khung trùng nhau, hệ thống ưu tiên nhãn YOLO11, tiếp theo là YOLO-World, sau cùng là vùng thay đổi chưa có tên. Bỏ chọn một lớp chỉ tắt lớp đó trong YOLO11. Tên nhập vào và khung hình được xử lý cục bộ. Telegram chỉ gửi ảnh nếu người vận hành bật.

**Giới hạn.** Vật nhỏ như chìa khóa, đồ bị che và cảnh thay đổi góc máy vẫn có thể bị bỏ sót. Đồ bị dời, bóng đổ hoặc thay đổi ánh sáng có thể gây báo nhầm. Chọn vùng quan tâm để giảm nhiễu. Một tên nhập được không đảm bảo model sẽ nhận diện đúng.

## Sử dụng

1. Mở thư mục dự án, nhấp đúp **run.bat**. Giữ cửa sổ lệnh mở trong lúc sử dụng.
2. Mở [Giám sát](http://127.0.0.1:8765) nếu trình duyệt chưa tự mở. Chọn **Mẫu** rồi **Bắt đầu giám sát**. Lần đầu cần thêm thời gian để nạp PyTorch và YOLO.
3. Theo dõi khung người màu xanh dương và đồ vật màu xanh ngọc. Khung cam báo đang chờ. Khi chuyển sang đỏ, bấm vào sự kiện ở **Cảnh báo trong phiên** hoặc **Lịch sử**.
4. Chọn **Xem clip**, **Tải ảnh**, **Tải clip** hoặc đánh giá **Xác nhận đúng** / **Báo sai**. Có thể đổi lại thành **Chờ xem**. Bấm **Thống kê** để lọc theo ngày và nguồn. **Xuất CSV** trong lịch sử xuất toàn bộ bảng.
5. Bấm **Dừng giám sát** trước khi đổi nguồn. Nhấp đúp **stop.bat** hoặc nhấn Ctrl+C trong cửa sổ lệnh để tắt cả hai máy chủ. Đóng tab trình duyệt vẫn để phiên đang chạy trên máy.

Mặc định ứng dụng chỉ lắng nghe trên máy cục bộ. API tương tác nằm tại [Swagger UI](http://127.0.0.1:8765/docs). [Báo cáo Streamlit](http://127.0.0.1:8766) đọc cùng cơ sở dữ liệu với ứng dụng.

## Thử với dữ liệu của bạn

- **Video** hỗ trợ các tệp MP4, MKV, AVI, MOV, WebM và M4V tối đa 1 GiB. Ưu tiên MP4 H.264 có tốc độ khung hình cố định. Video được sao chép vào thư mục `data/uploads` trên máy.
- **Webcam** dùng chỉ số 0 theo mặc định. Bấm **Xem thử** để chụp một khung, sau đó **Bắt đầu giám sát** để đọc liên tục. Có thể chọn chỉ số khác nếu máy có nhiều camera. Không có webcam nào được mở khi khởi động ứng dụng.
- **Vẽ vùng** cho phép kéo một hình chữ nhật trên ảnh trước khi bắt đầu. Chỉ vật có tâm nằm trong vùng mới được xét. Hệ thống vẫn xét người bên ngoài nếu họ ở gần vật. **Xóa vùng** để trở lại toàn khung.
- Mặc định theo dõi cả ba nhóm trên. Bấm vào từng loại để bật hoặc tắt. Nếu vật rất nhỏ, hãy đặt camera gần hơn hoặc đổi góc đặt.
- Với video, ngưỡng chờ tính theo thời gian nguồn. Tốc độ 4× rút ngắn thời gian xem nếu phần cứng xử lý kịp. Webcam dùng đồng hồ đơn điệu theo thời gian thực.

### Kịch bản trình diễn

Video mẫu là cảnh phòng học của [ABODA, video 9](https://github.com/kevinlin311tw/ABODA). Bản xem trước lấy một khung ở giây 32. Phiên bắt đầu từ giây 26 để thấy người mang túi tới. Chờ 30 giây tính từ lúc đồ vật đứng yên và người rời xa. Clip có tối đa 5 giây trước và 5 giây sau sự kiện, có thể ngắn hơn khi dừng sớm hoặc video kết thúc. Bản mẫu luôn tắt Telegram.

Trong lần kiểm thử trên GTX 1660 Ti, hệ thống phát hiện túi xách ở giây 67,8 sau 30,1 giây không có người ở gần và lưu một clip 10 giây. Độ phân giải suy luận 960 px và ngưỡng 35% được chọn sau khi thử trên chính đoạn phim này. Đây là kiểm tra luồng hoạt động trên một cảnh. Cần đánh giá riêng trên các góc máy mới.

Để tự quay, đặt camera cố định nhìn được cả người và đồ vật. Đứng cạnh ba lô khoảng 3 giây, đặt xuống, lùi ra khỏi khung hình và tiếp tục quay thêm 40 giây. Quay thêm một lần có người trở lại sớm và một lần mang ba lô đi để kiểm tra khả năng tránh báo nhầm.

## Cách ra quyết định

```text
Video / webcam  →  OpenCV  →  YOLO11s + YOLO-World + trừ nền  →  ByteTrack
                                             ↓
                           Liên kết người – vật theo thời gian
                                             ↓
                         Vật đứng yên + không còn người gần
                                             ↓
                  Cảnh báo → SQLite + JPEG + MP4 + Telegram (tùy chọn)
                                    ↓
                        FastAPI + Web / Streamlit
```

1. YOLO11s dùng trọng số COCO, YOLO-World dùng các cụm từ đã mã hóa. Trừ nền so sánh điểm ảnh với nền tham chiếu, loại vùng người, hiệu chỉnh thay đổi sáng và chỉ cập nhật nền ở vùng yên tĩnh. ByteTrack gán mã qua nhiều khung. Mỗi phiên đặt lại tracker.
2. Khoảng cách lấy từ tâm vật tới cạnh gần nhất của khung người, bằng 0 khi tâm nằm trong khung. Ngưỡng gần mặc định bằng 45% chiều cao người. Hệ thống liên kết sau 0,5 giây gần liên tục. Mã P chỉ thể hiện liên kết ước lượng trong phiên.
3. Vật cần đứng yên tối thiểu 1,2 giây. Khi tâm dịch quá ngưỡng theo kích thước vật và khung hình, bộ đếm đặt lại. Mất dấu quá 1,5 giây sẽ xóa trạng thái. Với đổi mã ngắn, hệ thống nối lại theo độ chồng lấp của hai khung.
4. Người liên kết quay lại gần sẽ hủy đếm. Người khác đứng cạnh từ 2,5 giây trở lên được coi là có thể đang trông đồ. Đi ngang ngắn chỉ tạm hoãn phát cảnh báo. Tùy chọn **Cần thấy người từng ở gần đồ vật** giúp tránh báo đồ đã có sẵn khi mở camera.
5. Khi đủ thời gian chờ và không có người ở gần, hệ thống báo một lần. Vật di chuyển rõ rệt hoặc có người quay lại đủ lâu sẽ cho phép cảnh báo ở lần bỏ quên tiếp theo.
6. Khi mã người đổi, bộ nhớ tạm so sánh histogram màu vùng áo trong tối đa 90 giây. Dữ liệu này chỉ nằm trong RAM. Đây là quy tắc gần đúng để nối mã, dễ nhầm khi quần áo giống nhau. Hệ thống không xác định danh tính hay quyền sở hữu.

## Cài từ mã nguồn trên Windows

Dùng Python 3.12 64-bit. Chạy `setup.bat` để tạo môi trường riêng, cài PyTorch và tải các tài nguyên đã kiểm tra SHA-256. Trên máy mới không có GPU NVIDIA, dùng `setup.bat cpu`. Khi đã cài xong, dùng `run.bat`. Thư mục .venv phụ thuộc đường dẫn, cần tạo lại nếu chuyển dự án sang máy khác.

| Đường dẫn | Nội dung |
|---|---|
| `smartvision/vision.py`, `bytetrack.yaml` | Mô hình, tracker và vẽ khung |
| `smartvision/rules.py` | Khoảng cách, liên kết, trạng thái, chống báo lặp |
| `smartvision/session.py` | Luồng đọc camera và đồng hồ video |
| `smartvision/evidence.py`, `store.py` | Bộ đệm, FFmpeg, SQLite, Telegram |
| `smartvision/api.py`, `web/` | REST API và giao diện điều khiển |
| `report.py` | Báo cáo Streamlit |
| `data/events/`, `data/smartvision.sqlite3` | Ảnh, clip, dữ liệu đánh giá |
| `tools/`, `tests/` | Tải tài nguyên, kiểm thử tự động và chạy kiểm tra video thật |

### Telegram tùy chọn

Sao chép `.env.example` thành `.env`. Điền `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` của bạn. Khởi động lại, chọn **Video** hoặc **Webcam**, mở **Tùy chỉnh nâng cao** và chọn **Gửi ảnh qua Telegram**. Chỉ bật nếu bạn được phép gửi ảnh cho cuộc trò chuyện đó. Xem [Bot API sendPhoto](https://core.telegram.org/bots/api#sendphoto). Giữ tệp .env riêng tư. Một lỗi gửi ảnh không chặn lưu sự kiện cục bộ.

### Kiểm thử

Chạy trong PowerShell tại thư mục dự án.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tools\validate.py
.\.venv\Scripts\python.exe tools\check_modes.py
```

Bộ pytest kiểm tra quy tắc, API, tạo clip từ chuỗi khung thử, lưu SQLite, đánh giá và Telegram giả lập. Lệnh thứ hai dùng đúng video ABODA, YOLO và ByteTrack. Lệnh thứ ba kiểm tra lần lượt từng nhánh trên cùng cảnh, xác minh vị trí, thời gian và số cảnh báo. Kết quả thử độc lập nằm trong `work/validation/`.

### Lưu ý vận hành

- Mỗi lần chỉ chạy một nguồn. Khi webcam bận, đóng ứng dụng khác đang dùng camera, kiểm tra quyền camera Windows hoặc đổi chỉ số camera.
- Nếu cần CPU, đặt `SMARTVISION_DEVICE=cpu` trong .env rồi mở lại. Khi trùng cổng, cấu hình `SMARTVISION_PORT` và `SMARTVISION_REPORT_PORT` bằng hai cổng khác nhau.
- Tệp đầu vào, cảnh báo và dữ liệu đánh giá được giữ trên ổ đĩa. Theo dõi dung lượng, lưu trữ hoặc dọn các bản sao video tải lên khi đã tắt ứng dụng. Hạn chế quyền truy cập thư mục chứa hình ảnh. Không đưa thư mục data, work, .venv và .env lên Git.
- Phụ thuộc góc máy, ánh sáng, che khuất và chất lượng phát hiện. Với cảnh đông người, chủ thể có thể bị nối nhầm. Nên xác minh từ ảnh và clip trước khi xử lý. Báo cáo chỉ tính số báo sai chia cho tổng đã đánh giá. Muốn đo các trường hợp bỏ sót cần một bộ video gán nhãn độc lập.

## Tài nguyên tham khảo

Dùng [YOLO11 của Ultralytics](https://docs.ultralytics.com/models/yolo11/) với [ByteTrack](https://docs.ultralytics.com/modes/track/) và video nghiên cứu [ABODA của nhóm tác giả](https://github.com/kevinlin311tw/ABODA). Tải trực tiếp từ nguồn trong `tools/assets.py`. Repo ABODA không ghi giấy phép, nên dự án này không kèm video mà chỉ dùng một khung hình không có người để minh họa kết quả. Khi công bố hoặc phân phối, kiểm tra điều kiện dùng video và [giấy phép Ultralytics](https://www.ultralytics.com/license).
