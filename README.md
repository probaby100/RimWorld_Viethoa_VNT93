# Việt Hóa RimWorld — Toàn Diện Core & 5 DLC (VNT93)

<p align="center">
  <img src="Hướng%20dẫn/Media/RimWorld_VietHoa_Banner.png" alt="Việt Hóa RimWorld — Core & Full DLC (VNT93)" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Phi%C3%AAn%20b%E1%BA%A3n-v1.7.5028.2-2ea44f?style=flat-square" alt="Phiên bản: v1.7.5028.2">
  <img src="https://img.shields.io/badge/T%C6%B0%C6%A1ng%20th%C3%ADch-RimWorld%201.5%20%2F%201.6%20%2F%201.7-0969da?style=flat-square" alt="Tương thích: RimWorld 1.5 / 1.6 / 1.7">
  <img src="https://img.shields.io/badge/%C4%90%E1%BB%99%20ph%E1%BB%A7-100%25%20Core%20%2B%205%20DLC-8250df?style=flat-square" alt="Độ phủ: 100% Core + 5 DLC">
  <img src="https://img.shields.io/badge/An%20to%C3%A0n-100%25%20XML%2FTXT%20thu%E1%BA%A7n%20t%C3%BAy-1f883d?style=flat-square" alt="An toàn: 100% XML/TXT thuần túy">
  <img src="https://img.shields.io/badge/Ph%C3%A1t%20h%C3%A0nh-Mi%E1%BB%85n%20ph%C3%AD%20%E2%80%A2%20VNT93-d97706?style=flat-square" alt="Phát hành: Miễn phí • VNT93">
</p>

> [!IMPORTANT]
> **Dịch bởi AI — Hiệu chỉnh bởi VNT93.**  
> **Bản dịch này hoàn toàn miễn phí. Nếu bạn phải trả tiền để mua bản dịch này, bạn đã bị lừa.**

---

## 📊 Tổng quan nhanh

| Hạng mục | Thông tin |
| :--- | :--- |
| **Tựa game & DLC hỗ trợ** | ***RimWorld*** `1.5` / `1.6` / `1.7` *(đã kiểm định `1.7.5028 rev893`)* — **Core** + đủ **5 DLC**: *Royalty*, *Ideology*, *Biotech*, *Anomaly*, *Odyssey* |
| **Quy mô gói ngôn ngữ** | **`1.622` tệp** gồm **`1.615` tệp ngôn ngữ XML/TXT chuẩn hóa** + 7 tệp cấu hình/tài nguyên (`packageId: vnt93.rimworld.tiengviet`) |
| **Kiểm định chất lượng** | Vượt **12/12 chốt chặn kỹ thuật (`G01`–`G12`)** & **16 lăng kính xưng hô** (`0` lỗi / `0` cảnh báo), `25/25` kịch bản hồi quy, khớp 1:1 `73` tệp `Strings/**/*.txt` (`45` kho từ `Words/*.txt`) |
| **Tương thích DLC & Mod** | Tự nhận diện DLC qua `LoadFolders.xml` (`IfModActive`, 0 Red Error khi thiếu DLC) • Chạy song song mượt với các Mod Việt hóa cộng đồng khác |
| **Cơ chế cài đặt** | **Mod ngôn ngữ XML/TXT thuần túy** • **0 tệp `.exe`**, **0 tệp `.dll`** • Không sửa đổi bất kỳ tệp gốc nào của game |

---

## ✨ Tính năng nổi bật

- **Phủ trọn vẹn bản gốc Core & cả 5 bản mở rộng chính thức:**
  - **Royalty:** *Đế Chế Tan Vỡ*, tước hiệu Hoàng gia, liên kết & kỹ năng tâm linh Psycast.
  - **Ideology:** Hệ tư tưởng tín ngưỡng, hạt nhân tư tưởng, nghi lễ & vai trò thuộc địa.
  - **Biotech:** Di truyền học chủng gen, huyết tộc Sanguophage, sinh nở & điều khiển cơ giới.
  - **Anomaly:** Thực thể Hư Không, cột đá hắc ám, nghi lễ tâm linh hắc ám & sổ tay dị thể.
  - **Odyssey:** Tàu phản trọng lực Gravship, du hành quỹ đạo, trạm không gian & Tổ Chúa Cơ Giới.
