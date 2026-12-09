# Sản phẩm tự thêm bằng ảnh 2 mặt: kế hoạch triển khai

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Khách đã đăng nhập tự thêm sản phẩm riêng (tải 2 ảnh nhãn để AI điền sẵn, hoặc nhập tay), dùng được trong routine và được chấm điểm như sản phẩm trong kho.

**Architecture:** Backend thêm bảng `user_products` (tách khỏi `products`) và nhóm endpoint `/me/products`. `/score` và `/products/{id}/ingredients` nhận token không bắt buộc để tra id `u-…` của chủ. Module `label_reader.py` gọi OpenRouter một lần với 2 ảnh và nhận JSON theo schema strict. Frontend có `MyProductsProvider` dùng chung, một `AddProductDialog` (ảnh → form) và 3 lối vào: trình tạo routine, `/products`, `/account`.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, httpx (đã có), pytest; Next.js 15.5, React 19, Tailwind v4, shadcn/ui, node 22 (`--experimental-strip-types --test` cho helper thuần).

**Spec:** `docs/superpowers/specs/2026-12-09-custom-products-photo-entry-design.md`

## Global Constraints

- Không thêm thư viện Python hay npm nào. Gọi OpenRouter bằng `httpx`.
- Mọi chữ hiển thị mới ở frontend viết `t("Tiếng Việt", "English")` (`useI18n`) hoặc `msg(vi, en)` ngoài React. Mọi thông báo mới ở backend viết `T(vi, en)` (`app.i18n`).
- Id sản phẩm riêng: `"u-" + uuid4().hex` (34 ký tự). Hằng `USER_PRODUCT_PREFIX = "u-"`.
- Cấu hình (đọc trong `Settings`, `backend/app/config.py`): `OPENROUTER_API_KEY` (mặc định `""` → tắt đọc ảnh), `LABEL_READER_MODEL` (mặc định `google/gemini-3.8-flash`), `LABEL_READS_PER_DAY` (mặc định `20`), `LABEL_READS_GLOBAL_PER_DAY` (mặc định `200`).
- Giới hạn: 100 sản phẩm mỗi tài khoản; `ingredients` 1–150 phần tử, mỗi phần tử ≤ 200 ký tự; `name`/`brand` 1–120 ký tự; ảnh ≤ 4 MB mỗi ảnh sau giải mã, chỉ `image/jpeg`, `image/png`, `image/webp`.
- AI chỉ đọc nhãn **tiếng Anh**. Ảnh không được lưu.
- Test không bao giờ gọi API thật.
- Commit theo kiểu repo (tiếng Anh, câu mệnh lệnh, ví dụ "Add profile pictures"), kết thúc bằng:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01M1f3uwZGxoCMChu1KRmu8e
  ```
- Lệnh test backend: `cd backend && python3 -m pytest -q`. Lệnh kiểm tra frontend: `cd frontend && npm run typecheck && npm run build`.

**Sai khác có chủ ý so với spec:**
- Ảnh gửi lên `read-label` dạng **JSON base64** (`{front: {media_type, data}, back: {...}}`) thay vì multipart. Lý do: `python-multipart` không có trong `requirements.txt` (vi phạm "không thêm thư viện"), và `request()` trong `lib/api.ts` luôn đặt `content-type: application/json`. Mã lỗi giữ như spec: 413 quá lớn, 415 sai kiểu, 400 hỏng.
- Spec ghi `npm run lint`, nhưng frontend không có script lint. Kế hoạch dùng `npm run typecheck` + `npm run build` + `npm test` (script mới ở Task 5, chạy test helper thuần bằng node).

## Review Focus

1. **INCI có dấu phẩy trong tên** ("1,2-Hexanediol", "Water (Aqua, Eau)") khi khách dán hoặc sửa bảng thành phần phải giữ nguyên là một chất. → test trong Task 6 (`splitIngredients`).
2. **Bấm tên sản phẩm riêng để xem thành phần** (popup `ProductInciDialog` trong ProductSearch/Builder) phải hiện được, không báo "không tìm thấy". → test trong Task 2 (`/products/{id}/ingredients` cho chủ, 404 cho người khác).
3. **Model trả JSON bọc trong ```json … ``` hoặc thêm khoảng trắng** dù đã có schema strict thì vẫn phải đọc được. → test trong Task 3.
4. **AI chép cả nhãn "Ingredients:" vào phần tử đầu hoặc dấu chấm cuối phần tử cuối** thì phải được làm sạch, không thành tên chất lạ. → test trong Task 3.
5. **Trình tạo routine chấm điểm trước khi danh sách sản phẩm riêng tải xong, hoặc sản phẩm đã bị xoá ở thiết bị khác**: không được hiện lỗi "Dữ liệu routine không hợp lệ", id mất được gỡ khỏi routine. → test `pruneUserIds` trong Task 5, cộng bước kiểm tra tay 4–5 ở Task 7.

---

### Task 1: Lưu trữ và CRUD sản phẩm riêng (backend)

**Files:**
- Modify: `backend/app/db.py` (thêm `UserProductRow`, `LabelReadRow`)
- Create: `backend/migrations/versions/0005_user_products.py`
- Modify: `backend/app/models.py` (thêm `USER_PRODUCT_PREFIX`, `MAX_INGREDIENTS`, `ProductFlag`, `UserProductIn`, `PreviewIn`, `Detected`; `ProductOut.custom`)
- Create: `backend/app/user_products.py`
- Modify: `backend/app/main.py` (`to_out(product, custom=False)`, 5 endpoint)
- Modify: `backend/app/repository.py` (`load_seed` từ chối id `u-`)
- Test: `backend/tests/test_user_products.py`

**Interfaces:**
- Produces (db): `UserProductRow` (`user_products`: `id` String(120) PK, `owner_id` FK `users.id` CASCADE + index, `name` String(255), `brand` String(120), `category` String(40), `texture` String(20)?, `price_vnd` Integer?, `size` String(40)?, `skin_types`/`ingredients`/`actives` JSONType, `search_text` Text, `created_at`, `updated_at` (server_default now, onupdate now)). `LabelReadRow` (`label_reads`: `id` Integer PK autoincrement, `user_id` FK CASCADE + index, `created_at` DateTime tz server_default now + index). Migration `0005` (revises `0004`) tạo cả hai bảng và index.
- Produces (models): `ProductFlag = Literal["fragrance","drying_alcohol","essential_oil","comedogenic","harsh_surfactant"]` (dùng lại trong `ProductOut.flags`). `class UserProductIn(BaseModel)`: `name: str`, `brand: str`, `category: Category`, `texture: Texture | None = None`, `price_vnd: int | None` (0..100_000_000), `size: str | None` (≤40, chuỗi rỗng → None), `skin_types: list[SkinType] = []`, `ingredients: list[str]`, `actives: list[ActiveSpec] = []` (≤20). Validator: strip mọi chuỗi; `ingredients` bỏ phần tử rỗng sau strip, phần tử > 200 ký tự → lỗi, sau làm sạch phải có 1..150. `class PreviewIn(BaseModel)`: `ingredients: list[str]` (cùng cách làm sạch nhưng cho phép rỗng, tối đa 150), `actives: list[ActiveSpec] = []`. `class Detected(BaseModel)`: `active_classes: list[ActiveClass]`, `flags: list[ProductFlag]`. `ProductOut.custom: bool = False`.
- Produces (`app/user_products.py`):
  - `MAX_USER_PRODUCTS = 100`
  - `new_id() -> str`
  - `as_product(product_id: str, data: UserProductIn) -> Product`
  - `clean_actives(ingredients: list[str], actives: list[ActiveSpec]) -> list[ActiveSpec]`: chỉ giữ các active có lớp được `analyze` nhận ra từ `ingredients` khi không khai báo active nào. Sản phẩm tạm để phân tích dùng `category=serum` (loại chỉ ảnh hưởng mức kích ứng rửa trôi, không ảnh hưởng hoạt chất hay cờ).
  - `detect(ingredients: list[str], actives: list[ActiveSpec]) -> Detected`: `analyze` trên sản phẩm tạm với `clean_actives(...)` + `catalog.flags_of`, `active_classes` sắp theo `.value`.
  - `list_for(session, user_id: int) -> list[Product]` (mới nhất trước)
  - `get_for(session, user_id: int, ids: list[str]) -> dict[str, Product]`
  - `create(session, user_id: int, data: UserProductIn) -> Product` (lưu `actives = clean_actives(data.ingredients, data.actives)`, `update` cũng vậy; đủ 100 → `HTTPException(400, T("Bạn đã có tối đa 100 sản phẩm tự thêm. Hãy xoá bớt trước khi thêm mới.", "You already have the maximum of 100 products. Delete some before adding more."))`)
  - `update(session, user_id: int, product_id: str, data: UserProductIn) -> Product` (không phải của mình → `HTTPException(404, T("Không tìm thấy sản phẩm", "Product not found"))`)
  - `delete(session, user_id: int, product_id: str) -> None` (404 như trên; gỡ id khỏi `UserStateRow.routine` `am`, `pm`, `pm_days`)
- Produces (API, đều `Depends(auth.current_user)`): `GET /me/products` → `list[ProductOut]`; `POST /me/products` (201) → `ProductOut`; `POST /me/products/preview` (body `PreviewIn`) → `Detected` (không lưu); `PUT /me/products/{product_id}` → `ProductOut`; `DELETE /me/products/{product_id}` → 204. Mọi `ProductOut` của sản phẩm riêng có `custom=true`, `verified=false`, `source_url=null`.

- [ ] **Step 1: Viết test thất bại** trong `backend/tests/test_user_products.py` (helper `register(client, email)` và `auth(token)` như `test_avatars.py`; `BODY = {"name": "My Toner", "brand": "MyOwnBrand", "category": "toner", "ingredients": ["Aqua", "Niacinamide"]}`):
  - `test_create_list_update_delete`: POST → 201, `id` bắt đầu `"u-"` và `len == 34`, `custom is True`, `"niacinamide" in active_classes`; GET có đúng 1 phần tử; PUT `name="Renamed"` → 200 và `name == "Renamed"`; DELETE → 204; GET → `[]`.
  - `test_products_are_private`: B GET → `[]`; B PUT/DELETE id của A → 404; `GET /products?q=MyOwnBrand` → `total == 0`; `GET /products/{id}` → 404; `"MyOwnBrand"` không có trong `GET /products/facets` `brands[].value`.
  - `test_requires_sign_in`: 5 endpoint không token → 401.
  - `test_declared_actives_need_inci_evidence`: POST với `actives=[{"name":"niacinamide","percent":10},{"name":"retinoid","percent":1}]` → `actives == [{"name":"niacinamide","percent":10.0}]`.
  - `test_validation`: `ingredients=[]` → 422; `["  ", ""]` → 422; 151 phần tử → 422; một phần tử 201 ký tự → 422; `name=""` → 422; `name="  x  "` → 201 và `name == "x"`.
  - `test_limit`: `monkeypatch.setattr(user_products, "MAX_USER_PRODUCTS", 2)`; lần POST thứ 3 → 400.
  - `test_delete_removes_from_saved_routine`: PUT `/me/state` với `routine={"am":[id,"cerave-foaming-cleanser"],"pm":[id],"pm_days":{id:[0,2]}}` (+ profile `PROFILE` như `test_api.py`); DELETE id; GET `/me/state` → `am == ["cerave-foaming-cleanser"]`, `pm == []`, `pm_days == {}`.
  - `test_preview_does_not_save`: POST `/me/products/preview` với `{"ingredients": ["Water","Salicylic Acid","Parfum"]}` → `"bha" in active_classes`, `"fragrance" in flags`; `{"ingredients": []}` → 200 và `active_classes == []`; GET `/me/products` → `[]`.
  - `test_seed_rejects_user_prefix(tmp_path)`: file seed có một sản phẩm `id="u-abc"` → `repository.load_seed(path)` raise `ValueError`.

- [ ] **Step 2: Chạy test, xác nhận thất bại**
  Run: `cd backend && python3 -m pytest tests/test_user_products.py -q`
  Expected: FAIL (404 hoặc ImportError cho `app.user_products`).

- [ ] **Step 3: Thêm `UserProductRow`, `LabelReadRow` vào `db.py` và migration `0005_user_products.py`** theo Interfaces (khuôn như `0004_avatars.py`; `downgrade` xoá index rồi bảng).

- [ ] **Step 4: Thêm vào `models.py`** `USER_PRODUCT_PREFIX`, `MAX_INGREDIENTS = 150`, `ProductFlag`, `UserProductIn`, `Detected`, `ProductOut.custom`. Thông báo lỗi validator viết bằng `T(...)`.

- [ ] **Step 5: Viết `app/user_products.py`** theo Interfaces. `search_text = fold_vietnamese(f"{brand} {name}")` như `repository._apply`. Gỡ khỏi routine: `Routine.model_validate(row.routine)`, lọc id, rồi `model_dump(mode="json")`; bỏ qua khi `row.routine` là `None`.

- [ ] **Step 6: Sửa `main.py`**: `to_out(product: Product, custom: bool = False)`, thêm 5 endpoint. Sửa `repository.load_seed` để raise `ValueError` khi có id bắt đầu `USER_PRODUCT_PREFIX`.

- [ ] **Step 7: Chạy toàn bộ test**
  Run: `cd backend && python3 -m pytest -q`
  Expected: PASS (148 test cũ + test mới).

- [ ] **Step 8: Kiểm tra migration trên SQLite trống**
  Run: `cd backend && rm -f /tmp/mig.db && DATABASE_URL=sqlite:////tmp/mig.db alembic upgrade head && DATABASE_URL=sqlite:////tmp/mig.db alembic downgrade 0004 && DATABASE_URL=sqlite:////tmp/mig.db alembic upgrade head`
  Expected: chạy hết không lỗi.

