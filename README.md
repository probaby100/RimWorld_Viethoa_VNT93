# Việt Hóa RimWorld 1.7 Toàn Diện — Core & 5 DLC (VNT93)

> **Dịch bởi AI - Hiệu chỉnh bởi VNT93.**  
> **Bản dịch này là miễn phí, nếu bạn trả tiền cho bản dịch này, bạn đã bị lừa.**

---

## 1. Giới thiệu tổng quan

Đây là bộ Mod Việt hóa hoàn chỉnh (**1.623 tệp**, gồm **1.615 tệp ngôn ngữ XML/TXT chuẩn hóa** và 8 tệp cấu hình/tài nguyên đi kèm — đã kiểm định tương thích **`1.7.5028 rev893`**) dành cho tựa game mô phỏng xây dựng thuộc địa viễn tưởng ***RimWorld*** của Ludeon Studios, bao phủ trọn vẹn bản gốc **Core** cùng toàn bộ **5 bản mở rộng (DLC) chính thức**:

- **Royalty** *(Đế Chế Tan Vỡ, tước hiệu Hoàng gia, liên kết & kỹ năng tâm linh Psycast)*
- **Ideology** *(Hệ tư tưởng tín ngưỡng, hạt nhân tư tưởng, nghi lễ & vai trò thuộc địa)*
- **Biotech** *(Di truyền học chủng gen, huyết tộc Sanguophage, sinh nở & điều khiển cơ giới)*
- **Anomaly** *(Thực thể Hư Không, cột đá hắc ám, nghi lễ tâm linh hắc ám & sổ tay dị thể)*
- **Odyssey** *(Tàu phản trọng lực Gravship, du hành quỹ đạo, trạm không gian & Tổ Chúa Cơ Giới)*

### Điểm nổi bật về kỹ thuật & chất lượng bản dịch:
- **An toàn tuyệt đối — Mod độc lập 100% XML/TXT thuần túy:** Không chứa bất kỳ tệp `.exe` hay `.dll` can thiệp mã nguồn nào, **không chỉnh sửa hay ghi đè bất kỳ tệp gốc nào của game**.
- **Tương thích linh hoạt mọi cấu hình DLC (`1.5` / `1.6` / `1.7`):** Tệp `LoadFolders.xml` tích hợp điều kiện `IfModActive` tự động nhận diện chính xác các DLC bạn đang bật — dù bạn chỉ chơi bản gốc Core hay cài đủ cả 5 DLC đều chạy mượt, **không báo lỗi đỏ (Red Error)**.
- **Tương thích song song với các Mod Việt hóa bên thứ ba:** Sử dụng định danh thư mục ngôn ngữ riêng `Vietnamese (Tiếng Việt - Vnt93)` kèm tiền tố phân hệ (`Core_`, `Royalty_`, `Ideology_`, `Biotech_`, `Anomaly_`, `Odyssey_`) để tránh xung đột `TryRegisterFileIfNew`, đồng thời engine RimWorld vẫn tự động nạp các thư mục `Languages/Vietnamese/` từ những Mod cộng đồng khác bạn cài thêm.
- **Kiểm định đa tầng chuẩn v6.0 & đối chiếu trực tiếp mã máy C# (`Assembly-CSharp.dll` — `1.7.5028 rev893`):**
  - Vượt qua **12 nhóm chốt chặn kỹ thuật (`G01`–`G12`)** với `0 ERROR | 0 WARN` và `25/25` kịch bản kiểm thử hồi quy.
  - Chuẩn hóa toàn bộ quy tắc ghép câu động `GrammarResolver` (`RulePackDef` + **45 tệp kho từ `Words/*.txt`** trong tổng số **73 tệp `Strings/**/*.txt`** khớp 1:1 từng dòng với bản gốc), trật tự biến sở hữu cách, vai trò `TargetA/B/C`, phân biệt rạch ròi `HediffDef` (*vết thương/sẹo*) với `DamageDef` (*loại sát thương*), đồ đa chất liệu `madeFromStuff` và toàn bộ nhãn phím tắt sinh tự động (`ImpliedDefs`).

---

## 2. Cấu trúc thư mục

