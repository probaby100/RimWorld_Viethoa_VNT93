#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bộ Kiểm Thử Hồi Quy Độc Lập 25 Kịch Bản (PHẦN 7 — Chuẩn RimWorld Localization Suite v6.0)
Chạy hoàn toàn trên thư mục cách ly riêng biệt (`tempfile`), tuyệt đối không chạm vào dữ liệu bản dịch chính.

Kiểm chứng tự động toàn bộ 21 kịch bản bắt buộc của Phần 7 + 4 kịch bản mở rộng:
  - Mọi trường hợp lỗi cơ chế / cấu trúc / quy trình BẮT BUỘC trả về mã thoát khác 0 (`rc != 0`).
  - Mọi trường hợp hợp lệ BẮT BUỘC trả về mã thoát `0` và bảo toàn nguyên vẹn dữ liệu.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, List, Tuple


SUITE_DIR = Path(__file__).resolve().parent
LINTER = SUITE_DIR / "kiem_tra_xml_rimworld_v4.py"
SPLITTER = SUITE_DIR / "chia_va_ghep_lo_xml_rimworld.py"
SCANNER = SUITE_DIR / "quet_va_bo_sung_thuat_ngu_rimworld.py"
GLOSSARY = SUITE_DIR / "RimWorld_Glossary_ThuVienChuan.json"


def run_cmd(args: List[str], cwd: Path | None = None) -> Tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


def write_xml(path: Path, body: str, root: str = "LanguageData") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<{root}>\n{body}\n</{root}>\n', encoding="utf-8")
    return path


# ==============================================================================
# CÁC CA KIỂM THỬ ĐỘC LẬP (T01 .. T25)
# ==============================================================================

