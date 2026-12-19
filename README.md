<div align="center">

<img src="frontend/public/landing/cica-logo.png" alt="Cica" width="96" />

# Cica

**Dựng routine chăm da từ sản phẩm có bán ở Việt Nam, và biết ngay routine đó hợp với da bạn đến đâu.**

*Build a skincare routine from products sold in Vietnam and see how well it suits your skin.*

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11+-009688?logo=fastapi&logoColor=white)
![OR-Tools](https://img.shields.io/badge/OR--Tools-CP--SAT-4285F4)
[![backend](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml/badge.svg)](https://github.com/TienNg-CS/Group-Project-Intro-To-CS/actions/workflows/backend.yml)

</div>

---

## Vấn đề

Mua mỹ phẩm thì dễ, ghép chúng thành một routine an toàn thì khó. Người mới thường gặp ba chuyện:

- **Không biết thứ tự và tần suất.** Bôi retinol chung tối với AHA, quên kem chống nắng buổi sáng, dùng hoạt chất mạnh mỗi tối ngay từ tuần đầu.
- **Không đọc được bảng thành phần.** Hương liệu, cồn khô, chất dễ bít tắc hay chất mình từng dị ứng nằm lẫn trong một dòng INCI dài bằng tiếng Anh.
- **Lời khuyên trên mạng không theo da của mình.** Cùng một sản phẩm, da dầu mụn và da khô nhạy cảm cần cách dùng khác nhau.

Cica giải quyết việc đó: bạn chọn sản phẩm, app chấm điểm cả routine theo đúng làn da của bạn, nói rõ chỗ nào chưa ổn và sửa giúp bằng một chạm.

## Tính năng chính

| | Tính năng | Bạn làm được gì |
|---|---|---|
| 🧪 | **Quiz da** | Trả lời vài câu về loại da, độ nhạy cảm, mối lo, kinh nghiệm, ngân sách và chất cần tránh. App lưu thành hồ sơ da. |
| 🧴 | **Routine builder** | Tìm trong 964 sản phẩm (gõ không dấu vẫn ra), kéo thả vào buổi sáng / tối, sắp thứ tự. Sản phẩm hợp da nhất được xếp lên đầu. |
| 📊 | **Chấm điểm tức thì** | Đổi một sản phẩm hay một câu trả lời trong hồ sơ, điểm 0–100 tính lại ngay, kèm lý do, cảnh báo và nút sửa nhanh. |
| 🗓️ | **Lịch skin cycling** | Chọn ngày dùng cho từng sản phẩm buổi tối. App chỉ báo xung đột khi hai chất thật sự dùng chung một tối, và gợi ý lịch 4 đêm. |
| 🔍 | **Đọc bảng thành phần** | Bấm vào sản phẩm để xem từng thành phần INCI làm gì, mức kích ứng, và chất nào trùng với danh sách bạn cần tránh. |
| 📷 | **Thêm sản phẩm của bạn** | Không có trong kho? Chụp 2 mặt bao bì, AI đọc nhãn và điền sẵn, hoặc dán bảng thành phần. |
| 💬 | **Trợ lý AI** | Hỏi đáp về chăm sóc da, mọi câu trả lời kèm nguồn. Tìm sản phẩm theo giá, loại da, thành phần, và hiểu câu hỏi nối tiếp như "cái nào dưới 200k?". |
| 🌐 | **Tiếng Việt / English** | Đổi ngôn ngữ ngay trên thanh điều hướng, không tải lại trang. Có chế độ sáng / tối. |

<!--
Ảnh chụp màn hình: đặt file vào docs/images/ rồi bỏ comment khối dưới.

<p align="center">
  <img src="docs/images/builder.png" alt="Routine builder" width="49%" />
  <img src="docs/images/score.png" alt="Bảng điểm" width="49%" />
</p>
<p align="center">
  <img src="docs/images/ai.png" alt="Trợ lý AI" width="49%" />
  <img src="docs/images/inci.png" alt="Giải thích thành phần" width="49%" />
</p>
-->

## Điểm routine được tính thế nào

Điểm không do AI đoán. Đây là một bộ quy tắc cố định: cùng hồ sơ và cùng routine thì luôn ra cùng một điểm, và lần ra được từng lý do.

| Tiêu chí | Trọng số | Xem xét |
|---|---|---|
| Độ hợp da | 25% | Kết cấu so với loại da; hương liệu, cồn khô với da nhạy cảm; chất dễ bít tắc với da dầu mụn |
| Mức kích ứng | 20% | Tổng "tải kích ứng" mỗi buổi so với ngưỡng chịu được của bạn |
| Xung đột hoạt chất | 20% | Retinoid + AHA/BHA/BPO, vitamin C + acid, trùng hoạt chất mạnh |
| Độ đầy đủ | 15% | Có chống nắng buổi sáng, làm sạch và dưỡng ẩm buổi tối chưa |
| Đáp ứng mối lo | 10% | Mỗi mối lo (mụn, thâm, lão hoá...) đã có hoạt chất phù hợp chưa |
| Thứ tự & cấu trúc | 5% | Thứ tự các lớp, retinoid buổi sáng, trùng loại sản phẩm |
| Ngân sách | 5% | Tổng giá so với ngân sách |

Routine còn cảnh báo **nguy cơ** (ví dụ chứa chất bạn dị ứng) bị giới hạn trong khoảng 50–69 điểm. Routine còn **lưu ý** bị giới hạn trong khoảng 70–84. Mức "Rất phù hợp" chỉ dành cho routine không còn cảnh báo nào.

## Trợ lý AI: trả lời có nguồn, biết từ chối

```mermaid
flowchart LR
    Q[Câu hỏi] --> G{Chặn y khoa}
    G -- mang thai, mụn nang,<br/>bệnh da nền --> D[Khuyên gặp bác sĩ]
    G -- an toàn --> R{Phân loại ý định}
    R -- kiến thức --> K[Tìm trong 20 tài liệu<br/>+ 55 hồ sơ hoạt chất]
    R -- tìm sản phẩm --> P[Lọc kho 964 sản phẩm<br/>theo giá, loại da, dị ứng]
    R -- lạc đề --> X[Từ chối]
    K --> A[Câu trả lời kèm nguồn]
    P --> A
```

- **Tìm kiếm lai.** Kết hợp BM25, n-gram ký tự (gõ không dấu, teencode vẫn hiểu) và embedding, rồi trộn kết quả bằng Reciprocal Rank Fusion. Không có mạng hay API key thì trợ lý vẫn trả lời bằng đoạn tài liệu phù hợp nhất.
- **Không bịa.** Trích dẫn không có trong tài liệu tìm được sẽ bị xoá. Giá hay thương hiệu không có trong kho thì câu trả lời được thay bằng bản dựng sẵn. Câu hỏi về da mà tài liệu chưa có thì được trả lời ngắn và ghi rõ là không có nguồn đã kiểm chứng.
- **An toàn trước.** Mang thai, cho con bú, mụn nang, bệnh da nền thì trợ lý dừng và khuyên gặp bác sĩ. Câu phủ định như "mình không mang thai" không bị chặn nhầm.
- **Tự cải thiện.** Người dùng bấm 👍/👎 cho từng câu trả lời. Câu bị 👎 vào hàng chờ cho quản trị viên duyệt. Model chỉ được huấn luyện lại khi kết quả trên tập kiểm tra tốt hơn bản cũ.

### Kết quả đánh giá

Bộ đánh giá gồm 171 tình huống hội thoại: câu không dấu, teencode, câu dài, tiếng Anh, an toàn y khoa, lạc đề, tìm sản phẩm có ràng buộc, hội thoại nhiều lượt. Bộ này chạy tự động trên GitHub Actions ở mỗi lần push. Chỉ số nào tụt quá 0,02 so với mốc thì build báo lỗi.

| Chỉ số (chế độ offline, không gọi LLM) | Kết quả |
|---|---|
| Tỉ lệ tình huống đạt | 171 / 171 |
| Tài liệu đúng ở vị trí 1 / trong top 3 | 91,2% / 100% |
| MRR của trích dẫn | 0,952 |
| Bắt đúng câu lạc đề / từ chối nhầm câu hợp lệ | 100% / 0% |
| Bắt đúng ca cần bác sĩ / chặn nhầm | 100% / 0% |
| Tìm sản phẩm đúng ràng buộc | 100% |

Bộ đánh giá tìm kiếm riêng (113 câu, gồm câu diễn đạt khác và tiếng Anh) đạt recall@5 = 1,0 và MRR = 0,99.

## Kiến trúc

```mermaid
flowchart LR
    U[Trình duyệt] --> F[Next.js 16<br/>Vercel]
    F -- /api/* --> B[FastAPI<br/>Render]
    B --> S[Bộ chấm điểm<br/>quy tắc thuần]
    B --> AI[Trợ lý AI<br/>RAG + CP-SAT]
    B --> DB[(PostgreSQL<br/>Supabase)]
    AI -. tuỳ chọn .-> OR[OpenRouter]
    B -. email .-> M[Resend / Brevo / SMTP]
```

| Lớp | Công nghệ |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, dnd-kit, three.js |
| Backend | FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Chấm điểm | Hàm Python thuần, không gọi database hay LLM |
| AI | RAG lai (BM25 + n-gram + embedding, RRF), Google OR-Tools CP-SAT, mô hình phân loại NumPy, LLM qua OpenRouter (tuỳ chọn) |
| Dữ liệu | 964 sản phẩm có bán ở Việt Nam, 20 tài liệu kiến thức, 55 hồ sơ hoạt chất |
| Triển khai | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Resend (email) |

**Bảo mật tài khoản:** mật khẩu băm bằng scrypt. Email phải được xác minh bằng mã 6 số. Phiên đăng nhập dùng cookie httpOnly và database chỉ lưu bản băm của token. Người dùng xem và đăng xuất được từng thiết bị, và tự xoá được toàn bộ dữ liệu của mình.

## Chạy thử trên máy

Cần Python 3.11+ và Node.js 20+. Không cần Docker vì file cấu hình mẫu dùng SQLite.

```bash
git clone https://github.com/TienNg-CS/Group-Project-Intro-To-CS.git
```

**Backend** (terminal thứ nhất):

```bash
cd Group-Project-Intro-To-CS/backend
```

```bash
cp .env.example .env && python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -r requirements.txt && alembic upgrade head && python -m scripts.seed
```

```bash
uvicorn app.main:app --reload --port 8000
```

**Frontend** (terminal thứ hai):

```bash
cd Group-Project-Intro-To-CS/frontend && npm install && npm run dev
```

Mở http://localhost:3000 và đăng ký tài khoản. Khi chưa cấu hình email, mã xác minh được in ra terminal đang chạy backend.

Cách chạy trên Windows, Codespaces, với PostgreSQL, bật đăng nhập Google, đọc nhãn bằng AI và toàn bộ API có trong [**Tài liệu cho nhà phát triển**](docs/development.md). Hướng dẫn triển khai lên Vercel, Render và Supabase có trong [docs/deploy.md](docs/deploy.md).

## Phạm vi và lưu ý

Cica dành cho chăm sóc da thông thường. Cica **không thay thế bác sĩ da liễu**. Mang thai, cho con bú, thuốc da liễu kê đơn và bệnh da nền nằm ngoài phạm vi: app chỉ khuyên bạn gặp bác sĩ.

Các ngưỡng và trọng số chấm điểm là quy ước của nhóm, dựa trên tài liệu da liễu, không phải chỉ định y khoa. Danh sách chất cần tránh chỉ dò theo tên thành phần, không thay cho xét nghiệm dị ứng. Thông tin sản phẩm có thể chưa đầy đủ: sản phẩm chưa có đủ bảng thành phần được đánh dấu là chưa xác minh.

## Nhóm phát triển

Dự án nhóm môn Nhập môn Khoa học Máy tính.

<!-- Điền tên thành viên và vai trò:
| Thành viên | Vai trò |
|---|---|
| ... | ... |
-->
