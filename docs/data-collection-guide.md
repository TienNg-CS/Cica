# Hướng dẫn thu thập dữ liệu sản phẩm (cho Antigravity / người nhập liệu)

Mục tiêu: điền **400–500 sản phẩm chăm sóc da bán tại Việt Nam** vào file CSV để web đề xuất routine chính xác.
Độ chính xác của routine phụ thuộc trực tiếp vào độ đúng của dữ liệu này, nên **thà để trống hoặc ghi "neutral" còn hơn đoán**.

## File cần dùng
| File | Dùng để |
|------|---------|
| `data/templates/products_template.csv` | File trống (chỉ có hàng tiêu đề). **Copy file này ra rồi điền.** |
| `data/templates/products_example.csv` | 2 dòng ví dụ đã điền đúng, để tham khảo |

Mở bằng Excel hoặc Google Sheets đều được. Khi lưu, chọn **CSV UTF-8** (để không lỗi tiếng Việt).

## Các cột
| Cột | Bắt buộc | Điền gì |
|-----|:--:|---------|
| `name` | ✓ | Tên sản phẩm đầy đủ như trên bao bì |
| `brand` | ✓ | Thương hiệu |
| `category` | ✓ | `oil_cleanser`, `cleanser`, `toner`, `essence`, `serum`, `treatment`, `moisturizer`, `sunscreen`, `mask`, `exfoliant` |
| `price_vnd` | ✓ | Giá bán lẻ (VNĐ, số nguyên, ví dụ `180000`) |
| `size_ml` | ✓ | Dung tích (ml hoặc g), số nguyên |
| `style` | ✓ | `korean` (thương hiệu/công thức Hàn), `western` (Âu-Mỹ), `neutral` (Việt, Nhật, khó phân loại hoặc không chắc) |
| `origin_country` |  | Mã nước: `KR`, `US`, `FR`, `JP`, `VN`... |
| `texture` |  | `gel`, `lotion`, `cream`, `oil`, `foam`, `water`, `balm` |
| `skin_types` | ✓ | Loại da phù hợp, ngăn cách bằng `|`: `oily`, `dry`, `combination`, `normal`, `sensitive`. Ví dụ `oily|combination` |
| `concerns` |  | Vấn đề da hướng tới, ngăn cách bằng `|`: `acne`, `blackheads`, `dark_spots`, `dullness`, `aging`, `redness`, `dehydration`, `oiliness` |
| `has_fragrance` | ✓ | TRUE nếu bảng thành phần có Parfum/Fragrance |
| `has_drying_alcohol` | ✓ | TRUE nếu có cồn khô (Alcohol Denat., SD Alcohol) |
| `has_essential_oils` | ✓ | TRUE nếu có tinh dầu (Lavandula..., Citrus... Oil) |
| `is_comedogenic_risk` |  | TRUE nếu có thành phần dễ bít tắc (để trống nếu không chắc) |
| `spf` | chỉ chống nắng | Số SPF, ví dụ `50` |
| `pa` | chỉ chống nắng | `PA+`, `PA++`, `PA+++`, `PA++++` |
| `sunscreen_type` | chỉ chống nắng | `chemical`, `mineral`, `hybrid` |
| `strength` | ✓ | Độ mạnh hoạt chất (xem bên dưới) |
| `time_of_day` | ✓ | `am` (sáng), `pm` (tối), `both` |
| `ingredients_raw` | ✓ | **Chép nguyên văn** bảng thành phần (INCI), cách nhau bằng dấu phẩy |
| `image_url`, `buy_url` |  | Link ảnh, link mua |
| `source` | ✓ | Link trang bạn lấy dữ liệu (trang chính hãng hoặc cửa hàng uy tín) |

### `strength`
- `strong`: retinoid (retinol, retinal, tretinoin, adapalene), benzoyl peroxide, AHA >= 5%, BHA >= 2%
- `moderate`: vitamin C dạng L-ascorbic acid, AHA/BHA nồng độ thấp
- `mild`: niacinamide, azelaic acid, PHA, hoạt chất dịu nhẹ
- `none`: không có hoạt chất đặc trị (sữa rửa mặt thường, kem dưỡng cơ bản...)

## Quy tắc quan trọng
1. **Chép nguyên văn thành phần** từ bao bì/trang chính hãng. Không tự suy đoán, không dịch, không bỏ bớt.
2. Không bịa dữ liệu. Không tìm được thì để trống (trừ cột bắt buộc, khi đó bỏ sản phẩm đó đi).
3. Mỗi sản phẩm **một dòng**. Cùng sản phẩm khác dung tích thì tách thành các dòng riêng.
4. Giá theo VNĐ ở thời điểm thu thập.
5. Chỉ dùng đúng các giá trị liệt kê ở trên (đúng chính tả, chữ thường).
6. Không điền các cột khác ngoài bảng trên, không đổi tên cột.

## Kiểm tra dữ liệu trước khi gửi
Sau khi điền xong, chạy script kiểm tra (từ thư mục gốc dự án):
```bash
python backend/scripts/validate_products.py data/ten_file_cua_ban.csv
```
Script báo `ERROR` (phải sửa) và `WARN` (nên xem lại) kèm số dòng. Hết `ERROR` thì xuất JSON:
```bash
python backend/scripts/validate_products.py data/ten_file_cua_ban.csv --out data/products.json
```

## Câu lệnh mẫu để dán cho Antigravity
> Bạn hãy thu thập dữ liệu khoảng 400–500 sản phẩm chăm sóc da (skincare) đang bán tại Việt Nam, đủ các loại: dầu tẩy trang, sữa rửa mặt, toner, essence, serum, đặc trị, kem dưỡng, kem chống nắng, mặt nạ, tẩy da chết. Gồm cả thương hiệu Hàn, Âu-Mỹ và Việt Nam, nhiều mức giá.
> Điền vào file CSV theo đúng mẫu `data/templates/products_template.csv` (xem ví dụ ở `data/templates/products_example.csv`) và đọc kỹ `docs/data-collection-guide.md`.
> Yêu cầu bắt buộc: chép **nguyên văn** bảng thành phần (INCI) từ trang chính hãng hoặc cửa hàng uy tín và ghi link vào cột `source`; **không bịa dữ liệu**, thiếu thông tin thì bỏ qua sản phẩm đó; chỉ dùng đúng các giá trị cho phép của từng cột; mỗi sản phẩm một dòng.
> Lưu CSV UTF-8 vào `data/products_raw.csv`, rồi chạy `python backend/scripts/validate_products.py data/products_raw.csv` và sửa hết `ERROR` trước khi báo hoàn thành.

## Sau khi có dữ liệu
Dữ liệu từ máy thu thập vẫn có thể sai. Chọn ngẫu nhiên khoảng 30 sản phẩm, so lại bảng thành phần và giá với nguồn gốc (`source`) trước khi nạp thật vào database.
Nạp vào Supabase:
```bash
python backend/scripts/seed.py --products data/products.json
```
