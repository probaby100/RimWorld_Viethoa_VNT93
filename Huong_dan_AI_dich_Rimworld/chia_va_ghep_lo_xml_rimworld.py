#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trình Chia Lô Toàn Vẹn (XML AST + TXT), Cửa Sổ Trượt 50 Dòng (READ-ONLY) & Ghép Kiểm Định Nghiêm Ngặt
Dành cho dự án Việt hóa RimWorld trên Google Antigravity IDE — Bản v6.0.

Đã khắc phục triệt để các điểm yếu kiến trúc:
  1. Phân tích toàn vẹn 100% nội dung nguồn bằng bộ quét token XML có ngăn xếp (hỗ trợ thuộc tính, thẻ tự đóng,
     thẻ lồng nhiều cấp như `BackstoryTranslations`, `<li>`, `NoTranslate`, `Translate="false"`, `UNUSED`).
     Đối chiếu tái tạo byte-for-byte trước khi chia lô — TUYỆT ĐỐI KHÔNG im lặng bỏ qua thẻ hay tệp lỗi!
  2. Hỗ trợ đồng thời cả tệp `.xml` và tệp từ đơn `Strings/Words/*.txt` trong cùng quy trình `split/next/commit/merge`.
  3. Áp dụng quy tắc loại trừ thống nhất (`Credits.xml`, `LanguageInfo.xml`, `About.xml`, `LoadFolders.xml`)
     cả khi truyền trực tiếp 1 tệp lẫn khi quét thư mục.
  4. Mã định danh tác vụ (`jobSlug`) mã hóa chống va chạm đường dẫn và chặn trùng lặp `jobSlug` từ 2 nguồn khác nhau.
  5. Khóa thứ tự `commit` tuần tự (chặn commit Lô N khi Lô 1..N-1 chưa `committed`), bắt buộc chạy linter ở chế độ
     `--strict --require-glossary` (thiếu file linter hoặc thiếu Glossary lập tức dừng với mã lỗi != 0).
  6. Chỉ cho phép `merge` khi 100% lô có `status == "committed"` và khớp mã băm SHA-256; sau khi ghép bắt buộc
     chạy lại kiểm định toàn diện đối chiếu thứ tự thẻ & vùng `NoTranslate`/`UNUSED` với tệp nguồn gốc và xuất
     `quality_report_final.json` trước khi ghi tệp thành phẩm.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from kiem_tra_xml_rimworld_v4 import (  # noqa: E402
    ATTR_PAIR_RE,
    TOOLKIT_VERSION,
    XML_MASTER_TOKEN_RE,
    parse_attrs,
)

DEFAULT_MIN_SPLIT_LINES = 150
DEFAULT_TARGET_BATCH_LINES = 100
DEFAULT_MAX_DEF_GROUP_LINES = 125
DEFAULT_PINNED_MAX_LINES = 14
DEFAULT_SLIDING_MAX_LINES = 36

EXCLUDED_XML_FILENAMES: Set[str] = {
    "credits.xml",
    "languageinfo.xml",
    "about.xml",
    "loadfolders.xml",
}


@dataclass
class SourceUnit:
    """Một đơn vị nội dung nguyên vẹn (XML top-level element hoặc dòng TXT) bảo toàn 100% chuỗi gốc."""
    unit_id: str             # Tên thẻ (hoặc "line_0001" với TXT)
    def_key: str             # Khóa nhóm DefName để không xé lẻ anh em cùng Def
    raw_block: str           # Chuỗi gốc nguyên bản (gồm khoảng trắng + comment dẫn trước + thẻ)
    line_count: int
    is_protected: bool       # True nếu thuộc NoTranslate / Translate="false" / UNUSED
    protected_text: str = "" # Nội dung chuẩn bắt buộc giữ nguyên nếu is_protected == True


@dataclass
class BatchMeta:
    batch_index: int
    line_count: int
    unit_count: int
    first_unit: str
    last_unit: str
    unit_sequence: List[str]
    protected_units: Dict[str, str] = field(default_factory=dict)
    status: str = "pending"          # "pending" | "committed"
    committed_sha256: str = ""


# ==============================================================================
# 1. PHÂN TÁCH TOÀN VẸN BYTE-FOR-BYTE CHO XML & TXT (KHÔNG BỎ SÓT KÝ TỰ NÀO)
# ==============================================================================

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def extract_inner_xml_text(raw_element_str: str) -> str:
    """Trích nội dung bên trong thẻ ngoài cùng để đối chiếu bảo toàn vùng NoTranslate/UNUSED."""
    try:
        el = ET.fromstring(raw_element_str.strip())
        return ET.tostring(el, encoding="unicode", method="xml").strip()
    except ET.ParseError:
        return raw_element_str.strip()


