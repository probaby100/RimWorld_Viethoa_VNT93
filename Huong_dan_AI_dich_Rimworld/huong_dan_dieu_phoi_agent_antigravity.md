# HƯỚNG DẪN & MẪU LỆNH ĐIỀU PHỐI TỰ ĐỘNG CHO AGENT TRONG GOOGLE ANTIGRAVITY (RIMWORLD v6.0)

Tài liệu này cung cấp cấu trúc thư mục và quy trình điều phối đồng bộ **bản v6.0** để Agent trong **Google Antigravity IDE** vận hành khép kín chu trình: **`split` (kiểm chứng toàn vẹn XML/TXT) ➔ `next` ➔ Dịch chuẩn v6.0 ➔ `commit` (bắt buộc `--strict --require-glossary` trên 12 nhóm `G01`–`G12` & trượt ngữ cảnh 50 dòng `READ_ONLY`) ➔ `merge` (kiểm định lại toàn cục đối chiếu tệp gốc & xuất báo cáo chất lượng)** cho dự án Việt hóa **[RimWorld](https://store.steampowered.com/app/294100/RimWorld/)**.

## 1. Đồng Bộ 6 Tệp Công Cụ Chuẩn v6.0 Trong Workspace

Đặt đầy đủ 6 tệp cốt lõi (đồng bộ phiên bản **v6.0**) tại thư mục gốc dự án trong Workspace của Antigravity:

| Tệp / Thư mục trong Workspace | Vai trò kỹ thuật trong dây chuyền v6.0 |
| :--- | :--- |
| `quy_tac_dich_rimworld_google_antigravity.md` | Bộ quy tắc chuẩn **v6.0**: bảo vệ ý đồ nhà phát triển, đa nghĩa theo ngữ cảnh, cực cảm xúc `ThoughtDef`, 10 quy tắc biến & phân định rõ phần kiểm định Python vs phần ngữ nghĩa AI. |
| `RimWorld_Glossary_ThuVienChuan.json` | Thư viện **525 thuật ngữ** kèm `uiFixed` (`true` = khóa cứng nhãn / `false` = định hướng ngữ cảnh), `xmlCase`, `shortUiVi` (1–4 âm tiết) và `deprecatedVi`. |
| `kiem_tra_xml_rimworld_v4.py` | Trình kiểm định AST XML & TXT **v6.0** gồm **12 nhóm chốt chặn (`G01`–`G12`)**: so sánh `Counter` thực cho `{...}`, `[...]` và con số cơ chế, ngăn xếp thẻ màu, kế thừa `ParentName`, cực cảm xúc `baseMoodEffect` và bảo vệ `NoTranslate`/`UNUSED`. *(Giữ nguyên tên tệp để tương thích ngược).* |
| `chia_va_ghep_lo_xml_rimworld.py` | Trình chia và ghép lô toàn vẹn **v6.0**: hỗ trợ cả `.xml` (có thuộc tính, thẻ lồng nhau) và `Strings/Words/*.txt`, loại trừ thống nhất `Credits.xml`, chặn trùng `jobSlug`, khóa thứ tự `commit` tuần tự và bắt buộc chạy kiểm định `--strict` cả khi `commit` lẫn sau khi `merge`. |
| `quet_va_bo_sung_thuat_ngu_rimworld.py` | Trình quét & hợp nhất thuật ngữ **v6.0**: dùng chung bảng từ cấm với Linter, phân tầng `Module` chống ghi đè liên DLC, phân giải `ParentName`, gán `uiFixed: false` cho mục mới, tạo `.bak` và ghi nguyên tử. |
| `Nguon_SongNgu_EN_ZH/` | Thư mục nguồn từ [`Ludeon/RimWorld-ChineseSimplified`](https://github.com/Ludeon/RimWorld-ChineseSimplified/blob/master/Core/DefInjected/ChemicalDef/Luciferium.xml) (gồm cả `DefInjected/`, `Keyed/` và `Strings/Words/*.txt`) theo 6 mô-đun [`Ludeon/RimWorld-ChineseTraditional`](https://github.com/Ludeon/RimWorld-ChineseTraditional). |
| `Game_Defs/` *(khuyến nghị mạnh)* | Thư mục [`Data/`](https://steamdb.info/depot/294101/apps/) gốc của game (`Core/Defs` + 5 DLC) để Linter và Scanner phân giải kế thừa `ParentName` (`madeFromStuff`), `baseMoodEffect` của `ThoughtDef` và `<include>` của `RulePackDef`. |
| `BanDich_TiengViet/` | Thư mục nhận tệp `.xml` / `.txt` hoàn chỉnh sau khi vượt qua kiểm định nghiêm ngặt toàn cục. |

## 2. Thứ Tự Thực Thi 4 Pha Phụ Thuộc

1. **Pha 1 (Nền móng & Kho từ đơn)**: `Core/Keyed/Misc_Gameplay.xml`, `Core/Keyed/Menus_Main.xml`, `Core/Keyed/Time.xml`, toàn bộ `Strings/Words/*.txt` và `DefInjected/RulePackDef/`.
2. **Pha 2 (Thực thể, Cơ chế & Giao diện)**: `DefInjected/PawnRelationDef/`, `RoyalTitleDef/`, `BodyPartDef/`, `DamageDef/`, `HediffDef/`, `SkillDef/`, `WorkTypeDef/`, `StatDef/`, `ThingDef/`, `JobDef/`, `TraitDef/`, `GeneDef/`, `XenotypeDef/`, `AbilityDef/`, `MemeDef/`, `PreceptDef/` và phần còn lại của `Keyed/` (như [`Keyed/Messages.xml`](https://github.com/Ludeon/RimWorld-ar/blob/master/Keyed/Messages.xml)).
3. **Pha 3 (Tâm lý & Tiểu sử)**: `DefInjected/ThoughtDef/` và [`Backstories/Backstories.xml`](https://github.com/Ludeon/RimWorld-Finnish/blob/master/Backstories/Backstories.xml).
4. **Pha 4 (Kịch bản & Nhật ký động)**: `DefInjected/TaleDef/` (như [`Tales_Caravan.xml`](https://github.com/Ludeon/RimWorld-Finnish/blob/master/DefInjected/TaleDef/Tales_Caravan.xml)), `InteractionDef/` và `QuestScriptDef/`.

## 3. Mẫu Prompt Điều Phối Chuẩn v6.0 Cho Agent Trong Google Antigravity

Thay `<THU_MUC_NGUON>` và `<THU_MUC_DICH>` vào mẫu dưới đây để giao việc cho Agent:

```text
Bạn là Agent Bản địa hóa cho dự án RimWorld Tiếng Việt (chuẩn v6.0). Hãy dịch và kiểm định toàn bộ `<THU_MUC_NGUON>` sang `<THU_MUC_DICH>` theo đúng quy trình nghiêm ngặt sau:

BƯỚC 0 — ĐỌC QUY TẮC & GLOSSARY v6.0 TRƯỚC KHI DỊCH:
1. Đọc kỹ `quy_tac_dich_rimworld_google_antigravity.md` (bản v6.0):
   - Đọc đầy đủ `DefName`, `DefType`, `.description`, dữ liệu `Game_Defs` (nếu có: `ParentName`, `baseMoodEffect`, `<include>`) trước khi dịch.
   - Áp dụng đúng thuật ngữ đa nghĩa theo ngữ cảnh (`Bill` = đơn chế tạo ở bàn việc; `Tend` y tế = băng bó nhưng `tends to + V` = có xu hướng; `Strip` trang phục = lột đồ nhưng `landing strip` = đường băng; `Downed` = gục ngã còn sống).
   - Bảo toàn chính xác số lần xuất hiện (`Counter`) của mọi biến `{...}`, `[...]`, biến trần `TargetA/B/C`, con số cơ chế (nguyên, thập phân, `+/-`, `%`, `x`) và thứ tự đóng/mở thẻ màu `(*Tag)...(/Tag)`.
   - Giữ nguyên tuyệt đối mọi thẻ `NoTranslate`, `Translate="false"` và vùng `<!-- UNUSED -->`.
2. Tra cứu `RimWorld_Glossary_ThuVienChuan.json` (525 mục): tuân thủ bắt buộc `translationVi` cho các mục `uiFixed: true`, tuân thủ `xmlCase` (`lower` / `proper`), dùng `shortUiVi` cho nút/cột hẹp và tránh mọi từ trong `deprecatedVi`.

BƯỚC 1 — KIỂM CHỨNG TOÀN VẸN NGUỒN & CHIA LÔ (XML + TXT):
python chia_va_ghep_lo_xml_rimworld.py split "<THU_MUC_NGUON>" -o workspace_batches
(Nếu lệnh trả về mã thoát != 0 do XML lỗi, trùng slug hoặc truyền nhầm Credits.xml, dừng ngay và báo cáo chi tiết, không bỏ qua tệp lỗi).

BƯỚC 2 — VÒNG LẶP DỊCH TUẦN TỰ & KIỂM ĐỊNH STRICT:
Lặp liên tục tới khi lệnh `next` báo hoàn tất toàn bộ tác vụ XML & TXT trong workspace:

1. Xem lô kế tiếp theo đúng thứ tự:
   python chia_va_ghep_lo_xml_rimworld.py next workspace_batches

2. Đọc tệp `batch_XXX_prompt.txt` được chỉ định:
   - Chỉ tham khảo `[PINNED_HEADER_CONTEXT — READ_ONLY]` và `[SLIDING_CONTEXT_PREV_LINES — READ_ONLY]` — cấm in lặp lại vào kết quả!
   - Dịch đầy đủ khối `[BATCH_TO_TRANSLATE]` (giữ nguyên toàn bộ chú thích `<!-- EN: ... -->` cho tệp XML; giữ nguyên đúng số dòng từ vựng cho tệp TXT; không để trống bất kỳ bản dịch nào).
   - Lưu kết quả vào `temp_batch_out.xml` (hoặc `temp_batch_out.txt` đối với tệp TXT).

3. Chạy lệnh duyệt `commit` ở chế độ nghiêm ngặt (luôn truyền `--glossary` và `--defs-dir Game_Defs` nếu có thư mục `Game_Defs`):
   python chia_va_ghep_lo_xml_rimworld.py commit "<THU_MUC_TAC_VU>" --batch <SO_LO> --input <TEP_TAM> --glossary RimWorld_Glossary_ThuVienChuan.json --defs-dir Game_Defs -o "<THU_MUC_DICH>/<relativeXmlPath>"

4. Xử lý kết quả kiểm định:
   - `commit` luôn kích hoạt `kiem_tra_xml_rimworld_v4.py --strict --require-glossary` trên cả 12 nhóm `G01`–`G12` và xuất báo cáo `quality_report_batch_XXX.json`.
   - Nếu mã thoát != 0 (có bất kỳ `ERROR` hoặc `WARN` nào): đọc từng dòng báo lỗi trên terminal, sửa tận gốc trong tệp tạm và chạy lại `commit`. Tuyệt đối không sửa tay `manifest.json`, không chép đè vào `translated/`, và không commit nhảy cóc thứ tự lô!

BƯỚC 3 — KIỂM ĐỊNH KHÓA SỔ & BÁO CÁO CHẤT LƯỢNG CUỐI ĐỢT:
python kiem_tra_xml_rimworld_v4.py "<THU_MUC_DICH>" --strict --require-glossary --glossary RimWorld_Glossary_ThuVienChuan.json --defs-dir Game_Defs --json-report "<THU_MUC_DICH>/bao_cao_chat_luong_dot_dich.json"
Tổng hợp kết quả số tệp XML/TXT đã hoàn thành, xác nhận 0 ERROR / 0 WARN và liệt kê các ghi chú `REVIEW` (nếu có) để người phụ trách duyệt cuối.
```

## 4. Lưu Ý Vận Hành An Toàn

- **Khôi phục liền mạch khi ngắt quãng**: Mọi lô đã duyệt được đóng dấu băm `committed_sha256` trong `manifest.json`. Khi mở lại phiên làm việc, chỉ cần chạy từ **BƯỚC 2 (`next`)** — hệ thống tự nối đúng lô tiếp theo và ngăn mọi thao tác ghép nhầm tệp cũ chưa duyệt.
- **Khi thiếu `Game_Defs`**: Nếu chưa cung cấp `--defs-dir Game_Defs`, Linter và Scanner sẽ thông báo rõ trên đầu ra terminal và trong báo cáo JSON rằng kiểm tra kế thừa `ParentName` (`madeFromStuff`), `baseMoodEffect` của `ThoughtDef` và `<include>` của `RulePackDef` đang chạy ở mức danh sách cơ sở tích hợp sẵn chứ chưa có dữ liệu `Data/Defs` đầy đủ.