# Video Downloader AIO

Web app tải **video** hoặc **âm thanh (mp3)** từ URL của nhiều trang web (YouTube, Facebook, ... mọi trang mà [yt-dlp](https://github.com/yt-dlp/yt-dlp) hỗ trợ). Dán một hoặc nhiều link, chọn loại media và chất lượng, rồi tải về — dùng được cả trên điện thoại.

## Tính năng

- Dán **nhiều URL** cùng lúc (mỗi dòng một link, tối đa 20 link/lần).
- Chọn loại media: **Video** (mp4) hoặc **Âm thanh** (mp3).
- Chọn chất lượng: video `1080p / 720p / 480p / 360p`, âm thanh `320 / 192 / 128 / 96 kbps`.
- **Tự động hạ chất lượng**: nếu nguồn không có đủ chất lượng đã chọn, tool tải mức cao nhất nguồn có (giao diện cho biết chất lượng thực tế).
- Tải một link → nhận đúng file video/audio. Tải nhiều link → nhận một file `.zip` (tên file trùng nhau được tự đánh số).
- Theo dõi tiến độ từng link; link lỗi không làm hỏng cả lô.
- Có mã truy cập (access code) để chặn người lạ khi public.
- Giao diện responsive, dùng tốt trên di động.

## Kiến trúc

```
Trình duyệt ──► Frontend (Next.js, deploy Vercel)
                    │  REST + header X-Access-Code
                    ▼
              Backend (FastAPI + yt-dlp + ffmpeg)   ← chạy trên máy của bạn / server riêng
```

- `frontend/` — Next.js 14 (App Router), TypeScript, CSS thuần.
- `backend/` — FastAPI (Python). Mỗi yêu cầu tạo một *job* chạy nền; frontend poll trạng thái rồi tải file khi xong. File tạm tự xoá sau `JOB_TTL_MINUTES`.

> Backend cần chạy lâu và cần ffmpeg nên **không chạy được trên serverless của Vercel**. Frontend deploy lên Vercel, backend chạy ở nơi khác và được trỏ tới qua biến `NEXT_PUBLIC_API_BASE` (ví dụ qua Cloudflare Tunnel).

## Yêu cầu

- Python 3.10+
- Node.js 18+
- [ffmpeg](https://ffmpeg.org/) (bắt buộc để ghép video/audio và trích xuất mp3)
  - Windows: `winget install Gyan.FFmpeg`
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`

## Chạy local

### 1. Backend

```bash
cd backend
cp .env.example .env        # rồi sửa APP_ACCESS_CODE
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

| Biến (`backend/.env`) | Ý nghĩa |
|---|---|
| `APP_ACCESS_CODE` | Mã truy cập frontend phải gửi kèm (header `X-Access-Code`). **Để trống = tắt kiểm tra** — chỉ nên làm khi chạy local. |
| `ALLOWED_ORIGINS` | Danh sách origin được phép gọi API (CORS), cách nhau bằng dấu phẩy. Ví dụ `http://localhost:3000,https://ten-ban.vercel.app` |
| `JOB_TTL_MINUTES` | Thời gian giữ file đã xử lý xong trước khi xoá (mặc định 30). |

### 2. Frontend

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Mở http://localhost:3000, nhập access code đã đặt ở backend.

| Biến (`frontend/.env.local`) | Ý nghĩa |
|---|---|
| `NEXT_PUBLIC_API_BASE` | URL của backend, ví dụ `http://localhost:8000`. |

## API

Mọi endpoint (trừ `/api/health` và `/api/qualities`) yêu cầu header `X-Access-Code`.

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/api/health` | Kiểm tra backend còn sống |
| GET | `/api/qualities` | Danh sách chất lượng hỗ trợ |
| POST | `/api/jobs` | Tạo job: `{ "urls": [...], "media_type": "video"\|"audio", "quality": "720p" }` → `{ "job_id" }` |
| GET | `/api/jobs/{id}` | Trạng thái job và từng link (tiến độ, chất lượng thực tế, lỗi) |
| GET | `/api/jobs/{id}/download` | Tải kết quả (file đơn hoặc `.zip`) khi job `done` |

## Deploy

1. **Frontend → Vercel:** import thư mục `frontend/`, đặt `NEXT_PUBLIC_API_BASE` trỏ tới URL public của backend.
2. **Backend:** chạy trên máy/server của bạn, mở ra internet bằng Cloudflare Tunnel hoặc reverse proxy có HTTPS. Thêm domain Vercel vào `ALLOWED_ORIGINS` và đặt `APP_ACCESS_CODE` mạnh.

## Giới hạn

- Mỗi URL được xử lý như **một video** (không tự mở rộng playlist).
- Trang web không có extractor riêng trong yt-dlp có thể không tải được (ví dụ video nằm trong player JS tuỳ biến).
- Trang bị nhà mạng chặn thì máy chạy backend cần VPN/DNS phù hợp.

## Lưu ý pháp lý

Chỉ tải nội dung bạn có quyền tải. Nhiều nền tảng cấm tải nội dung trong điều khoản dịch vụ, và nội dung có bản quyền thuộc về chủ sở hữu. Dự án phục vụ mục đích cá nhân/học tập; người dùng tự chịu trách nhiệm về việc sử dụng.
