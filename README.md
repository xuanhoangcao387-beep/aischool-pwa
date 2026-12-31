# AI SCHOOL PWA – Bản B1

## Có gì trong bản này
- Giao diện PWA cài được trên điện thoại khi triển khai qua HTTPS.
- Service worker lưu bộ khung giao diện để mở lại khi mất mạng.
- IndexedDB lưu bài làm trên chính thiết bị, kể cả khi ngoại tuyến.
- Xuất các bài làm thành JSON để sao lưu.

## Giới hạn cần biết
Đây là PWA học sinh độc lập ở bước B1. Nó **chưa kết nối API** với ứng dụng Streamlit/SQLite hiện tại, chưa đồng bộ tự động giữa nhiều thiết bị và chưa xác thực tài khoản máy chủ. Ba câu hỏi trong PWA là dữ liệu mẫu tương ứng với các bài mẫu trong code hiện tại; đề/phiên giáo viên mở trên Streamlit chưa tự truyền sang PWA.

Không dùng bản B1 để thay thế thao tác nộp bài chính thức hoặc lưu điểm chính thức.

## Chạy thử trên máy tính
Cần Python 3.10+:

```bash
cd aischool_pwa
python -m http.server 8000
```

Mở `http://localhost:8000`. Service worker/PWA cài đặt đầy đủ cần HTTPS hoặc localhost.

## Triển khai
Đưa toàn bộ nội dung thư mục này lên một static host có HTTPS (ví dụ GitHub Pages). Sau khi có URL, đặt biến môi trường `AISCHOOL_PWA_URL` trong Streamlit để hiện liên kết mở PWA ở thanh bên.

## Bước tiếp theo để đồng bộ thật
Cần bổ sung API có xác thực, lưu trữ bền vững phía máy chủ, kiểm tra phiên/đề đang mở và endpoint nhận sự kiện có khử trùng theo `event_id`. Không nên đưa trực tiếp file SQLite hoặc mật khẩu tài khoản vào PWA.