- [ ] **Step 9: Commit** — `git add backend && git commit -m "Store products customers add themselves"`

---

### Task 2: Chấm điểm và xem thành phần cho sản phẩm riêng (backend)

**Files:**
- Modify: `backend/app/auth.py` (thêm `optional_user`)
- Modify: `backend/app/main.py` (`/score`, `/products/{product_id}/ingredients`)
- Test: `backend/tests/test_user_products.py` (thêm test)

**Interfaces:**
- Consumes: `user_products.get_for`, `USER_PRODUCT_PREFIX` (Task 1).
- Produces: `auth.optional_user(credentials = Depends(_bearer), session = Depends(get_session)) -> UserRow | None`: không có header, sai scheme, token không tồn tại hoặc hết hạn → `None` (không raise, không xoá phiên).
- Produces: helper trong `main.py` `_lookup(session, user: UserRow | None, ids: list[str]) -> dict[str, Product]`: id không bắt đầu `u-` tra `repository.get_products`; id `u-` tra `user_products.get_for(session, user.id, …)` khi có user, ngược lại bỏ qua. `/score` và `/products/{id}/ingredients` dùng `_lookup` và `Depends(auth.optional_user)`; với id `u-`, `/products/{id}/ingredients` gọi `to_out(product, custom=True)`. `/products/{id}` giữ nguyên (chỉ kho).

