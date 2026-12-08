# Group-Project-Intro-To-CS

**SkinRoutine**: build routine skincare từ sản phẩm có bán ở Việt Nam và chấm điểm theo làn da của người dùng.

- **Quiz da**: loại da, độ nhạy cảm, mối lo, kinh nghiệm, ngân sách.
- **Công cụ build routine**: tìm sản phẩm (gõ không dấu vẫn tìm được), thêm vào buổi sáng/tối, sắp xếp thứ tự.
- **Chấm điểm động**: đổi một sản phẩm hay một mục trong profile, điểm tính lại ngay, kèm lý do và cảnh báo.
- **Tài khoản**: đăng ký / đăng nhập bằng email và mật khẩu; profile và routine được lưu theo tài khoản, mở trên máy khác vẫn còn.
- **Cổng nhận khung từ RAG**: trợ lý tư vấn (xây ở repo khác) gửi khung routine qua `POST /frames`.

Phạm vi: chăm sóc da thông thường. Mang thai, cho con bú, thuốc da liễu kê đơn hoặc bệnh da nền nặng nằm ngoài phạm vi; app chỉ khuyến cáo gặp bác sĩ da liễu.

## Cấu trúc

```
backend/                 FastAPI + SQLAlchemy + Alembic (Python 3.11+)
  app/models.py          Contract dữ liệu (Pydantic)
  app/scoring/           Lõi chấm điểm: hàm thuần, không gọi DB hay LLM
    kb.py                Kho tri thức thành phần (hoạt chất, chất dễ kích ứng...)
    analysis.py          Phân tích một sản phẩm từ bảng INCI
    rules.py             Quy tắc xung đột hoạt chất, thứ tự các bước
    scorer.py            score(profile, routine, products) -> ScoreResult
  app/data/products.seed.json   43 sản phẩm mẫu (chưa xác minh)
  migrations/            Alembic
  tests/                 pytest
frontend/                Next.js (App Router, TypeScript)
  app/quiz, app/builder  Hai trang chính
  components/            ProfileBar, ProductSearch, RoutineColumn, ScorePanel, FrameGuide
docs/schema.md           Schema sản phẩm, hướng dẫn thu thập dữ liệu, contract với RAG
docker-compose.yml       PostgreSQL 16
```

## Chạy dự án

Cần Docker (hoặc một PostgreSQL có sẵn), Python 3.11+ và Node.js 20+.

**1. Database**

```bash
docker compose up -d db
```

Nếu dùng Supabase/Neon thì bỏ bước này và đặt `DATABASE_URL`, ví dụ `postgresql+psycopg://user:pass@host:5432/db`.

**Không có Docker (ví dụ Windows):** dùng SQLite, database chỉ là một file trong thư mục `backend`. Trong PowerShell, trước các lệnh `alembic`, `seed` và `uvicorn` ở bước 2, chạy:

```bash
$env:DATABASE_URL = "sqlite:///./skincare.db"
```

Trên PowerShell, kích hoạt môi trường bằng `.venv\Scripts\Activate.ps1` thay cho `source .venv/bin/activate`.

**2. Backend** (trong thư mục `backend/`)

```bash
python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
alembic upgrade head && python -m scripts.seed
```

```bash
uvicorn app.main:app --reload --port 8000
```

Tài liệu API tự sinh có ở http://localhost:8000/docs.

**3. Frontend** (trong thư mục `frontend/`)

```bash
npm install
```

```bash
npm run dev
```

Mở http://localhost:3000. Nếu backend không chạy ở `http://localhost:8000`, tạo `frontend/.env.local` theo mẫu `.env.example`.

**Test**

```bash
cd backend && pytest
```

```bash
cd frontend && npm run typecheck && npm run build
```

## Tài khoản

- `POST /auth/register`, `POST /auth/login`, `POST /auth/google` trả về `token`; gửi kèm header `Authorization: Bearer <token>`.
- `POST /auth/logout` thu hồi token; `GET /auth/me` trả về người dùng hiện tại.
- `POST /auth/change-password`: đổi mật khẩu (hoặc đặt mật khẩu cho tài khoản chỉ có Google); các thiết bị khác bị đăng xuất.
- `POST /auth/forgot-password` gửi email có liên kết đặt lại (hiệu lực 30 phút, dùng một lần); `POST /auth/reset-password` đặt mật khẩu mới và đăng xuất mọi thiết bị.
- `GET /me/state`, `PUT /me/state` đọc và lưu profile + routine của người dùng.

