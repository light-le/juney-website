# Hướng dẫn sửa nội dung website Tiệm Nhà Juney

Toàn bộ chữ và hình trên trang chủ nằm trong các file `.csv` ở thư mục **`content/`**.
Hình ảnh nằm trong thư mục **`images/`**. Sửa xong và bấm *Commit* là khoảng 1–2 phút sau
website tự cập nhật.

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
| `site.csv` | Mọi câu chữ cố định trên trang (tiêu đề, đoạn văn, nút, chân trang) | `key` (đừng sửa), `value` (chữ hiển thị), `note` (ghi chú vị trí) |
| `hero.csv` | Ảnh bìa trượt ở đầu trang; mỗi dòng = 1 ảnh | `image`, `alt` (mô tả ảnh), `link`, `position` |
| `nav.csv` | Menu trên cùng và các mục khi rê chuột | `menu`, `column` (cột số mấy), `heading` (nhóm chữ nhỏ màu xanh nhạt), `label`, `link` |
| `new_products.csv` | Mục **Sản phẩm mới** | `name`, `price`, `old_price` (giá cũ, có thể bỏ trống), `image`, `link` |
| `categories.csv` | Các tab của mục **Sản phẩm khác** (Nhẫn, Vòng tay…) | `category`, `link` (link của nút "Khám phá thêm") |
| `products.csv` | Sản phẩm trong từng tab | `category` (phải trùng tên trong categories.csv), `name`, `price`, `old_price`, `image`, `link` |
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

Vào tab **Actions** trên GitHub. Nếu thấy dấu ❌ đỏ, bấm vào → bấm *build* → mở bước
**Build site from content/*.csv**. Ở đó có danh sách lỗi và chỉ rõ cần sửa file nào, dòng nào
(ví dụ: hình không có trong thư mục `images`, gõ sai tên tab). Sửa xong và Commit lại là được;
trong lúc đó website vẫn giữ phiên bản cũ, không bị hỏng.