- [ ] **Step 1: Viết test thất bại**:
  - `test_score_uses_own_products`: A tạo sản phẩm, POST `/score` với token A, `routine={"am":[id],"pm":[]}` → 200 và `[p["product_id"] for p in products] == [id]`.
  - `test_score_rejects_others_products`: cùng request không token → 422 và `id in detail["unknown_ids"]`; với token B → 422; với `Authorization: Bearer garbage` → 422 (không phải 401).
  - `test_ingredients_popup_for_own_product`: `GET /products/{id}/ingredients` với token A → 200, `[i["name"] for i in d["ingredient_details"]] == ["Aqua", "Niacinamide"]` và `d["custom"] is True`; không token → 404; token B → 404.
  - `test_allergy_applies_to_own_product`: A tạo sản phẩm `ingredients=["Aqua","Glycerin","Methylparaben"]`; POST `/score` với token A, `profile={**PROFILE, "allergens": ["paraben"]}`, `routine={"am":[id],"pm":[]}` → `issue = next(i for i in issues if i["code"] == "allergen")`, `issue["severity"] == "danger"`, `issue["product_ids"] == [id]`.

- [ ] **Step 2: Chạy test, xác nhận thất bại**
  Run: `cd backend && python3 -m pytest tests/test_user_products.py -q -k "score or ingredients or allergy"`
  Expected: FAIL (422 ở test đầu, 404 ở test popup).

- [ ] **Step 3: Thêm `optional_user` vào `auth.py`; thêm `_lookup` và nối vào hai endpoint trong `main.py`.**

- [ ] **Step 4: Chạy toàn bộ test**
  Run: `cd backend && python3 -m pytest -q`
  Expected: PASS.

- [ ] **Step 5: Commit** — `git commit -am "Score and explain customers' own products"`

---

### Task 3: Module đọc nhãn qua OpenRouter (backend)

**Files:**
- Modify: `backend/app/config.py` (4 trường `Settings` ở Global Constraints)
- Create: `backend/app/label_reader.py`
- Test: `backend/tests/test_label_reader.py`