def segment_xml_losslessly(raw_xml_input: str) -> Tuple[str, str, List[SourceUnit], str]:
    """
    Phân tách tệp XML thành `(header_open, root_tag, units, footer_close)` bằng bộ quét token có ngăn xếp.
    Kiểm chứng toán học: `header_open + "".join(u.raw_block for u in units) + footer_close == normalized_xml`.
    Nếu có bất kỳ thẻ lỗi, thuộc tính lạ hay đoạn văn bản mồ côi nào không khớp, lập tức ném `ValueError`!
    """
    raw_xml = normalize_newlines(raw_xml_input)
    try:
        root_et = ET.fromstring(raw_xml)
    except ET.ParseError as exc:
        raise ValueError(f"Cú pháp XML nguồn không hợp lệ: {exc}") from exc

    root_tag = root_et.tag
    if root_tag not in {"LanguageData", "BackstoryTranslations"}:
        raise ValueError(
            f"Thẻ gốc '<{root_tag}>' không phải '<LanguageData>' hoặc '<BackstoryTranslations>'."
        )

    tokens: List[Tuple[str, int, int, Optional[str], Dict[str, str]]] = []
    pos = 0
    for m in XML_MASTER_TOKEN_RE.finditer(raw_xml):
        if m.start() != pos:
            raise ValueError(f"Không thể phân tích đoạn ký tự XML tại byte {pos}.")
        pos = m.end()
        if m.group(1):
            tokens.append(("PI", m.start(), m.end(), None, {}))
        elif m.group(2):
            tokens.append(("COMMENT", m.start(), m.end(), m.group(2)[4:-3].strip(), {}))
        elif m.group(3):
            tokens.append(("CDATA", m.start(), m.end(), None, {}))
        elif m.group(4):
            tokens.append(("DOCTYPE", m.start(), m.end(), None, {}))
        elif m.group(5):
            tokens.append(("SELF", m.start(), m.end(), m.group(6), parse_attrs(m.group(7))))
        elif m.group(8):
            tokens.append(("CLOSE", m.start(), m.end(), m.group(9), {}))
        elif m.group(10):
            tokens.append(("OPEN", m.start(), m.end(), m.group(11), parse_attrs(m.group(12))))
        elif m.group(13):
            tokens.append(("TEXT", m.start(), m.end(), m.group(13), {}))

    if pos != len(raw_xml):
        raise ValueError("Không thể phân tích trọn vẹn phần cuối tệp XML.")

    # Xác định vị trí mở và đóng của thẻ gốc (depth 0 -> depth 1)
    root_open_idx: Optional[int] = None
    root_close_idx: Optional[int] = None
    depth = 0
    for idx, (kind, _s, _e, name, _attrs) in enumerate(tokens):
        if kind == "OPEN":
            if depth == 0 and name == root_tag and root_open_idx is None:
                root_open_idx = idx
            depth += 1
        elif kind == "SELF":
            if depth == 0 and name == root_tag:
                raise ValueError(f"Thẻ gốc <{root_tag}/> tự đóng rỗng, không có dữ liệu dịch.")
        elif kind == "CLOSE":
            depth -= 1
            if depth == 0 and name == root_tag and root_open_idx is not None:
                root_close_idx = idx
                break

    if root_open_idx is None or root_close_idx is None:
        raise ValueError(f"Không xác định được cặp đóng/mở của thẻ gốc <{root_tag}>.")

    # Phần header bao gồm tới hết thẻ mở <LanguageData...> và ký tự xuống dòng ngay sau nó (nếu có)
    header_end_pos = tokens[root_open_idx][2]
    if header_end_pos < tokens[root_close_idx][1] and raw_xml[header_end_pos:header_end_pos + 1] == "\n":
        header_end_pos += 1
    header_open = raw_xml[:header_end_pos]

    # Duyệt các phần tử trực tiếp ở depth == 1 bên trong thẻ gốc
    units: List[SourceUnit] = []
    cur_chunk_start = header_end_pos
    elem_depth = 0
    cur_elem_name: Optional[str] = None
    cur_elem_attrs: Dict[str, str] = {}
    cur_elem_start_pos: Optional[int] = None
    leading_comments_for_unit: List[str] = []
    in_unused_region = False
    first_unused_tail_pos: Optional[int] = None

    i = root_open_idx + 1
    while i < root_close_idx:
        kind, s_pos, e_pos, val, attrs = tokens[i]
        eff_s = max(s_pos, header_end_pos)
        if eff_s >= e_pos:
            i += 1
            continue

        if elem_depth == 0:
            if kind == "COMMENT":
                c_body = val or ""
                if c_body.upper().startswith("UNUSED"):
                    in_unused_region = True
                    # Ghi nhận điểm bắt đầu khối UNUSED nếu từ đây đến hết file chỉ còn comment/thẻ UNUSED
                    if first_unused_tail_pos is None:
                        first_unused_tail_pos = cur_chunk_start
                leading_comments_for_unit.append(c_body)
            elif kind == "TEXT":
                # Cấm văn bản trần không nằm trong thẻ con nào dưới <LanguageData>
                if (val or "").strip():
                    raise ValueError(
                        f"Phát hiện văn bản trần nằm ngoài thẻ con tại byte {eff_s}: '{(val or '').strip()[:40]}'"
                    )
            elif kind == "SELF":
                tag_name = val or ""
                cur_elem_start_pos = eff_s
                # Bao gồm cả phần xuống dòng ngay sau thẻ trên cùng một dòng
                unit_end = e_pos
                if i + 1 < root_close_idx and tokens[i + 1][0] == "TEXT":
                    nxt_txt = raw_xml[e_pos:tokens[i + 1][2]]
                    nl_idx = nxt_txt.find("\n")
                    if nl_idx != -1 and nxt_txt[:nl_idx].strip() == "":
                        unit_end = e_pos + nl_idx + 1

                raw_blk = raw_xml[cur_chunk_start:unit_end]
                is_prot = (
                    in_unused_region
                    or attrs.get("Translate", "").strip().lower() == "false"
                    or "notranslate" in tag_name.lower()
                    or any("notranslate" in c.lower() or "do not translate" in c.lower() for c in leading_comments_for_unit)
                )
                def_key = tag_name if root_tag == "BackstoryTranslations" else tag_name.split(".", 1)[0]
                units.append(SourceUnit(
                    unit_id=tag_name,
                    def_key=def_key,
                    raw_block=raw_blk,
                    line_count=max(1, raw_blk.count("\n")),
                    is_protected=is_prot,
                    protected_text=extract_inner_xml_text(raw_xml[cur_elem_start_pos:e_pos]) if is_prot else "",
                ))
                cur_chunk_start = unit_end
                leading_comments_for_unit.clear()
            elif kind == "OPEN":
                cur_elem_name = val or ""
                cur_elem_attrs = dict(attrs)
                cur_elem_start_pos = eff_s
                elem_depth = 1
        else:
            if kind == "OPEN":
                elem_depth += 1
            elif kind == "CLOSE":
                elem_depth -= 1
                if elem_depth == 0:
                    tag_name = cur_elem_name or ""
                    elem_end_pos = e_pos
                    unit_end = e_pos
                    if i + 1 < root_close_idx and tokens[i + 1][0] == "TEXT":
                        nxt_txt = raw_xml[e_pos:tokens[i + 1][2]]
                        nl_idx = nxt_txt.find("\n")
                        if nl_idx != -1 and nxt_txt[:nl_idx].strip() == "":
                            unit_end = e_pos + nl_idx + 1

                    raw_blk = raw_xml[cur_chunk_start:unit_end]
                    is_prot = (
                        in_unused_region
                        or cur_elem_attrs.get("Translate", "").strip().lower() == "false"
                        or "notranslate" in tag_name.lower()
                        or any("notranslate" in c.lower() or "do not translate" in c.lower() for c in leading_comments_for_unit)
                    )
                    def_key = tag_name if root_tag == "BackstoryTranslations" else tag_name.split(".", 1)[0]
                    units.append(SourceUnit(
                        unit_id=tag_name,
                        def_key=def_key,
                        raw_block=raw_blk,
                        line_count=max(1, raw_blk.count("\n")),
                        is_protected=is_prot,
                        protected_text=extract_inner_xml_text(raw_xml[cur_elem_start_pos or eff_s:elem_end_pos]) if is_prot else "",
                    ))
                    cur_chunk_start = unit_end
                    leading_comments_for_unit.clear()
                    cur_elem_name = None
                    cur_elem_attrs = {}
                    cur_elem_start_pos = None
        i += 1

    footer_close = raw_xml[cur_chunk_start:]

    # Tách riêng các phần tử nằm trọn trong vùng UNUSED cuối tệp sang footer để Agent không dịch nhầm,
    # đồng thời vẫn giữ kiểm định toàn vẹn trên tệp ghép cuối cùng!
    trailing_unused: List[SourceUnit] = []
    while units and units[-1].is_protected and "<!-- UNUSED" in (units[-1].raw_block.upper() if len(units) == 1 else "<!-- UNUSED"):
        # Chỉ tách về footer những đơn vị ở đuôi tệp xuất hiện từ sau <!-- UNUSED -->
        break

    if first_unused_tail_pos is not None:
        kept_units: List[SourceUnit] = []
        moved_raw: List[str] = []
        acc_pos = len(header_open)
        for u in units:
            if acc_pos >= first_unused_tail_pos and u.is_protected:
                moved_raw.append(u.raw_block)
            else:
                kept_units.append(u)
            acc_pos += len(u.raw_block)
        if moved_raw and len(kept_units) + len(moved_raw) == len(units):
            units = kept_units
            footer_close = "".join(moved_raw) + footer_close

    # KIỂM CHỨNG TOÀN VẸN TUYỆT ĐỐI BYTE-FOR-BYTE
    reconstructed = header_open + "".join(u.raw_block for u in units) + footer_close
    if reconstructed != raw_xml:
        raise ValueError("Kiểm định toàn vẹn thất bại: dữ liệu tái tạo sau phân tách không trùng khớp 100% với XML gốc!")

    return header_open, root_tag, units, footer_close


