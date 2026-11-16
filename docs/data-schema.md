# Cấu trúc dữ liệu sản phẩm (bản nháp v0.1)

Tài liệu này để **đưa cho Antigravity** (hoặc bất kỳ ai thu thập dữ liệu) để dữ liệu khớp với engine. Chất lượng các thẻ (tag) quyết định độ chính xác của routine.

## Bảng `products`

| Cột | Kiểu | Bắt buộc | Mô tả |
|-----|------|----------|-------|
| `id` | uuid | ✓ | Khóa chính |
| `name` | text | ✓ | Tên sản phẩm |
| `brand` | text | ✓ | Thương hiệu |
| `category` | enum | ✓ | `oil_cleanser`, `cleanser`, `toner`, `essence`, `serum`, `treatment`, `moisturizer`, `sunscreen`, `mask`, `exfoliant` |
| `price_vnd` | int | ✓ | Giá bán lẻ tham khảo (VNĐ) |
| `size_ml` | int |  | Dung tích (ml hoặc g) |
| `style` | enum | ✓ | Trường phái sản phẩm: `western` (Âu-Mỹ), `korean` (Hàn), `neutral` (dùng tốt cho cả hai / không rõ) |
| `origin_country` | text |  | Nước xuất xứ/thương hiệu (ví dụ `KR`, `US`, `FR`, `VN`) |
| `texture` | enum |  | `gel`, `lotion`, `cream`, `oil`, `foam`, `water`, `balm` |
| `skin_types` | text[] | ✓ | Loại da phù hợp: `oily`, `dry`, `combination`, `normal`, `sensitive` |
| `concerns` | text[] |  | Vấn đề da sản phẩm hướng tới (cùng giá trị với câu 2 quiz) |
| `has_fragrance` | bool | ✓ | Có hương liệu/nước hoa |
| `has_drying_alcohol` | bool | ✓ | Có cồn khô (alcohol denat, SD alcohol...) |
| `has_essential_oils` | bool | ✓ | Có tinh dầu |
| `is_comedogenic_risk` | bool |  | Có thành phần dễ gây bít tắc |
| `spf` | int |  | Chỉ số SPF (chống nắng) |
| `pa` | text |  | `PA+`..`PA++++` |
| `sunscreen_type` | enum |  | `chemical`, `mineral`, `hybrid` |
| `strength` | enum | ✓ | Độ mạnh hoạt chất: `none`, `mild`, `moderate`, `strong` |
| `time_of_day` | enum | ✓ | `am`, `pm`, `both` |
| `ingredients_raw` | text | ✓ | Bảng thành phần INCI nguyên văn từ bao bì |
| `image_url` | text |  | Ảnh sản phẩm |
| `buy_url` | text |  | Link mua |
| `source` | text | ✓ | Nguồn dữ liệu (link trang gốc) |
| `verified` | bool | ✓ | Đã được người kiểm tra lại |

## Bảng `ingredients`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `id` | uuid | Khóa chính |
| `inci_name` | text | Tên INCI chuẩn, duy nhất (ví dụ `Niacinamide`) |
| `aliases` | text[] | Tên gọi khác để so khớp |
| `group` | enum | `bha`, `aha`, `pha`, `retinoid`, `vitamin_c`, `niacinamide`, `azelaic`, `benzoyl_peroxide`, `hyaluronic`, `ceramide`, `peptide`, `soothing`, `humectant`, `emollient`, `uv_filter`, `other` |
| `is_active` | bool | Là hoạt chất chính |

## Bảng `product_ingredients`

| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `product_id` | uuid | FK -> products |
| `ingredient_id` | uuid | FK -> ingredients |
| `position` | int | Vị trí trong bảng thành phần (1 = nhiều nhất) |
| `concentration_pct` | numeric | Nồng độ % nếu nhà sản xuất công bố (có thể trống) |

## Quy tắc điền dữ liệu (rất quan trọng)

1. **`ingredients_raw` phải chép nguyên văn** từ bao bì hoặc trang chính hãng. Không tự suy đoán thành phần.
2. **`strength`**: `strong` = retinoid, AHA/BHA >= 5%/2%, benzoyl peroxide; `moderate` = Vitamin C L-ascorbic, AHA/BHA thấp; `mild` = niacinamide, azelaic thấp; `none` = còn lại.
3. Giá theo VNĐ, ghi thời điểm lấy dữ liệu ở cột `source` hoặc thêm `price_updated_at`.
4. Các giá trị enum phải đúng chính tả như trên (không tự thêm giá trị mới mà không báo).
5. **`style`**: `korean` nếu thương hiệu/công thức Hàn Quốc (K-beauty); `western` nếu thương hiệu Âu-Mỹ (Mỹ, Pháp, Đức, Anh...); `neutral` cho thương hiệu Việt, Nhật hoặc các hãng khó phân loại. Khi không chắc để `neutral`.
6. Mỗi sản phẩm một dòng, không trùng (cùng tên + dung tích).

## Ví dụ một dòng (JSON)

```json
{
  "name": "Sữa rửa mặt ABC cho da dầu",
  "brand": "ABC",
  "category": "cleanser",
  "price_vnd": 180000,
  "size_ml": 150,
  "style": "korean",
  "origin_country": "KR",
  "texture": "gel",
  "skin_types": ["oily", "combination"],
  "concerns": ["acne", "oiliness"],
  "has_fragrance": false,
  "has_drying_alcohol": false,
  "has_essential_oils": false,
  "strength": "mild",
  "time_of_day": "both",
  "ingredients_raw": "Water, Glycerin, Cocamidopropyl Betaine, Salicylic Acid, ...",
  "source": "https://example.com/abc-cleanser",
  "verified": false
}
```

## Câu cần cậu duyệt
1. Antigravity đã làm cấu trúc dữ liệu riêng chưa? Nếu có, cậu gửi cho mình để đối chiếu và chỉnh cho khớp.
2. Thẻ `style` dựa theo xuất xứ thương hiệu có ổn không, hay cậu muốn phân loại theo công thức/triết lý sản phẩm?
3. Có cần lưu đánh giá/review hay số lượng bán không? Mình để ngoài MVP.
4. Một sản phẩm có nhiều dung tích/phiên bản thì tách thành nhiều dòng hay gộp? Bản nháp đang tách theo dòng đơn giản.
