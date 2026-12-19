# Tài liệu cho nhà phát triển

Phần giới thiệu sản phẩm nằm ở [README](../README.md). Trang này ghi cách chạy, cấu hình và các API.

**SkinRoutine**: build routine skincare từ sản phẩm có bán ở Việt Nam và chấm điểm theo làn da của người dùng.

- **Quiz da**: loại da, độ nhạy cảm, mối lo, kinh nghiệm, ngân sách.
- **Công cụ build routine**: tìm sản phẩm (gõ không dấu vẫn tìm được), thêm vào buổi sáng/tối, sắp xếp thứ tự.
- **Chấm điểm động**: đổi một sản phẩm hay một mục trong profile, điểm tính lại ngay, kèm lý do và cảnh báo.
- **Tài khoản**: đăng ký bằng email (xác minh bằng mã 6 số gửi qua email) hoặc đăng nhập Google; profile và routine được lưu theo tài khoản, mở trên máy khác vẫn còn. Mọi trang trừ đăng nhập, quên và đặt lại mật khẩu đều cần đăng nhập; người chưa đăng nhập được chuyển về `/login`.
- **Trợ lý AI** (`/ai`): hỏi đáp có trích nguồn từ kho kiến thức (RAG) và lên khung routine bằng bộ giải OR-Tools CP-SAT; khung mở thẳng trong Routine builder qua `POST /frames`.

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
  app/user_products.py   Sản phẩm người dùng tự thêm (riêng từng tài khoản)
  app/label_reader.py    Đọc nhãn sản phẩm từ 2 ảnh qua OpenRouter
  app/data/products.seed.json   964 sản phẩm (sản phẩm chưa đủ INCI có verified=false)
  app/ai/                Trợ lý AI: RAG, bộ giải CP-SAT, tìm sản phẩm, router; dữ liệu trong ai/data/
  migrations/            Alembic
  tests/                 pytest
frontend/                Next.js 16 (App Router) + Tailwind CSS v4 + shadcn/ui
  app/                   Các trang: /, /login, /builder, /products, /ai, /account, /quiz...
  app/globals.css        Token màu (sáng/tối), font, tiện ích chung
  components/ui/         Component shadcn/ui (sinh bằng CLI, sửa được trực tiếp)
  components/            Component của app: Builder, ScoreLabel, RoutineColumn, WeekPlan...
  lib/                   Gọi API, đăng nhập, lịch skin cycling, tỉnh/thành, kiểu dữ liệu
