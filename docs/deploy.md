# Deploy SkinRoutine

| Phần | Dịch vụ | Gói |
|---|---|---|
| Frontend (Next.js, thư mục `frontend/`) | Vercel | Hobby (miễn phí) |
| Backend (FastAPI, thư mục `backend/`) | Render, cấu hình sẵn trong `render.yaml` | Free |
| Database (PostgreSQL) | Supabase | Free |
| Email (mã xác minh, đặt lại mật khẩu) | Resend, gửi qua HTTP API, cần tên miền riêng | Free (100 email/ngày, 3.000/tháng) |

Deploy từ nhánh `main`. Làm theo đúng thứ tự dưới đây, vì bước sau cần địa chỉ của bước trước.

Trình duyệt chỉ nói chuyện với Vercel. Vercel chuyển mọi request `/api/*` sang backend trên Render, nên không phải cấu hình CORS hay cookie khác domain.

## 1. Supabase (database)

1. Tạo project mới, chọn region **Southeast Asia (Singapore)**. Lưu lại mật khẩu database.
2. Bấm **Connect** ở đầu trang project, chọn **Session pooler** và copy chuỗi kết nối, dạng:
   `postgresql://postgres.<mã project>:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres`
3. Thay `[YOUR-PASSWORD]` bằng mật khẩu thật. Nếu mật khẩu có ký tự đặc biệt (`@ : / # ?`…), mã hóa chúng (ví dụ `@` thành `%40`), hoặc đặt lại mật khẩu chỉ gồm chữ và số.

Phải dùng **Session pooler**, không dùng *Direct connection*: kết nối trực tiếp của Supabase chỉ có IPv6, mà Render không gọi ra IPv6 được.

Không cần tạo bảng bằng tay: backend tự chạy migration và nạp danh mục sản phẩm mỗi lần khởi động.

## 2. Resend (email)

Cần một tên miền riêng (ví dụ `skinroutine.id.vn`). Không có tên miền, Resend chỉ gửi được tới email của chính chủ tài khoản.

1. Đăng ký tài khoản Resend.
2. **Domains → Add Domain**: nhập tên miền. Nên chọn region gần Việt Nam nếu được hỏi.
3. Resend hiện vài bản ghi DNS (`TXT` cho SPF và DKIM, `MX` cho tên miền phụ `send`). Vào trang **Quản lý DNS** ở nơi mua tên miền, thêm từng bản ghi với đúng **Type, Name (Host), Value** như Resend ghi.
   - Ô Name: nếu Resend ghi `send` hay `resend._domainkey` thì nhập y vậy. Nhiều trang DNS tự thêm tên miền phía sau; đừng nhập cả tên miền nếu trang đã tự thêm.
   - Bản ghi `MX` có ô Priority: nhập số Resend ghi (thường là 10).
4. Quay lại Resend bấm **Verify**. Thường xong trong vài phút đến vài giờ; trạng thái chuyển **Verified** là được.
5. **API Keys → Create API Key**, quyền **Sending access**. Copy key (bắt đầu bằng `re_`); key chỉ hiện một lần.

Không dùng Gmail SMTP: gói Free của Render chặn các cổng SMTP (25, 465, 587), mail sẽ không đi. Resend gửi qua HTTPS nên không bị chặn.

Code cũng hỗ trợ Brevo (`BREVO_API_KEY`) và Mailjet (`MAILJET_API_KEY` + `MAILJET_SECRET_KEY`); Resend được dùng trước nếu có key.

## 3. Render (backend)

1. **New → Blueprint**, chọn repo này. Render đọc `render.yaml` và tạo service `skinroutine-api` (nhánh `main`, thư mục `backend`, region Singapore).
2. Điền các biến Render hỏi:

   | Biến | Giá trị |
   |---|---|
   | `DATABASE_URL` | Chuỗi Session pooler ở bước 1 |
   | `RESEND_API_KEY` | Key ở bước 2 |
   | `SMTP_FROM` | `SkinRoutine <no-reply@tên-miền-của-bạn>` (phải đúng tên miền đã Verified trong Resend) |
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

Nếu không nhận được mail: Render → **Logs**, tìm dòng `Resend refused email`. Resend ghi rõ lý do, thường là tên miền chưa Verified, `SMTP_FROM` khác tên miền, hoặc key sai.

## Lưu ý khi dùng gói miễn phí

- **Render Free ngủ** sau khoảng 15 phút không có request; lần mở đầu tiên sau đó phải chờ khoảng 1 phút. Trước khi demo, mở trang vài phút trước.
- **Supabase Free tạm dừng project** nếu lâu không dùng; vào dashboard bấm *Restore* là chạy lại.
- **Resend Free**: 100 email mỗi ngày, 3.000 mỗi tháng.
- Backend chạy **một tiến trình** (lệnh khởi động trong `render.yaml`): AI giữ chỉ mục tìm kiếm và giới hạn số lần gọi mô hình mỗi ngày trong bộ nhớ. Đừng thêm `--workers`.
