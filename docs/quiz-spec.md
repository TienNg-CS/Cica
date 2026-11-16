# Đặc tả Quiz (bản nháp v0.1)

Mục tiêu: thu thập đủ thông tin để tạo **hồ sơ da** (skin profile) cho engine đề xuất.
Quiz gồm 10 câu, hiển thị từng câu một. Mỗi câu có `id` cố định để backend dùng.

## Danh sách câu hỏi

| # | id | Câu hỏi | Kiểu | Đáp án |
|---|----|---------|------|--------|
| 1 | `skin_type` | Sau khi rửa mặt khoảng 1 giờ, da bạn thế nào? | chọn 1 | `oily` Bóng dầu toàn mặt · `combination` Vùng chữ T bóng, má bình thường/khô · `dry` Căng, khô, có thể bong · `normal` Thoải mái, không bóng không khô · `unsure` Không chắc |
| 2 | `concerns` | Vấn đề da bạn muốn cải thiện nhất? (tối đa 3) | chọn nhiều | `acne` Mụn viêm/mụn mủ · `blackheads` Mụn đầu đen, lỗ chân lông to · `dark_spots` Thâm/nám/đốm nâu · `dullness` Da xỉn màu · `aging` Nếp nhăn/lão hóa · `redness` Đỏ, kích ứng · `dehydration` Thiếu nước, da khô căng · `oiliness` Dầu thừa |
| 3 | `sensitivity` | Da bạn có dễ bị đỏ, châm chích, kích ứng khi thử sản phẩm mới không? | chọn 1 | `low` Hiếm khi · `medium` Thỉnh thoảng · `high` Thường xuyên / đã được chẩn đoán (rosacea, viêm da cơ địa) |
| 4 | `avoid` | Bạn muốn tránh thành phần nào? | chọn nhiều | `fragrance` Hương liệu · `alcohol` Cồn khô · `essential_oils` Tinh dầu · `silicone` Silicone · `other` Khác (nhập tay, danh sách tên thành phần) |
| 5 | `experience` | Bạn đã từng dùng hoạt chất mạnh chưa? | chọn nhiều | `none` Chưa · `acids` AHA/BHA/PHA · `retinoid` Retinol/Retinal/Tretinoin · `vitamin_c` Vitamin C nồng độ cao |
| 6 | `budget` | Ngân sách cho mỗi sản phẩm? | chọn 1 | `low` Dưới 250.000đ · `mid` 250.000–600.000đ · `high` Trên 600.000đ · `any` Không giới hạn |
| 7 | `routine_size` | Bạn muốn routine bao nhiêu bước? | chọn 1 | `minimal` 3 bước (rửa mặt, dưỡng ẩm, chống nắng) · `standard` 4–5 bước (thêm serum/toner) · `full` 6 bước trở lên |
| 8 | `makeup` | Bạn có trang điểm hoặc dùng kem chống nắng hằng ngày không? | chọn 1 | `none` Không · `sunscreen_only` Chỉ chống nắng · `makeup` Có trang điểm |
| 8b | `makeup_frequency` | *(chỉ hỏi khi câu 8 = `makeup`)* Bạn trang điểm thường xuyên cỡ nào? | chọn 1 | `daily` Hằng ngày · `often` 3–5 lần/tuần · `sometimes` 1–2 lần/tuần hoặc ít hơn |
| 9 | `environment` | Bạn thường ở đâu trong ngày? | chọn 1 | `outdoor` Ngoài trời nhiều, nắng nóng ẩm · `indoor_ac` Trong phòng máy lạnh · `mixed` Cả hai |
| 10 | `style` | Bạn thích trường phái chăm da nào? | chọn 1 | `western` Âu-Mỹ: ít bước, hoạt chất đặc trị, hiệu quả rõ · `korean` Hàn: nhiều lớp, cấp ẩm, dịu nhẹ, da căng bóng · `no_preference` Không quan tâm / chưa biết |

> Quiz **không hỏi về mang thai/cho con bú**. Vấn đề này thuộc tư vấn y khoa, để bác sĩ quyết định. Kết quả luôn có cảnh báo chung (xem `rules.md` mục 6).

## Quy tắc xử lý đáp án
- Câu 8b chỉ hiện khi câu 8 = `makeup`; không trả lời thì mặc định `daily`. `daily`/`often` -> dầu tẩy trang **mỗi tối**; `sometimes` -> dầu tẩy trang **chỉ vào ngày có trang điểm** (riêng trường phái Hàn vẫn dùng mỗi tối vì double cleansing).
- Câu 6 `budget` là **trần giá mỗi sản phẩm** (`low` ≤ 250.000đ, `mid` ≤ 600.000đ, `high`/`any` không giới hạn). Hết lựa chọn thì engine nới lên một mức và ghi chú trong kết quả.
- Câu 10 = `no_preference` -> `style = neutral`, engine tự chọn sản phẩm theo điểm, không cộng điểm trường phái.
- Câu 10 = `western` hoặc `korean` là **ưu tiên mềm** (cộng điểm), không lọc cứng. Nếu thiếu sản phẩm hợp trường phái ở một bước thì lấy sản phẩm `neutral`/trường phái còn lại và ghi chú trong kết quả.
- Câu 10 không được phép ghi đè các luật an toàn (da nhạy cảm, thành phần cần tránh, xung đột hoạt chất).
- Câu 1 = `unsure` -> suy ra từ câu 2 (có `oiliness`/`acne`/`blackheads` => `combination`, có `dehydration` => `dry`, còn lại => `normal`) và đánh dấu `skin_type_inferred = true`.
- Câu 3 = `high` -> bật `sensitive_mode`: ưu tiên không hương liệu/không cồn, bỏ hoạt chất mạnh khỏi routine.
- Câu 5 không có `retinoid` -> chỉ đề xuất retinoid nồng độ thấp, bắt đầu 2 đêm/tuần.
- Câu 2 chọn quá 3 -> chặn ở giao diện.

## Đầu ra: hồ sơ da (skin profile)
```json
{
  "skin_type": "combination",
  "concerns": ["acne", "dark_spots"],
  "sensitivity": "medium",
  "avoid_tags": ["fragrance"],
  "avoid_ingredients": [],
  "experience": ["acids"],
  "budget_tier": "mid",
  "steps_wanted": 5,
  "oil_cleanser": "none",
  "climate": "humid",
  "style": "korean"
}
```

## Câu cần cậu duyệt
1. 10 câu như vậy đủ chưa, có muốn thêm tuổi hoặc giới tính không? (Chúng ảnh hưởng ít tới skincare cơ bản nên mình để ngoài MVP.)
2. Ngân sách tính theo từng sản phẩm hay cho cả routine? Bản nháp đang tính theo từng sản phẩm vì dễ lọc hơn.
3. Có cần câu về tình trạng sức khỏe/thuốc đang dùng (ví dụ đang uống isotretinoin) không? Mình đề xuất thêm một dòng cảnh báo cuối kết quả thay vì thêm câu.