- **Linh hoạt mọi cấu hình DLC (`1.5` / `1.6` / `1.7`):** Dù bạn chỉ chơi bản gốc *Core* hay sở hữu đủ 5 DLC, tệp `LoadFolders.xml` sẽ tự kích hoạt đúng phân hệ tương ứng mà không báo lỗi đỏ (*Red Error*).
- **Chống xung đột với Mod Việt hóa bên thứ ba:** Định danh thư mục ngôn ngữ riêng `Vietnamese (Tiếng Việt - Vnt93)` kèm tiền tố phân hệ (`Core_`, `Royalty_`, `Ideology_`, `Biotech_`, `Anomaly_`, `Odyssey_`) tránh xung đột `TryRegisterFileIfNew`, trong khi game vẫn tự nạp thư mục `Languages/Vietnamese/` của các mod cộng đồng khác.
- **Chuẩn hóa ngữ pháp ghép câu động (`GrammarResolver`):** Đối chiếu trực tiếp mã nguồn `Assembly-CSharp.dll` (`1.7.5028 rev893`), phân biệt rạch ròi `HediffDef` *(vết thương/sẹo)* với `DamageDef` *(loại sát thương)*, đồ đa chất liệu `madeFromStuff` và toàn bộ nhãn tự sinh `ImpliedDefs`.

---

## 📥 Hướng dẫn cài đặt

1. Mở thư mục gốc cài đặt game ***RimWorld*** (nơi chứa tệp `RimWorldWin64.exe` và thư mục `Mods/`).
2. Mở **`Thư mục Việt Hóa/`**, chép nguyên thư mục **`RimWorld_TiengViet_VNT93/`** dán vào trong thư mục **`Mods/`** của game sao cho đúng đường dẫn:
   ```text
   <Thư_mục_RimWorld>/Mods/RimWorld_TiengViet_VNT93/About/About.xml
   ```
3. Mở game ***RimWorld*** → vào mục **Mods** → tích bật **`RimWorld Tiếng Việt (VNT93)`** *(đặt bên dưới `Core` và các DLC chính thức, hoặc bấm **Auto-sort**)*, lưu lại để game tải lại.
4. Tại màn hình chính *(hoặc trong Options)*, bấm vào biểu tượng **Quả Địa Cầu (Select Language)** ở góc phải màn hình → chọn **`Vietnamese (Tiếng Việt - Vnt93)`** *(hiển thị tên **`Tiếng Việt (VNT93)`**)* là hoàn tất!

---

## 🔍 Tra cứu Wiki & Dịch thêm Mod phụ

- **Tra nhanh tên gốc tiếng Anh để xem hướng dẫn trên RimWorld Wiki:** Mở tệp `Hướng dẫn/Tra cứu thuật ngữ Rimworld.xlsx` (`4.917` mục chia `8` tab), gõ tên tiếng Việt có dấu, không dấu hoặc tiếng Anh vào ô vàng `B5` ở tab **`1. Tra Cứu Nhanh`** để xem tên đối chiếu và mở thẳng **RimWorld Wiki / Google**.
- **Dùng AI dịch thêm Mod trên Steam Workshop / NexusMods:** Đưa kèm `Hướng dẫn/Hướng dẫn AI dịch.md` và `Hướng dẫn/Thư viện dịch thuật.json` (`529` thuật ngữ cốt lõi) cho AI để bản dịch mod phụ đồng nhất 100% thuật ngữ với game gốc.

---

## 📁 Cấu trúc thư mục

```text
4 Rimworld/
├── README.md                                          # Tài liệu hướng dẫn cài đặt & sử dụng
├── .gitignore                                         # Quy tắc loại trừ tệp tạm/nhật ký trên GitHub
├── Thư mục Việt Hóa/
│   └── RimWorld_TiengViet_VNT93/                      # Thư mục Mod sẵn sàng chép vào <RimWorld>/Mods/
│       ├── About/                                     # About.xml, ModIcon.png, Preview.png
│       ├── LoadFolders.xml                            # Tự động nhận diện DLC đang bật (1.5 / 1.6 / 1.7)
│       ├── Core/                                      # 606 tệp ngôn ngữ Core
│       ├── Royalty/                                   # 146 tệp ngôn ngữ DLC Royalty
│       ├── Ideology/                                  # 288 tệp ngôn ngữ DLC Ideology
│       ├── Biotech/                                   # 205 tệp ngôn ngữ DLC Biotech
│       ├── Anomaly/                                   # 180 tệp ngôn ngữ DLC Anomaly
│       └── Odyssey/                                   # 193 tệp ngôn ngữ DLC Odyssey
└── Hướng dẫn/
    ├── Tra cứu thuật ngữ Rimworld.xlsx                # Bảng Excel tra cứu 4.917 mục (8 tab + tra cứu tức thì)
    ├── Thư viện dịch thuật.json                       # Từ điển 529 thuật ngữ cốt lõi chuẩn hóa
    ├── Hướng dẫn AI dịch.md                           # Quy chuẩn dịch thuật & kiểm định v6.0
    └── Media/
        └── RimWorld_VietHoa_Banner.png                # Banner giới thiệu tối giản (1300×372 PNG)
```

