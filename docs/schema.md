# Schema dữ liệu và contract API

Nguồn sự thật là `backend/app/models.py`. Tài liệu này giải thích các trường và cách dùng.

## 1. Sản phẩm (`Product`)

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `id` | string | slug chữ thường, số, gạch ngang. Ví dụ `cerave-foaming-cleanser`. Không đổi sau khi tạo. |
| `name` | string | Tên sản phẩm như trên bao bì. |
| `brand` | string | Thương hiệu. |
| `category` | enum | `makeup_remover`, `cleanser`, `toner`, `essence`, `serum`, `treatment`, `eye_cream`, `moisturizer`, `sunscreen` |
| `texture` | enum, tuỳ chọn | `liquid`, `gel`, `foam`, `lotion`, `cream`, `balm`, `oil`. Ảnh hưởng điểm hợp da. |
| `price_vnd` | int, tuỳ chọn | Giá tham khảo (VNĐ) cho dung tích ở `size`. |
| `size` | string, tuỳ chọn | `"236ml"`, `"50g"`... |
| `skin_types` | list, tuỳ chọn | Loại da nhà sản xuất khuyên dùng. Để trống nếu dùng cho mọi loại da. |
| `ingredients` | list[string] | Bảng thành phần INCI **đầy đủ, đúng thứ tự** trên bao bì. |
| `actives` | list, tuỳ chọn | Hoạt chất kèm nồng độ khi hãng công bố, ví dụ `{"name": "bha", "percent": 2}`. |
| `verified` | bool | Chỉ đặt `true` sau khi đã đối chiếu INCI và giá với nguồn chính hãng. |
| `source_url` | string, tuỳ chọn | Link nguồn đã dùng để đối chiếu. |

Giá trị hợp lệ của `actives[].name`: `retinoid`, `aha`, `bha`, `pha`, `vitamin_c` (chỉ L-ascorbic acid), `vitamin_c_derivative`, `niacinamide`, `benzoyl_peroxide`, `azelaic_acid`, `tranexamic_acid`, `arbutin`, `hyaluronic_acid`, `ceramide`, `centella`, `panthenol`, `peptide`, `zinc`.

Hệ thống **tự nhận diện** hoạt chất và các cờ (hương liệu, cồn khô, tinh dầu, chất dễ bít tắc, SLS) từ `ingredients`, nên chỉ cần khai `actives` khi biết nồng độ, hoặc khi INCI không thể hiện rõ.

### Hướng dẫn thu thập 500 sản phẩm

1. Copy INCI từ bao bì hoặc trang chính hãng, giữ nguyên thứ tự. Thứ tự quan trọng: cồn khô chỉ bị tính khi nằm trong 10 thành phần đầu.
2. Nồng độ chỉ ghi khi hãng công bố, ví dụ "Niacinamide 10%".
3. Giá lấy từ nhà phân phối chính thức hoặc sàn TMĐT chính hãng, ghi kèm `size`.
4. Đặt `verified: true` và điền `source_url` sau khi kiểm tra xong.
5. Có thể chia nhỏ thành nhiều file JSON cùng định dạng với `backend/app/data/products.seed.json`, rồi nạp từng file bằng `python -m scripts.seed duong-dan/file.json`. Script này cập nhật theo `id`, chạy lại nhiều lần vẫn an toàn.

> 43 sản phẩm trong file seed hiện tại là **dữ liệu mẫu**: thành phần chỉ gồm các chất chủ chốt, giá là ước lượng. Tất cả có `verified: false` và cần được thay bằng dữ liệu đã đối chiếu.

## 2. Profile và routine

```json
{
  "profile": {
    "skin_type": "combination",
    "sensitivity": "medium",
    "concerns": ["acne", "dark_spots"],
    "experience": "beginner",
    "budget_vnd": 1000000,
    "avoid_fragrance": false
  },
  "routine": {
    "am": ["cerave-foaming-cleanser", "the-ordinary-niacinamide-10-zinc-1", "beauty-of-joseon-relief-sun"],
    "pm": ["bioderma-sensibio-h2o", "cerave-foaming-cleanser", "cerave-pm-facial-moisturizing-lotion"]
  }
}
```

`POST /score` nhận đúng body này và trả về `ScoreResult`: điểm tổng, xếp loại, 7 tiêu chí (kèm trọng số và lý do), danh sách vấn đề (`danger`/`warning`/`info`) và điểm của từng sản phẩm trong routine.

## 3. Contract với RAG (`RoutineFrame`)

RAG gửi khung routine lên `POST /frames`:

