# Bảng luật đề xuất (bản nháp v0.1)

> Mang thai/cho con bú **không nằm trong phạm vi** hệ thống, để bác sĩ tư vấn.
>
> Đây là kiến thức nền cho engine. **Cần cậu (hoặc người có chuyên môn) duyệt kỹ**, vì ảnh hưởng trực tiếp tới kết quả. Đây là thông tin tham khảo, không thay thế bác sĩ da liễu.

## 1. Cấu trúc routine

**Sáng:** Sữa rửa mặt -> Toner (tùy chọn) -> Serum -> Kem dưỡng -> **Kem chống nắng (bắt buộc)**
**Tối:** Tẩy trang/dầu rửa mặt (nếu có makeup hoặc chống nắng) -> Sữa rửa mặt -> Toner (tùy chọn) -> Serum/Treatment -> Kem dưỡng

| `routine_size` | Bước bắt buộc | Bước thêm |
|----------------|---------------|-----------|
| `minimal` | Rửa mặt, Dưỡng ẩm, Chống nắng | – |
| `standard` | như trên | + 1 Serum chính (+ Toner nếu còn chỗ) |
| `full` | như trên | + Toner, + 1–2 Serum/Treatment, + Mặt nạ/Exfoliant (1–2 lần/tuần) |

Quy tắc:
- Kem chống nắng luôn có, không phụ thuộc `routine_size`.
- Bước tẩy trang chỉ thêm khi `makeup = makeup` hoặc dùng chống nắng chống nước.

## 2. Hồ sơ da -> hoạt chất ưu tiên

| Điều kiện | Hoạt chất nên có | Ghi chú |
|-----------|------------------|---------|
| `concerns` có `acne` | Salicylic acid (BHA), Niacinamide, Azelaic acid, Benzoyl peroxide (nồng độ thấp) | Da nhạy cảm: ưu tiên Azelaic/Niacinamide |
| `blackheads` | BHA, Niacinamide, Retinoid | – |
| `dark_spots` | Vitamin C, Niacinamide, Azelaic acid, Tranexamic acid, Arbutin, Alpha-arbutin | Chống nắng càng quan trọng |
| `dullness` | Vitamin C, AHA (Glycolic/Lactic), Niacinamide | – |
| `aging` | Retinoid, Peptide, Vitamin C | Người mới bắt đầu liều thấp |
| `redness` | Centella asiatica, Panthenol, Allantoin, Azelaic acid | Tránh acid mạnh |
| `dehydration` | Hyaluronic acid, Glycerin, Panthenol, Ceramide | – |
| `oiliness` | Niacinamide, BHA, kết cấu gel/lotion | – |
| `skin_type = dry` | Ceramide, Squalane, Glycerin, kết cấu cream | Tránh toner chứa cồn |
| `skin_type = oily` | Kết cấu gel/lotion, Niacinamide | Tránh dầu nặng |

## 3. Hồ sơ da -> thành phần cần tránh (lọc cứng)

| Điều kiện | Loại bỏ sản phẩm có |
|-----------|---------------------|
| `sensitivity = high` | Hương liệu, Cồn khô, Tinh dầu, AHA/BHA nồng độ cao, Retinoid, Vitamin C dạng L-ascorbic nồng độ cao |
| `avoid` có `fragrance` | Thẻ `has_fragrance = true` |
| `avoid` có `alcohol` | Thẻ `has_drying_alcohol = true` |
| `avoid` có `essential_oils` | Thẻ `has_essential_oils = true` |
| `avoid.other` | Sản phẩm chứa thành phần người dùng nhập (so khớp tên INCI) |
| `budget` | Giá ngoài khoảng đã chọn (lọc mềm: nếu hết lựa chọn thì nới lên 1 mức và ghi chú) |

## 4. Xung đột hoạt chất

Engine không xếp hai sản phẩm xung đột vào **cùng một buổi**. Nếu không tránh được thì tách sáng/tối hoặc cách ngày.

| Cặp | Xử lý |
|-----|-------|
| Retinoid + AHA/BHA | Khác đêm (đêm chẵn/lẻ) |
| Retinoid + Benzoyl peroxide | Khác buổi |
| Vitamin C (L-ascorbic) + AHA/BHA | Vitamin C buổi sáng, acid buổi tối |
| Vitamin C + Benzoyl peroxide | Khác buổi |
| Retinoid + Vitamin C | Vitamin C sáng, retinoid tối |
| 2 sản phẩm cùng nhóm acid mạnh | Chỉ chọn 1 |
| Người mới (không có kinh nghiệm retinoid/acid) | Mỗi routine tối đa 1 hoạt chất mạnh; bắt đầu 2 lần/tuần |

Retinoid, AHA/BHA, Benzoyl peroxide: chỉ dùng **buổi tối** (trừ BHA nồng độ thấp trong sữa rửa mặt). Vitamin C: ưu tiên **buổi sáng**.

## 5. Chấm điểm sản phẩm (sau khi lọc cứng)

Với mỗi bước, tính điểm cho các sản phẩm còn lại:

```
score = 3 * (số hoạt chất ưu tiên khớp vấn đề da)
      + 2 * (loại da phù hợp)
      + 1 * (kết cấu phù hợp khí hậu: gel/lotion cho nóng ẩm, cream cho lạnh khô)
      + 1 * (giá nằm đúng mức ngân sách)
      - 2 * (hoạt chất mạnh nhưng người dùng chưa có kinh nghiệm)
      - 1 * (hương liệu khi da nhạy cảm mức vừa)
```

Chọn sản phẩm điểm cao nhất; nếu hòa thì ưu tiên giá thấp hơn. Mỗi lựa chọn kèm **lý do** (ví dụ "Chứa 2% BHA giúp giảm mụn đầu đen, phù hợp da hỗn hợp").

Kem chống nắng: lọc theo SPF >= 30 và PA+++ trở lên, ưu tiên kết cấu theo khí hậu; da nhạy cảm ưu tiên chống nắng vật lý (mineral).

## 6. Cảnh báo luôn hiển thị
- "Thử trước ở một vùng nhỏ (patch test) 24–48 giờ."
- "Đang mang thai, cho con bú, đang dùng thuốc điều trị da (ví dụ isotretinoin) hoặc có bệnh da: hãy hỏi bác sĩ trước khi dùng sản phẩm mới."

## Câu cần cậu duyệt
1. Các bảng 2, 3, 4 có thiếu hoặc sai hoạt chất nào không?
2. Trọng số chấm điểm ở mục 5 là con số khởi điểm, sẽ chỉnh sau khi thử với dữ liệu thật.
3. Có muốn thêm mặt nạ/exfoliant hàng tuần vào MVP không, hay để sau?