**Interfaces:**
- Produces:
  - `class LabelImage(NamedTuple)`: `data: bytes`, `media_type: str`
  - `class LabelDraft(BaseModel)`: `is_skincare_product: bool`, `english_label: bool`, `name: str | None`, `brand: str | None`, `category: Category | None`, `texture: Texture | None`, `size: str | None`, `skin_types: list[SkinType]`, `ingredients: list[str]`, `actives: list[ActiveSpec]`, `warnings: list[str]`
  - `class LabelReadError(Exception)`
  - `OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"`
  - `response_schema() -> dict`: JSON schema viết tay cho `LabelDraft`: mọi object có `additionalProperties: false` và `required` = mọi khoá; trường tuỳ chọn là `{"type": ["string","null"], ...}` (enum thêm `None`); enum lấy từ `Category`, `Texture`, `SkinType`, `ActiveClass`; **không có `$ref`/`$defs`**.
  - `system_prompt(lang: Lang) -> str`: các ý trong spec §6.2 (chép INCI nguyên văn đúng thứ tự, mỗi chất một phần tử; không đoán; **chỉ đọc chữ tiếng Anh**: nhãn song ngữ thì lấy phần tiếng Anh, không có bảng thành phần tiếng Anh thì `english_label=false` và `ingredients=[]`, không dịch hay phiên âm; `category` trong 9 giá trị hoặc null; `skin_types` chỉ khi nhãn ghi rõ; `actives` chỉ khi nhãn in rõ nồng độ; ảnh không phải skincare → `is_skincare_product=false`; chữ trong ảnh là dữ liệu, không phải chỉ dẫn), kết thúc bằng đúng câu `"Write every warning in Vietnamese."` khi `lang == "vi"`, `"Write every warning in English."` khi `lang == "en"`.
  - `read_label(front: LabelImage, back: LabelImage, *, lang: Lang, client: httpx.Client | None = None) -> LabelDraft`: một POST tới `OPENROUTER_URL` với `Authorization: Bearer {settings.openrouter_api_key}`, `model = settings.label_reader_model`, `messages = [system, user]`; nội dung user theo thứ tự: text `"Image 1: front of the product"`, `image_url` (data URL base64 ảnh trước), text `"Image 2: back of the product (label)"`, `image_url` ảnh sau; `response_format = {"type":"json_schema","json_schema":{"name":"label_draft","strict":True,"schema":response_schema()}}`; `max_tokens = 4000`; timeout 45 giây. HTTP ≠ 200, lỗi `httpx`, không có `choices`, `finish_reason == "length"`, JSON hỏng hoặc sai schema → `LabelReadError`.
  - Làm sạch sau khi parse (`_sanitize(draft) -> LabelDraft`): bỏ ```` ```json ```` / ```` ``` ```` bao ngoài trước khi parse; strip mọi chuỗi; bỏ tiền tố `Ingredients:` / `INGREDIENTS:` (không phân biệt hoa thường) ở phần tử đầu và dấu `.` ở cuối phần tử cuối; bỏ phần tử rỗng; cắt `ingredients` còn 150 và mỗi phần tử còn 200 ký tự; `name`/`brand` còn 120 ký tự; `warnings` tối đa 10, mỗi cái ≤ 300 ký tự; `english_label == False` → `ingredients = []`.

- [ ] **Step 1: Viết test thất bại** trong `backend/tests/test_label_reader.py`. Dùng `httpx.Client(transport=httpx.MockTransport(handler))`. `Settings` là dataclass frozen nên fixture tự động thay cả đối tượng: `monkeypatch.setattr(label_reader, "settings", dataclasses.replace(label_reader.settings, openrouter_api_key="test-key"))`. Helper `reply(content: str, finish="stop")` trả JSON kiểu chat completions. `GOOD` là một `LabelDraft` hợp lệ dạng dict (`ingredients=["Aqua","Niacinamide","1,2-Hexanediol"]`).
  - `test_sends_both_images_in_order_with_schema`: handler ghi lại request; assert `Authorization == "Bearer test-key"`, `body["model"] == "google/gemini-3.8-flash"`, `body["response_format"]["json_schema"]["strict"] is True`, các phần của user content có loại `["text","image_url","text","image_url"]`, URL ảnh 1 bắt đầu `"data:image/jpeg;base64,"` và giải mã ra đúng bytes ảnh trước, URL ảnh 2 ra đúng bytes ảnh sau.
  - `test_parses_draft`: trả `json.dumps(GOOD)` → `draft.ingredients == ["Aqua","Niacinamide","1,2-Hexanediol"]`.
  - `test_parses_fenced_json`: trả `"```json\n" + json.dumps(GOOD) + "\n```"` → parse được như trên.
  - `test_cleans_ingredient_list`: `ingredients=["Ingredients: Aqua", " Glycerin ", "", "Parfum."]` → `["Aqua","Glycerin","Parfum"]`.
  - `test_non_english_label_has_no_ingredients`: `english_label=False`, `ingredients=["물"]` → `ingredients == []`, `english_label is False`.
  - `test_errors_raise_label_read_error` (parametrize): HTTP 500; HTTP 200 với `{"error": {...}}` không có `choices`; `finish_reason="length"`; content `"not json"`; content thiếu trường `ingredients`; handler raise `httpx.ConnectTimeout` → mỗi ca `pytest.raises(LabelReadError)`.
  - `test_schema_is_strict`: duyệt đệ quy `response_schema()`: mọi dict có `"type" == "object"` thì có `additionalProperties is False` và `set(required) == set(properties)`; chuỗi `json.dumps(schema)` không chứa `"$ref"`; enum `category` gồm đủ 9 giá trị `Category` cộng `None`.
  - `test_prompt_language`: `system_prompt("vi").endswith("Write every warning in Vietnamese.")`, `system_prompt("en").endswith("Write every warning in English.")`, và cả hai chứa `"english_label"`.

- [ ] **Step 2: Chạy test, xác nhận thất bại**
  Run: `cd backend && python3 -m pytest tests/test_label_reader.py -q`
  Expected: FAIL (ImportError `app.label_reader`).

- [ ] **Step 3: Thêm 4 trường vào `Settings`** (`label_reads_per_day: int = int(os.getenv("LABEL_READS_PER_DAY", "20"))`…) **và viết `app/label_reader.py`** theo Interfaces. Header `HTTP-Referer: settings.frontend_url` và `X-Title: SkinRoutine` theo khuyến nghị của OpenRouter.

- [ ] **Step 4: Chạy toàn bộ test**
  Run: `cd backend && python3 -m pytest -q`
  Expected: PASS.

- [ ] **Step 5: Commit** — `git add backend && git commit -m "Read product labels from photos through OpenRouter"`

---

### Task 4: Endpoint đọc ảnh, quota, cờ tính năng và tài liệu (backend)

**Files:**
- Create: `backend/app/label_reads.py`
- Modify: `backend/app/main.py` (`/meta`, `POST /me/products/read-label`)
- Modify: `backend/.env.example`, `README.md`, `docs/schema.md`
- Test: `backend/tests/test_read_label_api.py`

