# Group-Project-Intro-To-CS
Web skincare: khách làm quiz -> nhận routine chăm da phù hợp từ kho sản phẩm Việt Nam.

## Cấu trúc
| Thư mục | Nội dung |
|---------|----------|
| `docs/` | Đặc tả quiz, bảng luật đề xuất, cấu trúc dữ liệu (bản nháp, chỉnh được) |
| `backend/` | FastAPI: engine đề xuất routine |
| `frontend/` | Next.js: giao diện quiz và trang kết quả |
| `supabase/` | `schema.sql`: cấu trúc database |
| `data/` | Dữ liệu mẫu (giả lập) để thử engine |

## Chạy backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # http://localhost:8000/health
```
Chạy test:
```bash
cd backend && PYTHONPATH=. pytest
```

## Thử engine đề xuất
Backend có sẵn `POST /api/routine`. Cách thử nhanh: mở `/docs` (trang thử API của FastAPI), chọn `POST /api/routine`, bấm **Try it out**, dán:
```json
{"skin_type": "combination", "concerns": ["acne", "dark_spots"], "budget": "mid",
 "routine_size": "standard", "style": "korean"}
```
Chưa cấu hình Supabase thì engine tự dùng dữ liệu mẫu (kết quả có `"data_source": "sample"`).
Luật nằm trong `backend/app/engine/config/rules.yaml`, chỉnh file này để đổi hành vi engine.

## Chạy frontend
```bash
cd frontend
npm install
npm run dev                      # http://localhost:3000
```

## Database (Supabase)
1. Tạo project trên supabase.com.
2. Sao chép `.env.example` thành `.env`, điền `SUPABASE_URL` và `SUPABASE_SERVICE_KEY` (Project Settings -> API Keys, dùng **Secret key** hoặc `service_role`). **Không commit `.env`.**
3. Vào Supabase -> **SQL Editor**, dán nội dung `supabase/schema.sql` và bấm Run.
4. Nạp dữ liệu mẫu (từ thư mục gốc, đã kích hoạt venv của backend):
```bash
python backend/scripts/seed.py            # nạp thật
python backend/scripts/seed.py --dry-run  # chỉ kiểm tra, không cần database
```
5. Mở `/api/products` (ví dụ `http://localhost:8000/api/products?category=serum`) để kiểm tra.

> Dữ liệu trong `data/` là **mẫu giả lập** (`verified: false`), chỉ để thử engine, không phải thông tin thật của hãng.

## Biến môi trường
Sao chép `.env.example` thành `.env` (không commit file `.env`).
