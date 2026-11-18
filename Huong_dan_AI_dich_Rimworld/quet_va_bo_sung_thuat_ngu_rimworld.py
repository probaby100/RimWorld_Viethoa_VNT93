#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trình Quét Tự Động Thuật Ngữ Từ `Data/*/Defs/` + Bản Tiếng Trung (`RimWorld-ChineseSimplified`)
& Hợp Nhất An Toàn Có Sao Lưu Vào `RimWorld_Glossary_ThuVienChuan.json` — Bản v6.0.

Đã đồng bộ hoàn toàn với `kiem_tra_xml_rimworld_v4.py` (v6.0):
  1. Dùng chung 100% bảng từ cấm `ZH_INFECTION_HARD_BAN`, `SAFE_COMPOUNDS_WHITELIST`, `FORBIDDEN_STUFF_WORDS_RE`,
     bộ kiểm tra schema `validate_glossary_schema` và bộ phân giải kế thừa `DefDatabaseIndex`.
  2. Đưa `Module` (`Core`, `Royalty`, `Ideology`, `Biotech`, `Anomaly`, `Odyssey`) vào khóa tra cứu tiếng Trung
     `(module, def_type, tag_full)` — không để DLC sau ghi đè DLC trước khi trùng `DefType` và `DefName`!
  3. Phân giải kế thừa đa tầng `Name -> ParentName` trên `Data/Defs` để nhận diện chính xác đồ `madeFromStuff`,
     chấn thương `Hediff_Injury`, và quét đầy đủ `.label`, `.labelFemale`, `.labelShort`, `TraitDef/degreeDatas`,
     `ThoughtDef/stages` (kèm `baseMoodEffect`), `HediffDef/stages`. Báo cáo rõ các mục không thể quét tự động
     và nguồn dữ liệu nào bị thiếu (`--defs-dir` / `--zh-dir`).
  4. Gán mặc định `"uiFixed": false` cho thuật ngữ mới quét chưa qua xác nhận con người.
  5. Khi `import`: chặn mục bỏ trống `translationVi`, chặn bỏ trống `description` (TUYỆT ĐỐI KHÔNG lấy `enDescription`
     thay cho mô tả tiếng Việt), kiểm tra `shortUiVi` 1–4 âm tiết (trừ biến `{...}` hoặc cờ `allowLongShortUi`),
     tạo bản sao lưu `.bak`, kiểm định schema toàn cục và ghi tệp nguyên tử (`os.replace`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from kiem_tra_xml_rimworld_v4 import (  # noqa: E402
    CJK_AND_FULLWIDTH_RE,
    FORBIDDEN_STUFF_WORDS_RE,
    KNOWN_MODULES,
    SAFE_COMPOUNDS_WHITELIST,
    TOOLKIT_VERSION,
    ZH_INFECTION_HARD_BAN,
    DefDatabaseIndex,
    mask_valid_compounds,
    parse_xml_entries_ast,
    validate_glossary_schema,
)


TARGET_DEF_TYPES: Dict[str, Tuple[str, str]] = {
    "SkillDef":              ("Kỹ năng / Chức năng", "core"),
    "WorkTypeDef":           ("Kỹ năng / Chức năng", "core"),
    "StatDef":               ("Kỹ năng / Chức năng", "core"),
    "PawnCapacityDef":       ("Kỹ năng / Chức năng", "core"),
    "NeedDef":               ("Kỹ năng / Chức năng", "core"),
    "DamageDef":             ("Kỹ năng / Chức năng", "core"),
    "HediffDef":             ("Kỹ năng / Chức năng", "core"),
    "BodyPartDef":           ("Kỹ năng / Chức năng", "core"),
    "PawnRelationDef":       ("Nhân vật",            "core"),
    "XenotypeDef":           ("Xưng hô / Thành ngữ", "core"),
    "PawnKindDef":           ("Nhân vật",            "standard"),
    "StorytellerDef":        ("Nhân vật",            "core"),
    "FactionDef":            ("Xưng hô / Thành ngữ", "core"),
    "RoyalTitleDef":         ("Xưng hô / Thành ngữ", "core"),
    "RoyalTitlePermitDef":   ("Kỹ năng / Chức năng", "standard"),
    "BiomeDef":              ("Địa danh",            "core"),
    "WorldObjectDef":        ("Địa danh",            "standard"),
    "PocketMapDef":          ("Địa danh",            "standard"),
    "RoomRoleDef":           ("Địa danh",            "standard"),
    "GameConditionDef":      ("Kỹ năng / Chức năng", "standard"),
    "MemeDef":               ("Kỹ năng / Chức năng", "core"),
    "PreceptDef":            ("Kỹ năng / Chức năng", "standard"),
    "AbilityDef":            ("Kỹ năng / Chức năng", "standard"),
    "PsychicRitualDef":      ("Kỹ năng / Chức năng", "standard"),
    "TraitDef":              ("Kỹ năng / Chức năng", "standard"),
    "GeneDef":               ("Kỹ năng / Chức năng", "standard"),
    "ThoughtDef":            ("Kỹ năng / Chức năng", "standard"),
    "InteractionDef":        ("Kỹ năng / Chức năng", "standard"),
    "JobDef":                ("Kỹ năng / Chức năng", "standard"),
    "MentalStateDef":        ("Kỹ năng / Chức năng", "standard"),
    "MentalBreakDef":        ("Kỹ năng / Chức năng", "standard"),
    "InspirationDef":        ("Kỹ năng / Chức năng", "standard"),
    "ScenarioDef":           ("Xưng hô / Thành ngữ", "standard"),
    "DesignationCategoryDef":("Địa danh",            "core"),
    "ResearchProjectDef":    ("Kỹ năng / Chức năng", "standard"),
    "ThingDef":              ("Vật phẩm",            "standard"),
}


@dataclass
class CandidateTerm:
    module: str
    def_type: str
    def_name: str
    field_name: str          # "label" | "labelFemale" | "labelShort" | "degreeDatas.label" | "stages.label"
    en_label: str
    zh_label: str
    en_desc: str
    made_from_stuff: bool = False
    is_injury_hediff: bool = False
    mood_effect: Optional[float] = None


def detect_module_from_path(path: Path) -> str:
    parts_lower = {p.lower(): p for p in path.parts}
    for mod in KNOWN_MODULES:
        if mod.lower() in parts_lower:
            return mod
    return "Core"


def detect_deftype_from_definjected_path(path: Path) -> Optional[str]:
    parts = list(path.parts)
    for idx, part in enumerate(parts):
        if part in TARGET_DEF_TYPES:
            return part
        if part.lower() == "definjected" and idx + 1 < len(parts):
            cand = parts[idx + 1]
            if cand in TARGET_DEF_TYPES:
                return cand
    return None


def slugify_label(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


# ==============================================================================
# 1. CHỈ MỤC TIẾNG TRUNG CÓ PHÂN TẦNG MODULE `(module, def_type, tag_full)`
# ==============================================================================

def index_chinese_simplified_dir(
    zh_dir: Optional[Path],
) -> Tuple[Dict[Tuple[str, str, str], str], Dict[Tuple[str, str], Set[str]], List[CandidateTerm]]:
    """
    Quét kho `RimWorld-ChineseSimplified` bằng bộ phân tích cây XML AST chuẩn:
      - `by_mod_dt_tag`: `{(module, def_type, tag_full): zh_val}` (KHÔNG BAO GIỜ ghi đè chéo giữa 2 DLC!)
      - `by_mod_en`    : `{(module, en_lower): {zh_vals}}`
      - `standalone`   : Danh sách ứng viên trích từ `DefInjected` khi người dùng chưa truyền `--defs-dir`.
    """
    by_mod_dt_tag: Dict[Tuple[str, str, str], str] = {}
    by_mod_en: Dict[Tuple[str, str], Set[str]] = {}
    standalone: List[CandidateTerm] = []

    if not zh_dir or not zh_dir.is_dir():
        return by_mod_dt_tag, by_mod_en, standalone

    for xml_path in sorted(zh_dir.rglob("*.xml")):
        def_type = detect_deftype_from_definjected_path(xml_path)
        if not def_type:
            continue
        module = detect_module_from_path(xml_path)
        try:
            raw = xml_path.read_text(encoding="utf-8-sig")
        except OSError:
            continue

        entries, _ = parse_xml_entries_ast(raw)
        desc_map: Dict[str, str] = {}
        label_rows: List[Tuple[str, str, str, str]] = []

        for e in entries:
            if e.in_unused or e.is_no_translate:
                continue
            tag_full = e.tag_path
            en_comment = e.en_text.strip()
            zh_val = e.vi_text.strip()

            if zh_val:
                by_mod_dt_tag[(module, def_type, tag_full)] = zh_val
            if en_comment and "\n" not in en_comment and zh_val:
                by_mod_en.setdefault((module, en_comment.lower()), set()).add(zh_val)

            if tag_full.endswith(".description") and en_comment:
                prefix = tag_full[:-len(".description")]
                desc_map[prefix] = re.sub(r"\s+", " ", en_comment)
            elif en_comment and "\n" not in en_comment:
                for suffix in (".label", ".labelFemale", ".labelShort"):
                    if tag_full.endswith(suffix):
                        prefix = tag_full[:-len(suffix)]
                        label_rows.append((prefix, suffix.lstrip("."), en_comment, zh_val))
                        break

        for prefix, f_name, en_lbl, zh_lbl in label_rows:
            standalone.append(CandidateTerm(
                module=module,
                def_type=def_type,
                def_name=prefix,
                field_name=f_name,
                en_label=en_lbl,
                zh_label=zh_lbl,
                en_desc=desc_map.get(prefix, desc_map.get(prefix.split(".", 1)[0], "")),
                made_from_stuff=False,
                is_injury_hediff=(def_type == "HediffDef" and "injury" in xml_path.name.lower()),
            ))

    return by_mod_dt_tag, by_mod_en, standalone


# ==============================================================================
# 2. QUÉT `Data/*/Defs/` KÈM PHÂN GIẢI KẾ THỪA `ParentName` ĐA TẦNG
# ==============================================================================

def lookup_zh_term(
    module: str,
    def_type: str,
    tag_candidates: Sequence[str],
    en_label: str,
    zh_by_mod_dt_tag: Dict[Tuple[str, str, str], str],
    zh_by_mod_en: Dict[Tuple[str, str], Set[str]],
) -> str:
    # 1. Ưu tiên khớp chính xác (module, def_type, tag_full)
    for tg in tag_candidates:
        if (module, def_type, tg) in zh_by_mod_dt_tag:
            return zh_by_mod_dt_tag[(module, def_type, tg)]
    # 2. Khớp theo (module, en_lower) nếu không mơ hồ trong cùng module
    mod_set = zh_by_mod_en.get((module, en_label.lower()), set())
    if len(mod_set) == 1:
        return next(iter(mod_set))
    # 3. Chỉ fallback sang module khác nếu duy nhất 1 module có tag này (không xung đột liên DLC)
    cross_matches = {
        zh_by_mod_dt_tag[(m, def_type, tg)]
        for m in KNOWN_MODULES
        for tg in tag_candidates
        if (m, def_type, tg) in zh_by_mod_dt_tag
    }
    if len(cross_matches) == 1:
        return next(iter(cross_matches))
    return ""


def find_inherited_text(chain: Sequence[object], child_tag: str) -> str:
    for node in chain:
        el = getattr(node, "elem").find(child_tag)
        if el is not None and (el.text or "").strip():
            return re.sub(r"\s+", " ", el.text.strip())
    return ""


def scan_game_defs_with_inheritance(
    defs_dir: Path,
    zh_by_mod_dt_tag: Dict[Tuple[str, str, str], str],
    zh_by_mod_en: Dict[Tuple[str, str], Set[str]],
) -> Tuple[List[CandidateTerm], Dict[str, int]]:
    """
    Quét `Data/Defs` thông qua `DefDatabaseIndex` (phân giải đầy đủ `ParentName`),
    đồng thời thống kê rõ các loại Def/trường không thể quét nhãn tự động.
    """
    def_db = DefDatabaseIndex(defs_dir)
    candidates: List[CandidateTerm] = []
    unscannable_stats: Dict[str, int] = {
        "abstractBaseDefsSkipped": 0,
        "unsupportedDefTypesSkipped": 0,
        "defsWithoutTranslatableLabel": 0,
        "rulePackGrammarDefsRequiresManualOrBatch": 0,
    }

    for node in def_db.all_nodes:
        if node.abstract or not node.def_name:
            unscannable_stats["abstractBaseDefsSkipped"] += 1
            continue
        if node.def_type == "RulePackDef":
            unscannable_stats["rulePackGrammarDefsRequiresManualOrBatch"] += 1
            continue
        if node.def_type not in TARGET_DEF_TYPES:
            unscannable_stats["unsupportedDefTypesSkipped"] += 1
            continue

        chain = def_db.resolve_lineage(node)
        def_name = node.def_name
        def_type = node.def_type
        module = node.module

        en_desc = find_inherited_text(chain, "description")
        made_from_stuff = (def_type == "ThingDef" and def_name in def_db.stuffable_defs)
        is_injury = (def_type == "HediffDef" and def_name in def_db.injury_hediffs)

        extracted_any = False

        # 1. Các trường nhãn trực tiếp hoặc kế thừa từ cha: label, labelFemale, labelShort
        for f_tag in ("label", "labelFemale", "labelShort"):
            # Chỉ lấy label trực tiếp cho label/labelShort trừ khi node thực sự thừa hưởng tên hiển thị,
            # còn labelFemale luôn kiểm tra trực tiếp trên Def
            if f_tag == "label":
                val = find_inherited_text(chain, "label")
            else:
                el = node.elem.find(f_tag)
                val = el.text.strip() if (el is not None and (el.text or "").strip()) else ""
            if val:
                extracted_any = True
                zh_lbl = lookup_zh_term(
                    module, def_type, [f"{def_name}.{f_tag}"], val, zh_by_mod_dt_tag, zh_by_mod_en
                )
                candidates.append(CandidateTerm(
                    module=module,
                    def_type=def_type,
                    def_name=def_name,
                    field_name=f_tag,
                    en_label=val,
                    zh_label=zh_lbl,
                    en_desc=en_desc,
                    made_from_stuff=made_from_stuff,
                    is_injury_hediff=is_injury,
                ))

        # 2. TraitDef -> degreeDatas/li/label
        if def_type == "TraitDef":
            for idx, li_el in enumerate(node.elem.findall("./degreeDatas/li")):
                d_lbl = (li_el.findtext("label") or "").strip()
                if not d_lbl:
                    continue
                extracted_any = True
                d_desc = re.sub(r"\s+", " ", (li_el.findtext("description") or "").strip()) or en_desc
                slug = slugify_label(d_lbl)
                zh_lbl = lookup_zh_term(
                    module,
                    def_type,
                    [f"{def_name}.degreeDatas.{slug}.label", f"{def_name}.degreeDatas.{idx}.label"],
                    d_lbl,
                    zh_by_mod_dt_tag,
                    zh_by_mod_en,
                )
                candidates.append(CandidateTerm(
                    module=module,
                    def_type=def_type,
                    def_name=f"{def_name}.degreeDatas.{slug or idx}",
                    field_name="degreeDatas.label",
                    en_label=d_lbl,
                    zh_label=zh_lbl,
                    en_desc=d_desc,
                    made_from_stuff=False,
                    is_injury_hediff=False,
                ))

        # 3. ThoughtDef & HediffDef -> stages/li/label (kèm baseMoodEffect cho ThoughtDef!)
        if def_type in {"ThoughtDef", "HediffDef"}:
            for idx, li_el in enumerate(node.elem.findall("./stages/li")):
                s_lbl = (li_el.findtext("label") or "").strip()
                if not s_lbl:
                    continue
                extracted_any = True
                s_desc = re.sub(r"\s+", " ", (li_el.findtext("description") or "").strip()) or en_desc
                slug = slugify_label(s_lbl)
                mood_val = def_db.thought_stage_mood.get((def_name, idx))
                zh_lbl = lookup_zh_term(
                    module,
                    def_type,
                    [f"{def_name}.stages.{slug}.label", f"{def_name}.stages.{idx}.label"],
                    s_lbl,
                    zh_by_mod_dt_tag,
                    zh_by_mod_en,
                )
                candidates.append(CandidateTerm(
                    module=module,
                    def_type=def_type,
                    def_name=f"{def_name}.stages.{slug or idx}",
                    field_name="stages.label",
                    en_label=s_lbl,
                    zh_label=zh_lbl,
                    en_desc=s_desc,
                    made_from_stuff=False,
                    is_injury_hediff=False,
                    mood_effect=mood_val,
                ))

        if not extracted_any:
            unscannable_stats["defsWithoutTranslatableLabel"] += 1

    return candidates, unscannable_stats


# ==============================================================================
# 3. XUẤT ĐỀ XUẤT `scan` & KIỂM ĐỊNH HỢP NHẤT AN TOÀN `import`
# ==============================================================================

def normalize_base_en(term: str) -> str:
    return re.sub(
        r"\s*\((?:Hediff|Damage|Medical|Male \.label|Female \.labelFemale)\)\s*$",
        "",
        term.strip(),
        flags=re.IGNORECASE,
    ).lower()


def format_canonical_en_key(en_label: str) -> str:
    return (en_label[0].upper() + en_label[1:]) if en_label else en_label


def build_ai_hint(cand: CandidateTerm) -> str:
    hints: List[str] = ["Chuẩn v6.0, bảo toàn ý đồ gốc nhà phát triển, cấm dịch âm Hán-Việt cứng từ termZh."]
    if cand.made_from_stuff:
        hints.insert(0, "ĐỒ ĐA CHẤT LIỆU (madeFromStuff / kế thừa ParentName): CẤM chứa chữ 'sắt/thép/đá/gỗ/vải' trong translationVi!")
    if cand.is_injury_hediff:
        hints.insert(0, "CHẤN THƯƠNG HEDIFF: Bắt buộc mở đầu bằng 'vết ...' (ví dụ: vết cắn, vết bỏng)!")
    elif cand.def_type == "DamageDef":
        hints.insert(0, "LOẠI SÁT THƯƠNG DAMAGEDEF: Dịch gọn KHÔNG kèm chữ 'vết' để lắp vào '{0} sát thương {1}'!")
    elif cand.def_type == "ThoughtDef" and cand.mood_effect is not None:
        pol = f"+{cand.mood_effect:g} (TÍCH CỰC)" if cand.mood_effect > 0 else f"{cand.mood_effect:g} (TIÊU CỰC)"
        hints.insert(0, f"CỰC CẢM XÚC THOUGHTDEF: baseMoodEffect = {pol} — dịch đúng sắc thái cảm xúc này!")
    if cand.field_name == "labelFemale":
        hints.insert(0, "NHÃN GIỚI TÍNH NỮ (.labelFemale): Dịch riêng cho phái nữ, cấm dùng dấu '/'!")
    return " ".join(hints)


def cmd_scan(
    defs_dir: Optional[Path],
    zh_dir: Optional[Path],
    glossary_path: Path,
    output_path: Path,
    module_filter: Optional[str],
    deftype_filter: Optional[str],
    limit: int,
) -> int:
    has_defs = bool(defs_dir and defs_dir.is_dir())
    has_zh = bool(zh_dir and zh_dir.is_dir())
    if not has_defs and not has_zh:
        print(
            "[LỖI] Không tìm thấy nguồn dữ liệu hợp lệ! Phải truyền ít nhất `--defs-dir` hoặc `--zh-dir` tồn tại.",
            file=sys.stderr,
        )
        return 2

    existing_glossary: List[Dict[str, object]] = []
    if glossary_path.is_file():
        existing_glossary = json.loads(glossary_path.read_text(encoding="utf-8"))

    covered_mod_dt_en: Set[Tuple[str, str, str]] = set()
    covered_dt_en: Set[Tuple[str, str]] = set()
    for item in existing_glossary:
        raw_en = str(item.get("termEnZh", "")).strip()
        dt_full = str(item.get("defType", ""))
        base_en = normalize_base_en(raw_en)
        mod_part = dt_full.split("/", 1)[0].strip() if "/" in dt_full else "Core"
        base_dt = dt_full.split("/", 1)[-1].split("(", 1)[0].strip() if "/" in dt_full else dt_full.strip()
        covered_mod_dt_en.add((mod_part.lower(), base_dt.lower(), raw_en.lower()))
        covered_mod_dt_en.add((mod_part.lower(), base_dt.lower(), base_en))
        covered_dt_en.add((base_dt.lower(), raw_en.lower()))

    zh_by_mod_dt_tag, zh_by_mod_en, zh_standalone = index_chinese_simplified_dir(zh_dir if has_zh else None)
    unscannable_stats: Dict[str, int] = {}
    if has_defs and defs_dir is not None:
        raw_candidates, unscannable_stats = scan_game_defs_with_inheritance(
            defs_dir, zh_by_mod_dt_tag, zh_by_mod_en
        )
    else:
        raw_candidates = zh_standalone
        unscannable_stats = {
            "missingDefsDirWarning": 1,
            "note": 0,
        }

    # Xác định từ đồng âm HediffDef vs DamageDef và trùng tên liên DLC
    label_deftypes: Dict[str, Set[str]] = {}
    mod_dt_defname_zh: Dict[Tuple[str, str], Set[str]] = {}
    for c in raw_candidates:
        label_deftypes.setdefault(c.en_label.lower(), set()).add(c.def_type)
        mod_dt_defname_zh.setdefault((c.def_type, c.en_label.lower()), set()).add(c.module)

    suggestions: List[Dict[str, object]] = []
    seen_new: Set[Tuple[str, str, str]] = set()

    for c in raw_candidates:
        if module_filter and c.module.lower() != module_filter.lower():
            continue
        if deftype_filter and c.def_type.lower() != deftype_filter.lower():
            continue

        base_lower = c.en_label.lower()
        dts_for_label = label_deftypes.get(base_lower, set())
        xml_case = "proper" if (c.en_label and c.en_label[0].isupper()) else "lower"
        canon_en = format_canonical_en_key(c.en_label)

        if c.field_name == "labelFemale":
            term_key = f"{canon_en} (Female .labelFemale)"
        elif c.def_type in {"HediffDef", "DamageDef"} and ({"HediffDef", "DamageDef"} <= dts_for_label):
            suffix = "Hediff" if c.def_type == "HediffDef" else "Damage"
            term_key = f"{canon_en} ({suffix})"
        else:
            term_key = canon_en

        dedup_tuple = (c.module.lower(), c.def_type.lower(), term_key.lower())
        if dedup_tuple in covered_mod_dt_en or dedup_tuple in seen_new:
            continue
        # Nếu chỉ 1 module sử dụng nhãn này và đã có trong Glossary cùng DefType thì bỏ qua
        if len(mod_dt_defname_zh.get((c.def_type, base_lower), set())) <= 1 and (c.def_type.lower(), term_key.lower()) in covered_dt_en:
            continue

        seen_new.add(dedup_tuple)
        cat, default_prio = TARGET_DEF_TYPES.get(c.def_type, ("Vật phẩm", "standard"))
        def_type_str = f"{c.module} / ThingDef (madeFromStuff)" if c.made_from_stuff else f"{c.module} / {c.def_type}"
        prio = "core" if c.made_from_stuff else default_prio

        suggestions.append({
            "termEnZh": term_key,
            "termZh": c.zh_label,
            "translationVi": "",
            "shortUiVi": "",
            "category": cat,
            "defType": def_type_str,
            "xmlCase": xml_case,
            "description": "",
            "priority": prio,
            "uiFixed": False,  # Mặc định FALSE cho tới khi được người duyệt xác nhận!
            "deprecatedVi": [],
            "module": c.module,
            "defName": c.def_name,
            "fieldName": c.field_name,
            "baseMoodEffect": c.mood_effect,
            "enDescription": c.en_desc,
            "dataSources": {
                "fromGameDefs": has_defs,
                "fromChineseSimplified": has_zh,
            },
            "aiHintVi": build_ai_hint(c),
        })

    suggestions.sort(key=lambda x: (0 if x["priority"] == "core" else 1, str(x["defType"]), str(x["termEnZh"])))
    if limit > 0:
        suggestions = suggestions[:limit]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(suggestions, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 80)
    print(f" KẾT QUẢ QUÉT THUẬT NGỮ RIMWORLD v{TOOLKIT_VERSION} (PHÂN GIẢI PARENTNAME & MODULE)")
    print("=" * 80)
    print(f"• Nguồn Data/Defs : {'CÓ (' + str(defs_dir) + ')' if has_defs else 'THIẾU (Chưa kiểm tra được kế thừa ParentName / madeFromStuff / baseMoodEffect!)'}")
    print(f"• Nguồn Tiếng Trung: {'CÓ (' + str(zh_dir) + ')' if has_zh else 'THIẾU (Chưa ghép cặp được termZh tiếng Trung!)'}")
    print(f"• Thư viện hiện có : {len(existing_glossary)} mục")
    print(f"• Tổng nhãn đã quét: {len(raw_candidates)} nhãn | Đề xuất mới: {len(suggestions)} mục (`uiFixed: false`)")
    if unscannable_stats:
        print(f"• Thống kê loại trừ/không quét tự động: {unscannable_stats}")
    print(f"• Tệp nháp đầu ra  : {output_path}")
    print("-" * 80)
    return 0


def next_glossary_index(existing_data: Sequence[Dict[str, object]]) -> int:
    max_num = 0
    for item in existing_data:
        m = re.match(r"^rw-(\d+)$", str(item.get("id", "")))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return max(max_num + 1, len(existing_data) + 1)


def cmd_import(
    candidates_path: Path,
    glossary_path: Path,
    output_glossary_path: Optional[Path],
) -> int:
    if not candidates_path.is_file():
        print(f"[LỖI] Không tìm thấy tệp đề xuất: {candidates_path}", file=sys.stderr)
        return 2
    if not glossary_path.is_file():
        print(f"[LỖI] Không tìm thấy tệp Glossary gốc: {glossary_path}", file=sys.stderr)
        return 2

    existing_data: List[Dict[str, object]] = json.loads(glossary_path.read_text(encoding="utf-8"))
    base_schema_errs = validate_glossary_schema(existing_data)
    if base_schema_errs:
        print("[LỖI] Tệp Glossary gốc đang có lỗi schema:", file=sys.stderr)
        for e in base_schema_errs:
            print(f"  • {e}", file=sys.stderr)
        return 2

    new_items: List[Dict[str, object]] = json.loads(candidates_path.read_text(encoding="utf-8"))
    if not isinstance(new_items, list) or not new_items:
        print("[LỖI] Tệp đề xuất rỗng hoặc không phải mảng JSON!", file=sys.stderr)
        return 1

    existing_pairs: Set[Tuple[str, str]] = {
        (str(x.get("termEnZh", "")).strip().lower(), str(x.get("defType", "")).strip().lower())
        for x in existing_data
    }
    valid_phrases_lower = [w.lower() for w in SAFE_COMPOUNDS_WHITELIST] + [
        str(x.get("translationVi", "")).strip().lower()
        for x in existing_data
        if str(x.get("translationVi", "")).strip()
    ]
    valid_phrases_lower = sorted(set(valid_phrases_lower), key=len, reverse=True)

    validation_errors: List[str] = []
    ready_to_append: List[Dict[str, object]] = []
    next_id = next_glossary_index(existing_data)

    for idx, item in enumerate(new_items, start=1):
        if not isinstance(item, dict):
            validation_errors.append(f"Mục #{idx}: Không phải đối tượng JSON object.")
            continue

        en = str(item.get("termEnZh", "")).strip()
        vi = str(item.get("translationVi", "")).strip()
        ui = str(item.get("shortUiVi", "")).strip()
        dt = str(item.get("defType", "")).strip()
        cat = str(item.get("category", "")).strip()
        xc = str(item.get("xmlCase", "")).strip()
        pr = str(item.get("priority", "standard")).strip()
        desc = str(item.get("description", "")).strip()
        en_desc = str(item.get("enDescription", "")).strip()
        hint = str(item.get("aiHintVi", ""))
        allow_long_ui = bool(item.get("allowLongShortUi", False))

        # 1. Cấm âm thầm bỏ qua mục chưa điền translationVi / shortUiVi / description tiếng Việt!
        if not en:
            validation_errors.append(f"Mục #{idx}: Thiếu `termEnZh`.")
            continue
        if not vi:
            validation_errors.append(f"Mục #{idx} ({en}): `translationVi` đang bị bỏ trống!")
            continue
        if not ui:
            validation_errors.append(f"Mục #{idx} ({en}): `shortUiVi` đang bị bỏ trống!")
            continue
        if not desc:
            validation_errors.append(
                f"Mục #{idx} ({en}): `description` tiếng Việt đang bị bỏ trống (cấm lấy `enDescription` thay thế)!"
            )
            continue
        if en_desc and desc.lower() == en_desc.lower():
            validation_errors.append(
                f"Mục #{idx} ({en}): `description` đang chép nguyên tiếng Anh từ `enDescription` — phải viết mô tả tiếng Việt!"
            )
        if not dt or not cat or xc not in {"lower", "proper"} or pr not in {"core", "standard"}:
            validation_errors.append(f"Mục #{idx} ({en}): Thiếu hoặc sai trường `defType` / `category` / `xmlCase` / `priority`.")

        pair_key = (en.lower(), dt.lower())
        if pair_key in existing_pairs:
            validation_errors.append(f"Mục #{idx} ({en}, {dt}): Bị trùng khóa `(termEnZh, defType)` đã tồn tại!")
            continue

        if CJK_AND_FULLWIDTH_RE.search(vi) or CJK_AND_FULLWIDTH_RE.search(ui) or CJK_AND_FULLWIDTH_RE.search(desc):
            validation_errors.append(f"Mục #{idx} ({en}): Sót chữ Hán hoặc dấu câu Trung Quốc.")

        # Giới hạn shortUiVi chuẩn 1–4 âm tiết tiếng Việt (tương đương 1–3 từ ghép), trừ biến {...} hoặc cờ kỹ thuật
        max_ui_syllables = 5 if allow_long_ui else 4
        if "{" not in ui and len(ui.split()) > max_ui_syllables:
            validation_errors.append(
                f"Mục #{idx} ({en}): `shortUiVi` vượt quá {max_ui_syllables} âm tiết ('{ui}', {len(ui.split())} âm tiết)."
            )

        # Dùng chung 100% bảng từ cấm Hán-Việt `ZH_INFECTION_HARD_BAN` với Linter!
        vi_lower = vi.lower()
        for banned, sug in ZH_INFECTION_HARD_BAN.items():
            if banned in vi_lower:
                masked = mask_valid_compounds(vi_lower, valid_phrases_lower, banned)
                if re.search(rf"(?<!\w){re.escape(banned)}(?!\w)", masked):
                    validation_errors.append(
                        f"Mục #{idx} ({en}): Chứa từ Hán-Việt bị cấm '{banned}' trong '{vi}' (gợi ý: '{sug}')."
                    )

        if "(madeFromStuff)" in dt:
            stuff_m = FORBIDDEN_STUFF_WORDS_RE.search(vi)
            if stuff_m:
                validation_errors.append(
                    f"Mục #{idx} ({en}): Đồ đa chất liệu (`madeFromStuff`) chứa từ chất liệu cấm '{stuff_m.group(0)}' trong '{vi}'."
                )

        if "CHẤN THƯƠNG HEDIFF" in hint and not vi_lower.startswith(("vết ", "sẹo ")):
            validation_errors.append(
                f"Mục #{idx} ({en}): Chấn thương `HediffDef` bắt buộc mở đầu bằng 'vết ...' hoặc 'sẹo ...' ('{vi}')."
            )

        deps = item.get("deprecatedVi", [])
        if not isinstance(deps, list) or not all(isinstance(x, str) for x in deps):
            validation_errors.append(f"Mục #{idx} ({en}): `deprecatedVi` phải là danh sách chuỗi.")
            continue

        clean_entry = {
            "id": item.get("id") if (isinstance(item.get("id"), str) and item.get("id")) else f"rw-{next_id}",
            "termEnZh": en,
            "termZh": str(item.get("termZh", "")).strip(),
            "translationVi": vi,
            "shortUiVi": ui,
            "category": cat,
            "defType": dt,
            "xmlCase": xc,
            "description": desc,
            "addedAt": f"Quét & kiểm định từ Data/Defs (Chuẩn v{TOOLKIT_VERSION})",
            "priority": pr,
            "uiFixed": bool(item.get("uiFixed", False)),  # Không tự gán True nếu chưa được xác nhận!
            "updatedAt": f"{datetime.now().strftime('%Y-%m-%d')} (v{TOOLKIT_VERSION} Verified Import)",
            "deprecatedVi": list(deps),
        }
        ready_to_append.append(clean_entry)
        existing_pairs.add(pair_key)
        if clean_entry["id"] == f"rw-{next_id}":
            next_id += 1

    if validation_errors:
        print(f"[CHẶN HỢP NHẤT] Phát hiện {len(validation_errors)} lỗi kiểm định v{TOOLKIT_VERSION}:", file=sys.stderr)
        for err in validation_errors:
            print(f"  • {err}", file=sys.stderr)
        return 1

    merged = existing_data + ready_to_append
    merged_schema_errs = validate_glossary_schema(merged)
    if merged_schema_errs:
        print("[CHẶN HỢP NHẤT] Tệp sau khi gộp vi phạm schema/trùng ID:", file=sys.stderr)
        for err in merged_schema_errs:
            print(f"  • {err}", file=sys.stderr)
        return 1

    target_out = output_glossary_path or glossary_path
    target_out.parent.mkdir(parents=True, exist_ok=True)

    # Tạo bản sao lưu .bak an toàn trước khi ghi đè tệp Glossary gốc!
    if target_out.is_file():
        bak_path = target_out.with_suffix(target_out.suffix + ".bak")
        shutil.copy2(target_out, bak_path)
        print(f"• Đã tạo bản sao lưu an toàn: {bak_path}")

    # Ghi nguyên tử qua tệp tạm cùng thư mục rồi os.replace
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=str(target_out.parent), delete=False) as tf:
        tf.write(json.dumps(merged, ensure_ascii=False, indent=2) + "\n")
        tmp_name = tf.name
    os.replace(tmp_name, target_out)

    print(f"✔ ĐÃ KIỂM ĐỊNH & HỢP NHẤT AN TOÀN {len(ready_to_append)} THUẬT NGỮ MỚI!")
    print(f"• Tổng số mục trong thư viện hiện tại: {len(merged)} mục ({target_out})")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"Trình quét thuật ngữ Data/Defs (kế thừa ParentName + Module) & hợp nhất an toàn RimWorld v{TOOLKIT_VERSION}."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Quét Data/Defs và kho tiếng Trung để xuất đề xuất thuật ngữ còn thiếu.")
    p_scan.add_argument("--defs-dir", type=Path, default=None)
    p_scan.add_argument("--zh-dir", type=Path, default=None)
    p_scan.add_argument("--glossary", type=Path, default=Path("RimWorld_Glossary_ThuVienChuan.json"))
    p_scan.add_argument("-o", "--output", type=Path, default=Path("goi_y_thuat_ngu_moi.json"))
    p_scan.add_argument("--module", type=str, default=None)
    p_scan.add_argument("--def-type", type=str, default=None)
    p_scan.add_argument("--limit", type=int, default=0)

    p_imp = sub.add_parser("import", help="Kiểm định nghiêm ngặt, sao lưu .bak và gộp vào RimWorld_Glossary_ThuVienChuan.json.")
    p_imp.add_argument("candidates", type=Path)
    p_imp.add_argument("--glossary", type=Path, default=Path("RimWorld_Glossary_ThuVienChuan.json"))
    p_imp.add_argument("-o", "--output", type=Path, default=None)

    args = parser.parse_args(argv)

    if args.command == "scan":
        return cmd_scan(
            defs_dir=args.defs_dir,
            zh_dir=args.zh_dir,
            glossary_path=args.glossary,
            output_path=args.output,
            module_filter=args.module,
            deftype_filter=args.def_type,
            limit=args.limit,
        )
    if args.command == "import":
        return cmd_import(
            candidates_path=args.candidates,
            glossary_path=args.glossary,
            output_glossary_path=args.output,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())