---

## 📝 Lịch sử phát hành

<details open>
<summary><b>v1.7.5028.2 (29/12/2026)</b> — Rà soát 16 lăng kính xưng hô & đồng bộ bảng tra cứu Excel</summary>

- **Vá 25 lỗi đại từ, xưng hô, giới tính & vai vế họ hàng trên 13 tệp XML** (qua bộ kiểm toán 16 lăng kính đối chiếu `Data/*/Defs`, `SolidBio` và các gói ngôn ngữ đối chiếu `DE/RU/JP/ZH`):
  - Sửa lỗi vỡ cụm biến sở hữu `[PAWN_possessive]` sau động từ bị động ở tiểu sử `Castaway57`.
  - Thống nhất ngôi tự sự `tôi / của tôi` trong các `ThoughtDef` (`GoJuiceHigh`, `ReignedInThroneroom`, `DryadDied`, `Expectations`, `HumanLeatherApparelHappy`, `PyroUsed`).
  - Chuẩn hóa ngôi thứ 2 số nhiều (`các bạn`) cho kịch bản 5 người `LostTribe` khớp lời thoại mở đầu.
  - Gỡ nam hóa cứng (`hắn`) trên mục tiêu đa giới tính tại `DefeatedHostileFactionLeader`, `NeuralComputation` và `SkipAbduction`.
  - Chuẩn hóa vai vế & độ tuổi cho 9 suy nghĩ họ hàng mất tích (`Core_Thoughts_Memory_Lost.xml`) và gọt tự nhiên cụm `chính bản thân [*_objective]` trong 2 `TaleDef`.
- **Đồng bộ bảng tra cứu người chơi:** Cập nhật khớp `38` ô mô tả trong `Hướng dẫn/Tra cứu thuật ngữ Rimworld.xlsx` (`8` tab, `4.917` dòng, bảo toàn công thức tra cứu nhanh với `0` lỗi).
- **Kiểm định toàn diện:** `1.545/1.545` tệp XML hợp lệ UTF-8 NFC, `0` lỗi biến/thẻ/từ cấm và `0` lỗi tồn đọng khi quét lại toàn bộ 16 lăng kính.

</details>

<details>
<summary><b>v1.7.5028.1 (14/12/2026)</b> — Chuẩn hóa tương thích 1.7.5028 rev893 & bố cục kho GitHub</summary>

- Cập nhật toàn diện bộ ngôn ngữ tương thích **`1.7.5028 rev893`** (`1.622` tệp / `1.615` tệp XML/TXT chuẩn hóa, vượt 12/12 chốt chặn kỹ thuật `G01`–`G12` với `0` lỗi / `0` cảnh báo).
- *(26/12/2026)* Chuẩn hóa cấu trúc kho GitHub theo bố cục 4 mục chuẩn (`Thư mục Việt Hóa/`, `Hướng dẫn/`, `README.md`, `.gitignore`) và bổ sung banner giới thiệu tối giản `1300×372` PNG từ tư liệu gốc trong game (không thay đổi nội dung gói dịch `v1.7.5028.1`).

</details>

<details>
<summary><b>v1.7.5005.2 (30/11/2026) &amp; v1.7.5005.1 (18/11/2026)</b> — Các bản phát hành đầu tiên cho Core &amp; 5 DLC</summary>

- Phát hành bản Việt hóa trọn bộ Core + 5 DLC (*Royalty*, *Ideology*, *Biotech*, *Anomaly*, *Odyssey*) kèm từ điển thuật ngữ Excel (`4.917` mục) và bộ quy chuẩn dịch thuật cho AI.

</details>

---

## 🗑️ Gỡ cài đặt (Trở về nguyên bản 100%)

- Đổi ngôn ngữ ở biểu tượng **Quả Địa Cầu** về **English**, hoặc tắt / xóa thư mục `Mods/RimWorld_TiengViet_VNT93/` khỏi thư mục game.
- Không có bất kỳ tệp gốc nào của game bị sửa đổi.

---

## ⚖️ Bản quyền & Ghi công

- **Bản dịch Tiếng Việt & Kiểm định kỹ thuật:** Dịch bởi **AI** — Hiệu chỉnh & biên tập bởi **Văn Ngọc Tuyên (VNT93)** (100% miễn phí).
- **Trò chơi gốc & Dữ liệu tham chiếu:** ***RimWorld*** thuộc bản quyền của **Ludeon Studios** (`https://rimworldgame.com/`).