docs/schema.md           Schema sản phẩm, hướng dẫn thu thập dữ liệu, contract với RAG
docs/deploy.md           Triển khai lên Vercel + Render + Supabase + Resend
docker-compose.yml       PostgreSQL 16
render.yaml              Cấu hình Render cho backend
```

## Chạy dự án

Cần Python 3.11+ và Node.js 20+. Không cần Docker: file `.env` mẫu dùng SQLite (database là một file trong `backend/`). Nếu không có `.env` và không đặt `DATABASE_URL`, backend sẽ tìm PostgreSQL ở `localhost:5432`.

Trình duyệt chỉ nói chuyện với frontend (cổng 3000); frontend chuyển tiếp mọi request `/api/*` sang backend (cổng 8000). Vì vậy không cần mở cổng 8000 ra ngoài và không phải cấu hình CORS.

### 1. Cấu hình một lần

Copy file mẫu thành `backend/.env` rồi điền giá trị (ví dụ `GOOGLE_CLIENT_ID`). File này không được đưa lên Git.

```bash
cp backend/.env.example backend/.env
```

Trên Windows PowerShell dùng `copy backend\.env.example backend\.env`. Biến môi trường đặt bằng `export` / `$env:` vẫn được ưu tiên hơn file `.env`.

### 2. Backend (terminal thứ nhất)

```bash
cd backend
```

```bash
python -m venv .venv
```

Kích hoạt môi trường: macOS, Linux, Codespaces dùng `source .venv/bin/activate`; Windows PowerShell dùng `.venv\Scripts\Activate.ps1`.

```bash
pip install -r requirements.txt
```

```bash
alembic upgrade head && python -m scripts.seed
```

```bash
uvicorn app.main:app --reload --port 8000
```

Lần sau chỉ cần kích hoạt `.venv` rồi chạy lệnh `uvicorn`. Sau khi kéo code mới có migration, chạy lại `alembic upgrade head`. Khi file `app/data/products.seed.json` thay đổi, chạy lại `python -m scripts.seed`: lệnh này cập nhật sản phẩm và xoá những sản phẩm đã bị bỏ khỏi file (thêm `--keep-missing` nếu không muốn xoá). Sản phẩm khách tự thêm không bị ảnh hưởng.

### 3. Frontend (terminal thứ hai)

```bash
cd frontend
```

```bash
npm install
```

```bash
npm run dev
```

Mở http://localhost:3000.

### Chạy trên GitHub Codespaces

Làm y như trên, không cần thêm gì. Sau khi chạy `npm run dev`, vào tab **PORTS**, bấm biểu tượng quả địa cầu ở dòng **3000** để mở app. Cổng 8000 để riêng tư cũng được.

Link trong email đặt lại mật khẩu tự dùng địa chỉ codespace. Với đăng nhập Google, thêm địa chỉ của cổng 3000 (dạng `https://<tên-codespace>-3000.app.github.dev`) vào "Authorized JavaScript origins" của OAuth client; xem địa chỉ bằng:

```bash
echo "https://${CODESPACE_NAME}-3000.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
```

### Dùng PostgreSQL thay SQLite

```bash
docker compose up -d db
```

Rồi trong `backend/.env` đặt `DATABASE_URL=postgresql+psycopg://skincare:skincare@localhost:5432/skincare` (hoặc chuỗi kết nối Supabase/Neon), và chạy lại `alembic upgrade head && python -m scripts.seed`.

### Backend ở máy khác

Frontend mặc định chuyển tiếp tới `http://127.0.0.1:8000`. Đổi bằng biến `BACKEND_URL` trong `frontend/.env.local` (xem `frontend/.env.example`), rồi khởi động lại frontend.

### Test

```bash
cd backend && pytest
```

```bash
cd frontend && npm run typecheck && npm run build
```

## Giao diện

- **Stack:** Tailwind CSS v4 + shadcn/ui (Radix, preset Nova), icon `lucide-react`, toast `sonner`. Font **Be Vietnam Pro** (chữ thường) và **Fraunces** (chữ có chân cho tiêu đề) cài qua `@fontsource` (không cần mạng lúc build).
- **Phong cách "Editorial Botanical Lab":** nền kem, chữ xanh rêu đậm, màu chính xanh rừng (cica); màu trạng thái (tốt / ổn / lưu ý / nguy cơ) chỉ dùng cho điểm và cảnh báo. Điểm nhấn duy nhất là `components/ScoreLabel.tsx`: bảng điểm trình bày như nhãn thành phần trên bao bì.
- **Đổi màu:** sửa các biến trong `:root` (và khối `:root[data-theme="dark"]`) ở `frontend/app/globals.css`. Chế độ tối theo tuỳ chọn giao diện trong Tài khoản (`system` / `light` / `dark`); `system` thì theo cài đặt máy.
- **Thêm component shadcn:** trong thư mục `frontend/`:

```bash
npx shadcn@latest add accordion
```

Component được chép vào `components/ui/` và sửa được như code của mình.

## Ngôn ngữ (Tiếng Việt / English)

Nút **VI / EN** trên thanh điều hướng (trong menu trên điện thoại, và trong Tài khoản → Tuỳ chọn) đổi ngôn ngữ ngay, không cần tải lại trang. Lựa chọn được lưu trong trình duyệt; mặc định là tiếng Việt.

- **Frontend:** chữ được viết ngay tại chỗ dùng, hai ngôn ngữ cạnh nhau: `t("Kho sản phẩm", "Products")` (`lib/i18n.tsx`, hook `useI18n()`). Hằng số đặt ngoài component dùng dạng `{ vi: "...", en: "..." }` và `pick(...)`.
- **Backend:** mọi request gửi kèm `Accept-Language: vi|en` (hoặc `?lang=en`). `LanguageMiddleware` (`app/i18n.py`) ghi lại ngôn ngữ, và code ở đâu cũng gọi được `T("tiếng Việt", "English")`. Nhãn trong `GET /meta`, lý do và cảnh báo khi chấm điểm, giải thích thành phần INCI, thông báo lỗi và email đặt lại mật khẩu đều trả về theo ngôn ngữ đó. Điểm số không phụ thuộc ngôn ngữ.
- Tên sản phẩm, thương hiệu và tên tỉnh/thành giữ nguyên như trên bao bì.

Thêm câu mới: viết cả hai ngôn ngữ ở cùng một chỗ. `tests/test_i18n.py` kiểm tra kết quả chấm điểm và giải thích thành phần bằng tiếng Anh không còn sót chữ tiếng Việt.

## Kho sản phẩm

`GET /products` lọc và phân trang sản phẩm. Các tham số có thể lặp lại để chọn nhiều giá trị (`?category=serum&category=toner`):

| Tham số | Ý nghĩa |
| --- | --- |
| `q` | Tìm theo tên, thương hiệu, thành phần (không cần dấu) |
| `category`, `brand` | Loại sản phẩm, thương hiệu (lặp lại được) |
| `skin_type` | Hợp loại da này (sản phẩm không ghi loại da được coi là hợp mọi da) |
| `concern` | Mỗi vấn đề da được chọn phải có ít nhất một hoạt chất xử lý |
| `active` | Phải chứa tất cả các nhóm hoạt chất được chọn |
| `exclude` | Không chứa: `fragrance`, `drying_alcohol`, `essential_oil`, `comedogenic`, `harsh_surfactant` |
| `min_price`, `max_price` | Khoảng giá (VND) |
| `sort` | `name`, `price_asc`, `price_desc` |
| `limit`, `offset` | Phân trang; phản hồi có `total` |

`GET /products/{id}/ingredients` trả về sản phẩm kèm giải thích từng thành phần INCI: nhóm công dụng (cấp ẩm, làm mềm, màng lọc UV, bảo quản…), mô tả ngắn tiếng Việt, hoạt chất và mức kích ứng ước tính, các lưu ý (hương liệu, chất tạo mùi dễ dị ứng, cồn khô, tinh dầu, chất dễ bít tắc, chất tẩy rửa mạnh). Mô tả nằm trong `backend/app/ingredients.py`, thêm thành phần mới bằng cách thêm một dòng `E(...)`; phần nhận diện hoạt chất và lưu ý dùng chung `scoring/kb.py` với bộ chấm điểm. Bấm vào sản phẩm trong kho hoặc trong Routine builder sẽ mở thông tin này trong một cửa sổ nhỏ ngay trên trang (`components/catalog/ProductInci.tsx`).

`GET /products/facets` trả về số sản phẩm theo từng loại, thương hiệu, hoạt chất và khoảng giá để dựng bộ lọc. Trang `/products` giữ bộ lọc trên URL (chia sẻ link và nút Back đều đúng), có nút "Lọc theo hồ sơ da", và trên điện thoại bộ lọc mở trong một ngăn trượt.

`POST /products/for-me` là ô tìm kiếm trong Routine builder: gửi `{"profile": ...}` trong body, cùng `q`, `category`, `limit`, `offset` như trên. Sản phẩm hợp với làn da nhất đứng đầu, mỗi sản phẩm kèm `fit` (0-100, cùng con số "Độ hợp da" khi đã thêm vào routine), `fit_grade` và tối đa 3 lý do trong `fit_notes`. Trong builder, nút **Xếp theo: Hợp da nhất / Tên A–Z** đổi giữa hai cách xếp.

## Sản phẩm tự thêm

Không tìm thấy sản phẩm đang dùng, người dùng bấm **"Thêm sản phẩm của bạn"** (dưới ô tìm của Routine builder, ở đầu trang Kho sản phẩm, hoặc ở Tài khoản → Sản phẩm của tôi). Có hai cách:

- **Chụp 2 mặt sản phẩm**: AI đọc nhãn và điền sẵn tên, hãng, loại, dung tích, bảng thành phần; người dùng xem lại rồi mới lưu. Hiện **chỉ đọc nhãn tiếng Anh** (bảng INCI); nhãn chỉ có tiếng Hàn, Nhật, Trung... thì nhập tay. Ảnh được thu nhỏ trên trình duyệt, gửi cho AI rồi bỏ đi, không lưu lại.
- **Nhập tay**: dán bảng thành phần (cách nhau bằng dấu phẩy hoặc xuống dòng).

Sau khi lưu, sản phẩm hiện ở mục **"Sản phẩm của bạn"** trong ô tìm của Routine builder (bấm Sáng/Tối để thêm vào routine) và ở đầu trang Kho sản phẩm. Sản phẩm tự thêm chỉ người đó thấy (sửa hay xoá cũng chỉ ảnh hưởng tới người đó, không đổi kho chung), được chấm điểm và kiểm tra dị ứng giống hệt sản phẩm trong kho. Chi tiết API ở [`docs/schema.md`](schema.md#4-sản-phẩm-của-người-dùng).

### Bật tính năng đọc ảnh (OpenRouter)

1. Tạo key ở [openrouter.ai/keys](https://openrouter.ai/keys), **đặt hạn mức chi tiêu (credit limit)** cho key, và tắt tuỳ chọn cho phép dùng dữ liệu để huấn luyện trong cài đặt tài khoản OpenRouter.
2. Ghi key vào `OPENROUTER_API_KEY=` trong `backend/.env` (không commit file này), rồi khởi động lại `uvicorn`.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `OPENROUTER_API_KEY` | trống | Để trống thì tính năng tắt, người dùng vẫn nhập tay được |
| `LABEL_READER_MODEL` | `google/gemini-3.8-flash` | Model có thị giác trên OpenRouter (khoảng 0,005 USD mỗi lần đọc) |
| `LABEL_READS_PER_DAY` | `20` | Số lần đọc ảnh mỗi người trong 24 giờ |
| `LABEL_READS_GLOBAL_PER_DAY` | `200` | Trần cho cả hệ thống trong 24 giờ |

Test không bao giờ gọi API thật (`httpx.MockTransport`).

## Trợ lý AI

Trang `/ai` (`POST /ai/chat`) trả lời từ `backend/app/ai/`:

- **Kho kiến thức**: 20 tài liệu markdown trong `data/kb_docs/` (chia theo mục `##`) và hồ sơ 55 hoạt chất. Mọi câu trả lời kèm nguồn `[DOC-…]` / `[ACT-…]`; câu hỏi ngoài chăm sóc da bị từ chối thay vì bịa.
- **Tìm kiếm lai**: BM25 + n-gram ký tự (chạy offline, gõ không dấu vẫn tìm được), thêm embedding OpenRouter khi có key; trộn bằng Reciprocal Rank Fusion. Câu hỏi tiếng Anh được nối sang từ tiếng Việt của tài liệu.
- **Tìm sản phẩm**: câu nhắc tới một loại sản phẩm kèm giá, loại da hoặc từ hỏi chọn ("Toner cho da nhạy cảm", "Có kem dưỡng ẩm nào dưới 200k không?", "Recommend a sunscreen for oily skin") được tìm trong kho 964 sản phẩm, lọc theo hồ sơ da và dị ứng. Câu hỏi kiến thức về loại sản phẩm đó ("kem chống nắng bôi mấy lần", "vật lý và hóa học khác nhau thế nào") vẫn trả lời từ tài liệu. Mặt nạ chỉ được gợi ý khi người dùng hỏi mặt nạ; "tẩy tế bào chết" chỉ trả sản phẩm tẩy da chết. Nếu model viết một giá hay thương hiệu không có trong dữ liệu kho thì câu trả lời bị thay bằng bản dựng sẵn.
- **Lên routine**: mô tả làn da/mục tiêu (hoặc nói rõ "lên routine") thì bộ giải CP-SAT chọn hoạt chất và lịch skin cycling, kiểm 22 luật an toàn. Câu hỏi dạng "… là sao?", "how do I …" được trả lời từ tài liệu, không tự tạo routine. Tính năng này đang tạm đóng (`AI_ROUTINE_BUILDER_ENABLED=false`): khi đó `POST /ai/solve` trả 503, còn chat báo tạm đóng và đưa nút gợi ý sữa rửa mặt, kem dưỡng, kem chống nắng theo loại da người dùng đã nói.
- Hỏi "Niacinamide là gì?" trả hồ sơ hoạt chất bằng lời dễ hiểu (mức Dịu/Tiêu chuẩn/Mạnh, có hợp da mụn nấm không). Mục "Nguồn trích dẫn (PubMed)" của tài liệu chỉ đứng đầu khi người dùng hỏi về nguồn hay nghiên cứu.
- Mang thai/cho con bú, mụn nang, bệnh da nền: dừng và khuyên gặp bác sĩ. Câu phủ định ("mình không mang thai", "không phải mụn nang") không bị chặn; câu còn lưỡng lự ("không biết có phải mụn nang không") vẫn bị chặn.
- **Hỏi nối tiếp trong cùng cuộc trò chuyện** (`backend/app/ai/followup.py`): trình duyệt gửi kèm 10 tin nhắn gần nhất (và id các sản phẩm đã hiện), không lưu gì giữa các cuộc trò chuyện. Câu ngắn không có chủ đề riêng được hiểu theo câu trước:
  - "Vậy dùng chung với vitamin C được không?" ghép với hoạt chất nhắc ở tin trước (trừ hoạt chất người dùng nói là không dùng được); "Retinol là gì?" → "Dùng buổi sáng được không?" vẫn tìm tài liệu về retinol; "Tại sao KCN bị vón cục?" → "Khắc phục thế nào?" tìm theo câu hỏi trước.
  - Sau khi gợi ý sản phẩm: "Cái nào dưới 200k?", "Có loại nào không hương liệu không?" giữ loại sản phẩm và loại da; "Còn kem dưỡng thì sao?" đổi loại nhưng giữ loại da; "Cái thứ 2 có hợp da nhạy cảm không?" kiểm tra đúng sản phẩm thứ 2 đã hiện; "Rẻ hơn nữa" chỉ lấy sản phẩm rẻ hơn cái rẻ nhất đã hiện, kho không có thì nói rõ và đưa các lựa chọn rẻ nhất.
  - Loại da người dùng kể trước ("Da mình khô và nhạy cảm") được dùng cho lần tìm sản phẩm sau ("Gợi ý kem chống nắng").
- Câu hỏi về ăn uống, viên uống ("uống collagen", "cà phê") chỉ được trả lời từ đoạn tài liệu nói về chế độ ăn; không có thì từ chối, không trả hồ sơ hoạt chất bôi ngoài da.

Không có key OpenRouter thì trợ lý vẫn chạy: trả nguyên đoạn tài liệu phù hợp nhất. Có key thì model viết lại câu trả lời gọn hơn, chỉ từ các đoạn đã tìm được; trích dẫn nào không nằm trong các đoạn đó bị xoá.

Khi có key, thêm hai việc:

- **Router phân loại câu hỏi** (`backend/app/ai/llm_router.py`): câu rõ ràng vẫn đi theo luật (không tốn token). Chỉ câu khó mới hỏi một model nhỏ: hội thoại nhiều lượt, câu dài từ 16 từ, câu mơ hồ giữa lên routine / tìm sản phẩm / hỏi hoạt chất / lạc đề, và câu bị chặn y khoa nhưng có dấu hiệu giả định hoặc nói về người khác. Model lỗi hay quá thời gian thì quay về luật, và vẫn giữ chặn y khoa.
- **Câu hỏi chăm sóc da chưa có trong tài liệu** được trả lời ngắn từ kiến thức da liễu chung, cuối câu ghi rõ là không có nguồn đã kiểm chứng và không kèm trích dẫn. Câu không liên quan tới da vẫn bị từ chối.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `AI_CHAT_MODEL` | `google/gemini-3.8-flash` | Model viết câu trả lời |
| `AI_EMBEDDING_MODEL` | `google/gemini-embedding-001` | Để trống để chỉ dùng tìm kiếm offline. Lỗi embedding thì tự quay về offline và 10 phút sau mới thử lại (kể cả embedding của câu hỏi). Độ giống embedding chỉ được tính là bằng chứng khi câu hỏi có từ vựng chăm sóc da |
| `AI_ROUTER_MODEL` | `openai/gpt-6-luna` | Model nhỏ phân loại các câu khó; `off` hoặc để trống để chỉ dùng luật |
| `AI_RERANK_PROVIDER` | `auto` | Bộ xếp lại thứ tự đoạn tìm được: `auto` (Cohere, rồi Jina, rồi OpenRouter nếu `AI_RERANK_ENABLED=true`), `cohere`, `jina`, `openrouter`, `llm`, `off` |
| `COHERE_API_KEY`, `JINA_API_KEY` | trống | Key cho bộ xếp lại Cohere / Jina |
| `AI_RERANK_ENABLED` | `false` | Cho phép dùng OpenRouter để xếp lại khi `AI_RERANK_PROVIDER=auto` |
| `AI_ROUTINE_BUILDER_ENABLED` | `false` | Bật lại trợ lý tự lên routine (chat và `POST /ai/solve`) |
| `AI_CHAT_LLM_PER_DAY` | `500` | Số câu trả lời được gọi model trong 24 giờ cho cả hệ thống (API `/ai/chat` không cần đăng nhập); quá mức thì trả lời offline |
| `AI_ML_ADMIN_KEY` | trống | Bật API quản trị active learning (header `X-Admin-Key`); để trống thì các API này trả 503 |

Người dùng bấm 👍/👎 cho từng câu trả lời (`POST /ai/feedback`). API quản trị: `GET /ai/ml/queue` liệt kê các câu bị 👎 (đã che email, số điện thoại) kèm chẩn đoán nguyên nhân; `POST /ai/ml/overrides` duyệt một sửa đổi; `POST /ai/ml/auto-retrain` huấn luyện lại, chỉ nhận model mới khi kết quả trên tập kiểm tra tốt hơn. `GET /ai/ml/health` xem tình trạng các model. Lịch sử trò chuyện của từng tài khoản lưu ở `/me/ai-chats`.

Đánh giá chất lượng tìm kiếm: `cd backend && python tests/eval_rag_52.py` (bộ câu gốc, bộ câu diễn đạt khác + tiếng Anh, và câu lạc đề).

Đánh giá toàn bộ khung chat: `cd backend && python tests/eval_chat.py` chạy 171 ca qua `handle_chat` như trình duyệt gọi (câu không dấu, teencode, câu dài, tiếng Anh, an toàn y khoa, lạc đề, tìm sản phẩm có ràng buộc giá/loại da/thành phần, hội thoại nhiều lượt) và in tỉ lệ đạt từng nhóm, Hit@1/Hit@3/MRR của trích dẫn, tỉ lệ từ chối nhầm, chặn y khoa nhầm, cùng danh sách ca trượt. Ca nào gần trùng câu hỏi đã dùng để dựng index (`section_questions.json`) được liệt kê riêng và có chỉ số `pass_rate_no_leak` không tính chúng. `tests/test_eval_gate.py` (chạy cùng `pytest` và GitHub Actions) báo lỗi khi một chỉ số tụt quá 0,02 so với `tests/eval_baseline.json`; sau khi cải thiện có chủ đích thì chạy `python tests/eval_chat.py --update-baseline`. Ca vòng 1 đã được dùng để sửa lỗi nên không còn là câu "chưa thấy"; `fresh_pass_rate` chỉ chấm vòng 2 (viết sau đợt sửa, chưa chỉnh theo). Khi sửa theo một ca vòng 2 thì đánh dấu `tuned=True` và viết thêm vòng mới để vẫn có số đo khách quan.

## Tài khoản

- `POST /auth/register` tạo tài khoản chưa xác minh và gửi mã 6 số qua email (hiệu lực 10 phút, sai tối đa 5 lần); `POST /auth/verify-email` nhận mã và đăng nhập luôn; `POST /auth/resend-verification` gửi lại mã. Tài khoản chưa xác minh không đăng nhập được.
- `POST /auth/verify-email`, `POST /auth/login`, `POST /auth/google` trả về `token` và đặt cookie `skincare_session` (httpOnly, 30 ngày); gọi API bằng cookie đó hoặc header `Authorization: Bearer <token>`.
- `POST /auth/logout` thu hồi token; `GET /auth/me` trả về người dùng hiện tại.
- `POST /auth/change-password/request-code` gửi mã 6 số qua email (sau khi kiểm tra mật khẩu hiện tại, nếu có); `POST /auth/change-password` nhận mã và mật khẩu mới để đổi mật khẩu (hoặc đặt mật khẩu cho tài khoản chỉ có Google); các thiết bị khác bị đăng xuất.
- `POST /auth/forgot-password` gửi email có liên kết đặt lại (hiệu lực 30 phút, dùng một lần); `POST /auth/reset-password` đặt mật khẩu mới và đăng xuất mọi thiết bị.
- `GET /me/state`, `PUT /me/state` đọc và lưu profile + routine của người dùng.
- `PUT /me/avatar` (thân request là ảnh JPEG/PNG/WebP, tối đa 300KB), `DELETE /me/avatar`; ảnh được phục vụ ở `GET /avatars/{id}` (id ngẫu nhiên, đổi sau mỗi lần tải lên). Trình duyệt tự cắt vuông, thu về 256px và nén JPEG trước khi gửi, việc này cũng xoá thông tin vị trí GPS có trong ảnh chụp.
- `GET /me/info`, `PUT /me/info`: thông tin cá nhân.
- `PUT /me/profile` chỉ cập nhật hồ sơ da, giữ nguyên routine đã lưu (dùng ở trang Tài khoản và Quiz).
- `GET /me/sessions` liệt kê thiết bị đang đăng nhập (trình duyệt, hệ điều hành, lần hoạt động gần nhất; thiết bị hiện tại đứng đầu). `DELETE /me/sessions/{id}` đăng xuất một thiết bị, `POST /me/sessions/revoke-others` đăng xuất mọi thiết bị khác. `id` chỉ là 16 ký tự đầu của bản băm token, không dùng để đăng nhập được.
- `GET /me/preferences`, `PUT /me/preferences`: ngôn ngữ, giao diện (`system` / `light` / `dark`), giảm chuyển động, ô "Hôm nay dùng gì" ở trang chủ và email bảo mật. Trình duyệt áp dụng ngay (lưu trong localStorage) rồi đồng bộ lên tài khoản, nên thiết bị mới đăng nhập cũng nhận đúng lựa chọn.
- Khi đổi hoặc đặt lại mật khẩu, backend gửi email báo (tắt được ở Tài khoản → Bảo mật).
- `POST /me/delete` với `{confirm_email, password}` xoá tài khoản và mọi dữ liệu gắn với nó (hồ sơ, routine, ảnh, sản phẩm tự thêm, phiên đăng nhập). Tài khoản chỉ có Google không cần mật khẩu, chỉ cần nhập đúng email.

Có 12 migration (mới nhất là `0012_active_learning`). Sau khi kéo code mới, chạy `alembic upgrade head`.

Mật khẩu được mã hoá bằng scrypt (có salt riêng). Token đăng nhập và token đặt lại mật khẩu là chuỗi ngẫu nhiên, database chỉ lưu bản băm sha256. Khi đăng xuất, dữ liệu lưu trên trình duyệt cũng bị xoá.

### Gửi email đặt lại mật khẩu

Khi chưa cấu hình mail, backend **in liên kết (và mã xác minh) ra terminal** đang chạy `uvicorn` để bạn thử. Để gửi email thật, dùng một trong hai cách:

- **HTTP API** (dùng khi deploy, vì gói Free của Render chặn cổng SMTP): `RESEND_API_KEY` (được dùng trước nếu có), `BREVO_API_KEY`, hoặc `MAILJET_API_KEY` + `MAILJET_SECRET_KEY`. `SMTP_FROM` phải là địa chỉ đã xác minh ở dịch vụ đó. Xem [`docs/deploy.md`](deploy.md).
- **SMTP** (chạy trên máy): điền các biến sau vào `backend/.env`:

| Biến | Ví dụ |
|---|---|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | địa chỉ gửi |
| `SMTP_PASSWORD` | mật khẩu ứng dụng (Gmail: App Password) |
| `SMTP_FROM` | `SkinRoutine <no-reply@ten-mien.vn>` |
| `FRONTEND_URL` | địa chỉ frontend; để trống thì dùng `http://localhost:3000`, hoặc địa chỉ codespace khi chạy trên Codespaces |

### Đăng nhập bằng Google

1. Vào Google Cloud Console → APIs & Services → Credentials → Create credentials → OAuth client ID, chọn loại **Web application**.
2. Ở "Authorized JavaScript origins" thêm `http://localhost:3000`, địa chỉ codespace nếu dùng Codespaces, và tên miền thật khi triển khai.
3. Ghi Client ID nhận được vào dòng `GOOGLE_CLIENT_ID=` trong `backend/.env`, rồi khởi động lại `uvicorn`. Frontend tự lấy Client ID qua `GET /auth/config`, không cần cấu hình thêm.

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

### Dị ứng và thành phần cần tránh

Hồ sơ da có thêm mục "Dị ứng và thành phần cần tránh" (quiz, Tài khoản → Hồ sơ da, nút "Sửa" trên thanh hồ sơ trong builder):

- `avoid_fragrance`: hương liệu (như trước).
- `allergens`: nhóm chất dễ gây dị ứng: tinh dầu, cồn khô, paraben, MI/MCI, chất giải phóng formaldehyde, lanolin, propylene glycol, cocamidopropyl betaine, sulfate tạo bọt, màng lọc UV hoá học (`app/scoring/allergens.py`).
- `avoid_actives`: hoạt chất da bị kích ứng (retinoid, AHA, niacinamide, ...).
- `avoid_ingredients`: tên thành phần tự nhập, khớp một phần tên INCI ("paraben" khớp Methylparaben). Tối đa 30, mỗi tên ít nhất 3 ký tự.

Sản phẩm chứa thứ trong danh sách bị trừ 50 điểm "Độ hợp da" và tạo cảnh báo **Nguy cơ** (`allergen`) kèm gợi ý một chạm "Bỏ khỏi routine" (`Fix.remove`). Vì là cảnh báo nguy cơ, tổng điểm routine bị kéo về khoảng 50–69. Kho sản phẩm lọc được bằng `allergen`, `avoid_active`, `avoid_ingredient` (nút "Lọc theo hồ sơ da" tự điền), và `GET /products/{id}/ingredients` nhận cùng các tham số đó để đánh dấu đỏ thành phần khớp. Hồ sơ cũ không có các trường này vẫn đọc được bình thường.

Danh sách chỉ dò theo tên thành phần, không thay cho xét nghiệm dị ứng; giao diện nhắc người dùng hỏi bác sĩ da liễu nếu từng bị dị ứng nặng.

### Xung đột hoạt chất và skin cycling

Buổi tối có thể đặt lịch theo tuần: `routine.pm_days` ghi mỗi sản phẩm dùng vào tối nào (0 = T2 … 6 = CN; không ghi = mọi tối). Điểm được chấm cho buổi sáng và cho từng nhóm tối giống nhau, nên xung đột chỉ tính khi hai chất thật sự dùng chung một tối.

- Mỗi xung đột (retinoid + AHA/BHA/BPO, vitamin C + acid, trùng hoạt chất mạnh...) kèm gợi ý `fix`: tách hai sản phẩm sang các tối khác nhau, hoặc chuyển sản phẩm từ sáng sang tối. Trong builder, sản phẩm xung đột được viền màu và có nút áp dụng gợi ý.
- Số tối dùng hoạt chất mạnh mỗi tuần được so với mức hợp với da (người mới 3, đã có kinh nghiệm 5, quen dùng 7; trừ 1 hoặc 2 nếu da nhạy cảm). Vượt mức thì có cảnh báo và gợi ý lịch skin cycling.
- Builder có nút "Lịch theo ngày" để chọn ngày cho từng sản phẩm, mẫu skin cycling 4 đêm (tẩy da chết T2, T6; retinoid T3, T7; còn lại phục hồi) và bảng lịch tuần.

Các ngưỡng và điểm số là quy ước heuristic của nhóm (xem `kb.py`, `rules.py`, `scorer.py`), không phải chỉ định y khoa. Muốn thêm quy tắc mới, thêm dữ liệu vào `rules.py` hoặc `kb.py` kèm test trong `tests/test_scorer.py`.