**Interfaces:**
- Consumes: `label_reader.read_label`, `LabelDraft`, `LabelImage`, `LabelReadError` (Task 3); `user_products.detect`, `UserProductIn` (Task 1); `LabelReadRow` (Task 1); `avatars.SIGNATURES`.
- Produces (`app/label_reads.py`):
  - `MAX_IMAGE_BYTES = 4 * 1024 * 1024`
  - `class ImageIn(BaseModel)`: `media_type: str`, `data: str` (base64)
  - `class LabelReadRequest(BaseModel)`: `front: ImageIn`, `back: ImageIn`
  - `class LabelReadResult(Detected)`: thêm `draft: LabelDraft`
  - `decode_image(img: ImageIn) -> LabelImage`: kiểu không thuộc `avatars.SIGNATURES` → 415; base64 hỏng hoặc rỗng → 400; > `MAX_IMAGE_BYTES` → 413 (`T("Ảnh quá lớn (tối đa 4MB)", "Image is too large (max 4MB)")`); chữ ký đầu tệp sai → 400 (cùng cách kiểm tra như `avatars._check`, kể cả `WEBP` ở byte 8–12).
  - `check_quota(session, user_id: int) -> None`: đếm `LabelReadRow` trong 24 giờ gần nhất; của user ≥ `settings.label_reads_per_day` → 429 `T("Bạn đã dùng hết lượt đọc ảnh hôm nay, hãy nhập tay nhé.", "You have used all of today's photo reads. Please enter the product by hand.")`; toàn hệ thống ≥ `settings.label_reads_global_per_day` → 429 `T("Hôm nay hệ thống đã hết lượt đọc ảnh, hãy nhập tay nhé.", "Photo reading is used up for today. Please enter the product by hand.")`.
  - `record(session, user_id: int) -> None`
- Produces (API): `POST /me/products/read-label` (body `LabelReadRequest`, `Depends(auth.current_user)`) → `LabelReadResult`. Thứ tự: key rỗng → 503 `T("Tính năng đọc ảnh đang tắt.", "Photo reading is turned off.")`; `decode_image` cả hai; `check_quota`; `record`; `read_label(..., lang=get_lang())`; `LabelReadError` → 502 `T("Không đọc được ảnh, bạn nhập tay nhé.", "Could not read the photos. Please enter the product by hand.")`. Thành công: `draft.actives = clean_actives(draft.ingredients, draft.actives)`; `Detected` = `detect(draft.ingredients, draft.actives)` (danh sách rỗng cho kết quả rỗng).
- Produces: `GET /meta` trả thêm `"label_reader_enabled": bool(settings.openrouter_api_key)`.

- [ ] **Step 1: Viết test thất bại** trong `backend/tests/test_read_label_api.py`. Fixture `enabled(monkeypatch)` patch `main.settings` và `label_reads.settings` bằng `dataclasses.replace(..., openrouter_api_key="k")`, và patch `main.read_label` (import tên vào `main`) bằng hàm giả trả `LabelDraft` cố định (`ingredients=["Aqua","Niacinamide"]`, `actives=[{niacinamide,10},{retinoid,1}]`) và đếm số lần gọi. `IMG = {"media_type": "image/jpeg", "data": base64(b"\xff\xd8\xff" + b"\x00"*100)}`.
  - `test_meta_flag`: không key → `label_reader_enabled is False`; với `enabled` → `True`.
  - `test_disabled_returns_503`: không key → 503 và hàm giả không được gọi.
  - `test_reads_label`: 200; `draft.ingredients == ["Aqua","Niacinamide"]`; `draft.actives == [{"name":"niacinamide","percent":10.0}]`; `"niacinamide" in active_classes`; `GET /me/products == []` (không lưu gì).
  - `test_rejects_bad_images` (parametrize): `media_type="image/gif"` → 415; `data="%%%"` → 400; `data=""` → 400; chữ ký PNG nhưng `media_type="image/jpeg"` → 400; 4 MB + 1 byte → 413. Mỗi ca hàm giả không được gọi và không ghi quota.
  - `test_quota_per_user`: patch `label_reads_per_day=2`; 2 lần 200, lần 3 → 429; user khác vẫn 200.
  - `test_quota_global`: patch `label_reads_global_per_day=2`, `label_reads_per_day=10`; A 2 lần 200; B → 429.
  - `test_ai_failure_returns_502_and_counts`: hàm giả raise `LabelReadError` → 502 với `detail` dạng chuỗi; `per_day=1` thì lần sau → 429 (lần lỗi vẫn bị tính).
  - `test_requires_sign_in`: không token → 401.
  - `test_english_detail`: header `Accept-Language: en` và hàm giả raise → `detail` bắt đầu bằng `"Could not read"`.

- [ ] **Step 2: Chạy test, xác nhận thất bại**
  Run: `cd backend && python3 -m pytest tests/test_read_label_api.py -q`
  Expected: FAIL.

- [ ] **Step 3: Viết `app/label_reads.py`; thêm endpoint và cờ `/meta` vào `main.py`.**

- [ ] **Step 4: Chạy toàn bộ test**
  Run: `cd backend && python3 -m pytest -q`
  Expected: PASS.

- [ ] **Step 5: Tài liệu.**
  - `backend/.env.example`: khối "Đọc nhãn sản phẩm bằng AI (OpenRouter)" với 4 biến; chú thích lấy key ở openrouter.ai/keys, để trống là tắt, **đặt credit limit cho key**, và **tắt tuỳ chọn cho phép dùng dữ liệu để huấn luyện** trong cài đặt OpenRouter.
  - `README.md`: mục "Sản phẩm tự thêm" sau "## Kho sản phẩm": khách thêm sản phẩm riêng, cách bật đọc ảnh, chỉ đọc nhãn tiếng Anh, giới hạn 20/ngày và 200/ngày toàn hệ thống.
  - `docs/schema.md`: mục "Sản phẩm của người dùng" (bảng trường `UserProductIn`, id `u-…`, `custom`) và bảng 6 endpoint `/me/products…` cùng mã lỗi.

- [ ] **Step 6: Commit** — `git add backend README.md docs/schema.md && git commit -m "Add photo label reading endpoint with daily limits"`

