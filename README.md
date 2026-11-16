# Group-Project-Intro-To-CS
Web skincare: khách làm quiz -> nhận routine chăm da phù hợp từ kho sản phẩm Việt Nam.

## Cấu trúc
| Thư mục | Nội dung |
|---------|----------|
| `docs/` | Đặc tả quiz, bảng luật đề xuất, cấu trúc dữ liệu (bản nháp, chỉnh được) |
| `backend/` | FastAPI: engine đề xuất routine |
| `frontend/` | Next.js: giao diện quiz và trang kết quả |
| `supabase/` | (sắp có) schema database |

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

## Chạy frontend
```bash
cd frontend
npm install
npm run dev                      # http://localhost:3000
```

## Biến môi trường
Sao chép `.env.example` thành `.env` (không commit file `.env`).