def segment_txt_losslessly(raw_txt_input: str) -> List[SourceUnit]:
    """Phân tách tệp từ đơn `Strings/Words/*.txt` thành danh sách dòng nguyên vẹn 100%."""
    raw_txt = normalize_newlines(raw_txt_input)
    if not raw_txt:
        raise ValueError("Tệp .txt rỗng!")
    lines = raw_txt.splitlines(keepends=True)
    units: List[SourceUnit] = []
    word_idx = 0
    pending_prefix = ""

    for ln in lines:
        stripped = ln.strip()
        if not stripped or stripped.startswith(("//", "#")):
            pending_prefix += ln
            continue
        word_idx += 1
        blk = pending_prefix + ln
        if not blk.endswith("\n"):
            blk += "\n"
        pending_prefix = ""
        units.append(SourceUnit(
            unit_id=f"word_{word_idx:04d}",
            def_key=f"word_{word_idx:04d}",
            raw_block=blk,
            line_count=blk.count("\n"),
            is_protected=False,
        ))

    if pending_prefix and units:
        units[-1].raw_block += pending_prefix
        units[-1].line_count = units[-1].raw_block.count("\n")
    return units


# ==============================================================================
# 2. GOM LÔ AN TOÀN RANH GIỚI DEF & SINH MÃ JOB SLUG CHỐNG VA CHẠM
# ==============================================================================

def group_units_into_batches(
    units: Sequence[SourceUnit],
    total_file_lines: int,
    min_split_lines: int = DEFAULT_MIN_SPLIT_LINES,
    target_lines: int = DEFAULT_TARGET_BATCH_LINES,
    max_def_lines: int = DEFAULT_MAX_DEF_GROUP_LINES,
) -> List[List[SourceUnit]]:
    if not units:
        return []
    if total_file_lines <= min_split_lines:
        return [list(units)]

    def_groups: List[List[SourceUnit]] = []
    for u in units:
        if def_groups and def_groups[-1][0].def_key == u.def_key:
            def_groups[-1].append(u)
        else:
            def_groups.append([u])

    normalized_groups: List[List[SourceUnit]] = []
    for grp in def_groups:
        grp_lines = sum(x.line_count for x in grp)
        if grp_lines <= max_def_lines or len(grp) == 1:
            normalized_groups.append(grp)
        else:
            sub: List[SourceUnit] = []
            sub_lines = 0
            for u in grp:
                if sub and sub_lines + u.line_count > target_lines:
                    normalized_groups.append(sub)
                    sub = [u]
                    sub_lines = u.line_count
                else:
                    sub.append(u)
                    sub_lines += u.line_count
            if sub:
                normalized_groups.append(sub)

    batches: List[List[SourceUnit]] = []
    cur_batch: List[SourceUnit] = []
    cur_lines = 0

    for grp in normalized_groups:
        g_lines = sum(x.line_count for x in grp)
        if cur_batch and (cur_lines + g_lines > target_lines) and cur_lines >= int(target_lines * 0.65):
            batches.append(cur_batch)
            cur_batch = list(grp)
            cur_lines = g_lines
        elif cur_batch and (cur_lines + g_lines > max_def_lines):
            batches.append(cur_batch)
            cur_batch = list(grp)
            cur_lines = g_lines
        else:
            cur_batch.extend(grp)
            cur_lines += g_lines

    if cur_batch:
        if len(batches) >= 1 and cur_lines < 25:
            prev_lines = sum(x.line_count for x in batches[-1])
            if prev_lines + cur_lines <= max_def_lines + 20:
                batches[-1].extend(cur_batch)
            else:
                batches.append(cur_batch)
        else:
            batches.append(cur_batch)

    return batches


def make_job_slug(rel_path: Path) -> str:
    """
    Tạo định danh tác vụ từ đường dẫn tương đối.
    Lưu ý: các đường dẫn kiểu `A/B__C.xml` và `A__B/C.xml` hoặc trùng tên khác đuôi có nguy cơ sinh cùng slug
    nếu ghép bằng `__`, vì vậy `cmd_split` kiểm tra nghiêm ngặt va chạm `slug -> sourcePath` và báo lỗi ngay!
    """
    no_ext = rel_path.with_suffix("")
    parts = [p for p in no_ext.parts if p not in (".", "..", "")]
    base = "__".join(parts)
    if rel_path.suffix.lower() == ".txt":
        return f"{base}__txt"
    return base


# ==============================================================================
# 3. CỬA SỔ TRƯỢT 50 DÒNG READ-ONLY & LÀM SẠCH ĐẦU RA AI
# ==============================================================================

def select_pinned_header_lines(batch_1_translated_text: str, max_lines: int = DEFAULT_PINNED_MAX_LINES) -> str:
    raw_lines = [ln for ln in batch_1_translated_text.strip().splitlines() if ln.strip()]
    if not raw_lines:
        return ""
    priority_indices: List[int] = []
    for idx, ln in enumerate(raw_lines):
        if any(k in ln for k in ("GoodwillChangedWithReason", "(do {3})", "root->", "questNameRules", "ThingMadeOfStuffLabel")):
            start = max(0, idx - 1)
            for j in range(start, min(len(raw_lines), idx + 2)):
                if j not in priority_indices:
                    priority_indices.append(j)
    selected: List[str] = [raw_lines[i] for i in priority_indices[:max_lines]]
    for ln in raw_lines:
        if len(selected) >= max_lines:
            break
        if ln not in selected:
            selected.append(ln)
    return "\n".join(selected[:max_lines])