Mật khẩu được mã hoá bằng scrypt (có salt riêng). Token đăng nhập và token đặt lại mật khẩu là chuỗi ngẫu nhiên, database chỉ lưu bản băm sha256. Khi đăng xuất, dữ liệu lưu trên trình duyệt cũng bị xoá.

### Gửi email đặt lại mật khẩu

Khi chưa cấu hình mail, backend **in liên kết ra terminal** đang chạy `uvicorn` để bạn bấm thử. Để gửi email thật, đặt các biến môi trường cho backend:

| Biến | Ví dụ |
|---|---|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | địa chỉ gửi |
| `SMTP_PASSWORD` | mật khẩu ứng dụng (Gmail: App Password) |
| `SMTP_FROM` | `SkinRoutine <no-reply@ten-mien.vn>` |
| `FRONTEND_URL` | địa chỉ frontend, mặc định `http://localhost:3000` |

### Đăng nhập bằng Google

1. Vào Google Cloud Console → APIs & Services → Credentials → Create credentials → OAuth client ID, chọn loại **Web application**.
2. Ở "Authorized JavaScript origins" thêm `http://localhost:3000` (và tên miền thật khi triển khai).
3. Đặt Client ID nhận được vào biến môi trường `GOOGLE_CLIENT_ID` của **backend**, rồi khởi động lại `uvicorn`. Frontend tự lấy Client ID qua `GET /auth/config`, không cần cấu hình thêm.

Khi chưa có `GOOGLE_CLIENT_ID`, nút Google hiện ở trạng thái tắt. Đăng nhập Google với email đã đăng ký sẽ liên kết vào đúng tài khoản đó; tài khoản tạo mới qua Google có thể đặt thêm mật khẩu trong trang Tài khoản → Bảo mật.

## Cách chấm điểm

Điểm routine (0-100) là trung bình có trọng số của 7 tiêu chí:

| Tiêu chí | Trọng số | Nội dung |
|---|---|---|
| Độ hợp da | 25% | Kết cấu so với loại da, hương liệu/tinh dầu/cồn khô với da nhạy cảm, chất dễ bít tắc với da dầu/mụn, hoạt chất mạnh với người mới |
| Mức kích ứng | 20% | Tổng "tải kích ứng" mỗi buổi so với ngưỡng (theo kinh nghiệm và độ nhạy cảm) |
| Xung đột hoạt chất | 20% | Retinoid + AHA/BHA/BPO, vitamin C + acid, trùng hoạt chất mạnh... (chỉ xét sản phẩm để trên da) |
| Độ đầy đủ | 15% | Chống nắng buổi sáng, làm sạch và dưỡng ẩm buổi tối... |
| Đáp ứng mối lo | 10% | Mỗi mối lo có hoạt chất phù hợp chưa |
| Thứ tự & cấu trúc | 5% | Thứ tự các lớp, retinoid buổi sáng, trùng loại sản phẩm |
| Ngân sách | 5% | Tổng giá so với ngân sách |

Routine có vấn đề mức **nguy cơ** bị ép vào khoảng 50-69 điểm, có **lưu ý** thì vào khoảng 70-84. Điểm vẫn thay đổi theo từng chỉnh sửa, nhưng mức "Rất phù hợp" chỉ dành cho routine không còn cảnh báo. Mỗi sản phẩm cũng có điểm riêng trong routine: độ hợp da, mức tương thích với các bước khác, mức đáp ứng mối lo và giá so với ngân sách.

Các ngưỡng và điểm số là quy ước heuristic của nhóm (xem `kb.py`, `rules.py`, `scorer.py`), không phải chỉ định y khoa. Muốn thêm quy tắc mới, thêm dữ liệu vào `rules.py` hoặc `kb.py` kèm test trong `tests/test_scorer.py`.
