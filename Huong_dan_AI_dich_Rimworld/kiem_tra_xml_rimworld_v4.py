#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trình Kiểm Định Tự Động XML & TXT Bản Địa Hóa RimWorld — Bản v6.0 (Chuẩn Bảo Toàn Cơ Chế & Ngữ Cảnh)
Dành cho quy trình dịch thuật trên Google Antigravity IDE.

Đồng bộ 12 nhóm chốt chặn kỹ thuật (G01 .. G12) ở cấp độ phân tích cây XML + Counter thực:
  1. [G01_MODERN_VI]          Quét bảng cấm Hán-Việt dùng chung, đối chiếu Glossary theo (Module, DefType, DefName,
                              .label/.labelFemale/.labelShort, uiFixed) và quy tắc đa nghĩa theo ngữ cảnh thực tế.
  2. [G02_POSSESSIVE_ORDER]   Kiểm tra biến sở hữu `_possessive` đứng trước danh từ/biến danh từ, lặp `của _possessive`,
                              và mẫu `{A}'s {B}` chưa đảo trật tự.
  3. [G03_JOBDEF_TARGETS]     Đối chiếu `Counter` biến trần `TargetA/TargetB/TargetC` và phân biệt vai trò tác nhân,
                              vật thể, đích đến trong `JobDef.reportString`.
  4. [G04_PAIR_PASSIVE]       Kiểm tra cặp biến `{0} sát thương {1}`, `{PAWN_race} {PAWN_gender}`, khuôn `Misc_Gameplay`,
                              câu bị động dịch máy `bị ... bởi {Tác_nhân}` và dư mạo từ trước `*_indefinite/*_definite`.
  5. [G05_HEDIFF_STUFF]       Phân giải kế thừa đa tầng `Name -> ParentName` từ `Data/Defs` để nhận diện đồ `madeFromStuff`
                              và phân biệt chấn thương `HediffDef` (`vết/sẹo`) với loại sát thương `DamageDef`.
  6. [G06_XML_CASE]           Đọc trực tiếp `xmlCase` từ Glossary, bắt lỗi viết Hoa/thường sai quy chuẩn trong `.label`,
                              cấm dấu `/` (trừ đơn vị đo kỹ thuật có trong gốc) và cấm tự chèn ngoặc đơn không hợp lệ.
  7. [G07_NO_CJK]             Phát hiện toàn bộ ký tự chữ Hán (gồm cả Ext-A/Compatibility) và dấu câu Trung Quốc.
  8. [G08_NO_EN_SUFFIX]       Chặn hậu tố tiếng Anh dính sau ngoặc (`[PAWN_objective]self`, `[Enemy]s`, `[PAWN_nameDef]'s`).
  9. [G09_PLACEHOLDERS]       So sánh số lần xuất hiện thực tế bằng `Counter` cho `{...}`, `[...]` và kiểm tra thứ tự
                              đóng/mở hợp lệ theo ngăn xếp (LIFO stack) cho thẻ màu `(*Tag)...(/Tag)`.
 10. [G10_RULEPACK_CLAUSE]    Bảo toàn khóa trái `key->` (kể cả trọng số `(p=...)`), kiểm tra mảnh câu `GoodwillChangedReason_*`
                              và đối chiếu kế thừa `<include>` của `RulePackDef` khi có dữ liệu `Data/Defs`.
 11. [G11_XML_SYNTAX]         Kiểm tra cú pháp XML hợp lệ, cấm `<br>`, bắt `&` trần, bắt chú thích `<!-- EN: -->` gắn lệch,
                              và bảo vệ nguyên vẹn vùng `NoTranslate` / `UNUSED`.
 12. [G12_ANTI_HALLUCINATION] Chặn bản dịch rỗng, thiếu `<!-- EN: ... -->`, sót tiếng Anh (kể cả nhãn ngắn 1–2 từ hoặc không
                              có EN comment), bảo toàn `Counter` mọi con số cơ chế (nguyên, thập phân, `+/-`, `%`, `x`),
                              bắt lặp từ ngáo, cảnh báo lệch độ dài và kiểm tra cực cảm xúc `ThoughtDef` (`baseMoodEffect`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple


TOOLKIT_VERSION = "6.0"

KNOWN_MODULES: Tuple[str, ...] = (
    "Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey"
)

# ==============================================================================
# NGUỒN CẤU HÌNH DÙNG CHUNG DUY NHẤT CHO LINTER, SCANNER & SPLITTER (v6.0)
# ==============================================================================

ZH_INFECTION_HARD_BAN: Dict[str, str] = {
    "hành thi": "thây ma vật vờ",
    "bàn san quái": "thây ma vật vờ",
    "thôn phệ": "nuốt chửng",
    "huyết thực": "ăn xác / nuốt thịt",
    "linh trí": "có ý thức",
    "phong bế": "chặn / làm tê liệt",
    "tử khí": "sương chết chóc / sương gọi xác",
    "hiếu sát": "khát máu",
    "thân pháp": "phản xạ / né đòn",
    "thương thế": "vết thương / tình trạng thương tích",
    "ấu tể": "con non / thú non",
    "ấu thể": "cá thể non / con non",
    "thọ thực": "ăn / dùng bữa",
    "ẩm dụng": "uống",
    "tiến thực": "ăn",
    "huề đái": "mang theo",
    "thôi hủy": "phá hủy",
    "vẫn mệnh": "thiệt mạng / chết",
    "tang sinh": "mất mạng / chết",
    "phối ngẫu": "chồng (.label) / vợ (.labelFemale)",
    "cựu phối ngẫu": "chồng cũ (.label) / vợ cũ (.labelFemale)",
    "vị hôn phu": "chồng sắp cưới",
    "vị hôn thê": "vợ sắp cưới",
    "kế tử": "con trai riêng",
    "kế nữ": "con gái riêng",
    "kế phụ": "cha dượng",
    "kế mẫu": "mẹ kế",
    "nhạc phụ": "bố vợ hoặc bố chồng",
    "nhạc mẫu": "mẹ vợ hoặc mẹ chồng",
    "gia cô": "mẹ vợ hoặc mẹ chồng",
    "tử tức": "con cái",
    "khu cán": "thân mình",
    "tỏa cốt": "xương đòn",
    "hung cốt": "xương ức",
    "cốt bồn": "xương chậu",
    "hĩnh cốt": "xương ống chân",
    "đại bia": "bia tưởng niệm lớn",
    "cự bia": "bia tưởng niệm đồ sộ",
    "trư nhân": "người lai heo",
    "mao nhân": "người thú lông dày Yttakin",
    "viêm nhân": "tộc quỷ lửa Impid",
    "kỹ nhân": "người chế tác Genie",
    "hỏa miêu": "Hellcat",
    "độc nhãn": "một mắt",
    "dưỡng khí": "oxy",
    "ái tình": "tình cảm / tình yêu",
    "ma quỷ tố": "Luciferium",
    "thủy tinh cương": "thép nhựa",
    "khoái cước chấp": "Go-juice",
    "tiên thụ": "cây tâm linh Anima",
    "tinh thần thương": "nhiệt thần kinh",
    "hoạt thiết": "sắt sinh học",
    "bạch ngân": "bạc",
    "tọa lang": "sói Warg",
    "cơ sào": "Tổ Chúa Cơ Giới",
}

ZH_INFECTION_SOFT_WARN: Dict[str, str] = {
    "tử vong": "Ưu tiên 'chết / thiệt mạng' trong thông báo đời thường (trừ thuật ngữ y khoa).",
    "khước từ": "Ưu tiên 'từ chối / chống lại' để tự nhiên hơn (trừ lời thoại nghi lễ).",
    "thân quyến": "Ưu tiên 'người thân / họ hàng'.",
    "quyến thuộc": "Ưu tiên 'người thân / họ hàng'.",
    "phụ mẫu": "Ưu tiên 'cha / mẹ' (trừ lời thoại cổ điển của phe đặc thù).",
    "đoản kiếm": "Ưu tiên 'kiếm ngắn' cho đúng tông Sci-Fi sinh tồn.",
}

SAFE_COMPOUNDS_WHITELIST: Tuple[str, ...] = (
    "phổi lọc độc nhân tạo",
    "lọc độc nhân tạo",
    "chất độc nhân tạo",
    "độc nhân tạo",
    "thận nhân tạo",
    "cơ thể nhân tạo",
)

INJURY_HEDIFF_PREFIXES: Set[str] = {
    "Gunshot", "Cut", "Stab", "Scratch", "Bite", "Bruise",
    "Crack", "Crush", "Burn", "AcidBurn", "Frostbite", "Shredded",
}

DEFAULT_STUFFABLE_DEFNAMES: Set[str] = {
    "Apparel_SimpleHelmet", "Apparel_PlateArmor", "SteleSmall", "SteleLarge",
    "SteleGrand", "SlabBed", "Bed", "DoubleBed", "RoyalBed", "TableShort",
    "TableLong", "DiningChair", "Armchair", "Stool", "Door", "Autodoor",
    "MeleeWeapon_Club", "MeleeWeapon_Mace", "MeleeWeapon_LongSword",
    "MeleeWeapon_Gladius", "MeleeWeapon_Knife", "MeleeWeapon_Spear",
    "MeleeWeapon_Ikwa", "Wall", "Sandbags", "Brazier",
}

FORBIDDEN_STUFF_WORDS_RE = re.compile(
    r"(?<!\w)(bằng sắt|bằng thép|bằng đá|bằng gỗ|bằng vải|sắt|thép|đá|gỗ|vải)(?!\w)",
    re.IGNORECASE | re.UNICODE,
)

PROPER_WORD_ALLOWLIST: Set[str] = {
    "EMP", "AI", "SMG", "LMG", "AMR", "DNA", "UV", "OK", "DPS", "HP", "XP",
    "Psylink", "Mechlink", "Archotech", "Archite", "Thrumbo", "Muffalo", "Boomalope",
    "Warg", "Mastodon", "Dryad", "Luciferium", "Go-juice", "Wake-up", "Yayo",
    "Flake", "Neutroamine", "Penoxycyline", "Ambrosia", "Pemmican", "Anima",
    "Gauranlen", "Polux", "Horax", "Gladius", "Ikwa", "Cataphract", "Zeus",
    "Plasma", "Hellcat", "Sanguophage", "Hussar", "Genie", "Dirtmole",
    "Waster", "Impid", "Yttakin", "Pigskin", "Neanderthal", "Highmate",
    "Starjack", "Gravship", "Cerebrex", "Johnson-Tanaka", "Scyther", "Lancer",
    "Pikeman", "Centipede", "Militor", "Scorcher", "Tesseron", "Legionary",
    "Centurion", "Diabolus", "Warqueen", "Apocriton", "Cyclops", "Sightstealer",
    "Revenant", "Ghoul", "Noctol", "Dreadmeld", "Sophiamunda", "Sorne", "Scaria",
    "Psychite", "Cassandra", "Classic", "Phoebe", "Chillax", "Randy", "Random",
    "Aprimay", "Jugust", "Septober", "Decembary", "RimWorld", "Ludeon",
}

# Các danh từ riêng / hóa dược / tên Quý giữ nguyên tiếng Anh hợp lệ khi đứng độc lập ở .label
KEEP_ENGLISH_EXACT_ALLOWLIST: Set[str] = {
    "luciferium", "go-juice", "wake-up", "yayo", "flake", "neutroamine",
    "penoxycyline", "thrumbo", "boomalope", "dryad", "horax", "archonexus",
    "psylink", "mechlink", "sanguophage", "hussar", "genie", "dirtmole",
    "waster", "impid", "yttakin", "neanderthal", "highmate", "starjack",
    "scyther", "lancer", "pikeman", "centipede", "militor", "scorcher",
    "tesseron", "legionary", "centurion", "diabolus", "warqueen", "apocriton",
    "cyclops", "sightstealer", "chimera", "revenant", "ghoul", "noctol",
    "dreadmeld", "cassandra classic", "phoebe chillax", "randy random",
    "aprimay", "jugust", "septober", "decembary", "emp", "ai", "ok", "smg",
}

# Mở rộng dải CJK: CJK Radicals, Symbols/Punctuation, Ext-A, Unified, Compatibility, Fullwidth
CJK_AND_FULLWIDTH_RE = re.compile(
    r"[\u2e80-\u2fdf\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]"
)
CURLY_TOKEN_RE = re.compile(r"\{([^{}]+)\}")
SQUARE_TOKEN_RE = re.compile(r"\[([^\[\]]+)\]")
COLOR_TAG_SEQ_RE = re.compile(r"\((\*|/)([A-Za-z0-9_]+)\)")
BARE_TARGET_RE = re.compile(r"\bTarget[ABC]\b")
RAW_AMPERSAND_RE = re.compile(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)")
RAW_BR_TAG_RE = re.compile(r"<\s*br\s*/?\s*>", re.IGNORECASE)
EN_POST_BRACKET_SUFFIX_RE = re.compile(r"(?:\]|\})(?:self|s\b|'s\b)", re.IGNORECASE)
TECH_UNIT_SLASH_RE = re.compile(r"^[A-Za-z0-9°%]{1,4}/[A-Za-z0-9°%]{1,4}$")

DOUBLE_ARTICLE_BEFORE_VAR_RE = re.compile(
    r"\b(?:một\s+tên|một\s+con|một\s+gã|một\s+ả|một\s+mụ|một)\s+"
    r"(?:\{[A-Za-z0-9_]*(?:indefinite|definite|nameDef|labelShort)\}"
    r"|\[[A-Za-z0-9_]*(?:indefinite|definite|nameDef|labelShort)\])",
    re.IGNORECASE,
)

TRIPLE_WORD_STUTTER_RE = re.compile(r"\b([A-Za-zÀ-ỹ]{2,})\s+\1\s+\1\b", re.IGNORECASE | re.UNICODE)
BIGRAM_STUTTER_RE = re.compile(r"\b([A-Za-zÀ-ỹ]{2,}\s+[A-Za-zÀ-ỹ]{2,})\s+\1\b", re.IGNORECASE | re.UNICODE)

# Bắt ĐẦY ĐỦ con số cơ chế: số nguyên, số thập phân, dấu +/-, %, bội số x (ngoài biến & mã thực thể)
MECHANIC_NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_{#])([+-]?\d+(?:\.\d+)?(?:%|x)?)(?![A-Za-z0-9_}])",
    re.IGNORECASE,
)

# Nhận diện tiếng Anh chưa dịch ngay cả khi KHÔNG có <!-- EN: ... -->
EN_STOPWORDS_AND_VERBS: Set[str] = {
    "the", "and", "with", "from", "without", "cannot", "must", "will", "would",
    "should", "could", "have", "has", "been", "this", "that", "these", "those",
    "their", "your", "into", "onto", "upon", "after", "before", "while", "during",
    "under", "over", "between", "because", "against", "through", "about", "when",
    "where", "which", "what", "whose", "pawn", "pawns", "colonist", "colonists",
    "prisoner", "slave", "damage", "weapon", "armor", "apparel", "building",
    "health", "medical", "ate", "raw", "food", "table", "slept", "cold", "heat",
    "attack", "attacking", "killed", "downed", "tended", "bill", "complete",
    "simple", "meal", "steel", "silver", "wood", "stone", "rifle", "sword",
}
VI_ASCII_SYLLABLES: Set[str] = {
    "a", "ai", "am", "an", "anh", "ao", "ap", "at", "au",
    "ba", "bac", "ban", "bang", "bao", "bat", "bau", "bay", "be", "ben", "bi", "bia", "binh", "bo", "bon", "bong", "bu", "bui", "bung", "buoi", "buon",
    "ca", "cac", "cach", "cai", "cam", "can", "canh", "cao", "cap", "cat", "cau", "cay", "cha", "cham", "chan", "chao", "chap", "chat", "chau", "chay", "che", "chen", "chet", "chi", "chia", "chim", "chin", "chinh", "cho", "choi", "chon", "chong", "chop", "chot", "chu", "chua", "chui", "chum", "chung", "chup", "chut", "co", "coc", "coi", "com", "con", "cong", "cot", "cu", "cua", "cuc", "cui", "cum", "cung", "cuoc", "cuoi", "cuon", "cuop",
    "da", "dac", "dai", "dam", "dan", "dang", "danh", "dao", "dap", "dat", "dau", "day", "de", "dem", "den", "deo", "dep", "det", "di", "dia", "dich", "diem", "dien", "diep", "dieu", "inh", "dinh", "do", "doa", "doan", "doc", "doi", "dom", "don", "dong", "dot", "du", "dua", "duc", "dui", "dum", "dung", "duoc", "duoi", "duong",
    "em", "en", "eo", "ep",
    "ga", "gac", "gai", "gam", "gan", "gang", "gao", "gap", "gat", "gau", "gay", "ghe", "ghen", "ghep", "ghet", "ghi", "gia", "giac", "giai", "giam", "gian", "giang", "giao", "giap", "giat", "giau", "giay", "gieo", "giet", "gin", "gio", "gioi", "gion", "giong", "giot", "giu", "giua", "giup", "go", "goc", "goi", "gom", "gon", "gop", "got", "gu", "gui", "guom", "guong",
    "ha", "hac", "hai", "ham", "han", "hang", "hanh", "hao", "hap", "hat", "hau", "hay", "he", "hen", "heo", "hep", "het", "hi", "hien", "hiep", "hieu", "hinh", "ho", "hoa", "hoac", "hoai", "hoan", "hoang", "hoat", "hoc", "hoi", "hom", "hon", "hong", "hop", "hot", "hu", "hua", "huan", "hung", "huong", "huou", "hut", "huy", "huyen", "huyet",
    "ich", "im", "in", "it",
    "ke", "kem", "ken", "keo", "kep", "ket", "kha", "khac", "khai", "kham", "khan", "khang", "khanh", "khao", "khap", "khat", "khau", "khay", "khe", "khen", "kheo", "khep", "khi", "khia", "khich", "khien", "khinh", "kho", "khoa", "khoac", "khoai", "khoan", "khoang", "khoat", "khoc", "khoe", "khoi", "khom", "khon", "khong", "khop", "khu", "khua", "khuc", "khung", "khuon", "khuu", "khuya", "khuyen", "khuyet", "kia", "kich", "kiem", "kien", "kiet", "kieu", "kim", "kin", "kinh", "kip", "ky",
    "la", "lac", "lai", "lam", "lan", "lang", "lanh", "lao", "lap", "lat", "lau", "lay", "le", "lem", "len", "leo", "lep", "let", "leu", "li", "lia", "lich", "liem", "lien", "liep", "liet", "lieu", "lim", "linh", "lo", "loa", "loai", "loan", "loat", "loc", "loi", "lom", "lon", "long", "lop", "lot", "lu", "lua", "luan", "luat", "luc", "lui", "lum", "lun", "lung", "luoc", "luoi", "luom", "luon", "luong", "luot", "luu", "ly",
    "ma", "mac", "mai", "man", "mang", "manh", "mao", "map", "mat", "mau", "may", "me", "mem", "men", "meng", "meo", "mep", "met", "mi", "mia", "mich", "mieng", "mien", "miet", "mieu", "min", "minh", "mit", "mo", "moc", "moi", "mom", "mon", "mong", "mot", "mu", "mua", "muc", "mui", "mun", "mung", "muoi", "muon", "muong", "muot", "mut", "muu",
    "na", "nac", "nai", "nam", "nan", "nang", "nanh", "nao", "nap", "nat", "nau", "nay", "ne", "nem", "nen", "neo", "nep", "net", "neu", "nga", "ngac", "ngai", "ngam", "ngan", "ngang", "nganh", "ngao", "ngap", "ngat", "ngau", "ngay", "nghe", "nghen", "ngheo", "nghi", "nghia", "nghich", "nghiem", "nghien", "nghiep", "nghieng", "nghin", "ngho", "ngoi", "ngon", "ngong", "ngot", "ngu", "ngua", "nguc", "ngui", "ngung", "nguoc", "nguoi", "nguon", "nguong", "nguy", "nguyen", "nguyet", "nha", "nhac", "nhai", "nham", "nhan", "nhang", "nhanh", "nhao", "nhap", "nhat", "nhau", "nhay", "nhe", "nhem", "nhen", "nheo", "nhep", "nhi", "nhich", "nhiem", "nhien", "nhiet", "nhieu", "nhim", "nhin", "nhip", "nho", "nhoc", "nhoi", "nhom", "nhon", "nhong", "nhot", "nhu", "nhua", "nhuc", "nhui", "nhum", "nhung", "nhuoc", "nhuom", "nhuong", "nhut", "ni", "niem", "nien", "nieu", "inh", "ninh", "niu", "no", "noc", "noi", "nom", "non", "nong", "nop", "not", "nu", "nua", "nuc", "nui", "num", "nung", "nuoc", "nuoi", "nuong", "nuot",
    "o", "oa", "oai", "oan", "oanh", "oc", "oi", "om", "on", "ong", "op", "ot",
    "pha", "phac", "phai", "pham", "phan", "phang", "phanh", "phao", "phap", "phat", "phau", "phay", "phe", "phen", "phep", "phi", "phia", "phich", "phiem", "phien", "phiet", "phieu", "phim", "phinh", "pho", "phoi", "phong", "phot", "phu", "phuc", "phui", "phun", "phung", "phuoc", "phuong", "phut", "pin",
    "qua", "quac", "quai", "quan", "quang", "quanh", "quao", "quat", "quay", "que", "quen", "quet", "queo", "qui", "quy", "quyen", "quyet",
    "ra", "rac", "rach", "rai", "ram", "ran", "rang", "ranh", "rao", "rap", "rat", "rau", "ray", "re", "rem", "ren", "reo", "ret", "reu", "ri", "ria", "rich", "rieng", "riet", "rieu", "rim", "rinh", "ro", "roa", "roan", "roc", "roi", "rom", "ron", "rong", "rop", "rot", "ru", "rua", "ruc", "rui", "rum", "run", "rung", "ruoc", "ruoi", "ruom", "ruong", "ruot", "ruou", "rut",
    "sa", "sac", "sach", "sai", "sam", "san", "sang", "sanh", "sao", "sap", "sat", "sau", "say", "se", "sem", "sen", "seo", "sep", "set", "si", "sia", "sich", "sieng", "siet", "sieu", "inh", "sinh", "so", "soa", "soai", "soan", "soat", "soc", "soi", "som", "son", "song", "sop", "sot", "su", "sua", "suat", "suc", "sui", "sum", "sun", "sung", "suoi", "suon", "suong", "suot", "sup", "sut", "suu", "suy", "suyen",
    "ta", "tac", "tach", "tai", "tam", "tan", "tang", "tanh", "tao", "tap", "tat", "tau", "tay", "te", "tem", "ten", "teo", "tep", "tet", "tha", "thac", "thach", "thai", "tham", "than", "thang", "thanh", "thao", "thap", "that", "thau", "thay", "the", "them", "then", "theo", "thep", "thet", "theu", "thi", "thia", "thich", "thiem", "thien", "thiep", "thiet", "thieu", "thim", "thinh", "thit", "tho", "thoa", "thoai", "thoan", "thoat", "thoc", "thoi", "thom", "thon", "thong", "thop", "thot", "thu", "thua", "thuan", "thuat", "thuc", "thue", "thui", "thum", "thun", "thung", "thuoc", "thuong", "thuot", "thup", "thut", "thuy", "thuyen", "thuyet", "ti", "tia", "tich", "tiem", "tien", "tiep", "tiet", "tieu", "tim", "tin", "tinh", "tip", "tit", "to", "toa", "toai", "toan", "toat", "toc", "toi", "tom", "ton", "tong", "top", "tot", "tra", "trac", "trach", "trai", "tram", "tran", "trang", "tranh", "trao", "trap", "trat", "trau", "tray", "tre", "trem", "tren", "treo", "tri", "trich", "trien", "triet", "trieu", "trinh", "tro", "troc", "troi", "trom", "tron", "trong", "trop", "trot", "tru", "trua", "truc", "trui", "trum", "trung", "truoc", "truoi", "truong", "truot", "trut", "truyen", "tu", "tua", "tuan", "tuat", "tuc", "tui", "tum", "tung", "tuoc", "tuoi", "tuon", "tuong", "tuot", "tup", "tut", "tuy", "tuyen", "tuyet", "ty",
    "u", "ua", "uan", "uat", "uc", "ui", "um", "un", "ung", "uoc", "uoi", "uom", "uon", "uong", "uop", "uot", "up", "ut", "uu", "uy", "uyen",
    "va", "vac", "vach", "vai", "vam", "van", "vang", "vanh", "vao", "vap", "vat", "vau", "vay", "ve", "vem", "ven", "veo", "vep", "vet", "vi", "via", "vich", "viem", "vien", "viet", "vieu", "vim", "vin", "vinh", "vit", "vo", "voc", "voi", "vom", "von", "vong", "vop", "vot", "vu", "vua", "vuc", "vui", "vum", "vun", "vung", "vuoc", "vuon", "vuong", "vuot",
    "xa", "xac", "xach", "xai", "xam", "xan", "xang", "xanh", "xao", "xap", "xat", "xau", "xay", "xe", "xem", "xen", "xeo", "xep", "xet", "xi", "xia", "xich", "xiem", "xien", "xiet", "xieu", "xin", "xinh", "xit", "xo", "xoa", "xoai", "xoan", "xoat", "xoc", "xoi", "xom", "xon", "xong", "xop", "xot", "xu", "xua", "xuan", "xuat", "xuc", "xui", "xum", "xung", "xuoc", "xuoi", "xuong", "xuot", "xup", "xut", "xuy", "xuyen",
    "y", "yen", "yeu",
    "robot", "drone", "laser", "plasma", "nano", "gene", "gen", "oxy", "axit", "urani", "chip", "pin", "radar", "boong",
}

POSITIVE_DEF_SUFFIX_RE = re.compile(
    r"(?:Cannibal|Bloodlust|Masochist|Transhumanist|Approved|Preferred|Loved|Exalted|Sublime|Catharsis|Optimist|Sanguine|Joy|Happy)$",
    re.IGNORECASE,
)
NEGATIVE_DEF_SUFFIX_RE = re.compile(
    r"(?:Abhorrent|Horrible|Disapproved| hated|ButcheredHumanlikeCorpse|AteWithoutTable|AteRawFood|ObservedLayingCorpse)$",
    re.IGNORECASE,
)
VI_STRONG_NEGATIVE_WORDS = (
    "ghê tởm", "kinh tởm", "buồn nôn", "tội lỗi", "đáng nguyền rủa", "ghê rợn",
    "khủng khiếp", "tồi tệ", "kinh hoàng", "mất nhân tính", "đau khổ tột cùng",
)
VI_STRONG_POSITIVE_WORDS = (
    "ngon tuyệt", "khoái chí", "sảng khoái", "tuyệt vời", "hạnh phúc", "sung sướng",
    "đầy tự hào", "phấn khích", "thật dễ chịu", "hào hứng",
)

REQUIRED_GLOSSARY_FIELDS: Dict[str, type] = {
    "id": str,
    "termEnZh": str,
    "termZh": str,
    "translationVi": str,
    "shortUiVi": str,
    "category": str,
    "defType": str,
    "xmlCase": str,
    "description": str,
    "priority": str,
    "uiFixed": bool,
    "deprecatedVi": list,
}


@dataclass
class LintIssue:
    severity: str       # "ERROR" | "WARN" | "REVIEW"
    gate: str           # G01 .. G12
    file: str
    line: int
    tag: str
    message: str
    en_sample: str = ""
    vi_sample: str = ""


@dataclass
class GlossaryRecord:
    id: str
    term_en_zh: str
    clean_en: str
    aliases_en: List[str]
    term_zh: str
    translation_vi: str
    short_ui_vi: str
    module_hint: Optional[str]
    base_def_type: str
    field_hint: Optional[str]    # "label" | "labelFemale" | None
    xml_case: str                # "lower" | "proper"
    ui_fixed: bool
    priority: str
    deprecated_vi: List[str]


# ==============================================================================
# 1. KIỂM ĐỊNH SCHEMA GLOSSARY & CHỈ MỤC TRA CỨU NGỮ CẢNH (PHẦN 3)
# ==============================================================================

def validate_glossary_schema(data: object) -> List[str]:
    """Kiểm tra schema JSON nghiêm ngặt cho toàn bộ các mục trong Glossary."""
    errors: List[str] = []
    if not isinstance(data, list) or not data:
        return ["Tệp Glossary JSON phải là một mảng danh sách không rỗng."]

    seen_ids: Set[str] = set()
    seen_keys: Set[Tuple[str, str]] = set()

    for idx, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            errors.append(f"Mục #{idx}: Không phải đối tượng JSON object.")
            continue
        gid = str(item.get("id", f"#{idx}"))
        for req_key, expected_type in REQUIRED_GLOSSARY_FIELDS.items():
            if req_key not in item:
                errors.append(f"[{gid}] Thiếu trường bắt buộc '{req_key}'.")
            elif not isinstance(item[req_key], expected_type):
                errors.append(
                    f"[{gid}] Sai kiểu dữ liệu trường '{req_key}': cần {expected_type.__name__}, nhận {type(item[req_key]).__name__}."
                )

        if isinstance(item.get("id"), str):
            if not re.match(r"^rw-\d+$", item["id"]):
                errors.append(f"[{gid}] Mã id '{item['id']}' không đúng định dạng 'rw-<số>'.")
            if item["id"] in seen_ids:
                errors.append(f"[{gid}] Trùng lặp mã id '{item['id']}'.")
            seen_ids.add(item["id"])

        en = str(item.get("termEnZh", "")).strip()
        dt = str(item.get("defType", "")).strip()
        vi = str(item.get("translationVi", "")).strip()
        ui = str(item.get("shortUiVi", "")).strip()
        xc = str(item.get("xmlCase", "")).strip()
        pr = str(item.get("priority", "")).strip()

        if not en:
            errors.append(f"[{gid}] `termEnZh` bị rỗng.")
        if not vi:
            errors.append(f"[{gid}] `translationVi` bị rỗng.")
        if not ui:
            errors.append(f"[{gid}] `shortUiVi` bị rỗng.")
        if xc not in {"lower", "proper"}:
            errors.append(f"[{gid}] `xmlCase` phải là 'lower' hoặc 'proper' (nhận '{xc}').")
        if pr not in {"core", "standard"}:
            errors.append(f"[{gid}] `priority` phải là 'core' hoặc 'standard' (nhận '{pr}').")

        pair_key = (en.lower(), dt.lower())
        if pair_key in seen_keys:
            errors.append(f"[{gid}] Trùng lặp cặp (termEnZh, defType): {pair_key}.")
        seen_keys.add(pair_key)

        deps = item.get("deprecatedVi", [])
        if isinstance(deps, list):
            for d in deps:
                if not isinstance(d, str):
                    errors.append(f"[{gid}] Phần tử trong `deprecatedVi` không phải chuỗi.")

    return errors


def _parse_deftype_string(dt_raw: str) -> Tuple[Optional[str], str]:
    if "/" in dt_raw:
        left, right = dt_raw.split("/", 1)
        mod = left.strip()
        base_dt = right.split("(", 1)[0].strip()
        return (mod if mod in KNOWN_MODULES else None), base_dt
    return None, dt_raw.split("(", 1)[0].strip()


def _parse_en_and_field_hint(term_en_zh: str) -> Tuple[str, Optional[str]]:
    field_hint: Optional[str] = None
    if "(Male .label)" in term_en_zh:
        field_hint = "label"
    elif "(Female .labelFemale)" in term_en_zh:
        field_hint = "labelFemale"
    clean = re.sub(
        r"\s*\((?:Hediff|Damage|Medical|Male \.label|Female \.labelFemale)\)\s*$",
        "",
        term_en_zh.strip(),
        flags=re.IGNORECASE,
    ).strip()
    return clean, field_hint


class GlossaryRules:
    """Nạp, kiểm định schema và tra cứu đa chiều `RimWorld_Glossary_ThuVienChuan.json` (v6.0)."""

    def __init__(self, glossary_path: Optional[Path] = None, strict_schema: bool = False) -> None:
        self.records: List[GlossaryRecord] = []
        self.by_clean_en: Dict[str, List[GlossaryRecord]] = {}
        self.deprecated_rules: List[Tuple[str, GlossaryRecord]] = []
        self.valid_phrases: List[str] = list(SAFE_COMPOUNDS_WHITELIST)
        self.valid_exact_set: Set[str] = set()
        self.proper_tokens_from_glossary: Set[str] = set(PROPER_WORD_ALLOWLIST)
        self.keep_en_exact_from_glossary: Set[str] = set(KEEP_ENGLISH_EXACT_ALLOWLIST)
        self.schema_errors: List[str] = []
        self.loaded_path: Optional[Path] = None

        if glossary_path and glossary_path.is_file():
            self._load(glossary_path, strict_schema=strict_schema)
        elif strict_schema:
            raise FileNotFoundError(f"Không tìm thấy tệp Glossary bắt buộc: {glossary_path}")

    def _load(self, path: Path, strict_schema: bool) -> None:
        raw_data = json.loads(path.read_text(encoding="utf-8"))
        self.schema_errors = validate_glossary_schema(raw_data)
        if strict_schema and self.schema_errors:
            raise ValueError("Lỗi schema Glossary:\n  - " + "\n  - ".join(self.schema_errors))

        self.loaded_path = path
        for entry in raw_data:
            term_en_zh = str(entry.get("termEnZh", "")).strip()
            clean_en, field_hint = _parse_en_and_field_hint(term_en_zh)
            mod_hint, base_dt = _parse_deftype_string(str(entry.get("defType", "")))
            vi = str(entry.get("translationVi", "")).strip()
            ui = str(entry.get("shortUiVi", "")).strip()
            aliases = [str(a).strip() for a in entry.get("aliasesEn", []) if str(a).strip()]
            rec = GlossaryRecord(
                id=str(entry.get("id", "")),
                term_en_zh=term_en_zh,
                clean_en=clean_en,
                aliases_en=aliases,
                term_zh=str(entry.get("termZh", "")).strip(),
                translation_vi=vi,
                short_ui_vi=ui,
                module_hint=mod_hint,
                base_def_type=base_dt,
                field_hint=field_hint,
                xml_case=str(entry.get("xmlCase", "lower")).strip(),
                ui_fixed=bool(entry.get("uiFixed", False)),
                priority=str(entry.get("priority", "standard")).strip(),
                deprecated_vi=[str(d).strip() for d in entry.get("deprecatedVi", []) if str(d).strip()],
            )
            self.records.append(rec)

            keys_to_index = {clean_en.lower(), term_en_zh.lower()} | {a.lower() for a in aliases}
            for k in keys_to_index:
                self.by_clean_en.setdefault(k, []).append(rec)

            if vi and "{" not in vi:
                self.valid_phrases.append(vi.lower())
                self.valid_exact_set.add(vi.lower())
                if vi.lower() == clean_en.lower():
                    self.keep_en_exact_from_glossary.add(clean_en.lower())
                # Trích các từ viết Hoa hợp lệ nằm trong cụm xmlCase == "lower" (như Muffalo, Hellcat, Archotech)
                if rec.xml_case == "lower":
                    for tok in vi.split():
                        clean_tok = tok.strip(",.;:!?()[]{}\"'")
                        if clean_tok and clean_tok[0].isupper():
                            self.proper_tokens_from_glossary.add(clean_tok)
            if ui and "{" not in ui:
                self.valid_phrases.append(ui.lower())
                self.valid_exact_set.add(ui.lower())

        for rec in self.records:
            for dep in rec.deprecated_vi:
                if "{" in dep or "[" in dep:
                    continue
                if dep.lower() in self.valid_exact_set:
                    continue
                if len(dep.split()) < 2:
                    continue
                self.deprecated_rules.append((dep.lower(), rec))

        self.valid_phrases = sorted(set(self.valid_phrases), key=len, reverse=True)

    def match_label_record(
        self,
        en_text: str,
        def_prefix: str,
        field_suffix: str,
        file_module: Optional[str],
        file_def_type: Optional[str],
    ) -> Optional[GlossaryRecord]:
        """Tra thuật ngữ chính xác theo (Module, DefType, DefName, .label/.labelFemale/.labelShort, enText)."""
        candidates: List[GlossaryRecord] = []
        for key in (en_text.strip().lower(), def_prefix.strip().lower()):
            if key and key in self.by_clean_en:
                for r in self.by_clean_en[key]:
                    if r not in candidates:
                        candidates.append(r)
        if not candidates:
            return None

        scored: List[Tuple[int, GlossaryRecord]] = []
        for r in candidates:
            score = 0
            # Khớp trường giới tính .label vs .labelFemale
            if r.field_hint:
                if field_suffix == r.field_hint:
                    score += 50
                elif field_suffix in {"label", "labelFemale"} and field_suffix != r.field_hint:
                    continue
            # Khớp DefType (ví dụ HediffDef vs DamageDef, MemeDef vs PawnKindDef)
            if file_def_type:
                if r.base_def_type.lower() == file_def_type.lower():
                    score += 40
                elif r.base_def_type not in {"Concept", "Lore", "CodeTerm", "Keyed", "Designator", "Currency", "QualityCategory", "TechLevel"}:
                    # Nếu cùng từ đồng âm mà khác lớp Def cụ thể (ví dụ Cut ở DamageDef so với HediffDef), loại trừ bản lệch lớp
                    if any(other.base_def_type.lower() == file_def_type.lower() for other in candidates):
                        continue
                    score -= 15
            # Khớp Module DLC
            if file_module and r.module_hint:
                if r.module_hint.lower() == file_module.lower():
                    score += 15
            if en_text and r.clean_en.lower() == en_text.strip().lower():
                score += 20
            if def_prefix and r.clean_en.lower() == def_prefix.strip().lower():
                score += 10
            scored.append((score, r))

        if not scored:
            return None
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return scored[0][1]

    def audit_report(self) -> Dict[str, object]:
        """Kiểm toán toàn diện Glossary: schema, uiFixed=false, va chạm shortUiVi, cặp giới tính & từ đồng âm."""
        short_ui_groups: Dict[str, List[Dict[str, object]]] = {}
        ui_unfixed: List[Dict[str, object]] = []
        gender_pairs: Dict[str, Dict[str, str]] = {}
        homonyms: Dict[str, List[Dict[str, str]]] = {}

        for r in self.records:
            su_key = r.short_ui_vi.lower()
            short_ui_groups.setdefault(su_key, []).append({
                "id": r.id,
                "termEnZh": r.term_en_zh,
                "defType": f"{r.module_hint or 'Any'} / {r.base_def_type}",
                "uiFixed": r.ui_fixed,
                "translationVi": r.translation_vi,
                "shortUiVi": r.short_ui_vi,
            })
            if not r.ui_fixed:
                ui_unfixed.append({
                    "id": r.id,
                    "termEnZh": r.term_en_zh,
                    "defType": f"{r.module_hint or 'Any'} / {r.base_def_type}",
                    "translationVi": r.translation_vi,
                })
            if r.field_hint in {"label", "labelFemale"}:
                gender_pairs.setdefault(r.clean_en, {})[r.field_hint] = r.translation_vi
            homonyms.setdefault(r.clean_en.lower(), []).append({
                "id": r.id,
                "termEnZh": r.term_en_zh,
                "defType": f"{r.module_hint or 'Any'} / {r.base_def_type}",
                "translationVi": r.translation_vi,
            })

        collisions = {k: v for k, v in short_ui_groups.items() if len(v) > 1}
        incomplete_gender = {k: v for k, v in gender_pairs.items() if set(v.keys()) != {"label", "labelFemale"}}
        true_homonyms = {k: v for k, v in homonyms.items() if len(v) > 1 and k not in {x.lower() for x in gender_pairs}}

        return {
            "totalEntries": len(self.records),
            "schemaErrors": self.schema_errors,
            "uiFixedFalseCount": len(ui_unfixed),
            "uiFixedFalseItems": ui_unfixed,
            "shortUiCollisions": collisions,
            "incompleteGenderPairs": incomplete_gender,
            "homonymGroups": true_homonyms,
        }


# ==============================================================================
# 2. CƠ SỞ DỮ LIỆU KẾ THỪA `Data/Defs` (`ParentName`, `ThoughtDef`, `RulePackDef`)
# ==============================================================================

@dataclass
class RawDefNode:
    module: str
    def_type: str
    def_name: Optional[str]
    name_attr: Optional[str]
    parent_name: Optional[str]
    abstract: bool
    elem: ET.Element


class DefDatabaseIndex:
    """
    Phân giải kế thừa đa tầng `Name -> ParentName` trên toàn bộ `Data/*/Defs/` (Core + DLC):
      - Nhận diện chính xác 100% `ThingDef` đa chất liệu (`madeFromStuff`) kể cả kế thừa qua nhiều tầng `Abstract="True"`.
      - Nhận diện `HediffDef` chấn thương (`Hediff_Injury`) kế thừa qua `ParentName`.
      - Đọc `baseMoodEffect` thực tế của từng `stage` trong `ThoughtDef` để kiểm tra cực cảm xúc.
      - Đọc `<include>` và tập khóa trái `key->` của `RulePackDef` để kiểm tra mảnh câu kế thừa.
    """

    def __init__(self, defs_dir: Optional[Path] = None) -> None:
        self.stuffable_defs: Set[str] = set(DEFAULT_STUFFABLE_DEFNAMES)
        self.injury_hediffs: Set[str] = set(INJURY_HEDIFF_PREFIXES)
        self.thought_stage_mood: Dict[Tuple[str, int], float] = {}
        self.thought_any_mood: Dict[str, List[float]] = {}
        self.rulepack_keys: Dict[str, Set[str]] = {}
        self.rulepack_includes: Dict[str, List[str]] = {}
        self.nodes_by_name_attr: Dict[Tuple[str, str], RawDefNode] = {}
        self.all_nodes: List[RawDefNode] = []
        self.loaded_defs_dir: Optional[Path] = None

        if defs_dir and defs_dir.is_dir():
            self._load_defs_dir(defs_dir)

    @staticmethod
    def detect_module(path: Path) -> str:
        parts_lower = {p.lower(): p for p in path.parts}
        for mod in KNOWN_MODULES:
            if mod.lower() in parts_lower:
                return mod
        return "Core"

    def _load_defs_dir(self, defs_dir: Path) -> None:
        self.loaded_defs_dir = defs_dir
        for xml_file in sorted(defs_dir.rglob("*.xml")):
            parts_low = [p.lower() for p in xml_file.parts]
            if "languages" in parts_low or "patches" in parts_low:
                continue
            try:
                tree = ET.parse(xml_file)
            except ET.ParseError:
                continue
            root = tree.getroot()
            if root.tag != "Defs":
                continue
            mod = self.detect_module(xml_file)
            for elem in root:
                def_type = elem.tag
                def_name = (elem.findtext("defName") or "").strip() or None
                name_attr = elem.attrib.get("Name", "").strip() or None
                parent_name = elem.attrib.get("ParentName", "").strip() or None
                abstract = elem.attrib.get("Abstract", "").strip().lower() == "true"
                node = RawDefNode(mod, def_type, def_name, name_attr, parent_name, abstract, elem)
                self.all_nodes.append(node)
                if name_attr:
                    self.nodes_by_name_attr[(def_type, name_attr)] = node
                    # Fallback không phân biệt def_type cho trường hợp base chung
                    self.nodes_by_name_attr.setdefault(("*", name_attr), node)

        for node in self.all_nodes:
            if not node.def_name or node.abstract:
                continue
            chain = self.resolve_lineage(node)
            if node.def_type == "ThingDef":
                if self._lineage_has_stuff(chain):
                    self.stuffable_defs.add(node.def_name)
            elif node.def_type == "HediffDef":
                if self._lineage_is_injury(chain):
                    self.injury_hediffs.add(node.def_name)
            elif node.def_type == "ThoughtDef":
                self._extract_thought_moods(node.def_name, chain)
            elif node.def_type == "RulePackDef":
                self._extract_rulepack(node.def_name, chain)

    def resolve_lineage(self, node: RawDefNode) -> List[RawDefNode]:
        """Trả về chuỗi kế thừa từ con lên cha `[node, parent, grandparent, ...]` (chống vòng lặp)."""
        chain: List[RawDefNode] = [node]
        visited: Set[str] = set()
        cur = node
        while cur.parent_name and cur.parent_name not in visited:
            visited.add(cur.parent_name)
            parent = (
                self.nodes_by_name_attr.get((cur.def_type, cur.parent_name))
                or self.nodes_by_name_attr.get(("*", cur.parent_name))
            )
            if not parent:
                break
            chain.append(parent)
            cur = parent
        return chain

    @staticmethod
    def _lineage_has_stuff(chain: Sequence[RawDefNode]) -> bool:
        # Duyệt từ con lên cha (nếu con ghi Inherit="False" làm rỗng stuffCategories thì tôn trọng con)
        for n in chain:
            sc = n.elem.find("stuffCategories")
            csc = n.elem.find("costStuffCount")
            if sc is not None:
                if sc.attrib.get("Inherit", "").lower() == "false" and len(sc) == 0:
                    return False
                if len(sc) > 0 or (sc.text and sc.text.strip()):
                    return True
            if csc is not None and (csc.text or "").strip():
                try:
                    if int(csc.text.strip()) > 0:
                        return True
                except ValueError:
                    return True
        return False

    @staticmethod
    def _lineage_is_injury(chain: Sequence[RawDefNode]) -> bool:
        for n in chain:
            hc = (n.elem.findtext("hediffClass") or "").strip()
            if "Hediff_Injury" in hc or "Injury" in (n.name_attr or ""):
                return True
        return False

    def _extract_thought_moods(self, def_name: str, chain: Sequence[RawDefNode]) -> None:
        # Lấy stages của node đầu tiên trong chuỗi kế thừa có định nghĩa stages
        for n in chain:
            stages_el = n.elem.find("stages")
            if stages_el is not None:
                moods: List[float] = []
                for idx, li in enumerate(stages_el.findall("li")):
                    bm_txt = (li.findtext("baseMoodEffect") or "").strip()
                    if bm_txt:
                        try:
                            val = float(bm_txt)
                            self.thought_stage_mood[(def_name, idx)] = val
                            moods.append(val)
                        except ValueError:
                            pass
                if moods:
                    self.thought_any_mood[def_name] = moods
                break

    def _extract_rulepack(self, def_name: str, chain: Sequence[RawDefNode]) -> None:
        keys: Set[str] = set()
        includes: List[str] = []
        for n in chain:
            for inc_li in n.elem.findall("./include/li"):
                if inc_li.text and inc_li.text.strip():
                    includes.append(inc_li.text.strip())
            for r_li in n.elem.findall("./rulePack/rulesStrings/li"):
                txt = (r_li.text or "").strip()
                if "->" in txt:
                    raw_k = txt.split("->", 1)[0].strip()
                    clean_k = re.sub(r"\([^)]*\)$", "", raw_k).strip()
                    if clean_k:
                        keys.add(clean_k)
        self.rulepack_keys[def_name] = keys
        self.rulepack_includes[def_name] = includes

    def get_rulepack_closure_keys(self, def_name: str) -> Set[str]:
        """Tập hợp mọi khóa `key` có hiệu lực trong một `RulePackDef` (tính cả `<include>` đệ quy)."""
        result: Set[str] = set()
        stack = [def_name]
        visited: Set[str] = set()
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            result |= self.rulepack_keys.get(cur, set())
            for inc in self.rulepack_includes.get(cur, []):
                if inc not in visited:
                    stack.append(inc)
        return result


# ==============================================================================
# 3. BỘ PHÂN TÍCH CÂY XML BẢO TOÀN VỊ TRÍ DÒNG, THUỘC TÍNH & LỒNG NHAU
# ==============================================================================

XML_MASTER_TOKEN_RE = re.compile(
    r"(<\?[\s\S]*?\?>)"                                                           # 1: XML Decl / PI
    r"|(<!--[\s\S]*?-->)"                                                         # 2: Comment
    r"|(<![CDATA\[[\s\S]*?\]\]>)"                                                 # 3: CDATA
    r"|(<!DOCTYPE[\s\S]*?>)"                                                      # 4: DOCTYPE
    r"|(<([A-Za-z_][A-Za-z0-9_.\-:]*)((?:\s+[^<>\"']*(?:\"[^\"]*\"|'[^']*'))*\s*)/\s*>)"  # 5: SelfClose, 6: tag, 7: attrs
    r"|(</\s*([A-Za-z_][A-Za-z0-9_.\-:]*)\s*>)"                                   # 8: Close, 9: tag
    r"|(<([A-Za-z_][A-Za-z0-9_.\-:]*)((?:\s+[^<>\"']*(?:\"[^\"]*\"|'[^']*'))*\s*)>)"      # 10: Open, 11: tag, 12: attrs
    r"|([^<]+)",                                                                  # 13: Text
    re.MULTILINE,
)

ATTR_PAIR_RE = re.compile(r"([A-Za-z_:][A-Za-z0-9_.\-:]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")


@dataclass
class ParsedLeafEntry:
    line: int
    tag_path: str            # Ví dụ: "Apparel_SimpleHelmet.label", "ChildSpy23.title", "Insult.rulesStrings.li[0]"
    en_text: str
    vi_text: str
    has_en_comment: bool
    in_unused: bool
    is_no_translate: bool
    attrs: Dict[str, str] = field(default_factory=dict)
    raw_inner: str = ""


@dataclass
class XmlTreeNode:
    tag: str
    attrs: Dict[str, str]
    line: int
    leading_comments: List[Tuple[int, str]]
    in_unused_before: bool
    children: List["XmlTreeNode"] = field(default_factory=list)
    text_parts: List[str] = field(default_factory=list)
    self_closing: bool = False


def parse_attrs(attr_str: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in ATTR_PAIR_RE.finditer(attr_str or ""):
        val = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        out[m.group(1)] = val
    return out


def parse_xml_entries_ast(raw_text: str) -> Tuple[List[ParsedLeafEntry], List[Tuple[int, str, str]]]:
    """
    Phân tích toàn bộ tệp XML thành danh sách các thẻ lá cần kiểm định (xử lý đầy đủ thuộc tính,
    thẻ lồng nhiều cấp như BackstoryTranslations, danh sách <li>, NoTranslate, UNUSED, và bắt chú thích EN mồ côi).
    Trả về `(entries, structural_errors[(line, tag, msg)])`.
    """
    entries: List[ParsedLeafEntry] = []
    struct_errors: List[Tuple[int, str, str]] = []

    # Nếu XML lỗi vì <br> hoặc & trần, tạo bản vá tạm chỉ để có thể đi tiếp quét các lỗi ngữ nghĩa bên trong
    work_text = raw_text
    try:
        ET.fromstring(work_text)
    except ET.ParseError:
        patched = RAW_BR_TAG_RE.sub(" ", work_text)
        patched = RAW_AMPERSAND_RE.sub("&amp;", patched)
        try:
            ET.fromstring(patched)
            work_text = patched
        except ET.ParseError:
            return entries, struct_errors

    stack: List[XmlTreeNode] = []
    roots: List[XmlTreeNode] = []
    pending_comments: List[Tuple[int, str]] = []
    in_unused = False
    pos = 0

    for m in XML_MASTER_TOKEN_RE.finditer(work_text):
        if m.start() != pos:
            ln = work_text.count("\n", 0, pos) + 1
            struct_errors.append((ln, "XML", "Phát hiện đoạn ký tự không nhận diện được giữa các thẻ XML."))
        pos = m.end()
        line_no = work_text.count("\n", 0, m.start()) + 1

        if m.group(1) or m.group(4):
            continue
        if m.group(2):
            comment_body = m.group(2)[4:-3].strip()
            if comment_body.upper().startswith("UNUSED"):
                in_unused = True
            pending_comments.append((line_no, comment_body))
            continue
        if m.group(3):
            cdata_content = m.group(3)[9:-3]
            if stack:
                stack[-1].text_parts.append(cdata_content)
            continue
        if m.group(5):  # Self-closing <Tag ... />
            tag_name = m.group(6)
            attrs = parse_attrs(m.group(7))
            node = XmlTreeNode(
                tag=tag_name,
                attrs=attrs,
                line=line_no,
                leading_comments=list(pending_comments),
                in_unused_before=in_unused,
                self_closing=True,
            )
            pending_comments.clear()
            if stack:
                stack[-1].children.append(node)
            else:
                roots.append(node)
            continue
        if m.group(8):  # Close </Tag>
            # Nếu có EN comment nằm lơ lửng ngay trước thẻ đóng mà không có thẻ con nhận nó -> lỗi gắn lệch!
            for c_ln, c_txt in pending_comments:
                if c_txt.startswith("EN:"):
                    struct_errors.append((
                        c_ln,
                        m.group(9),
                        f"Chú thích `<!-- EN: ... -->` bị mồ côi trước thẻ đóng `</{m.group(9)}>` (không gắn với thẻ dịch nào)!",
                    ))
            pending_comments.clear()
            if stack:
                finished = stack.pop()
                if stack:
                    stack[-1].children.append(finished)
                else:
                    roots.append(finished)
            continue
        if m.group(10):  # Open <Tag ...>
            tag_name = m.group(11)
            attrs = parse_attrs(m.group(12))
            node = XmlTreeNode(
                tag=tag_name,
                attrs=attrs,
                line=line_no,
                leading_comments=list(pending_comments),
                in_unused_before=in_unused,
            )
            pending_comments.clear()
            stack.append(node)
            continue
        if m.group(13):  # Text
            txt = m.group(13)
            if stack:
                stack[-1].text_parts.append(txt)

    if pos != len(work_text):
        ln = work_text.count("\n", 0, pos) + 1
        struct_errors.append((ln, "XML", "Nội dung cuối tệp XML không thể phân tích trọn vẹn."))

    def extract_en_from_comments(
        comments: Sequence[Tuple[int, str]], owner_tag: str
    ) -> Tuple[Optional[str], List[str]]:
        en_comments = [(ln, c[3:].strip()) for ln, c in comments if c.startswith("EN:")]
        if len(en_comments) > 1:
            struct_errors.append((
                en_comments[0][0],
                owner_tag,
                f"Có {len(en_comments)} chú thích `<!-- EN: ... -->` liên tiếp trước `<{owner_tag}>` — dấu hiệu chú thích EN cũ gắn nhầm sang thẻ kế tiếp!",
            ))
        if not en_comments:
            return None, []
        en_body = en_comments[-1][1]
        li_items = [x.strip() for x in re.findall(r"<li>([\s\S]*?)</li>", en_body)]
        return en_body, li_items

    def has_notranslate_flag(node: XmlTreeNode, inherited_notranslate: bool) -> bool:
        if inherited_notranslate:
            return True
        if node.attrs.get("Translate", "").strip().lower() == "false":
            return True
        if "notranslate" in node.tag.lower():
            return True
        for _, c_txt in node.leading_comments:
            if "notranslate" in c_txt.lower() or "do not translate" in c_txt.lower():
                return True
        return False

    def walk(node: XmlTreeNode, prefix_parts: List[str], inherited_notranslate: bool, inherited_unused: bool) -> None:
        is_root_wrapper = (not prefix_parts) and node.tag in {"LanguageData", "BackstoryTranslations"}
        cur_notranslate = has_notranslate_flag(node, inherited_notranslate)
        cur_unused = inherited_unused or node.in_unused_before

        en_body, en_li_list = extract_en_from_comments(node.leading_comments, node.tag)
        cur_parts = prefix_parts if is_root_wrapper else (prefix_parts + [node.tag])
        full_tag_path = ".".join(cur_parts) if cur_parts else node.tag

        if not node.children:
            if is_root_wrapper:
                return
            raw_txt = "".join(node.text_parts)
            # Giải mã các entity XML tiêu chuẩn để kiểm tra nội dung thực tế
            unescaped = (
                raw_txt.replace("&lt;", "<")
                .replace("&gt;", ">")
                .replace("&quot;", '"')
                .replace("&apos;", "'")
                .replace("&amp;", "&")
                .strip()
            )
            entries.append(ParsedLeafEntry(
                line=node.line,
                tag_path=full_tag_path,
                en_text=en_body or "",
                vi_text=unescaped,
                has_en_comment=(en_body is not None),
                in_unused=cur_unused,
                is_no_translate=cur_notranslate,
                attrs=dict(node.attrs),
                raw_inner=raw_txt.strip(),
            ))
            return

        # Trường hợp nút cha chứa danh sách <li> (như rulesStrings, comps, stages)
        all_li_children = all(ch.tag == "li" and not ch.children for ch in node.children)
        if all_li_children and node.children:
            any_child_has_own_en = any(
                any(c.startswith("EN:") for _, c in ch.leading_comments) for ch in node.children
            )
            if en_li_list and not any_child_has_own_en and len(en_li_list) != len(node.children):
                struct_errors.append((
                    node.line,
                    full_tag_path,
                    f"Số lượng thẻ `<li>` ({len(node.children)}) lệch với chú thích `<!-- EN: ... -->` ({len(en_li_list)}) tại `<{full_tag_path}>`.",
                ))
            for idx, ch in enumerate(node.children):
                ch_notranslate = has_notranslate_flag(ch, cur_notranslate)
                ch_unused = cur_unused or ch.in_unused_before
                ch_en_own, _ = extract_en_from_comments(ch.leading_comments, f"{full_tag_path}.li[{idx}]")
                if ch_en_own is not None:
                    use_en = ch_en_own
                    has_en = True
                elif en_li_list and idx < len(en_li_list):
                    use_en = en_li_list[idx]
                    has_en = True
                elif en_body is not None and not en_li_list and len(node.children) == 1:
                    use_en = en_body
                    has_en = True
                else:
                    use_en = ""
                    has_en = (en_body is not None and idx < len(en_li_list))

                raw_txt = "".join(ch.text_parts)
                unescaped = (
                    raw_txt.replace("&lt;", "<")
                    .replace("&gt;", ">")
                    .replace("&quot;", '"')
                    .replace("&apos;", "'")
                    .replace("&amp;", "&")
                    .strip()
                )
                entries.append(ParsedLeafEntry(
                    line=ch.line,
                    tag_path=f"{full_tag_path}.li[{idx}]",
                    en_text=use_en,
                    vi_text=unescaped,
                    has_en_comment=has_en,
                    in_unused=ch_unused,
                    is_no_translate=ch_notranslate,
                    attrs=dict(ch.attrs),
                    raw_inner=raw_txt.strip(),
                ))
            return

        # Trường hợp thẻ lồng nhiều cấp (ví dụ BackstoryTranslations -> <Id> -> <title>, <desc>)
        if en_body is not None and not is_root_wrapper:
            struct_errors.append((
                node.line,
                full_tag_path,
                f"Chú thích `<!-- EN: ... -->` đặt ở thẻ cha `<{full_tag_path}>` thay vì đặt trực tiếp trên từng thẻ con!",
            ))
        for ch in node.children:
            walk(ch, cur_parts, cur_notranslate, cur_unused)

    for r in roots:
        walk(r, [], False, False)

    return entries, struct_errors


# ==============================================================================
# 4. CÁC HÀM HỖ TRỢ KIỂM ĐỊNH NGỮ NGHĨA, BIẾN SỐ, THẺ MÀU & TIẾNG ANH SÓT
# ==============================================================================

def normalize_curly_var(expr: str) -> str:
    if "?" in expr:
        return expr.split("?", 1)[0].strip() + "?"
    if ":" in expr:
        return expr.split(":", 1)[0].strip()
    return expr.strip()


def mask_valid_compounds(text_lower: str, valid_phrases: Sequence[str], banned_target: str) -> str:
    masked = text_lower
    for valid in valid_phrases:
        if len(valid) > len(banned_target) and banned_target in valid and valid in masked:
            masked = masked.replace(valid, " " * len(valid))
    return masked


def strip_placeholders_and_tags(text: str) -> str:
    s = re.sub(r"\{[^{}]*\}|\[[^\[\]]*\]", " ", text)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"&lt;[^&]*?&gt;", " ", s)
    s = re.sub(r"\(\*[A-Za-z0-9_]+\)|\(/[A-Za-z0-9_]+\)", " ", s)
    s = s.replace("\\n", " ")
    return re.sub(r"\s+", " ", s).strip()


def normalize_mechanic_num(num_str: str) -> str:
    s = num_str.strip().lower()
    if s.startswith("+"):
        # Giữ dấu + để bắt lỗi đổi +12 thành -12 hoặc mất dấu +
        return s
    return s


def validate_color_tag_stack(en_rhs: str, vi_rhs: str) -> Optional[str]:
    """Kiểm tra thẻ màu `(*Tag)...(/Tag)` bằng cả `Counter` VÀ ngăn xếp thứ tự đóng/mở (LIFO)."""
    en_opens = Counter(m.group(2) for m in COLOR_TAG_SEQ_RE.finditer(en_rhs) if m.group(1) == "*")
    en_closes = Counter(m.group(2) for m in COLOR_TAG_SEQ_RE.finditer(en_rhs) if m.group(1) == "/")

    vi_seq = [(m.group(1), m.group(2)) for m in COLOR_TAG_SEQ_RE.finditer(vi_rhs)]
    vi_opens = Counter(name for kind, name in vi_seq if kind == "*")
    vi_closes = Counter(name for kind, name in vi_seq if kind == "/")

    if en_rhs and (en_opens != vi_opens or en_closes != vi_closes):
        return (
            f"Số lần xuất hiện thẻ màu (*Tag)...(/Tag) lệch so với gốc "
            f"(Gốc mở={dict(en_opens)}, Dịch mở={dict(vi_opens)}, Dịch đóng={dict(vi_closes)})."
        )
    if vi_opens != vi_closes:
        return f"Thẻ màu mở và đóng không cân bằng (Mở={dict(vi_opens)}, Đóng={dict(vi_closes)})."

    stack: List[str] = []
    for kind, name in vi_seq:
        if kind == "*":
            stack.append(name)
        else:
            if not stack:
                return f"Thẻ đóng màu `(/{name})` xuất hiện TRƯỚC thẻ mở `(*{name})`!"
            top = stack.pop()
            if top != name:
                return f"Thẻ màu đóng/mở lồng chéo sai thứ tự: đang mở `(*{top})` nhưng lại gặp `(/{name})`!"
    if stack:
        return f"Còn thẻ màu mở chưa đóng: {stack}."
    return None


def is_approved_keep_english(plain_text: str, glossary: GlossaryRules) -> bool:
    low = plain_text.strip().lower()
    if not low:
        return True
    if low in glossary.keep_en_exact_from_glossary:
        return True
    tokens = [t.strip(",.;:!?()[]{}\"'") for t in plain_text.split()]
    tokens = [t for t in tokens if t and any(c.isalpha() for c in t)]
    if not tokens:
        return True
    return all(
        (t in glossary.proper_tokens_from_glossary) or (t.lower() in glossary.keep_en_exact_from_glossary)
        for t in tokens
    )


def detect_untranslated_english_without_en_comment(plain_vi: str, glossary: GlossaryRules) -> Optional[str]:
    """Phát hiện tiếng Anh chưa dịch ngay cả khi thẻ KHÔNG có `<!-- EN: ... -->`."""
    if not plain_vi or is_approved_keep_english(plain_vi, glossary):
        return None
    has_vi_diacritic = any(ord(c) > 127 for c in plain_vi)
    words = re.findall(r"[A-Za-zÀ-ỹ']+", plain_vi)
    if not words:
        return None

    ascii_words = [w for w in words if all(ord(c) < 128 for c in w)]
    # Nếu toàn bộ câu không có dấu tiếng Việt nào
    if not has_vi_diacritic and len(ascii_words) >= 1:
        non_vi_tokens = [
            w for w in ascii_words
            if w not in glossary.proper_tokens_from_glossary
            and w.lower() not in glossary.keep_en_exact_from_glossary
            and (w.lower() in EN_STOPWORDS_AND_VERBS or w.lower() not in VI_ASCII_SYLLABLES)
        ]
        if non_vi_tokens:
            return f"Phát hiện nội dung tiếng Anh chưa dịch: '{plain_vi}' (từ tiếng Anh: {non_vi_tokens[:5]})."

    # Kể cả khi có trộn vài chữ tiếng Việt nhưng còn sót cụm câu tiếng Anh >= 3 từ liên tiếp
    consec_en: List[str] = []
    for w in words:
        if (
            all(ord(c) < 128 for c in w)
            and w not in glossary.proper_tokens_from_glossary
            and w.lower() not in glossary.keep_en_exact_from_glossary
            and (w.lower() in EN_STOPWORDS_AND_VERBS or w.lower() not in VI_ASCII_SYLLABLES)
        ):
            consec_en.append(w)
            if len(consec_en) >= 2:
                return f"Sót cụm từ tiếng Anh chưa dịch trong câu: '{' '.join(consec_en)}'."
        else:
            consec_en.clear()
    return None


def infer_file_context(file_path: Path) -> Tuple[Optional[str], Optional[str]]:
    parts = list(file_path.parts)
    mod: Optional[str] = None
    for p in parts:
        for km in KNOWN_MODULES:
            if p.lower() == km.lower():
                mod = km
                break
    def_type: Optional[str] = None
    for idx, p in enumerate(parts):
        if p.lower() == "definjected" and idx + 1 < len(parts):
            def_type = parts[idx + 1]
            break
        if p.lower() == "keyed":
            def_type = "Keyed"
            break
        if p.endswith("Def") and p[0].isupper():
            def_type = p
    return mod, def_type


# ==============================================================================
# 5. KIỂM ĐỊNH TỆP `.TXT` (`Strings/Words/*.txt`) & TỆP `.XML`
# ==============================================================================

def lint_txt_file(
    file_path: Path,
    glossary: GlossaryRules,
    source_txt_path: Optional[Path] = None,
) -> List[LintIssue]:
    """Kiểm định tệp danh sách từ đơn `Strings/Words/*.txt`."""
    issues: List[LintIssue] = []
    rel_name = str(file_path)
    raw_text = file_path.read_text(encoding="utf-8-sig")
    lines = raw_text.splitlines()

    non_empty = [
        (idx + 1, ln.strip())
        for idx, ln in enumerate(lines)
        if ln.strip() and not ln.strip().startswith(("//", "#"))
    ]
    if not non_empty:
        issues.append(LintIssue(
            "ERROR", "G12_ANTI_HALLUCINATION", rel_name, 1, "TXT",
            "Tệp từ vựng .txt bị bỏ trống (không có dòng từ vựng hợp lệ nào)!"
        ))
        return issues

    if source_txt_path and source_txt_path.is_file():
        src_lines = [
            ln.strip()
            for ln in source_txt_path.read_text(encoding="utf-8-sig").splitlines()
            if ln.strip() and not ln.strip().startswith(("//", "#"))
        ]
        if len(src_lines) != len(non_empty):
            issues.append(LintIssue(
                "ERROR", "G11_XML_SYNTAX", rel_name, 1, "TXT",
                f"Số dòng từ vựng .txt ({len(non_empty)}) lệch với tệp nguồn ({len(src_lines)})!"
            ))

    path_norm = rel_name.replace("\\", "/").lower()
    is_verbs_txt = "/verbs/" in path_norm

    for ln_no, word in non_empty:
        if word.upper() == "TODO":
            issues.append(LintIssue("ERROR", "G12_ANTI_HALLUCINATION", rel_name, ln_no, "TXT", "Còn sót chữ TODO chưa dịch!", "", word))
            continue
        cjk_m = CJK_AND_FULLWIDTH_RE.search(word)
        if cjk_m:
            issues.append(LintIssue("ERROR", "G07_NO_CJK", rel_name, ln_no, "TXT", f"Sót chữ Hán/dấu câu Trung Quốc: '{cjk_m.group(0)}'.", "", word))
        w_low = word.lower()
        for bad_zh, sug in ZH_INFECTION_HARD_BAN.items():
            if bad_zh in w_low and re.search(rf"(?<!\w){re.escape(bad_zh)}(?!\w)", w_low):
                issues.append(LintIssue("ERROR", "G01_MODERN_VI", rel_name, ln_no, "TXT", f"Từ cấm Hán-Việt '{bad_zh}' -> đổi sang '{sug}'.", "", word))
        en_leak = detect_untranslated_english_without_en_comment(word, glossary)
        if en_leak:
            issues.append(LintIssue("ERROR", "G12_ANTI_HALLUCINATION", rel_name, ln_no, "TXT", en_leak, "", word))
        if is_verbs_txt and re.match(r"^(tôi|bạn|anh ấy|cô ấy|nó|chúng tôi|họ)\s+", w_low):
            issues.append(LintIssue(
                "ERROR", "G12_ANTI_HALLUCINATION", rel_name, ln_no, "TXT",
                "Tệp Verbs/*.txt chỉ chứa động từ nguyên thể, cấm kèm đại từ chủ ngữ ở đầu!",
                "", word
            ))

    return issues


def lint_file(
    file_path: Path,
    glossary: GlossaryRules,
    def_db: DefDatabaseIndex,
    allow_missing_en: bool = False,
    source_xml_path: Optional[Path] = None,
) -> List[LintIssue]:
    if file_path.suffix.lower() == ".txt":
        return lint_txt_file(file_path, glossary, source_txt_path=source_xml_path)

    issues: List[LintIssue] = []
    rel_name = str(file_path)
    raw_text = file_path.read_text(encoding="utf-8-sig")

    # --------------------------------------------------------------------------
    # GATE 11 — Kiểm tra Credits.xml, <br>, & trần, cú pháp XML & NoTranslate/UNUSED
    # --------------------------------------------------------------------------
    if file_path.name.lower() == "credits.xml":
        issues.append(LintIssue(
            "ERROR", "G11_XML_SYNTAX", rel_name, 1, "Credits.xml",
            "Tệp Credits.xml nằm trong danh sách loại trừ thống nhất — không được đưa vào luồng dịch!"
        ))
        return issues

    if file_path.name.lower() in {"about.xml", "loadfolders.xml", "languageinfo.xml"}:
        try:
            ET.fromstring(raw_text)
        except ET.ParseError as exc:
            issues.append(LintIssue("ERROR", "G11_XML_SYNTAX", rel_name, 1, "XML", f"Cú pháp XML lỗi: {exc}"))
        return issues

    no_comments_text = re.sub(r"<!--[\s\S]*?-->", lambda m: "\n" * m.group(0).count("\n"), raw_text)
    for br_m in RAW_BR_TAG_RE.finditer(no_comments_text):
        ln = no_comments_text.count("\n", 0, br_m.start()) + 1
        issues.append(LintIssue(
            "ERROR", "G11_XML_SYNTAX", rel_name, ln, "<br>",
            "CẤM dùng thẻ <br> trong XML RimWorld; bắt buộc thay bằng ký tự xuống dòng \\n hoặc \\n\\n."
        ))

    for amp_m in RAW_AMPERSAND_RE.finditer(no_comments_text):
        ln = no_comments_text.count("\n", 0, amp_m.start()) + 1
        issues.append(LintIssue(
            "ERROR", "G11_XML_SYNTAX", rel_name, ln, "&",
            "Ký tự '&' trần chưa được escape thành '&amp;' — sẽ làm gãy trình đọc XML của RimWorld."
        ))

    try:
        ET.fromstring(raw_text)
    except ET.ParseError as exc:
        ln = exc.position[0] if hasattr(exc, "position") else 1
        issues.append(LintIssue(
            "ERROR", "G11_XML_SYNTAX", rel_name, ln, "XML",
            f"Tệp XML không hợp lệ (ParseError): {exc}"
        ))

    entries, struct_errors = parse_xml_entries_ast(raw_text)
    for ln, tg, msg in struct_errors:
        gate = "G09_PLACEHOLDERS" if "<li>" in msg else "G11_XML_SYNTAX"
        issues.append(LintIssue("ERROR", gate, rel_name, ln, tg, msg))

    # Nếu có tệp nguồn gốc (`--source-xml`), đối chiếu thứ tự thẻ và bảo vệ 100% vùng NoTranslate / UNUSED
    source_entries_map: Dict[str, ParsedLeafEntry] = {}
    if source_xml_path and source_xml_path.is_file():
        src_entries, _ = parse_xml_entries_ast(source_xml_path.read_text(encoding="utf-8-sig"))
        src_seq = [e.tag_path for e in src_entries]
        cur_seq = [e.tag_path for e in entries]
        if src_seq != cur_seq:
            issues.append(LintIssue(
                "ERROR", "G11_XML_SYNTAX", rel_name, 1, "XML_ORDER",
                f"Danh sách hoặc thứ tự thẻ lệch so với tệp nguồn gốc (Nguồn={len(src_seq)} thẻ, Đích={len(cur_seq)} thẻ)!"
            ))
        source_entries_map = {e.tag_path: e for e in src_entries}

    file_module, file_def_type = infer_file_context(file_path)
    is_jobdef_file = (file_def_type == "JobDef")
    is_hediff_file = (file_def_type == "HediffDef")
    is_damagedef_file = (file_def_type == "DamageDef")
    is_thought_file = (file_def_type == "ThoughtDef")
    is_precept_file = (file_def_type == "PreceptDef")
    is_rulepack_file = (file_def_type == "RulePackDef")
    is_bodypart_file = file_def_type in {"BodyPartDef", "BodyDef"}
    is_pawnkind_or_race = file_def_type in {"PawnKindDef"}
    is_misc_gameplay = (file_path.name == "Misc_Gameplay.xml")

    for entry in entries:
        line_no = entry.line
        tag_name = entry.tag_path
        en_text = entry.en_text
        vi_text = entry.vi_text

        # Bảo vệ vùng NoTranslate & UNUSED
        if entry.is_no_translate or entry.in_unused:
            if tag_name in source_entries_map:
                orig_val = source_entries_map[tag_name].vi_text
                if vi_text != orig_val:
                    issues.append(LintIssue(
                        "ERROR", "G11_XML_SYNTAX", rel_name, line_no, tag_name,
                        f"Nội dung vùng bảo vệ ({'NoTranslate' if entry.is_no_translate else 'UNUSED'}) đã bị thay đổi trái phép! Phải giữ nguyên '{orig_val}'.",
                        orig_val, vi_text
                    ))
            elif entry.is_no_translate and en_text and vi_text != en_text:
                issues.append(LintIssue(
                    "ERROR", "G11_XML_SYNTAX", rel_name, line_no, tag_name,
                    f"Thẻ NoTranslate không được phép dịch hay sửa đổi! Gốc: '{en_text}', Hiện tại: '{vi_text}'.",
                    en_text, vi_text
                ))
            else:
                issues.append(LintIssue(
                    "REVIEW", "G11_XML_SYNTAX", rel_name, line_no, tag_name,
                    f"Giữ nguyên vùng bảo vệ ({'NoTranslate' if entry.is_no_translate else 'UNUSED'}).",
                    en_text, vi_text
                ))
            continue

        # ----------------------------------------------------------------------
        # GATE 12.0 — Chặn bản dịch rỗng & thiếu chú thích <!-- EN: ... -->
        # ----------------------------------------------------------------------
        if not entry.has_en_comment and not allow_missing_en:
            issues.append(LintIssue(
                "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                "Thiếu chú thích nguồn `<!-- EN: ... -->` ngay trên thẻ dịch!",
                "", vi_text
            ))

        if not vi_text.strip():
            if not entry.has_en_comment or en_text.strip() != "":
                issues.append(LintIssue(
                    "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                    "Bản dịch tiếng Việt bị bỏ trống!",
                    en_text, vi_text
                ))
            continue

        is_rulepack_line = ("->" in vi_text or "->" in en_text) and (".li[" in tag_name or is_rulepack_file)
        vi_rhs = vi_text.split("->", 1)[1].strip() if ("->" in vi_text and is_rulepack_line) else vi_text
        en_rhs = en_text.split("->", 1)[1].strip() if ("->" in en_text and is_rulepack_line) else en_text

        # ----------------------------------------------------------------------
        # GATE 10 — Khóa trái `RulePack` (`key->`), `<include>` & `GoodwillChangedReason_*`
        # ----------------------------------------------------------------------
        def_prefix = tag_name.split(".", 1)[0]
        field_suffix = tag_name.split(".", 1)[1] if "." in tag_name else ""
        leaf_field = tag_name.rsplit(".", 1)[-1]

        if "->" in en_text and is_rulepack_line:
            en_key = en_text.split("->", 1)[0].strip()
            if "->" not in vi_text:
                issues.append(LintIssue(
                    "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                    f"Mất mũi tên '->' của RulePack (khóa gốc: '{en_key}->').",
                    en_text, vi_text
                ))
            else:
                vi_key = vi_text.split("->", 1)[0].strip()
                if vi_key != en_key:
                    issues.append(LintIssue(
                        "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                        f"Đã dịch hoặc làm lệch khóa trái RulePack: '{vi_key}' != gốc '{en_key}'.",
                        en_text, vi_text
                    ))
                if not vi_rhs:
                    issues.append(LintIssue(
                        "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                        f"Vế phải sau '{en_key}->' của RulePack bị bỏ trống!",
                        en_text, vi_text
                    ))

        # Nếu có dữ liệu `RulePackDef` + `<include>` trong `DefDatabaseIndex`, đối chiếu các mảnh `[subkey]`
        if is_rulepack_file and def_db.loaded_defs_dir and def_prefix in def_db.rulepack_keys:
            valid_closure = def_db.get_rulepack_closure_keys(def_prefix)
            en_refs = set(SQUARE_TOKEN_RE.findall(en_rhs)) if en_rhs else set()
            for sym in SQUARE_TOKEN_RE.findall(vi_rhs):
                # Nếu sym không có trong en_rhs VÀ không thuộc tập khóa hợp lệ của RulePack + <include>
                if sym not in en_refs and "_" not in sym and sym not in valid_closure:
                    issues.append(LintIssue(
                        "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                        f"Mảnh câu con `[{sym}]` không tồn tại trong `{def_prefix}` hay các gói kế thừa `<include>`!",
                        en_text, vi_text
                    ))

        if tag_name.startswith("GoodwillChangedReason_"):
            if re.match(r"^(?:do|vì|bởi vì)\s+", vi_rhs, re.IGNORECASE):
                issues.append(LintIssue(
                    "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                    "Khóa con GoodwillChangedReason_* không được bắt đầu bằng 'do / vì / bởi vì' (câu mẹ đã có sẵn '(do {3})').",
                    en_text, vi_text
                ))
            elif vi_rhs.endswith(".") and (not en_rhs or not en_rhs.endswith(".")):
                issues.append(LintIssue(
                    "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                    "Khóa con GoodwillChangedReason_* không được kết thúc bằng dấu chấm '.' vì sẽ đẻ ra '(do ....).' khi ghép vào câu mẹ!",
                    en_text, vi_text
                ))
            elif vi_rhs[0].isalpha() and vi_rhs[0].isupper():
                first_w = vi_rhs.split()[0].strip(",.;:!?()[]{}\"'")
                if first_w not in glossary.proper_tokens_from_glossary:
                    issues.append(LintIssue(
                        "ERROR", "G10_RULEPACK_CLAUSE", rel_name, line_no, tag_name,
                        "Khóa con GoodwillChangedReason_* phải mở đầu bằng chữ thường để ghép liền mạch vào '(do {3})'.",
                        en_text, vi_text
                    ))

        # ----------------------------------------------------------------------
        # GATE 07 — Không sót chữ Hán & dấu câu Trung Quốc (trên toàn bộ vi_text)
        # ----------------------------------------------------------------------
        cjk_m = CJK_AND_FULLWIDTH_RE.search(vi_text)
        if cjk_m:
            issues.append(LintIssue(
                "ERROR", "G07_NO_CJK", rel_name, line_no, tag_name,
                f"Phát hiện ký tự chữ Hán hoặc dấu câu Trung Quốc sót lại: '{cjk_m.group(0)}'.",
                en_text, vi_text
            ))

        # ----------------------------------------------------------------------
        # GATE 08 — Không sót hậu tố tiếng Anh sau ngoặc `[...]self`, `[...]s`, `[...]'s`
        # ----------------------------------------------------------------------
        suf_m = EN_POST_BRACKET_SUFFIX_RE.search(vi_rhs)
        if suf_m:
            issues.append(LintIssue(
                "ERROR", "G08_NO_EN_SUFFIX", rel_name, line_no, tag_name,
                f"Sót hậu tố tiếng Anh dính ngay sau ngoặc biến: '{suf_m.group(0)}'.",
                en_text, vi_text
            ))

        # ----------------------------------------------------------------------
        # GATE 09 — So sánh `Counter` thực cho `{...}`, `[...]` & ngăn xếp `(*Tag)...(/Tag)`
        # ----------------------------------------------------------------------
        if en_rhs:
            en_curly = Counter(normalize_curly_var(m) for m in CURLY_TOKEN_RE.findall(en_rhs))
            vi_curly = Counter(normalize_curly_var(m) for m in CURLY_TOKEN_RE.findall(vi_rhs))
            if en_curly != vi_curly:
                missing_c = dict(en_curly - vi_curly)
                extra_c = dict(vi_curly - en_curly)
                issues.append(LintIssue(
                    "ERROR", "G09_PLACEHOLDERS", rel_name, line_no, tag_name,
                    f"Lệch số lần xuất hiện biến `{{...}}` (Counter)! Thiếu: {missing_c or 'không'}, Dư/Sai tên: {extra_c or 'không'}.",
                    en_text, vi_text
                ))

            en_sq = Counter(SQUARE_TOKEN_RE.findall(en_rhs))
            vi_sq = Counter(SQUARE_TOKEN_RE.findall(vi_rhs))
            if en_sq != vi_sq:
                missing_s = dict(en_sq - vi_sq)
                extra_s = dict(vi_sq - en_sq)
                issues.append(LintIssue(
                    "ERROR", "G09_PLACEHOLDERS", rel_name, line_no, tag_name,
                    f"Lệch số lần xuất hiện biến `[...]` (Counter)! Thiếu: {missing_s or 'không'}, Dư/Sai tên: {extra_s or 'không'}.",
                    en_text, vi_text
                ))

        color_err = validate_color_tag_stack(en_rhs, vi_rhs)
        if color_err:
            issues.append(LintIssue(
                "ERROR", "G09_PLACEHOLDERS", rel_name, line_no, tag_name,
                color_err,
                en_text, vi_text
            ))

        # ----------------------------------------------------------------------
        # GATE 01 — Từ cấm Hán-Việt, Đối chiếu Glossary (`uiFixed`) & Đa nghĩa theo ngữ cảnh
        # ----------------------------------------------------------------------
        vi_lower = vi_rhs.lower()
        en_lower = en_rhs.lower() if en_rhs else ""
        tag_lower = tag_name.lower()

        for bad_zh, suggestion in ZH_INFECTION_HARD_BAN.items():
            if bad_zh in vi_lower:
                masked = mask_valid_compounds(vi_lower, glossary.valid_phrases, bad_zh)
                if re.search(rf"(?<!\w){re.escape(bad_zh)}(?!\w)", masked):
                    issues.append(LintIssue(
                        "ERROR", "G01_MODERN_VI", rel_name, line_no, tag_name,
                        f"Từ Hán-Việt/tu tiên bị cấm '{bad_zh}' ➔ Hãy đổi sang tiếng Việt hiện đại: '{suggestion}'.",
                        en_text, vi_text
                    ))

        for dep_term, rec in glossary.deprecated_rules:
            if dep_term in ZH_INFECTION_HARD_BAN:
                continue
            base_en = rec.clean_en.lower()
            # Chỉ kích hoạt kiểm tra deprecatedVi đa nghĩa khi ngữ cảnh câu gốc thực sự chứa từ tiếng Anh tương ứng
            if en_lower:
                stem_en = base_en[:-1] if base_en.endswith("e") and len(base_en) >= 5 else base_en
                if stem_en not in en_lower and base_en.replace(" ", "") not in tag_lower:
                    continue
                # Ngoại lệ đa nghĩa theo ngữ cảnh (Phần 5.3):
                # - 'strip' trong 'landing strip / strip of land' không phải lệnh 'Strip' (lột đồ)
                if base_en == "strip" and re.search(r"\b(?:landing\s+strip|strip\s+of\b|strip\s+min)", en_lower):
                    continue
            if dep_term in vi_lower:
                masked = mask_valid_compounds(vi_lower, glossary.valid_phrases, dep_term)
                if re.search(rf"(?<!\w){re.escape(dep_term)}(?!\w)", masked):
                    issues.append(LintIssue(
                        "ERROR", "G01_MODERN_VI", rel_name, line_no, tag_name,
                        f"Dùng thuật ngữ cấm trong `deprecatedVi` '{dep_term}' ({rec.term_en_zh}) ➔ Chuẩn đã duyệt là: '{rec.translation_vi}'.",
                        en_text, vi_text
                    ))

        # Bắt lỗi khóa ngược đa nghĩa tiếng Anh: ví dụ 'tends to' (có xu hướng) mà dịch nhầm thành 'băng bó'!
        if en_lower and re.search(r"\btends?\s+to\s+(?!wound|injur|patient|them|him|her|\{|\[)", en_lower):
            if "băng bó" in vi_lower:
                issues.append(LintIssue(
                    "ERROR", "G01_MODERN_VI", rel_name, line_no, tag_name,
                    "Ngáo đa nghĩa 'tends to + V' (có xu hướng làm gì) nhưng lại dịch nhầm sang thuật ngữ y tế 'băng bó'!",
                    en_text, vi_text
                ))

        # Tra cứu khớp nhãn Glossary theo (Module, DefType, DefName, .label/.labelFemale/.labelShort)
        matched_rec: Optional[GlossaryRecord] = None
        if leaf_field in {"label", "labelFemale", "labelShort"} or (file_def_type == "Keyed" and "." not in tag_name):
            matched_rec = glossary.match_label_record(
                en_text=en_rhs,
                def_prefix=def_prefix,
                field_suffix=leaf_field,
                file_module=file_module,
                file_def_type=file_def_type,
            )
            if matched_rec and en_rhs and matched_rec.clean_en.lower() == en_rhs.strip().lower():
                allowed_vi = {matched_rec.translation_vi.lower()}
                if leaf_field == "labelShort" or file_def_type == "Keyed":
                    allowed_vi.add(matched_rec.short_ui_vi.lower())
                if vi_rhs.strip().lower() not in allowed_vi:
                    if matched_rec.ui_fixed:
                        issues.append(LintIssue(
                            "ERROR", "G01_MODERN_VI", rel_name, line_no, tag_name,
                            f"Thẻ nhãn khớp thuật ngữ đã khóa (`uiFixed: true`, {matched_rec.id} '{matched_rec.term_en_zh}') "
                            f"nhưng dịch khác chuẩn: '{vi_rhs}' != '{matched_rec.translation_vi}'.",
                            en_text, vi_text
                        ))
                    else:
                        issues.append(LintIssue(
                            "REVIEW", "G01_MODERN_VI", rel_name, line_no, tag_name,
                            f"Mục {matched_rec.id} ('{matched_rec.term_en_zh}') có `uiFixed: false` (gợi ý: '{matched_rec.translation_vi}', bản dịch dùng: '{vi_rhs}').",
                            en_text, vi_text
                        ))

        for soft_bad, hint in ZH_INFECTION_SOFT_WARN.items():
            if soft_bad in vi_lower and re.search(rf"(?<!\w){re.escape(soft_bad)}(?!\w)", vi_lower):
                issues.append(LintIssue(
                    "WARN", "G01_MODERN_VI", rel_name, line_no, tag_name,
                    f"Từ hơi nặng sách vở '{soft_bad}': {hint}",
                    en_text, vi_text
                ))

        # ----------------------------------------------------------------------
        # GATE 02 — Chống đảo ngược biến sở hữu cách (`[X_possessive]`, `{A}'s {B}`)
        # ----------------------------------------------------------------------
        if re.search(r"\bcủa\s+(?:\{[A-Za-z0-9_]*possessive\}|\[[A-Za-z0-9_]*possessive\])", vi_rhs, re.IGNORECASE):
            issues.append(LintIssue(
                "ERROR", "G02_POSSESSIVE_ORDER", rel_name, line_no, tag_name,
                "Lỗi lặp chữ 'của' trước biến _possessive (biến này đã mang sẵn nghĩa 'của anh ấy/cô ấy/nó').",
                en_text, vi_text
            ))

        # Bắt biến _possessive đứng ngay trước một biến danh từ khác (ví dụ `[PAWN_possessive] [Weapon]`) ở bất kỳ vị trí nào
        if re.search(
            r"(?:\{[A-Za-z0-9_]*possessive\}|\[[A-Za-z0-9_]*possessive\])\s+(?:\{[A-Za-z0-9_]+\}|\[[A-Za-z0-9_]+\])",
            vi_rhs,
        ):
            issues.append(LintIssue(
                "ERROR", "G02_POSSESSIVE_ORDER", rel_name, line_no, tag_name,
                "Biến sở hữu `_possessive` đang đứng TRƯỚC biến danh từ kiểu tiếng Anh ➔ Bắt buộc đẩy ra SAU danh từ chính!",
                en_text, vi_text
            ))
        elif re.search(
            r"(?:^|[,.!?;:]\s+|\b(?:bằng|với|cho|vào|tại|giận|cùng|bởi|từ|lấy|cầm|rút|rơi|mất|vung|nâng|ôm|giữ|xé|phá)\s+)"
            r"(?:\{[A-Za-z0-9_]*possessive\}|\[[A-Za-z0-9_]*possessive\])\s+[A-Za-zÀ-ỹ]",
            vi_rhs,
            re.IGNORECASE,
        ):
            issues.append(LintIssue(
                "ERROR", "G02_POSSESSIVE_ORDER", rel_name, line_no, tag_name,
                "Biến sở hữu `_possessive` đang đứng TRƯỚC danh từ kiểu tiếng Anh ➔ Bắt buộc đẩy ra SAU danh từ chính.",
                en_text, vi_text
            ))

        if en_rhs:
            poss_pair = re.search(r"(\{[A-Za-z0-9_]+\}|\[[A-Za-z0-9_]+\])'s\s+(\{[A-Za-z0-9_]+\}|\[[A-Za-z0-9_]+\])", en_rhs)
            if poss_pair:
                owner_tok, owned_tok = poss_pair.group(1), poss_pair.group(2)
                if owner_tok in vi_rhs and owned_tok in vi_rhs:
                    if vi_rhs.find(owner_tok) < vi_rhs.find(owned_tok) and "đơn " not in vi_lower:
                        issues.append(LintIssue(
                            "ERROR", "G02_POSSESSIVE_ORDER", rel_name, line_no, tag_name,
                            f"Câu gốc có sở hữu cách `{owner_tok}'s {owned_tok}` nhưng bản dịch vẫn đặt {owner_tok} trước {owned_tok} ➔ Phải đảo thành `{owned_tok} của/cho {owner_tok}`!",
                            en_text, vi_text
                        ))

        # ----------------------------------------------------------------------
        # GATE 03 — Bảo toàn `Counter` biến trần `TargetA/B/C` & vai trò đối tượng `JobDef`
        # ----------------------------------------------------------------------
        if is_jobdef_file or (en_rhs and BARE_TARGET_RE.search(en_rhs)):
            en_targets = Counter(BARE_TARGET_RE.findall(en_rhs)) if en_rhs else Counter()
            vi_targets = Counter(BARE_TARGET_RE.findall(vi_rhs))
            if en_targets and en_targets != vi_targets:
                issues.append(LintIssue(
                    "ERROR", "G03_JOBDEF_TARGETS", rel_name, line_no, tag_name,
                    f"Làm mất hoặc sai số lượng biến trần JobDef! Gốc cần {dict(en_targets)}, bản dịch có {dict(vi_targets)}.",
                    en_text, vi_text
                ))
            if en_rhs:
                # Nhóm 1: `feeding/administering TargetA to TargetB` (TargetA = thức ăn/thuốc, TargetB = người nhận)
                if re.search(r"\b(?:feeding|administering)\s+TargetA\s+to\s+TargetB\b", en_rhs, re.IGNORECASE):
                    # Bắt lỗi đảo vai trò kiểu "cho TargetA ăn TargetB" hoặc "cho ăn TargetA tới TargetB"
                    if re.search(r"\bcho\s+TargetA\s+(?:ăn|uống|dùng)\s+TargetB\b", vi_rhs, re.IGNORECASE) or (
                        "TargetA" in vi_rhs and "TargetB" in vi_rhs
                        and vi_rhs.find("TargetA") < vi_rhs.find("TargetB")
                        and not re.search(r"TargetA\s+cho\s+TargetB", vi_rhs, re.IGNORECASE)
                    ):
                        issues.append(LintIssue(
                            "ERROR", "G03_JOBDEF_TARGETS", rel_name, line_no, tag_name,
                            "Sai vai trò đối tượng JobDef (`TargetA` là thức ăn/thuốc, `TargetB` là người nhận) ➔ Dịch chuẩn: 'đang đút cho TargetB ăn TargetA.' hoặc 'đang cho TargetB dùng TargetA.'",
                            en_text, vi_text
                        ))
                # Nhóm 2: `hauling/carrying/taking/delivering TargetA to TargetB` (TargetA = vật mang đi, TargetB = đích đến)
                elif re.search(r"\b(?:hauling|carrying|taking|delivering|bringing)\s+TargetA\s+to\s+TargetB\b", en_rhs, re.IGNORECASE):
                    if "TargetA" in vi_rhs and "TargetB" in vi_rhs and vi_rhs.find("TargetB") < vi_rhs.find("TargetA"):
                        issues.append(LintIssue(
                            "ERROR", "G03_JOBDEF_TARGETS", rel_name, line_no, tag_name,
                            "Ngược vai trò vận chuyển JobDef (`TargetA` là vật được mang, `TargetB` là nơi đến) ➔ Không được đảo TargetB lên trước TargetA!",
                            en_text, vi_text
                        ))

        # ----------------------------------------------------------------------
        # GATE 04 — Đảo cặp biến, Bị động chuẩn & Chống dư mạo từ trước `*_indefinite`
        # ----------------------------------------------------------------------
        if re.search(r"\{0\}\s+\{1\}\s+sát thương\b", vi_rhs, re.IGNORECASE):
            issues.append(LintIssue(
                "ERROR", "G04_PAIR_PASSIVE", rel_name, line_no, tag_name,
                "Ngược trật tự sát thương ('{0} {1} sát thương' ➔ '12 chém sát thương')! Sửa thành '{0} sát thương {1}'.",
                en_text, vi_text
            ))

        if re.search(r"\{PAWN_gender\}\s+\{PAWN_race\}", vi_rhs):
            issues.append(LintIssue(
                "ERROR", "G04_PAIR_PASSIVE", rel_name, line_no, tag_name,
                "Ngược trật tự loài-giới tính ('{PAWN_gender} {PAWN_race}')! Sửa thành '{PAWN_race} {PAWN_gender}'.",
                en_text, vi_text
            ))

        if is_misc_gameplay or tag_name in {"ThingMadeOfStuffLabel", "MeatLabel", "LeatherLabel", "CorpseLabel"}:
            if tag_name == "ThingMadeOfStuffLabel" and vi_rhs.strip() == "{0} {1}":
                issues.append(LintIssue(
                    "ERROR", "G04_PAIR_PASSIVE", rel_name, line_no, tag_name,
                    "Chưa đảo ThingMadeOfStuffLabel! Phải đổi '{0} {1}' thành '{1} {0}' để ghép 'dao găm thép nhựa'.",
                    en_text, vi_text
                ))
            if re.match(r"^\{0\}\s+(thịt|da|xác|trứng|hộp sọ|bản thiết kế)\b", vi_rhs, re.IGNORECASE):
                issues.append(LintIssue(
                    "ERROR", "G04_PAIR_PASSIVE", rel_name, line_no, tag_name,
                    "Ngược khuôn sinh tên vật phẩm ('{0} thịt/da/xác') ➔ Đảo danh từ lên trước '{0}' ('thịt {0}', 'da {0}', 'xác {0}').",
                    en_text, vi_text
                ))

        if re.search(r"\b(?:bị|được)\s+[^.!?\n]{1,50}\bbởi\s+(?:\{|\[)", vi_rhs, re.IGNORECASE):
            issues.append(LintIssue(
                "ERROR", "G04_PAIR_PASSIVE", rel_name, line_no, tag_name,
                "Câu bị động dịch máy ('bị/được ... bởi {Tác_nhân}') ➔ Đẩy biến tác nhân lên ngay sau 'bị/được' ('bị {Tác_nhân} ăn thịt') hoặc chuyển sang câu chủ động.",
                en_text, vi_text
            ))

        art_m = DOUBLE_ARTICLE_BEFORE_VAR_RE.search(vi_rhs)
        if art_m:
            issues.append(LintIssue(
                "ERROR", "G04_PAIR_PASSIVE", rel_name, line_no, tag_name,
                f"Dư mạo từ/từ đệm trước biến động ('{art_m.group(0)}') ➔ Sẽ gây lặp 'một tên một cướp biển' hoặc 'một tên Tuyên'!",
                en_text, vi_text
            ))

        # ----------------------------------------------------------------------
        # GATE 05 — `HediffDef` vs `DamageDef` & Đồ đa chất liệu kế thừa `ParentName`
        # ----------------------------------------------------------------------
        if is_hediff_file and def_prefix in def_db.injury_hediffs:
            if leaf_field == "label" and not vi_lower.startswith(("vết ", "sẹo ")):
                issues.append(LintIssue(
                    "ERROR", "G05_HEDIFF_STUFF", rel_name, line_no, tag_name,
                    f"Chấn thương tồn tại trên cơ thể (`HediffDef` '{def_prefix}.label') bắt buộc mở đầu bằng 'vết ...' để khớp bảng Y tế.",
                    en_text, vi_text
                ))
            elif leaf_field == "permanentLabel" and not vi_lower.startswith(("sẹo ", "vết sẹo ")):
                issues.append(LintIssue(
                    "ERROR", "G05_HEDIFF_STUFF", rel_name, line_no, tag_name,
                    f"Sẹo vĩnh viễn '{tag_name}' bắt buộc mở đầu bằng 'sẹo ...' hoặc 'vết sẹo ...'.",
                    en_text, vi_text
                ))

        if is_damagedef_file and leaf_field == "label" and vi_lower.startswith(("vết ", "sẹo ")):
            issues.append(LintIssue(
                "ERROR", "G05_HEDIFF_STUFF", rel_name, line_no, tag_name,
                f"Loại sát thương gây ra (`DamageDef` '{def_prefix}.label') KHÔNG được mở đầu bằng 'vết/sẹo' vì sẽ lắp vào '{{0}} sát thương {{1}}' (thành '12 sát thương vết chém')!",
                en_text, vi_text
            ))

        if def_prefix in def_db.stuffable_defs and leaf_field == "label":
            stuff_m = FORBIDDEN_STUFF_WORDS_RE.search(vi_rhs)
            if stuff_m:
                issues.append(LintIssue(
                    "ERROR", "G05_HEDIFF_STUFF", rel_name, line_no, tag_name,
                    f"Đồ đa chất liệu (kế thừa/trực tiếp `madeFromStuff`) '{def_prefix}.label' chứa từ chất liệu '{stuff_m.group(0)}' ➔ Gây lỗi ghép chuỗi kiểu 'mũ sắt gỗ / bia đá ngọc bích'!",
                    en_text, vi_text
                ))

        if is_pawnkind_or_race and leaf_field == "label" and vi_lower.startswith("xác "):
            issues.append(LintIssue(
                "WARN", "G05_HEDIFF_STUFF", rel_name, line_no, tag_name,
                f"Tên sinh vật '{tag_name}' bắt đầu bằng 'xác ' ('{vi_rhs}') ➔ Khi chết ghép vào 'xác {{0}}' sẽ lặp 'xác {vi_rhs}'!",
                en_text, vi_text
            ))

        if is_bodypart_file and leaf_field in {"label", "customLabel"}:
            if re.match(r"^(trái|phải|trước|sau)\s+\w+", vi_lower):
                issues.append(LintIssue(
                    "ERROR", "G05_HEDIFF_STUFF", rel_name, line_no, tag_name,
                    "Ngược vị trí giải phẫu ('trái phổi / phải thận') ➔ Phải đẩy vị trí ra sau bộ phận ('phổi trái', 'thận phải').",
                    en_text, vi_text
                ))

        # ----------------------------------------------------------------------
        # GATE 06 — Đọc `xmlCase` trong Glossary, bắt lỗi viết Hoa/thường, dấu `/` & ngoặc `()`
        # ----------------------------------------------------------------------
        if leaf_field in {"label", "labelFemale", "labelShort"}:
            # 1. Cấm dấu gạch chéo `/` trong .label (kể cả khi EN hoặc ZH có dấu `/`, trừ đơn vị kỹ thuật m/s, c/s)
            if "/" in vi_rhs:
                slash_tokens = [tok for tok in vi_rhs.split() if "/" in tok]
                is_tech_unit = all(
                    TECH_UNIT_SLASH_RE.match(tok.strip(",.;:()")) and (en_rhs and tok.strip(",.;:()") in en_rhs)
                    for tok in slash_tokens
                )
                if not is_tech_unit:
                    issues.append(LintIssue(
                        "ERROR", "G06_XML_CASE", rel_name, line_no, tag_name,
                        f"CẤM dùng dấu gạch chéo '/' gộp lựa chọn trong thẻ nhãn '<{tag_name}>' ('{vi_rhs}') ➔ Tách riêng .label (Nam) và .labelFemale (Nữ) hoặc dùng chữ 'hoặc'.",
                        en_text, vi_text
                    ))

            # 2. Cấm tự thêm ngoặc đơn hoặc chèn ngoặc tiếng Anh không hợp lệ
            if "(" in vi_rhs or ")" in vi_rhs:
                if vi_rhs.count("(") != vi_rhs.count(")"):
                    issues.append(LintIssue(
                        "ERROR", "G06_XML_CASE", rel_name, line_no, tag_name,
                        f"Ngoặc đơn mở/đóng không cân bằng trong thẻ nhãn '<{tag_name}>' ('{vi_rhs}').",
                        en_text, vi_text
                    ))
                elif not en_rhs or "(" not in en_rhs:
                    issues.append(LintIssue(
                        "ERROR", "G06_XML_CASE", rel_name, line_no, tag_name,
                        f"CẤM tự chèn ngoặc đơn song ngữ/giải thích vào thẻ nhãn '<{tag_name}>' ('{vi_rhs}') khi câu gốc không có ngoặc!",
                        en_text, vi_text
                    ))

            # 3. Kiểm tra quy chuẩn viết Hoa / chữ thường từ `xmlCase` của Glossary (hoặc suy từ `en_rhs`)
            expected_case: Optional[str] = None
            if matched_rec and leaf_field != "labelShort":
                expected_case = matched_rec.xml_case
            elif en_rhs and en_rhs[0].isalpha():
                expected_case = "lower" if en_rhs[0].islower() else None

            if expected_case == "lower":
                bad_caps: List[str] = []
                for tok in vi_rhs.split():
                    clean_tok = tok.strip(",.;:!?()[]{}\"'")
                    if not clean_tok or "{" in clean_tok or "[" in clean_tok:
                        continue
                    # Hỗ trợ từ nối gạch ngang như Johnson-Tanaka, Go-juice
                    if (
                        clean_tok[0].isalpha()
                        and clean_tok[0].isupper()
                        and clean_tok not in glossary.proper_tokens_from_glossary
                    ):
                        bad_caps.append(clean_tok)
                if bad_caps:
                    issues.append(LintIssue(
                        "ERROR", "G06_XML_CASE", rel_name, line_no, tag_name,
                        f"Sai quy tắc `xmlCase: lower` trong thẻ '<{tag_name}>': từ {bad_caps} viết Hoa không phải tên riêng hợp lệ ('{vi_rhs}')!",
                        en_text, vi_text
                    ))
            elif expected_case == "proper" and leaf_field in {"label", "labelFemale"}:
                first_alpha = next((ch for ch in vi_rhs if ch.isalpha()), None)
                if first_alpha and first_alpha.islower():
                    issues.append(LintIssue(
                        "ERROR", "G06_XML_CASE", rel_name, line_no, tag_name,
                        f"Sai quy tắc `xmlCase: proper` từ Glossary trong thẻ '<{tag_name}>': chữ cái đầu phải viết Hoa ('{vi_rhs}')!",
                        en_text, vi_text
                    ))

        # ----------------------------------------------------------------------
        # GATE 12 — Chống Ảo Giác: Tiếng Anh sót, Số cơ chế Counter, Lặp từ & Cực cảm xúc ThoughtDef
        # ----------------------------------------------------------------------
        plain_vi = strip_placeholders_and_tags(vi_rhs)
        plain_en = strip_placeholders_and_tags(en_rhs) if en_rhs else ""

        # 12a. Bắt sót `TODO` hoặc câu/nhãn tiếng Anh chưa dịch (kể cả nhãn ngắn 1–2 từ VÀ khi thiếu EN comment!)
        if plain_vi.upper() == "TODO" and plain_en.upper() != "TODO":
            issues.append(LintIssue(
                "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                "Còn sót chữ 'TODO' chưa dịch!",
                en_text, vi_text
            ))
        elif plain_en:
            if (
                any(c.isalpha() for c in plain_en)
                and plain_vi.lower() == plain_en.lower()
                and not is_approved_keep_english(plain_en, glossary)
            ):
                issues.append(LintIssue(
                    "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                    f"Sót tiếng Anh chưa dịch (kể cả nhãn ngắn {len(plain_en.split())} từ): '{plain_vi}' trùng hệt bản gốc!",
                    en_text, vi_text
                ))
        else:
            en_leak_msg = detect_untranslated_english_without_en_comment(plain_vi, glossary)
            if en_leak_msg:
                issues.append(LintIssue(
                    "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                    en_leak_msg,
                    en_text, vi_text
                ))

        # 12b. Bắt ngáo lặp vòng từ ("đang đang đang" hoặc "đơn giản đơn giản")
        stutter_m = TRIPLE_WORD_STUTTER_RE.search(plain_vi) or BIGRAM_STUTTER_RE.search(plain_vi)
        if stutter_m:
            issues.append(LintIssue(
                "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                f"Phát hiện lỗi AI ngáo lặp từ liên tiếp: '{stutter_m.group(0)}'.",
                en_text, vi_text
            ))

        # 12c. Bảo toàn `Counter` thực sự cho MỌI con số cơ chế (nguyên, thập phân, +/-, %, x)
        if plain_en:
            en_nums = Counter(normalize_mechanic_num(x) for x in MECHANIC_NUM_RE.findall(plain_en))
            vi_nums = Counter(normalize_mechanic_num(x) for x in MECHANIC_NUM_RE.findall(plain_vi))
            if en_nums != vi_nums:
                missing_n = dict(en_nums - vi_nums)
                extra_n = dict(vi_nums - en_nums)
                issues.append(LintIssue(
                    "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                    f"Lệch hoặc mất lần xuất hiện con số cơ chế (Counter)! Thiếu so với gốc: {missing_n or 'không'}, Đổi thành/Dư: {extra_n or 'không'}.",
                    en_text, vi_text
                ))

        # 12d. Kiểm tra cực cảm xúc `ThoughtDef` & `PreceptDef` (đối chiếu `baseMoodEffect` thực tế + `DefName`)
        if is_thought_file or is_precept_file:
            polarity: Optional[int] = None  # +1 tích cực, -1 tiêu cực
            stage_m = re.search(r"\.stages\.[^.]*?(\d+)\.", tag_name)
            if stage_m and (def_prefix, int(stage_m.group(1))) in def_db.thought_stage_mood:
                bm = def_db.thought_stage_mood[(def_prefix, int(stage_m.group(1)))]
                polarity = 1 if bm > 0 else (-1 if bm < 0 else 0)
            elif def_prefix in def_db.thought_any_mood:
                moods = def_db.thought_any_mood[def_prefix]
                if all(m > 0 for m in moods):
                    polarity = 1
                elif all(m < 0 for m in moods):
                    polarity = -1
            if polarity is None:
                if POSITIVE_DEF_SUFFIX_RE.search(def_prefix):
                    polarity = 1
                elif NEGATIVE_DEF_SUFFIX_RE.search(def_prefix):
                    polarity = -1

            if polarity == 1:
                for neg_w in VI_STRONG_NEGATIVE_WORDS:
                    if neg_w in vi_lower and not re.search(rf"\b(?:không|chẳng|chưa)\s+(?:hề\s+)?{re.escape(neg_w)}", vi_lower):
                        issues.append(LintIssue(
                            "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                            f"Đảo ngược cực cảm xúc ThoughtDef/PreceptDef! `{def_prefix}` mang cực TÍCH CỰC (+Mood) nhưng bản dịch lại dùng từ ghê sợ/tiêu cực '{neg_w}'!",
                            en_text, vi_text
                        ))
                        break
            elif polarity == -1:
                for pos_w in VI_STRONG_POSITIVE_WORDS:
                    if pos_w in vi_lower and not re.search(rf"\b(?:không|chẳng|chưa)\s+(?:hề\s+|thể\s+)?{re.escape(pos_w)}", vi_lower):
                        issues.append(LintIssue(
                            "ERROR", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                            f"Đảo ngược cực cảm xúc ThoughtDef/PreceptDef! `{def_prefix}` mang cực TIÊU CỰC (-Mood) nhưng bản dịch lại dùng từ hưởng thụ/tích cực '{pos_w}'!",
                            en_text, vi_text
                        ))
                        break

        # 12e. Cảnh báo lệch tỷ lệ độ dài bất thường
        en_wc = len(plain_en.split())
        vi_wc = len(plain_vi.split())
        if en_wc >= 8 and vi_wc > 0:
            ratio = vi_wc / en_wc
            if ratio > 3.2 or ratio < 0.45:
                issues.append(LintIssue(
                    "WARN", "G12_ANTI_HALLUCINATION", rel_name, line_no, tag_name,
                    f"Tỷ lệ độ dài bất thường (VI={vi_wc} từ vs EN={en_wc} từ, tỷ lệ {ratio:.2f}x) — nguy cơ bịa thêm ý hoặc cắt cụt vế cơ chế!",
                    en_text, vi_text
                ))

    return issues


def iter_translatable_files(target: Path) -> Iterable[Path]:
    if target.is_file():
        yield target
    elif target.is_dir():
        for p in sorted(target.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix.lower() == ".xml" and p.name.lower() not in {"languageinfo.xml", "credits.xml", "about.xml", "loadfolders.xml"}:
                yield p
            elif p.suffix.lower() == ".txt":
                yield p


def find_default_glossary(script_dir: Path) -> Optional[Path]:
    candidates = [
        Path.cwd() / "RimWorld_Glossary_ThuVienChuan.json",
        script_dir / "RimWorld_Glossary_ThuVienChuan.json",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"Trình kiểm định XML & TXT RimWorld chuẩn v{TOOLKIT_VERSION} (Google Antigravity)."
    )
    parser.add_argument(
        "target",
        nargs="?",
        type=Path,
        default=None,
        help="Đường dẫn tới 1 file (.xml/.txt) hoặc thư mục ngôn ngữ cần kiểm tra.",
    )
    parser.add_argument(
        "--glossary",
        type=Path,
        default=None,
        help="Đường dẫn tới RimWorld_Glossary_ThuVienChuan.json.",
    )
    parser.add_argument(
        "--require-glossary",
        action="store_true",
        help="Bắt buộc phải có tệp Glossary hợp lệ (nếu thiếu hoặc lỗi schema sẽ dừng với mã thoát 2).",
    )
    parser.add_argument(
        "--audit-glossary",
        action="store_true",
        help="Chạy kiểm toán schema, va chạm shortUiVi và danh sách mục nghi vấn trên Glossary.",
    )
    parser.add_argument(
        "--defs-dir",
        type=Path,
        default=None,
        help="Đường dẫn tới thư mục Data/ của RimWorld để phân giải kế thừa ParentName, ThoughtDef & RulePackDef.",
    )
    parser.add_argument(
        "--source-xml",
        type=Path,
        default=None,
        help="(Tùy chọn) Tệp nguồn gốc trước khi dịch để đối chiếu thứ tự thẻ và bảo vệ vùng NoTranslate/UNUSED.",
    )
    parser.add_argument(
        "--allow-missing-en",
        action="store_true",
        help="Cho phép kiểm tra tệp bản dịch thành phẩm đã gỡ chú thích <!-- EN: ... -->.",
    )
    parser.add_argument(
        "--json-report",
        type=Path,
        default=None,
        help="Xuất báo cáo chi tiết dạng JSON (gồm ERROR, WARN, REVIEW).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Trả về mã thoát khác 0 ngay cả khi còn cảnh báo cơ chế/ngữ nghĩa (WARN).",
    )
    args = parser.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    if args.glossary is not None and not args.glossary.is_file():
        print(f"[LỖI NGHIÊM TRỌNG] Không tìm thấy tệp Glossary được chỉ định: {args.glossary}", file=sys.stderr)
        return 2

    glossary_path = args.glossary or find_default_glossary(script_dir)
    if args.require_glossary and (not glossary_path or not glossary_path.is_file()):
        print("[LỖI NGHIÊM TRỌNG] Chế độ bắt buộc Glossary (`--require-glossary`) nhưng không tìm thấy RimWorld_Glossary_ThuVienChuan.json!", file=sys.stderr)
        return 2

    try:
        glossary = GlossaryRules(glossary_path, strict_schema=bool(args.require_glossary or args.audit_glossary))
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"[LỖI GLOSSARY] {exc}", file=sys.stderr)
        return 2

    if args.audit_glossary:
        audit = glossary.audit_report()
        if args.json_report:
            args.json_report.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(audit, ensure_ascii=False, indent=2))
        return 1 if audit["schemaErrors"] else 0

    if args.target is None or not args.target.exists():
        print(f"[LỖI] Đường dẫn kiểm định không tồn tại hoặc chưa cung cấp: {args.target}", file=sys.stderr)
        return 2

    def_db = DefDatabaseIndex(args.defs_dir)

    print("=" * 80)
    print(f" TRÌNH KIỂM ĐỊNH XML & TXT RIMWORLD v{TOOLKIT_VERSION} (COUNTER + AST + INHERITANCE)")
    print("=" * 80)
    if glossary.loaded_path:
        print(f"• Thư viện chuẩn : {glossary.loaded_path.name} ({len(glossary.records)} mục, {len(glossary.deprecated_rules)} quy tắc deprecatedVi)")
    else:
        print("• Thư viện chuẩn : Chưa nạp JSON (chỉ dùng bảng cấm Hán-Việt tích hợp — KHÔNG đủ điều kiện commit!)")
    if def_db.loaded_defs_dir:
        print(
            f"• Dữ liệu Defs   : {def_db.loaded_defs_dir} "
            f"(madeFromStuff={len(def_db.stuffable_defs)}, Thought={len(def_db.thought_any_mood)}, RulePack={len(def_db.rulepack_keys)})"
        )
    else:
        print(f"• Dữ liệu Defs   : Chưa truyền --defs-dir (dùng {len(def_db.stuffable_defs)} madeFromStuff mặc định)")
    print(f"• Chế độ nghiêm  : {'BẬT (--strict)' if args.strict else 'Tiêu chuẩn'} | Mục tiêu: {args.target}")
    print("-" * 80)

    all_issues: List[LintIssue] = []
    scanned_files = 0
    for target_file in iter_translatable_files(args.target):
        scanned_files += 1
        src_match = args.source_xml if (args.source_xml and target_file == args.target) else None
        all_issues.extend(
            lint_file(
                target_file,
                glossary=glossary,
                def_db=def_db,
                allow_missing_en=args.allow_missing_en,
                source_xml_path=src_match,
            )
        )

    if scanned_files == 0:
        print("[LỖI] Không tìm thấy tệp .xml hoặc .txt hợp lệ nào để kiểm tra!", file=sys.stderr)
        return 2

    errors = [i for i in all_issues if i.severity == "ERROR"]
    warns = [i for i in all_issues if i.severity == "WARN"]
    reviews = [i for i in all_issues if i.severity == "REVIEW"]

    for issue in all_issues:
        if issue.severity == "REVIEW":
            continue
        icon = "[LỖI]" if issue.severity == "ERROR" else "[CẢNH BÁO]"
        print(f"{icon} [{issue.gate}] {issue.file}:{issue.line} (<{issue.tag}>)")
        print(f"   ↳ {issue.message}")
        if issue.en_sample:
            print(f"   • Gốc EN : {issue.en_sample}")
        if issue.vi_sample:
            print(f"   • Bản VI : {issue.vi_sample}")

    print("-" * 80)
    print(
        f"TỔNG KẾT: Đã quét {scanned_files} tệp | "
        f"{len(errors)} LỖI (ERROR) | {len(warns)} CẢNH BÁO (WARN) | {len(reviews)} GHI CHÚ DUYỆT (REVIEW)"
    )

    if args.json_report:
        report_payload = {
            "version": TOOLKIT_VERSION,
            "scannedFiles": scanned_files,
            "strictMode": bool(args.strict),
            "defsDirProvided": bool(def_db.loaded_defs_dir),
            "glossaryLoaded": str(glossary.loaded_path) if glossary.loaded_path else None,
            "errorCount": len(errors),
            "warnCount": len(warns),
            "reviewCount": len(reviews),
            "issues": [asdict(i) for i in all_issues],
        }
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(
            json.dumps(report_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"• Đã xuất báo cáo JSON tại: {args.json_report}")

    if errors or (args.strict and warns):
        return 1
    print(f"✔ VƯỢT QUA BỘ KIỂM ĐỊNH QUALITY GATE v{TOOLKIT_VERSION}!")
    return 0


if __name__ == "__main__":
    sys.exit(main())