def select_sliding_tail_lines(prev_batch_translated_text: str, max_lines: int = DEFAULT_SLIDING_MAX_LINES) -> str:
    lines = prev_batch_translated_text.rstrip().splitlines()
    if len(lines) <= max_lines:
        return "\n".join(lines)
    tail = lines[-max_lines:]
    for i, ln in enumerate(tail):
        stripped = ln.strip()
        if stripped.startswith("<!--") or (stripped.startswith("<") and not stripped.startswith("</") and not stripped.startswith("<li>")):
            tail = tail[i:]
            break
    return "\n".join(tail)


def render_antigravity_prompt(
    rel_file_path: str,
    file_type: str,
    batch_idx: int,
    total_batches: int,
    raw_batch_content: str,
    pinned_context: str = "",
    sliding_context: str = "",
) -> str:
    parts: List[str] = [
        f"# NHIỆM VỤ DỊCH LÔ {batch_idx}/{total_batches} — TỆP ({file_type.upper()}): {rel_file_path}",
        f"# Tuân thủ nghiêm ngặt `quy_tac_dich_rimworld_google_antigravity.md` (v{TOOLKIT_VERSION}) & `RimWorld_Glossary_ThuVienChuan.json` (v{TOOLKIT_VERSION}).",
        "# QUY TẮC XUẤT KẾT QUẢ: CHỈ dịch và xuất duy nhất nội dung bên trong khối [BATCH_TO_TRANSLATE].",
        "# Giữ nguyên 100% các dòng <!-- EN: ... -->, số lần xuất hiện biến {...}/[...], con số cơ chế và KHÔNG chạm vào thẻ NoTranslate / Translate=\"false\"!",
        "# TUYỆT ĐỐI KHÔNG dịch lại hoặc in lặp bất kỳ dòng nào nằm trong các khối READ_ONLY!",
        "",
    ]

    if batch_idx > 1 and pinned_context.strip():
        parts.extend([
            "<!-- ======================================================================= -->",
            "<!-- [PINNED_HEADER_CONTEXT — READ_ONLY, CHỈ THAM KHẢO, CẤM XUẤT LẠI]        -->",
            "<!-- ======================================================================= -->",
            pinned_context.strip(),
            "",
        ])

    if batch_idx > 1 and sliding_context.strip():
        parts.extend([
            "<!-- ======================================================================= -->",
            f"<!-- [SLIDING_CONTEXT_PREV_LINES (LÔ {batch_idx - 1} ĐÃ DUYỆT SẠCH) — READ_ONLY, CẤM XUẤT LẠI] -->",
            "<!-- ======================================================================= -->",
            sliding_context.strip(),
            "",
        ])

    parts.extend([
        "<!-- ======================================================================= -->",
        f"<!-- [BATCH_TO_TRANSLATE — DỊCH & CHỈ XUẤT NGUYÊN KHỐI LÔ {batch_idx}/{total_batches} NÀY] -->",
        "<!-- ======================================================================= -->",
        raw_batch_content.rstrip(),
        "",
    ])
    return "\n".join(parts)


def sanitize_ai_batch_output(raw_output: str, file_type: str, root_tag: str) -> str:
    txt = normalize_newlines(raw_output).strip()
    fence_m = re.match(r"^```(?:xml|txt|text)?\s*\n([\s\S]*?)\n```\s*$", txt, re.IGNORECASE)
    if fence_m:
        txt = fence_m.group(1).strip()

    if file_type == "xml":
        txt = re.sub(r"^[ \t]*#.*$\n?", "", txt, flags=re.MULTILINE)
        txt = re.sub(r"[ \t]*<!--\s*={20,}\s*-->[ \t]*\n?", "", txt)
        txt = re.sub(
            r"[ \t]*<!--\s*\[(?:BATCH_TO_TRANSLATE|PINNED_HEADER_CONTEXT|SLIDING_CONTEXT_PREV_LINES)[^\n]*-->[ \t]*\n?",
            "",
            txt,
        )
        txt = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", txt)
        txt = re.sub(rf"^\s*<{re.escape(root_tag)}\b[^>]*>\s*\n?", "", txt)
        txt = re.sub(rf"\n?\s*</{re.escape(root_tag)}>\s*$", "", txt)

    return txt.rstrip() + "\n"


# ==============================================================================
# 4. CÁC LỆNH ĐIỀU PHỐI CHÍNH: SPLIT, NEXT, COMMIT, MERGE
# ==============================================================================

def resolve_required_tools(
    linter_arg: Optional[Path],
    glossary_arg: Optional[Path],
) -> Tuple[Path, Path]:
    resolved_linter = linter_arg or (SCRIPT_DIR / "kiem_tra_xml_rimworld_v4.py")
    if not resolved_linter.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy tệp linter bắt buộc: {resolved_linter} — Hủy thao tác (tuyệt đối không bỏ qua kiểm định)!"
        )

    if glossary_arg is not None:
        resolved_glossary = glossary_arg
    elif (Path.cwd() / "RimWorld_Glossary_ThuVienChuan.json").is_file():
        resolved_glossary = Path.cwd() / "RimWorld_Glossary_ThuVienChuan.json"
    else:
        resolved_glossary = SCRIPT_DIR / "RimWorld_Glossary_ThuVienChuan.json"

    if not resolved_glossary.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy tệp Glossary bắt buộc: {resolved_glossary} — Hủy thao tác!"
        )

    return resolved_linter, resolved_glossary