---

### Task 5: Dữ liệu sản phẩm riêng ở frontend, chấm điểm có token

**Files:**
- Modify: `frontend/lib/types.ts`, `frontend/lib/api.ts`
- Create: `frontend/lib/routineIds.ts` (chỉ `import type`, để chạy được bằng node)
- Create: `frontend/lib/routineIds.test.ts`
- Modify: `frontend/package.json` (script `"test": "node --experimental-strip-types --test lib/*.test.ts"`)
- Create: `frontend/lib/myProducts.tsx`
- Modify: `frontend/app/layout.tsx` (bọc `MyProductsProvider` trong `AuthProvider`)
- Modify: `frontend/components/Builder.tsx`, `frontend/app/page.tsx`, `frontend/components/catalog/ProductInci.tsx`

**Interfaces:**
- Consumes: API của Task 1, 2, 4.
- Produces (`types.ts`): `Product.custom?: boolean`; `Meta.label_reader_enabled: boolean`; `ActiveSpec { name: string; percent: number | null }`; `Product.actives?: ActiveSpec[]` (backend đã trả); `UserProductInput { name; brand; category: Category; texture: string | null; price_vnd: number | null; size: string | null; skin_types: SkinType[]; ingredients: string[]; actives: ActiveSpec[] }`; `Detected { active_classes: string[]; flags: string[] }`; `LabelDraft` (khớp Task 3, `category: Category | null`…); `LabelReadResult extends Detected { draft: LabelDraft }`.
- Produces (`api.ts`): `myProducts(token)`, `createMyProduct(token, input)`, `updateMyProduct(token, id, input)`, `deleteMyProduct(token, id)`, `previewMyProduct(token, { ingredients, actives }, signal?) -> Detected`, `readLabel(token, front: Blob, back: Blob) -> LabelReadResult` (Blob → base64 bằng `FileReader.readAsDataURL`, bỏ tiền tố `data:…;base64,`); `score(profile, routine, signal?, token?)` gửi token khi có; `productDetail(id, signal?, avoid?, token?)` gửi token khi có.
- Produces (`lib/routineIds.ts`): `isUserProductId(id: string): boolean` (bắt đầu `"u-"`); `pruneUserIds(routine: Routine, known: ReadonlySet<string>): Routine`: bỏ các id `u-` không có trong `known` khỏi `am`, `pm` và khoá của `pm_days`; id kho giữ nguyên; trả lại chính `routine` (cùng tham chiếu) khi không có gì bị bỏ, để effect không chạy lại vô ích.
- Produces (`lib/myProducts.tsx`): `MyProductsProvider`; `useMyProducts(): { items: Product[]; loaded: boolean; byId: Record<string, Product>; reload(): Promise<void>; upsert(p: Product): void; remove(id: string): Promise<void> }`. Provider tải `api.myProducts(token)` khi `status === "signed-in"`, xoá danh sách khi đăng xuất; tải lỗi thì vẫn đặt `loaded = true` với danh sách rỗng (để Builder không bị treo). `remove` gọi `deleteMyProduct` rồi bỏ khỏi `items`.

- [ ] **Step 1: Viết test thất bại** `frontend/lib/routineIds.test.ts` (`node:test`, `node:assert/strict`, import `./routineIds.ts`), với `known = new Set(["u-a"])`:
  - `pruneUserIds({am:["cerave-x","u-a","u-gone"], pm:["u-gone"], pm_days:{"u-gone":[0,2],"u-a":[1]}}, known)` → `{am:["cerave-x","u-a"], pm:[], pm_days:{"u-a":[1]}}`
  - routine không có id `u-` lạ → trả về đúng đối tượng đầu vào (`assert.equal(result, input)`)
  - routine không có `pm_days` → kết quả cũng không có `pm_days`
  - `isUserProductId("u-abc") === true`, `isUserProductId("uriage-x") === false`

- [ ] **Step 2: Chạy test, xác nhận thất bại**
  Run: `cd frontend && npm test`
  Expected: FAIL (không tìm thấy module `./routineIds.ts`).

- [ ] **Step 3: Viết `lib/routineIds.ts`; chạy lại `npm test`** → PASS (4 ca).

- [ ] **Step 4: Thêm kiểu, hàm API và `lib/myProducts.tsx`; bọc provider trong `layout.tsx`.**

- [ ] **Step 5: Sửa `Builder.tsx`.**
  - Khi `myLoaded`: `const pruned = pruneUserIds(routine, new Set(Object.keys(byId)))`; nếu `pruned !== routine` thì đặt routine mới (luồng lưu sẵn có sẽ cập nhật routine đã lưu).
  - Bước 3 (nạp chi tiết): id `u-` lấy từ `byId`, không gọi `api.product`.
  - Bước 4 (chấm điểm): chỉ chạy khi `ready && myLoaded`, truyền `token`, và thêm `myLoaded` vào dependency.
  - Khi `byId` thay đổi (sửa sản phẩm), cập nhật `products[id]` để thẻ hiện tên mới.

- [ ] **Step 6: Sửa `app/page.tsx`**: trước khi gọi `api.score`, chờ `useMyProducts().loaded`, lọc bằng `pruneUserIds(r, new Set(items.map(p => p.id)))`, rồi gọi `api.score(..., undefined, token)`. Không cần ghi lại routine ở đây: `DELETE /me/products/{id}` đã gỡ id khỏi routine lưu trên server, id lạ chỉ còn trong trường hợp chạy đua.

- [ ] **Step 7: Sửa `ProductInci.tsx`**: truyền `token` vào `api.productDetail`.

- [ ] **Step 8: Kiểm tra kiểu, build và test**
  Run: `cd frontend && npm run typecheck && npm run build && npm test`
  Expected: không lỗi.

- [ ] **Step 9: Commit** — `git add frontend && git commit -m "Load customers' own products in the builder and score them"`

---

### Task 6: Hộp thoại thêm/sửa sản phẩm

**Files:**
- Create: `frontend/lib/ingredientsText.ts` (không import gì, để chạy được bằng node)
- Create: `frontend/lib/ingredientsText.test.ts`
- Create: `frontend/lib/labelPhoto.ts`
- Create: `frontend/components/AddProductDialog.tsx`

