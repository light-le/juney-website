# Hướng dẫn sửa nội dung website Tiệm Nhà Juney

Có hai nơi để sửa:

- **Sản phẩm** (nhẫn, vòng tay, vòng cổ, mặt dây): sửa trong **Google Drive**, xem phần ngay dưới đây.
- **Chữ và hình cố định** (ảnh bìa, menu, câu chữ, chân trang…): nằm trong các file `.csv` ở thư mục
  **`content/`** trên GitHub, hình nằm trong thư mục **`images/`**. Sửa xong và bấm *Commit* là khoảng
  1–2 phút sau website tự cập nhật.

## Sản phẩm: sửa trong Google Drive

Trong Drive, thư mục `juney_website/Categories/` có 4 thư mục: **Ring** (nhẫn), **Bracelet** (vòng tay),
**Necklace** (vòng cổ), **Pendant** (mặt dây & charm). Mỗi thư mục có:

1. **Một bảng tính** (ví dụ *Ring – sản phẩm*): mỗi dòng là một sản phẩm. Tab *Hướng dẫn* trong
   bảng giải thích từng cột. Những điều quan trọng:
   - **Mã sản phẩm** có dạng `RING_0001` (nhẫn), `BCL_0001` (vòng tay), `NKL_0001` (vòng cổ),
     `PDT_0001` (mặt dây). Mỗi mã chỉ dùng một lần.
   - **Trạng thái**: `Đang bán` (hiện bình thường), `Đã bán` (vẫn hiện, có dấu "Đã bán", xếp cuối),
     `Ẩn` (không hiện trên web, dùng khi đang soạn).
   - **Giá**: chỉ gõ số, ví dụ `1088000`. Có giá khuyến mãi thì giá gốc sẽ hiện gạch ngang.
   - **Sản phẩm mới** = `Có` thì sản phẩm hiện ở mục *Sản phẩm mới* trên trang chủ.
   - Loại đá, Sắc màu đá, Khung nhẫn / Chất liệu dùng cho **bộ lọc** trên trang danh mục, nên chọn
     từ danh sách có sẵn cho thống nhất.
   - Cột *Ghi chú nội bộ* không bao giờ hiện lên web.
2. **Hình sản phẩm**: tên file bắt đầu bằng mã sản phẩm, sau đó là số thứ tự ảnh:
   `RING_0001_01.jpg`, `RING_0001_02.jpg`… Ảnh `01` là ảnh chính. Chữ hoa hay thường đều được.
   Nên dùng ảnh vuông, tối thiểu 1000 × 1000. Muốn đổi ảnh thì tải ảnh mới lên với **đúng tên cũ**
   (xoá ảnh cũ đi), muốn bỏ ảnh thì xoá file.

**Bao lâu thì lên web?** Mỗi giờ website tự kiểm tra Drive một lần, có thay đổi là tự cập nhật.
Muốn lên ngay: GitHub → tab **Actions** → *Dev – build & deploy to GitHub Pages* → **Run workflow**.

**Đừng** đổi tên thư mục, đừng sửa dòng tiêu đề (dòng 1) của bảng và mỗi thư mục chỉ để **một**
bảng tính. Nếu bảng có lỗi (gõ sai mã, sai trạng thái, giá có chữ…), website giữ nguyên phiên bản cũ;
xem lỗi ở phần *Nếu website không cập nhật* cuối trang.

Hiện tại trang đang chạy bản thử (dev) trên GitHub Pages. Địa chỉ xem trang nằm trong
*Settings → Pages* của repo, dạng `https://<tên-tài-khoản>.github.io/<tên-repo>/`.

## Cách sửa nhanh nhất (ngay trên GitHub)

1. Mở repo trên GitHub → vào thư mục `content` → bấm vào file cần sửa.
2. Bấm biểu tượng **cây bút ✏️** (Edit) ở góc phải.
3. Sửa chữ → bấm **Commit changes…** → **Commit changes**.

**Lưu ý khi sửa trực tiếp:** mỗi dòng là một mục, các cột cách nhau bằng dấu phẩy `,`.
Nếu nội dung **có dấu phẩy**, phải đặt cả đoạn trong ngoặc kép, ví dụ:

```
story_lead,"Juney tin rằng, món trang sức đẹp nhất là…",Câu mở đầu in đậm
```

Không xoá hay đổi tên **dòng đầu tiên** (tên cột).

## Cách dễ hơn: sửa bằng Google Sheets