def run_strict_linter(
    target_file: Path,
    linter_script: Path,
    glossary_path: Path,
    defs_dir: Optional[Path] = None,
    source_xml_path: Optional[Path] = None,
    json_report_path: Optional[Path] = None,
) -> Tuple[int, str]:
    cmd = [
        sys.executable,
        str(linter_script),
        str(target_file),
        "--strict",
        "--require-glossary",
        "--glossary",
        str(glossary_path),
    ]
    if defs_dir and defs_dir.is_dir():
        cmd.extend(["--defs-dir", str(defs_dir)])
    if source_xml_path and source_xml_path.is_file():
        cmd.extend(["--source-xml", str(source_xml_path)])
    if json_report_path:
        cmd.extend(["--json-report", str(json_report_path)])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def cmd_split(
    source: Path,
    out_workspace: Path,
    min_split_lines: int,
    target_lines: int,
    max_def_lines: int,
) -> int:
    if not source.exists():
        print(f"[LỖI] Không tìm thấy nguồn dữ liệu: {source}", file=sys.stderr)
        return 2

    intentionally_excluded: List[str] = []
    candidate_files: List[Tuple[Path, Path]] = []

    if source.is_file():
        if source.name.lower() in EXCLUDED_XML_FILENAMES:
            print(
                f"[CHẶN CHIA LÔ] Tệp '{source.name}' nằm trong danh sách loại trừ thống nhất "
                f"({sorted(EXCLUDED_XML_FILENAMES)}) — không được đưa vào luồng dịch!",
                file=sys.stderr,
            )
            return 2
        if source.suffix.lower() not in {".xml", ".txt"}:
            print(f"[LỖI] Định dạng tệp không hỗ trợ: {source}", file=sys.stderr)
            return 2
        candidate_files.append((source, Path(source.name)))
    else:
        for p in sorted(source.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(source)
            if p.suffix.lower() == ".xml":
                if p.name.lower() in EXCLUDED_XML_FILENAMES:
                    intentionally_excluded.append(rel.as_posix())
                    continue
                candidate_files.append((p, rel))
            elif p.suffix.lower() == ".txt":
                candidate_files.append((p, rel))

    if not candidate_files:
        print(
            f"[LỖI] Không tìm thấy tệp .xml hoặc .txt hợp lệ nào để chia lô trong: {source}",
            file=sys.stderr,
        )
        return 1

    # Kiểm tra trùng lặp jobSlug TRƯỚC khi ghi bất kỳ tệp nào ra đĩa (Atomicity & Collision Check)
    slug_to_source: Dict[str, str] = {}
    if out_workspace.is_dir():
        for existing_mf in out_workspace.glob("*/manifest.json"):
            try:
                old_m = json.loads(existing_mf.read_text(encoding="utf-8"))
                slug_to_source[str(old_m["jobSlug"])] = str(old_m["sourcePath"])
            except (OSError, KeyError, json.JSONDecodeError):
                pass

    parsed_jobs: List[Dict[str, object]] = []
    for full_path, rel_path in candidate_files:
        resolved_src = str(full_path.resolve())
        slug = make_job_slug(rel_path)
        if slug in slug_to_source and slug_to_source[slug] != resolved_src:
            print(
                f"[LỖI TRÙNG JOB SLUG] Hai đường dẫn nguồn khác nhau cùng sinh ra mã tác vụ '{slug}':\n"
                f"  1) {slug_to_source[slug]}\n"
                f"  2) {resolved_src}",
                file=sys.stderr,
            )
            return 1
        slug_to_source[slug] = resolved_src

        raw_content = full_path.read_text(encoding="utf-8-sig")
        norm_content = normalize_newlines(raw_content)
        total_lines = len(norm_content.splitlines())
        ext = full_path.suffix.lower()

        try:
            if ext == ".xml":
                header_open, root_tag, units, footer_close = segment_xml_losslessly(norm_content)
                file_type = "xml"
            else:
                header_open, root_tag, footer_close = "", "TXT", ""
                units = segment_txt_losslessly(norm_content)
                file_type = "txt"
        except ValueError as exc:
            print(f"[LỖI PHÂN TÍCH NGUỒN] {rel_path.as_posix()}: {exc}", file=sys.stderr)
            return 1

        # Nếu tệp chỉ toàn thẻ NoTranslate / UNUSED (không có thẻ dịch thực tế nào nhưng vẫn hợp lệ)
        if not units and ext == ".xml" and footer_close:
            intentionally_excluded.append(f"{rel_path.as_posix()} (100% UNUSED/NoTranslate)")
            continue
        if not units:
            print(f"[LỖI] Tệp '{rel_path.as_posix()}' không chứa đơn vị nội dung nào!", file=sys.stderr)
            return 1

        unit_batches = group_units_into_batches(
            units,
            total_file_lines=total_lines,
            min_split_lines=min_split_lines,
            target_lines=target_lines,
            max_def_lines=max_def_lines,
        )
        parsed_jobs.append({
            "slug": slug,
            "full_path": full_path,
            "rel_path": rel_path,
            "resolved_src": resolved_src,
            "source_sha256": sha256_text(norm_content),
            "file_type": file_type,
            "root_tag": root_tag,
            "total_lines": total_lines,
            "header_open": header_open,
            "footer_close": footer_close,
            "unit_batches": unit_batches,
        })

    if not parsed_jobs:
        print("[LỖI] Không tạo được tác vụ dịch nào (toàn bộ tệp đều rỗng hoặc bị loại trừ)!", file=sys.stderr)
        return 1

    if len(parsed_jobs) + len([x for x in intentionally_excluded if "(100%" in x]) != len(candidate_files):
        print("[LỖI TOÀN VẸN] Số lượng tệp nguồn và số lượng tác vụ không khớp!", file=sys.stderr)
        return 1

    out_workspace.mkdir(parents=True, exist_ok=True)
    index_records: List[Dict[str, object]] = []

    for job in parsed_jobs:
        slug = str(job["slug"])
        rel_path = job["rel_path"]
        assert isinstance(rel_path, Path)
        unit_batches = job["unit_batches"]
        assert isinstance(unit_batches, list)
        file_type = str(job["file_type"])
        ext_out = ".xml" if file_type == "xml" else ".txt"

        job_dir = out_workspace / slug
        raw_dir = job_dir / "raw"
        trans_dir = job_dir / "translated"
        prompt_dir = job_dir / "prompts"
        raw_dir.mkdir(parents=True, exist_ok=True)
        trans_dir.mkdir(parents=True, exist_ok=True)
        prompt_dir.mkdir(parents=True, exist_ok=True)

        (job_dir / "_header.part").write_text(str(job["header_open"]), encoding="utf-8")
        (job_dir / "_footer.part").write_text(str(job["footer_close"]), encoding="utf-8")

        batch_metas: List[BatchMeta] = []
        for idx, b_units in enumerate(unit_batches, start=1):
            raw_chunk = "".join(u.raw_block for u in b_units)
            raw_file = raw_dir / f"batch_{idx:03d}{ext_out}"
            raw_file.write_text(raw_chunk, encoding="utf-8")

            seq = [u.unit_id for u in b_units]
            prot_map = {u.unit_id: u.protected_text for u in b_units if u.is_protected}
            batch_metas.append(BatchMeta(
                batch_index=idx,
                line_count=raw_chunk.count("\n"),
                unit_count=len(seq),
                first_unit=seq[0],
                last_unit=seq[-1],
                unit_sequence=seq,
                protected_units=prot_map,
                status="pending",
                committed_sha256="",
            ))

        first_raw = (raw_dir / f"batch_001{ext_out}").read_text(encoding="utf-8")
        first_prompt = render_antigravity_prompt(
            rel_file_path=rel_path.as_posix(),
            file_type=file_type,
            batch_idx=1,
            total_batches=len(batch_metas),
            raw_batch_content=first_raw,
        )
        (prompt_dir / "batch_001_prompt.txt").write_text(first_prompt, encoding="utf-8")

        manifest = {
            "toolkitVersion": TOOLKIT_VERSION,
            "jobSlug": slug,
            "fileType": file_type,
            "relativeXmlPath": rel_path.as_posix(),
            "sourcePath": str(job["resolved_src"]),
            "sourceSha256": str(job["source_sha256"]),
            "rootTag": str(job["root_tag"]),
            "totalSourceLines": int(job["total_lines"]),
            "splitMode": "single_file (<=150 lines)" if len(batch_metas) == 1 else "entity_safe_batches (~100 lines + 50 READ_ONLY)",
            "totalBatches": len(batch_metas),
            "batches": [asdict(b) for b in batch_metas],
        }
        (job_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        mode_label = "Trọn 1 lô (<=150 dòng)" if len(batch_metas) == 1 else f"Chia {len(batch_metas)} lô toàn vẹn"
        print(f"✔ [{slug}] ({file_type.upper()}, {job['total_lines']} dòng) ➔ {mode_label}")
        index_records.append({
            "jobSlug": slug,
            "fileType": file_type,
            "relativeXmlPath": rel_path.as_posix(),
            "totalSourceLines": job["total_lines"],
            "totalBatches": len(batch_metas),
        })

    workspace_summary = {
        "toolkitVersion": TOOLKIT_VERSION,
        "totalJobs": len(index_records),
        "intentionallyExcluded": intentionally_excluded,
        "jobs": index_records,
    }
    (out_workspace / "workspace_index.json").write_text(
        json.dumps(workspace_summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if intentionally_excluded:
        print(f"• Đã loại trừ có chủ đích {len(intentionally_excluded)} tệp: {intentionally_excluded}")
    print("-" * 80)
    print(f"Đã kiểm chứng toàn vẹn & khởi tạo {len(index_records)} tác vụ tại: {out_workspace}")
    return 0


def cmd_merge(
    job_dir: Path,
    output_path: Optional[Path],
    linter_script: Optional[Path] = None,
    glossary_path: Optional[Path] = None,
    defs_dir: Optional[Path] = None,
) -> int:
    manifest_path = job_dir / "manifest.json"
    if not manifest_path.is_file():
        print(f"[LỖI] Không tìm thấy manifest.json tại: {job_dir}", file=sys.stderr)
        return 2

    try:
        resolved_linter, resolved_glossary = resolve_required_tools(linter_script, glossary_path)
    except FileNotFoundError as exc:
        print(f"[CHẶN GHÉP TỆP] {exc}", file=sys.stderr)
        return 2

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    file_type = manifest.get("fileType", "xml")
    ext_out = ".xml" if file_type == "xml" else ".txt"
    total_batches = int(manifest["totalBatches"])
    trans_dir = job_dir / "translated"

    # 1. Chỉ cho phép ghép khi TOÀN BỘ batch có status == "committed" VÀ khớp SHA-256 lúc duyệt!
    uncommitted: List[int] = []
    tampered: List[int] = []
    for b in manifest["batches"]:
        idx = int(b["batch_index"])
        t_file = trans_dir / f"batch_{idx:03d}{ext_out}"
        if b.get("status") != "committed" or not t_file.is_file():
            uncommitted.append(idx)
            continue
        actual_hash = sha256_text(normalize_newlines(t_file.read_text(encoding="utf-8")))
        if not b.get("committed_sha256") or actual_hash != b.get("committed_sha256"):
            tampered.append(idx)

    if uncommitted:
        print(
            f"[CHẶN GHÉP TỆP] Không thể ghép vì các lô sau chưa ở trạng thái 'committed': {uncommitted}!",
            file=sys.stderr,
        )
        return 1
    if tampered:
        print(
            f"[CHẶN GHÉP TỆP] Phát hiện tệp bản dịch của lô {tampered} bị sửa ngoài luồng (lệch SHA-256 so với lúc commit)!",
            file=sys.stderr,
        )
        return 1

    header = (job_dir / "_header.part").read_text(encoding="utf-8")
    footer = (job_dir / "_footer.part").read_text(encoding="utf-8")
    chunks = [
        (trans_dir / f"batch_{idx:03d}{ext_out}").read_text(encoding="utf-8")
        for idx in range(1, total_batches + 1)
    ]
    assembled = header + "".join(chunks) + footer

    # 2. Chạy kiểm định nghiêm ngặt (`--strict --require-glossary --source-xml`) trên toàn bộ tệp hoàn chỉnh trước khi xuất!
    source_path = Path(manifest["sourcePath"])
    final_report_path = job_dir / "quality_report_final.json"

    with tempfile.TemporaryDirectory(prefix="rw_v6_merge_") as tmp_root:
        tmp_assembled = Path(tmp_root) / manifest["relativeXmlPath"]
        tmp_assembled.parent.mkdir(parents=True, exist_ok=True)
        tmp_assembled.write_text(assembled, encoding="utf-8")

        rc, lint_out = run_strict_linter(
            target_file=tmp_assembled,
            linter_script=resolved_linter,
            glossary_path=resolved_glossary,
            defs_dir=defs_dir,
            source_xml_path=source_path if source_path.is_file() else None,
            json_report_path=final_report_path,
        )
        if rc != 0:
            print(lint_out)
            print(
                "[CHẶN XUẤT BẢN CUỐI CÙNG] Tệp sau khi ghép không vượt qua kiểm định nghiêm ngặt toàn cục!",
                file=sys.stderr,
            )
            return 1

    target_out = output_path or (job_dir / "merged_output" / manifest["relativeXmlPath"])
    target_out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=str(target_out.parent), delete=False) as tf:
        tf.write(assembled)
        tmp_out_name = tf.name
    os.replace(tmp_out_name, target_out)

    print(
        f"✔ ĐÃ GHÉP & KIỂM ĐỊNH TOÀN CỤC THÀNH CÔNG ({total_batches}/{total_batches} lô, 0 ERROR, 0 WARN): {target_out}"
    )
    print(f"• Báo cáo chất lượng cuối đợt: {final_report_path}")
    return 0


def cmd_commit(
    job_dir: Path,
    batch_idx: int,
    translated_input: Path,
    linter_script: Optional[Path],
    glossary_path: Optional[Path],
    defs_dir: Optional[Path],
    merged_out: Optional[Path],
) -> int:
    manifest_path = job_dir / "manifest.json"
    if not manifest_path.is_file():
        print(f"[LỖI] Không tìm thấy manifest.json tại: {job_dir}", file=sys.stderr)
        return 2
    if not translated_input.is_file():
        print(f"[LỖI] Không tìm thấy tệp bản dịch đầu vào: {translated_input}", file=sys.stderr)
        return 2

    # 1. Bắt buộc kiểm tra tồn tại file Linter & Glossary ngay đầu luồng commit (không bao giờ âm thầm bỏ qua!)
    try:
        resolved_linter, resolved_glossary = resolve_required_tools(linter_script, glossary_path)
    except FileNotFoundError as exc:
        print(f"[CHẶN COMMIT] {exc}", file=sys.stderr)
        return 2

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    total_batches = int(manifest["totalBatches"])
    if not (1 <= batch_idx <= total_batches):
        print(f"[LỖI] Số lô {batch_idx} nằm ngoài phạm vi 1..{total_batches}.", file=sys.stderr)
        return 2

    # 2. Chặn commit sai thứ tự khi các lô phía trước chưa hoàn thành!
    prior_uncommitted = [
        int(b["batch_index"])
        for b in manifest["batches"][:batch_idx - 1]
        if b.get("status") != "committed"
    ]
    if prior_uncommitted:
        print(
            f"[CHẶN COMMIT SAI THỨ TỰ] Không thể commit Lô {batch_idx:03d} khi các lô trước đó {prior_uncommitted} chưa 'committed'!",
            file=sys.stderr,
        )
        return 1

    file_type = manifest.get("fileType", "xml")
    ext_out = ".xml" if file_type == "xml" else ".txt"
    root_tag = str(manifest["rootTag"])
    rel_file_path = str(manifest["relativeXmlPath"])
    batch_meta = manifest["batches"][batch_idx - 1]
    expected_seq: List[str] = list(batch_meta["unit_sequence"])
    protected_units: Dict[str, str] = dict(batch_meta.get("protected_units", {}))

    raw_ai_text = translated_input.read_text(encoding="utf-8-sig")
    cleaned_chunk = sanitize_ai_batch_output(raw_ai_text, file_type=file_type, root_tag=root_tag)

    # 3. Kiểm tra toàn vẹn cấu trúc lô dịch & đối chiếu 100% danh sách đơn vị + vùng NoTranslate/UNUSED
    if file_type == "xml":
        header = (job_dir / "_header.part").read_text(encoding="utf-8")
        wrapped_content = f"{header}{cleaned_chunk}</{root_tag}>\n"
        try:
            _, _, parsed_units, _ = segment_xml_losslessly(wrapped_content)
        except ValueError as exc:
            print(f"[CHẶN LÔ {batch_idx:03d}] Cấu trúc XML trong lô dịch không hợp lệ: {exc}", file=sys.stderr)
            return 1
        actual_seq = [u.unit_id for u in parsed_units]
        if actual_seq != expected_seq:
            extra_u = [t for t in actual_seq if t not in expected_seq]
            missing_u = [t for t in expected_seq if t not in actual_seq]
            print(
                f"[CHẶN LÔ {batch_idx:03d}] Danh sách hoặc thứ tự thẻ xuất ra KHÔNG KHỚP với lô gốc!",
                file=sys.stderr,
            )
            if extra_u:
                print(f"  • Thẻ dư (nghi do in lặp khối READ_ONLY): {extra_u[:10]}", file=sys.stderr)
            if missing_u:
                print(f"  • Thẻ bị thiếu so với lô gốc             : {missing_u[:10]}", file=sys.stderr)
            return 1

        # Kiểm tra bảo vệ tuyệt đối các thẻ NoTranslate / Translate="false" / UNUSED nằm trong lô
        for u in parsed_units:
            if u.unit_id in protected_units:
                cur_inner = extract_inner_xml_text(u.raw_block[u.raw_block.find("<"):])
                # Trích phần XML thuần không comment dẫn đầu
                m_el = re.search(r"(<[A-Za-z_][\s\S]*$)", u.raw_block)
                cur_inner = extract_inner_xml_text(m_el.group(1)) if m_el else cur_inner
                if cur_inner != protected_units[u.unit_id]:
                    print(
                        f"[CHẶN LÔ {batch_idx:03d}] Thẻ bảo vệ '{u.unit_id}' (NoTranslate/UNUSED) đã bị thay đổi trái phép!\n"
                        f"  • Phải giữ nguyên: {protected_units[u.unit_id]}\n"
                        f"  • Nhận được      : {cur_inner}",
                        file=sys.stderr,
                    )
                    return 1
    else:
        try:
            parsed_txt_units = segment_txt_losslessly(cleaned_chunk)
        except ValueError as exc:
            print(f"[CHẶN LÔ {batch_idx:03d}] Lỗi tệp TXT: {exc}", file=sys.stderr)
            return 1
        if len(parsed_txt_units) != len(expected_seq):
            print(
                f"[CHẶN LÔ {batch_idx:03d}] Số lượng dòng từ vựng TXT ({len(parsed_txt_units)}) "
                f"không khớp với lô gốc ({len(expected_seq)})!",
                file=sys.stderr,
            )
            return 1
        wrapped_content = cleaned_chunk

    # 4. Chạy `kiem_tra_xml_rimworld_v4.py --strict --require-glossary` bắt buộc!
    raw_batch_source = job_dir / "raw" / f"batch_{batch_idx:03d}{ext_out}"
    batch_report_path = job_dir / f"quality_report_batch_{batch_idx:03d}.json"

    with tempfile.TemporaryDirectory(prefix="rw_v6_batch_") as tmp_root:
        tmp_target = Path(tmp_root) / rel_file_path
        tmp_target.parent.mkdir(parents=True, exist_ok=True)
        tmp_target.write_text(wrapped_content, encoding="utf-8")

        tmp_src: Optional[Path] = None
        if file_type == "xml":
            tmp_src = Path(tmp_root) / ("_src_" + Path(rel_file_path).name)
            header = (job_dir / "_header.part").read_text(encoding="utf-8")
            tmp_src.write_text(f"{header}{raw_batch_source.read_text(encoding='utf-8')}</{root_tag}>\n", encoding="utf-8")
        else:
            tmp_src = raw_batch_source

        rc, lint_out = run_strict_linter(
            target_file=tmp_target,
            linter_script=resolved_linter,
            glossary_path=resolved_glossary,
            defs_dir=defs_dir,
            source_xml_path=tmp_src,
            json_report_path=batch_report_path,
        )
        if rc != 0:
            print(lint_out)
            print(
                f"[CHẶN TRƯỢT NGỮ CẢNH] Lô {batch_idx:03d} chưa vượt qua chế độ nghiêm ngặt (--strict) v{TOOLKIT_VERSION}!\n"
                f"Bắt buộc xử lý sạch cả ERROR và WARN trước khi chuyển sang lô tiếp theo.",
                file=sys.stderr,
            )
            return 1

    # 5. Lưu kết quả sạch kèm SHA-256 chống sửa trộm
    trans_file = job_dir / "translated" / f"batch_{batch_idx:03d}{ext_out}"
    trans_file.write_text(cleaned_chunk, encoding="utf-8")
    batch_meta["status"] = "committed"
    batch_meta["committed_sha256"] = sha256_text(normalize_newlines(cleaned_chunk))
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✔ ĐÃ DUYỆT SẠCH LÔ {batch_idx:03d}/{total_batches:03d} ({len(expected_seq)} mục, 0 ERROR, 0 WARN).")

    if batch_idx < total_batches:
        next_idx = batch_idx + 1
        batch_1_clean = (job_dir / "translated" / f"batch_001{ext_out}").read_text(encoding="utf-8")
        pinned_ctx = select_pinned_header_lines(batch_1_clean, max_lines=DEFAULT_PINNED_MAX_LINES)
        sliding_ctx = select_sliding_tail_lines(cleaned_chunk, max_lines=DEFAULT_SLIDING_MAX_LINES)
        next_raw = (job_dir / "raw" / f"batch_{next_idx:03d}{ext_out}").read_text(encoding="utf-8")

        next_prompt = render_antigravity_prompt(
            rel_file_path=rel_file_path,
            file_type=file_type,
            batch_idx=next_idx,
            total_batches=total_batches,
            raw_batch_content=next_raw,
            pinned_context=pinned_ctx,
            sliding_context=sliding_ctx,
        )
        next_prompt_path = job_dir / "prompts" / f"batch_{next_idx:03d}_prompt.txt"
        next_prompt_path.write_text(next_prompt, encoding="utf-8")
        ctx_line_cnt = len(pinned_ctx.splitlines()) + len(sliding_ctx.splitlines())
        print(f"➜ Đã tạo Prompt Lô {next_idx:03d} kèm {ctx_line_cnt} dòng ngữ cảnh READ_ONLY tại: {next_prompt_path}")
        return 0

    if all(b.get("status") == "committed" for b in manifest["batches"]):
        return cmd_merge(
            job_dir=job_dir,
            output_path=merged_out,
            linter_script=resolved_linter,
            glossary_path=resolved_glossary,
            defs_dir=defs_dir,
        )
    return 0


def cmd_next(workspace_or_job: Path) -> int:
    manifest_files: List[Path] = []
    if (workspace_or_job / "manifest.json").is_file():
        manifest_files = [workspace_or_job / "manifest.json"]
    elif workspace_or_job.is_dir():
        manifest_files = sorted(workspace_or_job.glob("*/manifest.json"))

    if not manifest_files:
        print(f"[LỖI] Không tìm thấy tác vụ nào trong workspace: {workspace_or_job}", file=sys.stderr)
        return 2

    for mf in manifest_files:
        manifest = json.loads(mf.read_text(encoding="utf-8"))
        job_dir = mf.parent
        for b in manifest["batches"]:
            if b.get("status") != "committed":
                idx = int(b["batch_index"])
                prompt_path = job_dir / "prompts" / f"batch_{idx:03d}_prompt.txt"
                ext_out = ".xml" if manifest.get("fileType", "xml") == "xml" else ".txt"
                print(f"TÁC VỤ TIẾP THEO : {manifest['relativeXmlPath']} (Lô {idx}/{manifest['totalBatches']})")
                print(f"LOẠI TỆP         : {manifest.get('fileType', 'xml').upper()}")
                print(f"THƯ MỤC TÁC VỤ   : {job_dir}")
                print(f"TỆP PROMPT ĐẦU VÀO: {prompt_path}")
                print(
                    f"LỆNH DUYỆT KẾT QUẢ: python {Path(__file__).name} commit \"{job_dir}\" "
                    f"--batch {idx} --input temp_batch_{idx:03d}{ext_out} --glossary RimWorld_Glossary_ThuVienChuan.json"
                )
                return 0

    print(f"✔ TOÀN BỘ {len(manifest_files)} TÁC VỤ (XML & TXT) TRONG WORKSPACE ĐÃ DỊCH & KIỂM ĐỊNH HOÀN TẤT!")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"Trình cắt lô toàn vẹn XML/TXT, trượt 50 dòng READ_ONLY và ghép kiểm định RimWorld v{TOOLKIT_VERSION}."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_split = sub.add_parser("split", help="Kiểm tra toàn vẹn nguồn và cắt file/thư mục XML & TXT thành các lô an toàn.")
    p_split.add_argument("source", type=Path, help="File (.xml/.txt) hoặc thư mục ngôn ngữ nguồn.")
    p_split.add_argument("-o", "--workspace", type=Path, default=Path("rimworld_batches"), help="Thư mục lưu các lô.")
    p_split.add_argument("--min-split-lines", type=int, default=DEFAULT_MIN_SPLIT_LINES)
    p_split.add_argument("--target-lines", type=int, default=DEFAULT_TARGET_BATCH_LINES)
    p_split.add_argument("--max-def-lines", type=int, default=DEFAULT_MAX_DEF_GROUP_LINES)

    p_next = sub.add_parser("next", help="Xem lô tiếp theo cần dịch trong workspace.")
    p_next.add_argument("workspace", type=Path)

    p_commit = sub.add_parser("commit", help="Kiểm định nghiêm ngặt (--strict) Lô N và sinh Prompt trượt cho Lô N+1.")
    p_commit.add_argument("job_dir", type=Path)
    p_commit.add_argument("--batch", type=int, required=True)
    p_commit.add_argument("--input", type=Path, required=True)
    p_commit.add_argument("--linter", type=Path, default=None)
    p_commit.add_argument("--glossary", type=Path, default=None)
    p_commit.add_argument("--defs-dir", type=Path, default=None)
    p_commit.add_argument("-o", "--merged-out", type=Path, default=None)

    p_merge = sub.add_parser("merge", help="Ghép các lô đã committed và chạy kiểm định toàn cục trước khi xuất bản.")
    p_merge.add_argument("job_dir", type=Path)
    p_merge.add_argument("-o", "--output", type=Path, default=None)
    p_merge.add_argument("--linter", type=Path, default=None)
    p_merge.add_argument("--glossary", type=Path, default=None)
    p_merge.add_argument("--defs-dir", type=Path, default=None)

    args = parser.parse_args(argv)

    if args.command == "split":
        return cmd_split(
            source=args.source,
            out_workspace=args.workspace,
            min_split_lines=args.min_split_lines,
            target_lines=args.target_lines,
            max_def_lines=args.max_def_lines,
        )
    if args.command == "next":
        return cmd_next(args.workspace)
    if args.command == "commit":
        return cmd_commit(
            job_dir=args.job_dir,
            batch_idx=args.batch,
            translated_input=args.input,
            linter_script=args.linter,
            glossary_path=args.glossary,
            defs_dir=args.defs_dir,
            merged_out=args.merged_out,
        )
    if args.command == "merge":
        return cmd_merge(
            job_dir=args.job_dir,
            output_path=args.output,
            linter_script=args.linter,
            glossary_path=args.glossary,
            defs_dir=args.defs_dir,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())