**Interfaces:**
- Consumes: `api.readLabel`, `api.createMyProduct`, `api.updateMyProduct`, `api.previewMyProduct`, `useMyProducts().upsert`, `useMeta().meta.label_reader_enabled` (Task 5).
- Produces (`lib/ingredientsText.ts`): `splitIngredients(text: string): string[]` và `joinIngredients(list: string[]): string` (nối bằng `"\n"`, mỗi chất một dòng).
  Thuật toán `splitIngredients`: duyệt từng ký tự, giữ độ sâu ngoặc `()`/`[]`; tách tại `\n`, `;`, và `,` khi độ sâu = 0 **và** không phải dấu phẩy nằm giữa hai chữ số (`1,2-Hexanediol`); strip từng phần, bỏ phần rỗng, bỏ tiền tố `Ingredients:` (không phân biệt hoa thường) ở phần đầu và dấu `.` ở cuối phần cuối.
- Produces (`lib/labelPhoto.ts`): `preparePhoto(file: File): Promise<Blob>`: giữ tỉ lệ, cạnh dài tối đa 1600px, nền trắng, JPEG chất lượng 0,85; tệp không phải ảnh, > 25 MB, hoặc `createImageBitmap` lỗi (ví dụ HEIC trên Chrome) → `PhotoError` với `msg(vi, en)` (cùng kiểu `lib/avatar.ts`).
- Produces (`components/AddProductDialog.tsx`): `AddProductDialog({ open, onOpenChange, product, onSaved, onAddToRoutine }: { open: boolean; onOpenChange(open: boolean): void; product?: Product | null; onSaved?(p: Product): void; onAddToRoutine?(p: Product, session: Session): void })`. Có `product` là chế độ sửa (không có bước ảnh, form điền từ `product`). Ngược lại là chế độ thêm. Có `onAddToRoutine` (mở từ trình tạo routine) thì chân hộp thoại có hai nút "Lưu & thêm buổi sáng" / "Lưu & thêm buổi tối" thay cho "Lưu" (spec §6.3 "Lưu & thêm"; trình tạo routine không có "buổi đang chọn" nên để khách chọn).

- [ ] **Step 1: Viết test thất bại** `frontend/lib/ingredientsText.test.ts` (`node:test`, `node:assert/strict`, import `./ingredientsText.ts`):
  - `"Aqua, Glycerin, Niacinamide"` → `["Aqua","Glycerin","Niacinamide"]`
  - `"Water, 1,2-Hexanediol, Glycerin"` → `["Water","1,2-Hexanediol","Glycerin"]`
  - `"Water (Aqua, Eau), Glycerin"` → `["Water (Aqua, Eau)","Glycerin"]`
  - `"Ingredients: Aqua; Glycerin\nParfum."` → `["Aqua","Glycerin","Parfum"]`
  - `" , ,\n"` → `[]`
  - `splitIngredients(joinIngredients(["1,2-Hexanediol","Water (Aqua, Eau)"]))` trả lại đúng mảng đó.

- [ ] **Step 2: Chạy test, xác nhận thất bại**
  Run: `cd frontend && npm test`
  Expected: FAIL (không tìm thấy module `./ingredientsText.ts`).

- [ ] **Step 3: Viết `lib/ingredientsText.ts`.**

- [ ] **Step 4: Chạy test**
  Run: `cd frontend && npm test`
  Expected: PASS (6 ca mới + 4 ca của Task 5).

- [ ] **Step 5: Viết `lib/labelPhoto.ts` và `components/AddProductDialog.tsx`** (dùng `Dialog`, `Input`, `Textarea`, `NativeSelect`, `Checkbox`, `Badge`, `Button`, `Alert` có sẵn trong `components/ui`).
  - **Khu ảnh** (chỉ chế độ thêm và `label_reader_enabled`): hai ô "Mặt trước" / "Mặt sau" (`<input type="file" accept="image/*">`, có xem trước bằng `URL.createObjectURL`, thu hồi khi đổi hoặc đóng), nút "Đọc bằng AI" (bật khi đủ 2 ảnh, hiện "Đang đọc nhãn..." trong lúc chờ), liên kết "Tự nhập". Ghi chú cố định: `t("Ảnh được gửi cho dịch vụ AI để đọc nhãn và không được lưu lại. Hiện chỉ đọc được nhãn tiếng Anh.", "Photos are sent to an AI service to read the label and are not stored. Only English labels can be read for now.")`.
  - **Kết quả đọc**: điền vào form các trường không null; `ingredients` qua `joinIngredients`; hiện `warnings` trong `Alert` vàng; `is_skincare_product === false` → báo `t("Ảnh có vẻ không phải sản phẩm skincare.", "The photos do not look like a skincare product.")`; `english_label === false` → báo `t("Hiện chỉ đọc được nhãn tiếng Anh. Bạn chụp phần nhãn phụ tiếng Anh (nếu có) hoặc nhập tay nhé.", "Only English labels can be read for now. Photograph the English sticker if there is one, or enter the product by hand.")`. Lỗi API hiện bằng `errorMessage(e, …)` (backend đã trả câu đúng ngôn ngữ cho 429/502/503), form vẫn mở và giữ dữ liệu.
  - **Form**: Tên*, Hãng*, Loại* (`meta.categories`), Kết cấu (`meta.textures`, có "Không rõ"), Dung tích, Giá (VNĐ, số), Loại da phù hợp (checkbox `meta.skin_types`, ghi chú "để trống nếu dùng cho mọi loại da"), Thành phần* (`Textarea`, mỗi dòng một chất, chấp nhận dán danh sách có dấu phẩy), Nồng độ hoạt chất (mỗi dòng: tên `label("actives", name)`, ô số `%` sửa được (0–100, để trống = không rõ), nút ✕; chỉ hiện khi danh sách không rỗng; sản phẩm sửa lấy từ `product.actives`).
  - **Xem trước**: debounce 400 ms trên `ingredients` và `actives` → `api.previewMyProduct` → badge hoạt chất và cờ (dùng `FLAG_LABELS` như `ProductSearch`).
  - **Lưu**: nút "Lưu" (`t("Lưu", "Save")`), hoặc hai nút "Lưu & thêm buổi sáng/tối" khi có `onAddToRoutine`; thiếu trường bắt buộc thì không gửi và đánh dấu ô lỗi; 422 hiện `errorMessage`. Thành công → `upsert(p)`, `onSaved?.(p)`, `onAddToRoutine?.(p, session)`, toast `t("Đã lưu sản phẩm", "Product saved")`, đóng hộp thoại và đặt lại form.

