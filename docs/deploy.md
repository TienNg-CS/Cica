# Deploy SkinRoutine

| Phần | Dịch vụ | Gói |
|---|---|---|
| Frontend (Next.js, thư mục `frontend/`) | Vercel | Hobby (miễn phí) |
| Backend (FastAPI, thư mục `backend/`) | Render, cấu hình sẵn trong `render.yaml` | Free |
| Database (PostgreSQL) | Supabase | Free |
| Email (mã xác minh, đặt lại mật khẩu) | Mailjet, gửi qua HTTP API | Free (khoảng 200 email/ngày) |

Deploy từ nhánh `main`. Làm theo đúng thứ tự dưới đây, vì bước sau cần địa chỉ của bước trước.

Trình duyệt chỉ nói chuyện với Vercel. Vercel chuyển mọi request `/api/*` sang backend trên Render, nên không phải cấu hình CORS hay cookie khác domain.

## 1. Supabase (database)

1. Tạo project mới, chọn region **Southeast Asia (Singapore)**. Lưu lại mật khẩu database.
2. Bấm **Connect** ở đầu trang project, chọn **Session pooler** và copy chuỗi kết nối, dạng:
   `postgresql://postgres.<mã project>:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres`
3. Thay `[YOUR-PASSWORD]` bằng mật khẩu thật. Nếu mật khẩu có ký tự đặc biệt (`@ : / # ?`…), mã hóa chúng (ví dụ `@` thành `%40`), hoặc đặt lại mật khẩu chỉ gồm chữ và số.

Phải dùng **Session pooler**, không dùng *Direct connection*: kết nối trực tiếp của Supabase chỉ có IPv6, mà Render không gọi ra IPv6 được.

Không cần tạo bảng bằng tay: backend tự chạy migration và nạp danh mục sản phẩm mỗi lần khởi động.

## 2. Mailjet (email)

1. Đăng ký tài khoản Mailjet, chọn gói Free.
2. Xác nhận email người gửi: **Account settings → Senders & Domains → Add a sender address**. Nhập email nhóm dùng để gửi (ví dụ một địa chỉ Gmail), rồi bấm link xác nhận Mailjet gửi tới email đó.
3. Lấy key: **Account settings → API Key Management**. Copy **API Key** và **Secret Key**. Secret Key có thể chỉ hiện một lần; lỡ mất thì tạo lại.

Không dùng Gmail SMTP: gói Free của Render chặn các cổng SMTP (25, 465, 587), mail sẽ không đi. Mailjet gửi qua HTTPS nên không bị chặn.

Email gửi từ địa chỉ `@gmail.com` qua Mailjet có thể vào mục Spam. Khi test, nhớ xem cả Spam. Tài khoản Mailjet mới đôi khi bị xét duyệt trước khi được gửi; nếu Mailjet báo vậy, làm theo hướng dẫn của họ.

Code cũng hỗ trợ Brevo: đặt `BREVO_API_KEY` thay cho hai key Mailjet.

## 3. Render (backend)

1. **New → Blueprint**, chọn repo này. Render đọc `render.yaml` và tạo service `skinroutine-api` (nhánh `main`, thư mục `backend`, region Singapore).
2. Điền các biến Render hỏi:

   | Biến | Giá trị |
   |---|---|
   | `DATABASE_URL` | Chuỗi Session pooler ở bước 1 |
   | `MAILJET_API_KEY` | API Key ở bước 2 |
   | `MAILJET_SECRET_KEY` | Secret Key ở bước 2 |
   | `SMTP_FROM` | `SkinRoutine <email-sender-đã-xác-minh@gmail.com>` |
   | `GOOGLE_CLIENT_ID` | Client ID của Google Sign-in (để trống thì tắt đăng nhập Google) |
   | `OPENROUTER_API_KEY` | Không bắt buộc. Để trống thì AI vẫn trả lời từ tài liệu, chỉ không có AI viết lại câu trả lời và không đọc nhãn từ ảnh |
   | `FRONTEND_URL`, `CORS_ORIGINS` | Tạm để trống, điền ở bước 5 |

3. Đợi deploy xong, mở `https://<tên-service>.onrender.com/health`: thấy `{"status":"ok"}` là được. Copy địa chỉ `https://<tên-service>.onrender.com`.

## 4. Vercel (frontend)

1. **Add New → Project**, import repo này.
2. **Root Directory**: `frontend`. Framework: Next.js (tự nhận).
3. **Environment Variables**: `BACKEND_URL` = địa chỉ Render ở bước 3 (không có dấu `/` ở cuối).
4. Deploy. **Production Branch** trong *Settings → Git* là `main`.

`BACKEND_URL` được đọc lúc build. Đổi biến này thì phải **Redeploy** mới có tác dụng.

## 5. Nối lại hai đầu

1. Render → service → **Environment**: đặt `FRONTEND_URL` và `CORS_ORIGINS` bằng địa chỉ Vercel, ví dụ `https://skinroutine.vercel.app`. Render tự deploy lại.
2. Google Cloud Console → **APIs & Services → Credentials** → OAuth client của app → **Authorized JavaScript origins**: thêm địa chỉ Vercel. Thiếu bước này thì nút đăng nhập Google báo lỗi.

## 6. Kiểm tra

- Mở trang Vercel, đăng ký tài khoản mới, nhận mã xác minh qua email (xem cả Spam).
- Làm quiz, vào Routine builder, thử trang AI.
- Đăng xuất rồi đăng nhập lại: routine vẫn còn, tức là database Supabase đang hoạt động.

Nếu không nhận được mail: Render → **Logs**, tìm dòng `Mailjet refused email`. Mailjet ghi rõ lý do, thường là sender chưa xác nhận hoặc key sai.

## Lưu ý khi dùng gói miễn phí

- **Render Free ngủ** sau khoảng 15 phút không có request; lần mở đầu tiên sau đó phải chờ khoảng 1 phút. Trước khi demo, mở trang vài phút trước.
- **Supabase Free tạm dừng project** nếu lâu không dùng; vào dashboard bấm *Restore* là chạy lại.
- **Mailjet Free**: khoảng 200 email mỗi ngày.
- Backend chạy **một tiến trình** (lệnh khởi động trong `render.yaml`): AI giữ chỉ mục tìm kiếm và giới hạn số lần gọi mô hình mỗi ngày trong bộ nhớ. Đừng thêm `--workers`.
