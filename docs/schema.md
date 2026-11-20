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