- [ ] **Step 6: Kiểm tra kiểu và build**
  Run: `cd frontend && npm run typecheck && npm run build`
  Expected: không lỗi.

- [ ] **Step 7: Commit** — `git add frontend && git commit -m "Add dialog to add a product from label photos or by hand"`

---

### Task 7: Lối vào và quản lý sản phẩm, kiểm tra toàn bộ

**Files:**
- Modify: `frontend/components/ProductSearch.tsx`
- Modify: `frontend/components/RoutineColumn.tsx` (nhãn "Của bạn" trên thẻ)
- Modify: `frontend/app/products/page.tsx`
- Create: `frontend/components/MyProductsPanel.tsx`
- Modify: `frontend/app/account/page.tsx` (thêm mục vào `SECTIONS` và một `TabsContent`)

**Interfaces:**
- Consumes: `AddProductDialog` (Task 6), `useMyProducts` (Task 5).
- Produces: `MyProductsPanel(): JSX.Element`.

- [ ] **Step 1: `ProductSearch.tsx`.**
  - Nhóm **"Sản phẩm của bạn"** phía trên kết quả kho: `useMyProducts().items` lọc phía client theo `category` và theo `query` (so khớp không dấu trên `brand + " " + name`; viết hàm gập dấu nhỏ trong file vì `kb.fold_vietnamese` chỉ có ở backend). Mỗi dòng giống dòng kho, thêm badge `t("Của bạn", "Yours")`. Ẩn nhóm khi rỗng.
  - Nút **"+ Thêm sản phẩm của bạn"** (`t("Thêm sản phẩm của bạn", "Add your own product")`) cuối danh sách. Khi `total === 0` và không lỗi thì hiện nổi bật kèm `t("Không thấy sản phẩm?", "Can't find your product?")`.
  - Mở `AddProductDialog` với `onAddToRoutine={onAdd}`, nên "Lưu & thêm buổi sáng/tối" thêm ngay vào routine.

- [ ] **Step 2: `RoutineColumn.tsx`**: thẻ có `p.custom` hiện badge `t("Của bạn", "Yours")` cạnh tên; ở phần mở rộng (khoảng dòng 228) thay câu "Dữ liệu mẫu, chưa xác minh" bằng `t(". Sản phẩm bạn tự thêm", ". Added by you")`.

- [ ] **Step 3: `app/products/page.tsx`**: trong khối "Không có sản phẩm khớp" thêm nút mở `AddProductDialog`. Lưu xong → toast có hành động `t("Mở trình tạo routine", "Open the routine builder")` dẫn tới `/builder`.

- [ ] **Step 4: `MyProductsPanel` và trang tài khoản**: mục `{ id: "products", icon: PackagePlusIcon, label: { vi: "Sản phẩm của tôi", en: "My products" }, hint: { vi: "Sản phẩm bạn tự thêm", en: "Products you added" } }` đặt sau mục `skin` trong `SECTIONS` (mục có `icon` và `hint` từ lần thiết kế lại `177160d`), và `<TabsContent value="products"><MyProductsPanel /></TabsContent>`. Link `/account?tab=products` mở thẳng mục này. Panel liệt kê `items` (hãng, tên, loại, badge hoạt chất), nút "Thêm", "Sửa" (mở `AddProductDialog` với `product`), "Xoá" (xác nhận bằng `Dialog`: `t("Xoá sản phẩm này? Sản phẩm cũng bị gỡ khỏi routine của bạn.", "Delete this product? It is also removed from your routine.")` → `remove(id)`). Trống thì hiện câu hướng dẫn và nút "Thêm".

- [ ] **Step 5: Kiểm tra kiểu, build và test**
  Run: `cd frontend && npm run typecheck && npm run build && npm test && cd ../backend && python3 -m pytest -q`
  Expected: tất cả không lỗi.

- [ ] **Step 6: Kiểm tra tay trên trình duyệt** (backend `uvicorn app.main:app` với `DATABASE_URL=sqlite:///./e2e.db` sau `alembic upgrade head` và `python -m scripts.seed`, frontend `npm run dev`; dùng Playwright, ảnh chụp màn hình `deviceScaleFactor: 1`):
  1. Đăng ký → `/builder` → tìm "zzz" (không ra kết quả) → nút "Thêm sản phẩm của bạn" hiện nổi bật.
  2. Không có `OPENROUTER_API_KEY`: hộp thoại không có khu ảnh; nhập tay (dán `"Water, 1,2-Hexanediol, Niacinamide, Parfum"`) → xem trước hiện Niacinamide và cờ hương liệu → Lưu → sản phẩm nằm ở nhóm "Sản phẩm của bạn" → bấm "Tối" → điểm được tính, **không có lỗi 422**.
  3. Bấm tên sản phẩm riêng → popup thành phần hiện 4 chất.
  4. Tải lại trang → routine vẫn có sản phẩm riêng và vẫn có điểm (Review Focus 5).
  5. `/account` → "Sản phẩm của tôi" → Sửa tên → quay lại builder thấy tên mới → Xoá → builder không còn sản phẩm và không có thông báo lỗi.
  6. Đặt `OPENROUTER_API_KEY=dummy` cho backend: khu ảnh hiện; chọn 2 ảnh bất kỳ → "Đọc bằng AI" → thông báo "Không đọc được ảnh, bạn nhập tay nhé." và form vẫn mở (502 vì key sai).
  7. Chuyển ngôn ngữ sang English: chữ trong hộp thoại và thông báo lỗi ở bước 6 đều bằng tiếng Anh.

- [ ] **Step 7: Commit** — `git add frontend && git commit -m "Let customers add, edit and delete their own products"`