- 📄 **`README.md`**: Tài liệu giới thiệu, hướng dẫn cài đặt và sử dụng bạn đang đọc.
- 📁 **`RimWorld_TiengViet_VNT93/`**: Thư mục Mod Việt hóa hoàn chỉnh (**`1.623` tệp**, gồm **`1.615` tệp ngôn ngữ XML/TXT chuẩn hóa**, `packageId: vnt93.rimworld.tiengviet`, tương thích **`1.7.5028 rev893`**) sẵn sàng chép thẳng vào thư mục `Mods` của game.
- 📊 **`Tra cứu thuật ngữ Rimworld.xlsx`**: Bảng tra cứu dành cho người chơi gồm **4.917 mục đối chiếu Việt – Anh** chia làm **8 tab** chủ đề (Vật phẩm & Vũ khí, Công trình & Tàu, Kỹ năng & Chỉ số, Tính cách/Gen & Tâm lý, Y tế/Nghiên cứu & Phép, Sinh vật/Phe & Tư tưởng), tích hợp **Ô tra cứu tức thì** hỗ trợ gõ có dấu, không dấu hoặc tiếng Anh kèm nút mở thẳng **RimWorld Wiki** và **Google**.
- 📘 **`Thư viện dịch thuật.json`**: Từ điển **529 thuật ngữ cốt lõi** chuẩn hóa xuyên suốt Core và 5 DLC (`translationVi`, `shortUiVi`, `xmlCase`, `uiFixed`, `deprecatedVi`).
- 📝 **`Hướng dẫn AI dịch.md`**: Bộ quy tắc dịch thuật & kiểm định kỹ thuật chuẩn v6.0 dành cho AI / cộng tác viên muốn dịch mở rộng thêm các Mod khác theo đúng chuẩn thuật ngữ của bản Việt hóa này.

---

## 3. Hướng dẫn cài đặt (Siêu đơn giản)

1. Mở thư mục gốc cài đặt game ***RimWorld*** (nơi chứa tệp `RimWorldWin64.exe` và thư mục `Mods`).
2. Copy nguyên thư mục **`RimWorld_TiengViet_VNT93`** dán vào trong thư mục **`Mods`** của game sao cho đúng đường dẫn:
   ```text
   <Thư_mục_RimWorld>/Mods/RimWorld_TiengViet_VNT93/About/About.xml
   ```
3. Mở game ***RimWorld*** ➔ vào mục **Mods** ➔ tích bật **`RimWorld Tiếng Việt (VNT93)`** (đặt bên dưới `Core` và các DLC chính thức, hoặc bấm nút **Auto-sort**), sau đó lưu và để game tải lại.
4. Tại màn hình chính (hoặc trong *Options*), bấm vào biểu tượng **Quả Địa Cầu (Select Language)** ở góc phải màn hình ➔ chọn **`Vietnamese (Tiếng Việt - Vnt93)`** (hiển thị tên **`Tiếng Việt (VNT93)`**) là hoàn tất!

### Cách gỡ bỏ (nếu muốn về nguyên bản tiếng Anh)
- Chỉ cần đổi ngôn ngữ ở biểu tượng Quả Địa Cầu về **English**, hoặc tắt / xóa thư mục `Mods/RimWorld_TiengViet_VNT93` — game trở về nguyên gốc ngay lập tức vì không có bất kỳ tệp gốc nào bị thay đổi.

---

## 4. Mẹo tra cứu Wiki & dịch thêm Mod phụ

- **Khi muốn xem công thức hoặc hướng dẫn trên Wiki tiếng Anh:** Mở tệp **`Tra cứu thuật ngữ Rimworld.xlsx`**, gõ tên tiếng Việt đang thấy trong game (ví dụ: *`Thép nhựa`*, *`thep nhua`*, *`Tàu phản trọng lực`*, *`Hút tuổi trẻ`*) vào ô màu vàng `B5` ở tab **`1. Tra Cứu Nhanh`** để xem ngay tên gốc tiếng Anh và bấm nút mở thẳng trang **RimWorld Wiki**.
- **Khi muốn dùng AI dịch thêm các Mod trên Steam Workshop / NexusMods:** Cung cấp kèm 2 tệp **`Hướng dẫn AI dịch.md`** và **`Thư viện dịch thuật.json`** cho AI để bản dịch Mod phụ khớp 100% hệ thống thuật ngữ với game gốc.

---

## 5. Thông tin Ghi công (Credits)

- **Bản dịch Tiếng Việt & Kiểm định kỹ thuật:** Dịch bởi **AI** — Hiệu chỉnh & biên tập bởi **Văn Ngọc Tuyên (VNT93)**.
- **Trò chơi gốc & Dữ liệu ngôn ngữ tham chiếu:** ***RimWorld*** thuộc bản quyền của **Ludeon Studios** (`https://rimworldgame.com/`).

### Mẫu thông tin Credit để dán lên trang mô tả NexusMods / Steam Workshop:
> **Credits & Distribution Notice:**
> - **RimWorld Vietnamese Localization (`vnt93.rimworld.tiengviet`):** Translated with AI assistance, curated, verified, and edited by **VNT93** (100% Free Localization for the community).
> - **Pure XML/TXT Language Mod:** Contains only standard RimWorld `DefInjected`, `Keyed`, and `Strings` localization files (`LoadFolders.xml` multi-DLC aware, compatible with RimWorld 1.5 / 1.6 / 1.7 — verified on `1.7.5028 rev893` + Royalty, Ideology, Biotech, Anomaly & Odyssey). Zero executables (`.exe`) and zero custom assemblies (`.dll`).