def t01_missing_second_curly_placeholder(tmp: Path) -> None:
    f = write_xml(tmp / "Keyed/Test.xml", """
  <!-- EN: Comparing {0} against {0} in combat. -->
  <CompareSelf>Đang so sánh {0} trong giao tranh.</CompareSelf>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G09_PLACEHOLDERS" in out, f"Expected G09 Counter error for {0}, got rc={rc}\n{out}"


def t02_missing_second_square_placeholder(tmp: Path) -> None:
    f = write_xml(tmp / "DefInjected/TaleDef/Tales.xml", """
  <!-- EN: [PAWN_name] looked at [PAWN_name] in the mirror. -->
  <Mirror.label>[PAWN_name] nhìn vào tấm gương.</Mirror.label>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G09_PLACEHOLDERS" in out, f"Expected G09 Counter error for [PAWN_name], got rc={rc}\n{out}"


def t03_missing_duplicate_percentage(tmp: Path) -> None:
    f = write_xml(tmp / "Keyed/Stats.xml", """
  <!-- EN: Grants 5% dodge chance and 5% melee hit chance. -->
  <BuffDesc>Tăng 5% tỷ lệ né đòn và tỷ lệ đánh trúng cận chiến.</BuffDesc>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G12_ANTI_HALLUCINATION" in out, f"Expected G12 Counter error for 5%, got rc={rc}\n{out}"


def t04_changed_plain_integer_mechanic(tmp: Path) -> None:
    f = write_xml(tmp / "Keyed/Duration.xml", """
  <!-- EN: Psychic coma lasts for 15 days. -->
  <ComaDesc>Cơn hôn mê tâm linh kéo dài trong 20 ngày.</ComaDesc>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G12_ANTI_HALLUCINATION" in out, f"Expected G12 error for 15 -> 20, got rc={rc}\n{out}"


def t05_empty_translation_blocked(tmp: Path) -> None:
    f = write_xml(tmp / "Keyed/Empty.xml", """
  <!-- EN: Colony needs a research bench. -->
  <NeedBench>   </NeedBench>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "bỏ trống" in out, f"Expected empty translation error, got rc={rc}\n{out}"


def t06_untranslated_english_without_en_comment_and_short_label(tmp: Path) -> None:
    # 6a. Không có EN comment (bị chặn ở cả chế độ mặc định lẫn --allow-missing-en)
    f1 = write_xml(tmp / "Keyed/NoEn.xml", """
  <RawEnglishKey>This colonist cannot haul heavy weapons</RawEnglishKey>""")
    rc1, out1 = run_cmd([str(LINTER), str(f1), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    rc2, out2 = run_cmd([str(LINTER), str(f1), "--allow-missing-en", "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc1 != 0 and rc2 != 0, f"Expected failure both with and without --allow-missing-en: rc1={rc1}, rc2={rc2}"

    # 6b. Nhãn ngắn 1–2 từ tiếng Anh chưa dịch (dù có EN comment)
    f2 = write_xml(tmp / "Core/DefInjected/ThingDef/Items.xml", """
  <!-- EN: simple meal -->
  <MealSimple.label>simple meal</MealSimple.label>""")
    rc3, out3 = run_cmd([str(LINTER), str(f2), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc3 != 0 and "G12_ANTI_HALLUCINATION" in out3, f"Expected short English label error, got rc={rc3}\n{out3}"


def t07_wrong_uppercase_in_label_vs_valid_proper_noun(tmp: Path) -> None:
    bad_f = write_xml(tmp / "Core/DefInjected/ThingDef/BadCap.xml", """
  <!-- EN: bionic eye -->
  <BionicEye.label>Mắt Cơ Sinh Học</BionicEye.label>""")
    rc_bad, out_bad = run_cmd([str(LINTER), str(bad_f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc_bad != 0 and "G06_XML_CASE" in out_bad, f"Expected G06 error on uppercase common label, got rc={rc_bad}\n{out_bad}"

    good_f = write_xml(tmp / "Core/DefInjected/ThingDef/GoodCap.xml", """
  <!-- EN: muffalo -->
  <Muffalo.label>bò Muffalo</Muffalo.label>""")
    rc_good, out_good = run_cmd([str(LINTER), str(good_f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc_good == 0, f"Expected valid proper noun Muffalo in lowercase phrase to pass, got rc={rc_good}\n{out_good}"


def t08_deprecated_vi_term_blocked(tmp: Path) -> None:
    f = write_xml(tmp / "Core/Keyed/Messages.xml", """
  <!-- EN: Bill complete: {0}. -->
  <MessageBillComplete>Hóa đơn hoàn tất: {0}.</MessageBillComplete>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G01_MODERN_VI" in out, f"Expected deprecatedVi 'hóa đơn' error, got rc={rc}\n{out}"


def t09_banned_term_without_glossary(tmp: Path) -> None:
    # Chạy ở thư mục trống không có Glossary nhưng vẫn phải chặn cứng từ Hán-Việt cấm
    isolated = tmp / "no_glossary_cwd"
    isolated.mkdir(parents=True, exist_ok=True)
    f = write_xml(isolated / "Test.xml", """
  <!-- EN: plasteel wall -->
  <WallDesc>Bức tường làm từ thủy tinh cương siêu cứng.</WallDesc>""")
    rc, out = run_cmd([str(LINTER), str(f)], cwd=isolated)
    assert rc != 0 and "G01_MODERN_VI" in out, f"Expected built-in banned term check to fail even without glossary, got rc={rc}\n{out}"


def t10_missing_linter_file_blocks_commit(tmp: Path) -> None:
    src = write_xml(tmp / "src/Keyed/A.xml", "  <!-- EN: silver -->\n  <Silver>白银</Silver>")
    ws = tmp / "ws_t10"
    rc_s, _ = run_cmd([str(SPLITTER), "split", str(src), "-o", str(ws)])
    assert rc_s == 0
    vi_in = tmp / "vi.xml"
    vi_in.write_text("  <!-- EN: silver -->\n  <Silver>bạc</Silver>\n", encoding="utf-8")
    rc_c, out_c = run_cmd([
        str(SPLITTER), "commit", str(ws / "A"), "--batch", "1",
        "--input", str(vi_in), "--linter", str(tmp / "missing_linter.py"), "--glossary", str(GLOSSARY),
    ])
    assert rc_c != 0, f"Expected non-zero exit when linter file missing, got rc={rc_c}\n{out_c}"


def t11_missing_glossary_file_blocks_linter_and_commit(tmp: Path) -> None:
    src = write_xml(tmp / "src11/Keyed/A.xml", "  <!-- EN: silver -->\n  <Silver>bạc</Silver>")
    rc_l, _ = run_cmd([str(LINTER), str(src), "--require-glossary", "--glossary", str(tmp / "missing_glossary.json")])
    assert rc_l != 0, "Expected linter to fail when glossary does not exist"

    ws = tmp / "ws_t11"
    run_cmd([str(SPLITTER), "split", str(src), "-o", str(ws)])
    vi_in = tmp / "vi11.xml"
    vi_in.write_text("  <!-- EN: silver -->\n  <Silver>bạc</Silver>\n", encoding="utf-8")
    rc_c, _ = run_cmd([
        str(SPLITTER), "commit", str(ws / "A"), "--batch", "1",
        "--input", str(vi_in), "--glossary", str(tmp / "missing_glossary.json"),
    ])
    assert rc_c != 0, "Expected commit to fail when glossary does not exist"


def t12_xml_with_attributes_and_nested_backstory(tmp: Path) -> None:
    src = write_xml(tmp / "Backstories/Backstories.xml", """  <RebelKid01 MayRequire="Ludeon.RimWorld.Royalty">
    <!-- EN: rebel scout -->
    <title>trinh sát nổi dậy</title>
    <!-- EN: scout -->
    <titleShort>trinh sát</titleShort>
    <!-- EN: [PAWN_nameDef] spied on imperial patrols. -->
    <desc>[PAWN_nameDef] từng theo dõi các toán tuần tra đế chế.</desc>
  </RebelKid01>""", root="BackstoryTranslations")
    ws = tmp / "ws_t12"
    rc_s, out_s = run_cmd([str(SPLITTER), "split", str(src), "-o", str(ws)])
    assert rc_s == 0, f"Split failed on nested/attributed XML: {out_s}"

    raw_batch = (ws / "Backstories" / "raw" / "batch_001.xml").read_text(encoding="utf-8")
    assert 'MayRequire="Ludeon.RimWorld.Royalty"' in raw_batch
    merged_out = tmp / "out12/Backstories.xml"
    rc_c, out_c = run_cmd([
        str(SPLITTER), "commit", str(ws / "Backstories"), "--batch", "1",
        "--input", str(ws / "Backstories" / "raw" / "batch_001.xml"),
        "--glossary", str(GLOSSARY), "-o", str(merged_out),
    ])
    assert rc_c == 0 and merged_out.is_file(), f"Commit/merge failed on nested XML: {out_c}"
    assert 'MayRequire="Ludeon.RimWorld.Royalty"' in merged_out.read_text(encoding="utf-8")


def t13_txt_word_files_in_source_directory(tmp: Path) -> None:
    src_dir = tmp / "Core_Src"
    write_xml(src_dir / "Keyed/Mini.xml", "  <!-- EN: steel -->\n  <SteelKey>钢铁</SteelKey>")
    txt_file = src_dir / "Strings/Words/Nouns/Colors.txt"
    txt_file.parent.mkdir(parents=True, exist_ok=True)
    txt_file.write_text("crimson\nazure\n", encoding="utf-8")

    ws = tmp / "ws_t13"
    rc_s, out_s = run_cmd([str(SPLITTER), "split", str(src_dir), "-o", str(ws)])
    assert rc_s == 0, f"Split failed on mixed XML+TXT dir: {out_s}"
    idx_data = json.loads((ws / "workspace_index.json").read_text(encoding="utf-8"))
    assert idx_data["totalJobs"] == 2, f"Expected both XML and TXT jobs, got: {idx_data}"

    # Nếu nộp lại tiếng Anh cho TXT -> phải bị chặn!
    bad_txt = tmp / "bad_colors.txt"
    bad_txt.write_text("crimson\nazure\n", encoding="utf-8")
    txt_job = ws / "Strings__Words__Nouns__Colors__txt"
    rc_bad, _ = run_cmd([str(SPLITTER), "commit", str(txt_job), "--batch", "1", "--input", str(bad_txt), "--glossary", str(GLOSSARY)])
    assert rc_bad != 0, "Expected untranslated English TXT words to be rejected"

    # Dịch đúng sang tiếng Việt cùng số dòng -> thành công!
    good_txt = tmp / "good_colors.txt"
    good_txt.write_text("đỏ thẫm\nxanh lam\n", encoding="utf-8")
    out_txt = tmp / "out13/Colors.txt"
    rc_ok, out_ok = run_cmd([
        str(SPLITTER), "commit", str(txt_job), "--batch", "1",
        "--input", str(good_txt), "--glossary", str(GLOSSARY), "-o", str(out_txt),
    ])
    assert rc_ok == 0 and out_txt.is_file(), f"Valid TXT commit failed: {out_ok}"


def t14_credits_xml_passed_directly_rejected(tmp: Path) -> None:
    cred = write_xml(tmp / "Credits.xml", "  <Credit>Name</Credit>")
    rc_s, _ = run_cmd([str(SPLITTER), "split", str(cred), "-o", str(tmp / "ws_cred")])
    rc_l, _ = run_cmd([str(LINTER), str(cred), "--glossary", str(GLOSSARY)])
    assert rc_s != 0 and rc_l != 0, f"Credits.xml direct call must fail: split={rc_s}, lint={rc_l}"


def t15_notranslate_content_modified_blocked(tmp: Path) -> None:
    src = write_xml(tmp / "src15/Keyed/Prot.xml", """  <!-- NoTranslate -->
  <InternalToken>DO_NOT_TOUCH_V1</InternalToken>
  <!-- EN: colony -->
  <ColonyWord>殖民地</ColonyWord>""")
    ws = tmp / "ws_t15"
    rc_s, out_s = run_cmd([str(SPLITTER), "split", str(src), "-o", str(ws)])
    assert rc_s == 0, out_s

    tampered = tmp / "tampered15.xml"
    tampered.write_text("""  <!-- NoTranslate -->
  <InternalToken>DA_BI_DICH_SAI</InternalToken>
  <!-- EN: colony -->
  <ColonyWord>thuộc địa</ColonyWord>
""", encoding="utf-8")
    rc_c, out_c = run_cmd([
        str(SPLITTER), "commit", str(ws / "Prot"), "--batch", "1",
        "--input", str(tampered), "--glossary", str(GLOSSARY),
    ])
    assert rc_c != 0, f"Modifying NoTranslate tag must be blocked! rc={rc_c}\n{out_c}"


def t16_uncommitted_batch_blocks_merge_and_out_of_order_commit(tmp: Path) -> None:
    lines = []
    for i in range(1, 95):
        lines.append(f"  <!-- EN: alert message number {i} -->\n  <AlertMsg{i}>cảnh báo số {i}</AlertMsg{i}>")
    src = write_xml(tmp / "src16/Keyed/Big.xml", "\n".join(lines))
    ws = tmp / "ws_t16"
    rc_s, out_s = run_cmd([str(SPLITTER), "split", str(src), "-o", str(ws)])
    assert rc_s == 0, out_s
    job = ws / "Big"

    # Cố tình chép file vào translated/ mà không qua commit rồi gọi merge -> PHẢI CHẶN!
    for raw_f in (job / "raw").glob("batch_*.xml"):
        shutil.copy2(raw_f, job / "translated" / raw_f.name)
    rc_m, out_m = run_cmd([str(SPLITTER), "merge", str(job), "--glossary", str(GLOSSARY)])
    assert rc_m != 0, f"Merge with uncommitted batches must fail! rc={rc_m}\n{out_m}"

    # Cố tình commit Lô 2 trước khi Lô 1 committed -> PHẢI CHẶN!
    rc_oo, out_oo = run_cmd([
        str(SPLITTER), "commit", str(job), "--batch", "2",
        "--input", str(job / "raw" / "batch_002.xml"), "--glossary", str(GLOSSARY),
    ])
    assert rc_oo != 0, f"Out-of-order commit must fail! rc={rc_oo}\n{out_oo}"


def t17_two_paths_colliding_on_same_slug_blocked(tmp: Path) -> None:
    src_root = tmp / "slug_clash"
    write_xml(src_root / "Alpha/Beta__Gamma.xml", "  <!-- EN: silver -->\n  <S1>bạc</S1>")
    write_xml(src_root / "Alpha__Beta/Gamma.xml", "  <!-- EN: steel -->\n  <S2>thép</S2>")
    rc, out = run_cmd([str(SPLITTER), "split", str(src_root), "-o", str(tmp / "ws_clash")])
    assert rc != 0 and "TRÙNG JOB SLUG" in out, f"Slug collision must fail with non-zero exit! rc={rc}\n{out}"


def t18_inherited_made_from_stuff_via_parent_name(tmp: Path) -> None:
    defs_dir = tmp / "Game_Defs/Core/Defs"
    defs_dir.mkdir(parents=True, exist_ok=True)
    (defs_dir / "Buildings_Base.xml").write_text("""<?xml version="1.0" encoding="UTF-8"?>
<Defs>
  <ThingDef Name="GrandparentStuffBase" Abstract="True">
    <stuffCategories>
      <li>Metallic</li>
      <li>Woody</li>
    </stuffCategories>
  </ThingDef>
  <ThingDef Name="MiddleFurnitureBase" ParentName="GrandparentStuffBase" Abstract="True">
    <altitudeLayer>Building</altitudeLayer>
  </ThingDef>
  <ThingDef ParentName="MiddleFurnitureBase">
    <defName>CustomRelicAltar</defName>
    <label>relic altar</label>
    <description>An altar crafted from various materials.</description>
  </ThingDef>
</Defs>
""", encoding="utf-8")

    # 1. Linter phải bắt được từ "đá" trong CustomRelicAltar.label nhờ phân giải ParentName 2 tầng!
    bad_vi = write_xml(tmp / "Core/DefInjected/ThingDef/Altar.xml", """
  <!-- EN: relic altar -->
  <CustomRelicAltar.label>bàn thờ đá thánh vật</CustomRelicAltar.label>""")
    rc_l, out_l = run_cmd([
        str(LINTER), str(bad_vi), "--strict", "--require-glossary",
        "--glossary", str(GLOSSARY), "--defs-dir", str(tmp / "Game_Defs"),
    ])
    assert rc_l != 0 and "G05_HEDIFF_STUFF" in out_l, f"Inherited madeFromStuff must block 'đá': rc={rc_l}\n{out_l}"

    # 2. Scanner cũng phải gắn đúng cờ (madeFromStuff) cho CustomRelicAltar!
    cand_out = tmp / "scan_altar.json"
    rc_sc, _ = run_cmd([
        str(SCANNER), "scan", "--defs-dir", str(tmp / "Game_Defs"),
        "--glossary", str(GLOSSARY), "-o", str(cand_out),
    ])
    assert rc_sc == 0
    scanned = json.loads(cand_out.read_text(encoding="utf-8"))
    assert any(x["defName"] == "CustomRelicAltar" and "(madeFromStuff)" in x["defType"] for x in scanned), scanned


def t19_two_dlcs_same_defname_different_chinese_terms(tmp: Path) -> None:
    defs_root = tmp / "Defs19"
    zh_root = tmp / "Zh19"
    for mod, en_lbl, zh_lbl in [
        ("Royalty", "imperial beacon", "帝国信标"),
        ("Odyssey", "orbital beacon", "星轨信标"),
    ]:
        d_file = defs_root / mod / "Defs/ThingDefs/Beacons.xml"
        d_file.parent.mkdir(parents=True, exist_ok=True)
        d_file.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<Defs>
  <ThingDef>
    <defName>SharedBeacon</defName>
    <label>{en_lbl}</label>
    <description>Beacon in {mod}.</description>
  </ThingDef>
</Defs>""", encoding="utf-8")
        write_xml(
            zh_root / mod / "DefInjected/ThingDef/Beacons.xml",
            f"  <!-- EN: {en_lbl} -->\n  <SharedBeacon.label>{zh_lbl}</SharedBeacon.label>",
        )

    out_json = tmp / "scan19.json"
    rc, out = run_cmd([
        str(SCANNER), "scan", "--defs-dir", str(defs_root),
        "--zh-dir", str(zh_root), "--glossary", str(GLOSSARY), "-o", str(out_json),
    ])
    assert rc == 0, out
    items = json.loads(out_json.read_text(encoding="utf-8"))
    zh_by_mod = {x["module"]: x["termZh"] for x in items if x["defName"] == "SharedBeacon"}
    assert zh_by_mod == {"Royalty": "帝国信标", "Odyssey": "星轨信标"}, f"Module ZH overwrite bug! Got {zh_by_mod}"


def t20_rulepack_subclauses_and_include_inheritance(tmp: Path) -> None:
    defs_dir = tmp / "Defs20/Core/Defs"
    defs_dir.mkdir(parents=True, exist_ok=True)
    (defs_dir / "RulePacks.xml").write_text("""<?xml version="1.0" encoding="UTF-8"?>
<Defs>
  <RulePackDef>
    <defName>SharedCombatSubrules</defName>
    <rulePack>
      <rulesStrings>
        <li>valid_flare->tia lửa xanh</li>
      </rulesStrings>
    </rulePack>
  </RulePackDef>
  <RulePackDef>
    <defName>LaserShotPack</defName>
    <include>
      <li>SharedCombatSubrules</li>
    </include>
    <rulePack>
      <rulesStrings>
        <li>r_logentry->[INITIATOR_definite] fired [valid_flare].</li>
      </rulesStrings>
    </rulePack>
  </RulePackDef>
</Defs>""", encoding="utf-8")

    # Gọi mảnh con không tồn tại [ghost_clause] -> PHẢI CHẶN!
    bad_rp = write_xml(tmp / "Core/DefInjected/RulePackDef/LaserBad.xml", """  <!-- EN:
    <li>r_logentry->[INITIATOR_definite] fired [valid_flare].</li>
  -->
  <LaserShotPack.rulePack.rulesStrings>
    <li>r_logentry->[INITIATOR_definite] bắn ra [valid_flare] và [ghost_clause].</li>
  </LaserShotPack.rulePack.rulesStrings>""")
    rc_bad, out_bad = run_cmd([
        str(LINTER), str(bad_rp), "--strict", "--require-glossary",
        "--glossary", str(GLOSSARY), "--defs-dir", str(tmp / "Defs20"),
    ])
    assert rc_bad != 0, f"Invalid RulePack subkey must fail: rc={rc_bad}\n{out_bad}"

    # Giữ đúng khóa trái và mảnh con kế thừa hợp lệ -> ĐẠT!
    ok_rp = write_xml(tmp / "Core/DefInjected/RulePackDef/LaserOk.xml", """  <!-- EN:
    <li>r_logentry->[INITIATOR_definite] fired [valid_flare].</li>
  -->
  <LaserShotPack.rulePack.rulesStrings>
    <li>r_logentry->[INITIATOR_definite] đã bắn ra [valid_flare].</li>
  </LaserShotPack.rulePack.rulesStrings>""")
    rc_ok, out_ok = run_cmd([
        str(LINTER), str(ok_rp), "--strict", "--require-glossary",
        "--glossary", str(GLOSSARY), "--defs-dir", str(tmp / "Defs20"),
    ])
    assert rc_ok == 0, f"Valid RulePack with inherited subkey failed: {out_ok}"


def t21_thoughtdef_polarity_from_actual_base_mood_effect(tmp: Path) -> None:
    defs_dir = tmp / "Defs21/Core/Defs"
    defs_dir.mkdir(parents=True, exist_ok=True)
    # Tên DefName trung tính ('StrangeCuisine'), cực cảm xúc nằm hoàn toàn ở stages/li/baseMoodEffect!
    (defs_dir / "Thoughts.xml").write_text("""<?xml version="1.0" encoding="UTF-8"?>
<Defs>
  <ThoughtDef>
    <defName>StrangeCuisine</defName>
    <stages>
      <li>
        <label>exotic spice</label>
        <description>That rare dish was unforgettable.</description>
        <baseMoodEffect>10</baseMoodEffect>
      </li>
      <li>
        <label>rotten sludge</label>
        <description>My stomach is turning inside out.</description>
        <baseMoodEffect>-12</baseMoodEffect>
      </li>
    </stages>
  </ThoughtDef>
</Defs>""", encoding="utf-8")

    # Dịch ngược cực cảm xúc của Stage 0 (+10 nhưng dịch là ghê tởm) -> PHẢI CHẶN!
    bad_th = write_xml(tmp / "Core/DefInjected/ThoughtDef/ThBad.xml", """
  <!-- EN: That rare dish was unforgettable. -->
  <StrangeCuisine.stages.0.description>Món ăn đó thật ghê tởm và buồn nôn.</StrangeCuisine.stages.0.description>""")
    rc_bad, out_bad = run_cmd([
        str(LINTER), str(bad_th), "--strict", "--require-glossary",
        "--glossary", str(GLOSSARY), "--defs-dir", str(tmp / "Defs21"),
    ])
    assert rc_bad != 0 and "G12_ANTI_HALLUCINATION" in out_bad, f"Reversed +Mood polarity must fail: rc={rc_bad}\n{out_bad}"

    # Dịch ngược cực cảm xúc của Stage 1 (-12 nhưng dịch là sảng khoái) -> PHẢI CHẶN!
    bad_th2 = write_xml(tmp / "Core/DefInjected/ThoughtDef/ThBad2.xml", """
  <!-- EN: My stomach is turning inside out. -->
  <StrangeCuisine.stages.1.description>Bụng tôi thấy thật sảng khoái và tuyệt vời.</StrangeCuisine.stages.1.description>""")
    rc_bad2, out_bad2 = run_cmd([
        str(LINTER), str(bad_th2), "--strict", "--require-glossary",
        "--glossary", str(GLOSSARY), "--defs-dir", str(tmp / "Defs21"),
    ])
    assert rc_bad2 != 0 and "G12_ANTI_HALLUCINATION" in out_bad2, f"Reversed -Mood polarity must fail: rc={rc_bad2}\n{out_bad2}"


def t22_color_tag_improper_nesting_and_reversed_order(tmp: Path) -> None:
    f = write_xml(tmp / "Keyed/ColorBad.xml", """
  <!-- EN: (*Name)Randy(/Name) sent (*Threat)mechanoids(/Threat). -->
  <ColorCross>(/Threat)cơ giới(*Threat) do (*Name)Randy(/Name) gửi tới.</ColorCross>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G09_PLACEHOLDERS" in out, f"Reversed color tag order must fail: rc={rc}\n{out}"


def t23_uifixed_true_vs_false_enforcement(tmp: Path) -> None:
    # Plasteel có uiFixed: true -> dịch lệch 'thép dẻo' phải bị chặn ERROR!
    bad_fixed = write_xml(tmp / "Core/DefInjected/ThingDef/Plasteel.xml", """
  <!-- EN: plasteel -->
  <Plasteel.label>thép dẻo</Plasteel.label>""")
    rc_bad, out_bad = run_cmd([str(LINTER), str(bad_fixed), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc_bad != 0 and "uiFixed: true" in out_bad, f"Expected uiFixed=true mismatch to fail: rc={rc_bad}\n{out_bad}"

    # High Stellarch có uiFixed: false -> dùng biến thể ngữ cảnh hợp lệ không bị chặn cứng
    flex_ok = write_xml(tmp / "Royalty/DefInjected/PawnKindDef/Stellarch.xml", """
  <!-- EN: high stellarch -->
  <Empire_Royal_Stellarch.label>tổng thống lĩnh tinh hệ</Empire_Royal_Stellarch.label>""")
    rc_ok, out_ok = run_cmd([str(LINTER), str(flex_ok), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc_ok == 0, f"uiFixed=false entry should allow valid non-deprecated phrasing: {out_ok}"


def t24_scanner_import_blocks_empty_vi_and_en_desc_copy_and_creates_backup(tmp: Path) -> None:
    g_copy = tmp / "GlossaryCopy.json"
    shutil.copy2(GLOSSARY, g_copy)

    # 1. Bỏ trống translationVi hoặc chép nguyên enDescription -> PHẢI CHẶN!
    bad_cands = tmp / "bad_cands.json"
    bad_cands.write_text(json.dumps([
        {
            "termEnZh": "Quantum lance",
            "termZh": "量子标枪",
            "translationVi": "",
            "shortUiVi": "Thương lượng tử",
            "category": "Vật phẩm",
            "defType": "Odyssey / ThingDef",
            "xmlCase": "lower",
            "description": "",
            "enDescription": "A quantum lance weapon.",
            "priority": "standard",
            "uiFixed": False,
            "deprecatedVi": [],
        }
    ], ensure_ascii=False), encoding="utf-8")
    rc_bad, _ = run_cmd([str(SCANNER), "import", str(bad_cands), "--glossary", str(g_copy)])
    assert rc_bad != 0, "Import must reject empty translationVi and empty Vietnamese description!"

    # 2. Mục hợp lệ -> thành công và tạo bản sao lưu .bak!
    good_cands = tmp / "good_cands.json"
    good_cands.write_text(json.dumps([
        {
            "termEnZh": "Quantum lance",
            "termZh": "量子标枪",
            "translationVi": "thương lượng tử",
            "shortUiVi": "Thương lượng tử",
            "category": "Vật phẩm",
            "defType": "Odyssey / ThingDef",
            "xmlCase": "lower",
            "description": "Vũ khí bắn tia lượng tử tầm xa.",
            "enDescription": "A quantum lance weapon.",
            "priority": "standard",
            "uiFixed": False,
            "deprecatedVi": [],
        }
    ], ensure_ascii=False), encoding="utf-8")
    rc_ok, out_ok = run_cmd([str(SCANNER), "import", str(good_cands), "--glossary", str(g_copy)])
    assert rc_ok == 0 and g_copy.with_suffix(".json.bak").is_file(), f"Valid import + backup failed: {out_ok}"


def t25_orphaned_double_en_comment_blocked(tmp: Path) -> None:
    f = write_xml(tmp / "Keyed/OrphanEn.xml", """
  <!-- EN: First orphaned comment -->
  <!-- EN: Second actual comment -->
  <ActualTag>Thẻ thực tế thứ hai</ActualTag>""")
    rc, out = run_cmd([str(LINTER), str(f), "--strict", "--require-glossary", "--glossary", str(GLOSSARY)])
    assert rc != 0 and "G11_XML_SYNTAX" in out, f"Back-to-back orphaned EN comment must fail: rc={rc}\n{out}"


ALL_TESTS: List[Tuple[str, Callable[[Path], None]]] = [
    ("T01 — Mất 1 lần xuất hiện của biến {0} (Counter)", t01_missing_second_curly_placeholder),
    ("T02 — Mất 1 lần xuất hiện của biến [PAWN_name] (Counter)", t02_missing_second_square_placeholder),
    ("T03 — Mất 1 lần xuất hiện của con số 5% (Counter)", t03_missing_duplicate_percentage),
    ("T04 — Thay đổi con số nguyên cơ chế (15 -> 20)", t04_changed_plain_integer_mechanic),
    ("T05 — Bỏ trống nội dung bản dịch", t05_empty_translation_blocked),
    ("T06 — Sót tiếng Anh không có EN comment & nhãn ngắn 1–2 từ", t06_untranslated_english_without_en_comment_and_short_label),
    ("T07 — Viết sai chữ Hoa trong .label vs ngoại lệ tên riêng", t07_wrong_uppercase_in_label_vs_valid_proper_noun),
    ("T08 — Dùng thuật ngữ cấm trong deprecatedVi", t08_deprecated_vi_term_blocked),
    ("T09 — Dùng từ bị cấm ngay cả khi chạy lẻ thiếu Glossary", t09_banned_term_without_glossary),
    ("T10 — File linter không tồn tại chặn cứng commit (rc != 0)", t10_missing_linter_file_blocks_commit),
    ("T11 — File Glossary không tồn tại chặn cứng linter & commit", t11_missing_glossary_file_blocks_linter_and_commit),
    ("T12 — XML có thuộc tính & cấu trúc lồng nhau BackstoryTranslations", t12_xml_with_attributes_and_nested_backstory),
    ("T13 — Tệp Strings/Words/*.txt trong thư mục nguồn (split/commit/merge)", t13_txt_word_files_in_source_directory),
    ("T14 — Truyền trực tiếp Credits.xml bị chặn thống nhất", t14_credits_xml_passed_directly_rejected),
    ("T15 — Thay đổi nội dung bảo vệ NoTranslate bị chặn cứng", t15_notranslate_content_modified_blocked),
    ("T16 — Lô chưa committed hoặc nhảy cóc thứ tự bị chặn merge/commit", t16_uncommitted_batch_blocks_merge_and_out_of_order_commit),
    ("T17 — Hai đường dẫn khác nhau nhưng trùng jobSlug bị chặn", t17_two_paths_colliding_on_same_slug_blocked),
    ("T18 — Kế thừa đa tầng đồ đa chất liệu qua ParentName", t18_inherited_made_from_stuff_via_parent_name),
    ("T19 — Hai DLC trùng DefName giữ riêng thuật ngữ tiếng Trung", t19_two_dlcs_same_defname_different_chinese_terms),
    ("T20 — RulePack mảnh câu con & kế thừa <include>", t20_rulepack_subclauses_and_include_inheritance),
    ("T21 — Cực cảm xúc ThoughtDef đối chiếu baseMoodEffect thực tế", t21_thoughtdef_polarity_from_actual_base_mood_effect),
    ("T22 — Thẻ màu (*Tag)...(/Tag) đóng trước mở / lồng chéo", t22_color_tag_improper_nesting_and_reversed_order),
    ("T23 — Thực thi uiFixed: true vs uiFixed: false từ Glossary", t23_uifixed_true_vs_false_enforcement),
    ("T24 — Import chặn rỗng / cấm chép enDescription / sao lưu .bak", t24_scanner_import_blocks_empty_vi_and_en_desc_copy_and_creates_backup),
    ("T25 — Bắt chú thích <!-- EN: ... --> mồ côi gắn lệch thẻ", t25_orphaned_double_en_comment_blocked),
]


def main() -> int:
    print("=" * 82)
    print(" BỘ KIỂM THỬ HỒI QUY ĐỘC LẬP 25 KỊCH BẢN — RIMWORLD LOCALIZATION SUITE v6.0")
    print("=" * 82)
    passed = 0
    failed = 0

    with tempfile.TemporaryDirectory(prefix="rw_v6_isolated_regression_") as tmp_root_str:
        tmp_root = Path(tmp_root_str)
        for idx, (title, fn) in enumerate(ALL_TESTS, start=1):
            case_dir = tmp_root / f"case_{idx:02d}"
            case_dir.mkdir(parents=True, exist_ok=True)
            try:
                fn(case_dir)
                passed += 1
                print(f"  [PASS] {title}")
            except Exception as exc:
                failed += 1
                print(f"  [FAIL] {title}\n         ↳ {exc}", file=sys.stderr)

    print("-" * 82)
    print(f"KẾT QUẢ KIỂM THỬ HỒI QUY: {passed}/{len(ALL_TESTS)} ĐẠT | {failed} THẤT BẠI")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())