1. Tải file `.csv` về máy (nút **Download raw file**).
2. Mở Google Sheets → *Tệp → Nhập* → chọn file vừa tải.
3. Sửa như bảng tính bình thường.
4. *Tệp → Tải xuống → Giá trị được phân tách bằng dấu phẩy (.csv)*.
5. Trên GitHub: vào thư mục `content` → *Add file → Upload files* → kéo file vào, **giữ đúng tên file cũ** → Commit.

Nếu dùng Excel thì khi lưu chọn **CSV UTF-8**, nếu không chữ tiếng Việt sẽ bị lỗi (website sẽ báo lỗi và không cập nhật).

## Thêm / đổi hình

1. Vào thư mục `images` → *Add file → Upload files* → tải hình lên → Commit.
2. Ghi **đúng tên file** (kể cả chữ hoa/thường và đuôi `.jpg` / `.png`) vào cột `image` trong file CSV.
   Cũng có thể dán link hình đầy đủ (bắt đầu bằng `https://`).

Kích thước nên dùng:

| Hình | Kích thước đề nghị |
|---|---|
| Ảnh bìa (hero) | ngang, tối thiểu 1920 × 1000 |
| Sản phẩm, viên đá | vuông, tối thiểu 600 × 600 |
| Thẻ bộ sưu tập | dọc, tỉ lệ 325 × 450 (ví dụ 650 × 900) |

## Mỗi file dùng để làm gì

| File | Nội dung | Các cột |
|---|---|---|
| `site.csv` | Mọi câu chữ cố định (tiêu đề, đoạn văn, nút, chân trang, chữ trên trang sản phẩm như nút *Đặt mua ngay*, link đặt hàng, nội dung *Vận chuyển* và *Chính sách đổi trả*) | `key` (đừng sửa), `value` (chữ hiển thị), `note` (ghi chú vị trí) |
| `hero.csv` | Ảnh bìa trượt ở đầu trang; mỗi dòng = 1 ảnh | `image`, `alt` (mô tả ảnh), `link`, `position` |
| `nav.csv` | Menu trên cùng và các mục khi rê chuột | `menu`, `column` (cột số mấy), `heading` (nhóm chữ nhỏ màu xanh nhạt), `label`, `link` |
| `categories.csv` | Các danh mục (Nhẫn, Vòng tay…): tên tab trên trang chủ, tiêu đề và đoạn giới thiệu trên nền xanh của trang danh mục | `category` (tên tab), `slug` (địa chỉ trang, đừng sửa), `drive_folder`, `code_prefix` (đừng sửa), `filter_frame_label` (tên bộ lọc khung/chất liệu), `title`, `description` |
| `new_products.csv`, `products.csv` | Sản phẩm **mẫu**, chỉ hiện khi chưa có sản phẩm thật trong Google Drive | `name`, `price`, `old_price`, `image`, `link` |
| `collections.csv` | Thẻ **Các bộ sưu tập** | `title`, `image` (bỏ trống = nền xanh đậm), `link` |
| `stones.csv` | Mục **Chọn viên đá bạn yêu thích** | `name` (tên tiếng Việt), `english_name` (dòng thứ hai), `image`, `link` |
| `footer_links.csv` | Hai cột link ở chân trang | `column` (VỀ TIỆM / GÓC HỖ TRỢ), `label`, `link` |
| `social.csv` | Biểu tượng mạng xã hội | `name`, `icon`, `link` |

Mẹo:

- **position** trong `hero.csv`: `behind_menu` = ảnh nằm phía sau logo và menu (như ảnh nhẫn),
  `below_menu` = ảnh bắt đầu bên dưới menu, phần trên giữ nền trắng.
- Trong `collections.csv`, dùng dấu `|` để **xuống dòng**: `hơi ấm|vùng baltic`.
- Chữ in hoa trên website được tạo tự động, gõ chữ thường cũng được.
- Link chưa có trang thì để `#`.

## Nếu website không cập nhật

Vào tab **Actions** trên GitHub. Nếu thấy dấu ❌ đỏ, bấm vào lần chạy đó:

- **Lỗi ở bảng sản phẩm (Google Drive):** kéo xuống phần **Summary**, có dòng *Chưa cập nhật được
  sản phẩm* kèm danh sách lỗi, ghi rõ bảng nào, dòng nào, sai gì. Sửa trong Google Sheets rồi chờ lần
  kiểm tra kế tiếp (hoặc bấm *Run workflow*).
- **Lỗi ở file CSV:** bấm *build* → mở bước **Build site from content/*.csv**. Ở đó chỉ rõ cần sửa
  file nào, dòng nào (ví dụ: hình không có trong thư mục `images`). Sửa xong và Commit lại là được.

Trong lúc đó website vẫn giữ phiên bản cũ, không bị hỏng.