```json
{
  "profile": { "skin_type": "oily", "sensitivity": "low", "concerns": ["acne"], "experience": "beginner" },
  "am": [
    { "category": "cleanser" },
    { "category": "serum", "suggested_actives": ["niacinamide"] },
    { "category": "sunscreen" }
  ],
  "pm": [
    { "category": "cleanser" },
    { "category": "treatment", "suggested_actives": ["bha"], "note": "2-3 tối/tuần" },
    { "category": "moisturizer" }
  ],
  "notes": "Tóm tắt lời khuyên của trợ lý",
  "source": "rag"
}
```

Phản hồi:

```json
{ "id": "3343eb0e7048448abe4e28a5e50d455e", "builder_path": "/builder?frame=3343eb0e7048448abe4e28a5e50d455e" }
```

RAG đưa người dùng tới `<địa chỉ frontend><builder_path>`. Công cụ build sẽ điền sẵn profile và hiện checklist các bước. Routine làm từ một khung được lưu riêng, không ghi đè routine người dùng tự build.

Quy tắc:
- `category` và `suggested_actives` phải nằm trong các enum ở trên, nếu không API trả `422`.
- Mọi trường trong `profile` ngoài `skin_type` đều có giá trị mặc định.
- Các ca ngoài phạm vi (mang thai, cho con bú, thuốc kê đơn, bệnh da nền nặng) thì RAG khuyên gặp bác sĩ da liễu và không tạo khung.

## 4. Sản phẩm của người dùng

Khi không tìm thấy sản phẩm trong kho, người dùng đã đăng nhập tự thêm sản phẩm của mình. Sản phẩm này **chỉ chủ sở hữu thấy và dùng được**: nó nằm trong bảng `user_products`, không xuất hiện ở `GET /products`, `GET /products/{id}` hay `GET /products/facets`.

Body thêm/sửa (`UserProductIn`) gồm các trường của `Product` trừ `id`, `verified`, `source_url`:

| Trường | Ràng buộc |
|---|---|
| `name`, `brand` | Bắt buộc, 1–120 ký tự (khoảng trắng đầu cuối bị bỏ). |
| `category` | Bắt buộc, một trong 9 loại. |
| `texture`, `price_vnd` (0–100.000.000), `size` (≤ 40 ký tự), `skin_types` | Tuỳ chọn. |
| `ingredients` | Bắt buộc, 1–150 thành phần, mỗi thành phần ≤ 200 ký tự. Phần tử rỗng bị bỏ. |
| `actives` | Tuỳ chọn, ≤ 20. Khi lưu, server **bỏ mọi hoạt chất không nhận ra được từ `ingredients`**, để ảnh chụp đọc sai không tự thêm hoạt chất. |

Server tự tạo `id` dạng `u-` + 32 ký tự hex (seed của kho không được dùng tiền tố `u-`). Phản hồi là `ProductOut` như kho, với `custom: true`, `verified: false`, `source_url: null`. Mỗi tài khoản có tối đa 100 sản phẩm.

| Method | Đường dẫn | Việc | Lỗi |
|---|---|---|---|
| `GET` | `/me/products` | Danh sách sản phẩm của mình, mới nhất trước | 401 |
| `POST` | `/me/products` | Thêm (201) | 400 đã đủ 100, 401, 422 |
| `PUT` | `/me/products/{id}` | Sửa | 401, 404 không phải của mình, 422 |
| `DELETE` | `/me/products/{id}` | Xoá (204), đồng thời gỡ id khỏi routine đã lưu | 401, 404 |
| `POST` | `/me/products/preview` | Body `{ingredients, actives}`; trả `{active_classes, flags}` để xem trước, không lưu | 401, 422 |
| `POST` | `/me/products/read-label` | Body `{front, back}`, mỗi ảnh `{media_type, data}` (`data` là base64 của JPEG/PNG/WebP ≤ 4MB). Trả `{draft, active_classes, flags}`; không lưu gì | 400 ảnh hỏng, 401, 413 ảnh quá lớn, 415 sai loại, 429 hết lượt, 502 AI lỗi, 503 tính năng tắt |

`draft` gồm `is_skincare_product`, `english_label` (false khi nhãn không có bảng thành phần tiếng Anh; khi đó `ingredients` rỗng), `name`, `brand`, `category`, `texture`, `size`, `skin_types`, `ingredients`, `actives`, `warnings` (viết theo ngôn ngữ của request).

`POST /score` và `GET /products/{id}/ingredients` nhận token **không bắt buộc**: id `u-…` chỉ được tìm thấy khi có token của chủ sở hữu; không có token hoặc token người khác thì `/score` trả `422` (`unknown_ids`) và trang thành phần trả `404`. `GET /meta` có thêm `label_reader_enabled`.
