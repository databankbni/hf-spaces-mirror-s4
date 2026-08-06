from __future__ import annotations

import re
import unicodedata


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.upper())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = text.replace("Đ", "D")
    return re.sub(r"\s+", " ", text)


# Each document type requires evidence from distinctive anchors. We score
# several anchors instead of trusting one brittle keyword.
RULES: dict[str, tuple[tuple[str, float], ...]] = {
    # Distinctive form titles outweigh incidental words inside the form (an
    # assessment sheet itself contains TOEIC/IELTS rows, for example).
    "danh_gia_so_tuyen": (("BANG DANH GIA UNG VIEN SO TUYEN", 4.0), ("TONG DIEM", .35), ("BAN SO TUYEN", .35)),
    "checklist": (("VI TRI DU TUYEN", 4.0), ("THONG TIN UNG VIEN", 2.0), ("LICH SO VAN", .4)),
    "ly_lich": (("LY LICH UNG VIEN", 1.0), ("TOM TAT QUA TRINH BAN THAN", .6), ("THONG TIN GIA DINH", .5)),
    "bang_cap": (("GIAY CHUNG NHAN TOT NGHIEP", 1.0), ("BANG CU NHAN", .8), ("HANG TOT NGHIEP", .35)),
    "cc_tin_hoc": (("UNG DUNG CONG NGHE THONG TIN", 1.0), ("CHUNG CHI", .25)),
    "cc_ngoai_ngu": (("IELTS", 1.0), ("TOEIC", 1.0), ("TOEFL", 1.0), ("APTIS", 1.0), ("LINGUASKILL", 1.0)),
    "cv": (("KINH NGHIEM", .55), ("RINH NGHIEM", .55), ("MUC TIEU NGHE NGHIEP", .45), ("VI TRI UNG TUYEN", .7)),
    "kham_suc_khoe_ket_luan": (("IV. KET LUAN", 1.2), ("PHAN LOAI SUC KHOE", .7), ("CAC BENH TAT", .5)),
    "kham_suc_khoe": (("GIAY KHAM SUC KHOE", 1.2), ("TIEN SU BENH", .4)),
    "identity_support": (("GIAY KHAI SINH", 1.5), ("GIAY KHAISINH", 1.5), ("CAN CUOC CONG DAN", 1.5)),
    "ignore": (("BANG DIEM", .8), ("TRUNG HOC PHO THONG", .8), ("DON DANG KY DU TUYEN", .8)),
}


def classify(text: str) -> tuple[str, float, list[str]]:
    normalized = normalize(text)
    scored: list[tuple[float, str, list[str]]] = []
    for doc_type, anchors in RULES.items():
        found = [anchor for anchor, _ in anchors if anchor in normalized]
        score = sum(weight for anchor, weight in anchors if anchor in normalized)
        scored.append((score, doc_type, found))
    score, doc_type, found = max(scored)
    if score < .45:
        return "unknown", min(.4, score), []
    confidence = min(.99, .55 + score / 2.5)
    return doc_type, confidence, found
