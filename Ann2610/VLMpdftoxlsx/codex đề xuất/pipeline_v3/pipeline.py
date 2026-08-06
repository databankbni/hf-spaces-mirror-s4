from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .document import (GROUP_CROP_KINDS, build_crops, contact_sheet, crop_hires,
                       footer_hires, page_hires, review_sheet, scan)
from .extract import printed_cv_activities, printed_observations
from .model import Candidate
from .resolve import resolve
from .vlm import Client, DEFAULT_MODEL, _valid_field, complete_prompt, observations

# completeness pass: field trống -> loại crop nào đáng thử đọc lại (ảnh gốc,
# KHÔNG qua contact sheet gộp — đã đo: gộp làm mất nét chữ viết tay). Thứ tự
# ưu tiên khớp đúng field đang yếu nhất theo benchmark (Thông tin ứng viên
# 0%, rồi cụm bằng cấp/xếp loại hay bị OCR garble, rồi sức khỏe/nội dung
# phỏng vấn nếu footer/packet trước đó vẫn bỏ sót).
COMPLETE_KIND_PRIORITY = [
    ("candidate_notes", ["Thông tin ứng viên"]),
    ("identity_education", [
        "Họ tên", "Năm sinh", "Vị trí tuyển dụng", "Bằng cấp chuyên môn",
        "Nơi đào tạo", "Năm tốt nghiệp", "Xếp loại tốt nghiệp",
        "Ngoại ngữ", "Vi tính", "Tình trạng hôn nhân"]),
    ("health", ["Sức khoẻ_Kết luận/Phân loại",
                "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị"]),
    ("department", ["Khoa dự kiến tuyển dụng"]),
    ("interviewers", ["Người sơ vấn"]),
    ("interview_score_date", ["Ngày sơ vấn", "Kết quả sơ vấn"]),
]
COMPLETE_CERTAINTY_CONF = {"high": .74, "medium": .66, "low": .58, "unreadable": 0}


def _completeness_pass(client: Client, candidate: Candidate, crops: list,
                       pdf: Path, packet_dir: Path, deadline: float,
                       packet_errors: dict, max_calls: int = 3) -> None:
    """Field nào SAU MỌI packet/reread vẫn trống -> gọi thêm nemotron trên
    ảnh trang gốc (ungridded), cố đọc thật kỹ. Đọc được thì GHI THẲNG vào
    candidate + status='green' (đổ thêm, best-effort — khác 'yellow' của
    luồng chính); vẫn không đọc được thì giữ trống, KHÔNG đoán bừa. Giới hạn
    max_calls lượt để không vượt ngân sách VLM cho phép."""
    calls_used = 0
    for kind, fields in COMPLETE_KIND_PRIORITY:
        if calls_used >= max_calls or time.monotonic() > deadline - 6:
            break
        missing = [f for f in fields if not str(candidate.single.get(f, "")).strip()]
        if not missing:
            continue
        crop = next((x for x in crops if x.kind == kind), None)
        if crop is None:
            continue
        # Render lại CHÍNH trang đó ở dpi=300 (không dùng crop.image dpi=220
        # có sẵn) — đã đo thực tế: độ nét cao hơn hẳn mới đọc đúng chữ nhỏ/
        # viết tay (giống footer_hires đã sửa Khoa dự kiến từ 0% lên đúng).
        image = page_hires(pdf, crop.page)
        image.save(packet_dir / f"complete_{kind}.jpg", quality=90)
        try:
            result = client.call(image, "complete",
                                 prompt_override=complete_prompt(missing))
            calls_used += 1
            (packet_dir / f"complete_{kind}.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            packet_errors[f"complete_{kind}"] = str(exc)
            continue
        for field, item in (result.get("single") or {}).items():
            if field not in missing or not isinstance(item, dict):
                continue
            value = item.get("value")
            if not isinstance(value, str) or not value.strip():
                continue
            # Validate CÙNG luật với packet chính (vlm._valid_field) — nếu
            # không, model có thể nhét sai định dạng vào field có cấu trúc
            # cố định (đã gặp thực tế: tên bệnh viện lọt vào Phân loại sức
            # khỏe, đáng lẽ chỉ nhận I/II/III/IV/V).
            value = _valid_field(field, value.strip())
            if not value:
                continue
            # Chốt chặn thêm: Năm tốt nghiệp trùng hệt Năm sinh đã biết gần
            # như chắc chắn là model đọc nhầm dòng "Ngày sinh" (đã gặp thực
            # tế). 1 người không tốt nghiệp đúng năm sinh.
            if field == "Năm tốt nghiệp" and value == candidate.single.get("Năm sinh"):
                continue
            certainty = item.get("certainty", "low")
            conf = COMPLETE_CERTAINTY_CONF.get(certainty, .5)
            if conf <= 0:
                continue
            candidate.single[field] = value
            candidate.confidence[field] = conf
            candidate.status[field] = "green"
            candidate.review[field] = (
                f"Đổ thêm qua completeness pass (không thuộc luồng chính) — "
                f"độ tin cậy {certainty}; nguồn crop {kind}. Kiểm tra kỹ trước khi dùng.")


# timeout=90: "cv" (Ngoại khoá) trả JSON dài nhất trong mọi packet (có hồ sơ
# ra tới ~19 mục hoạt động) nên model CẦN generate lâu hơn hẳn, không phải bị
# treo — gọi trực tiếp với timeout=150 đo được: hoàn tất thật ở 50.9s. Trần cũ
# 28s/45s/60s đều từng cắt ngang đúng lúc gần xong. 90s đủ dư; deadline_sec
# tổng vẫn cắt sớm nếu hết ngân sách hồ sơ.
def process_pdf(pdf: Path, output_dir: Path, *, use_vlm: bool = True,
                model: str = DEFAULT_MODEL, dpi: int = 150,
                timeout: float = 90, deadline_sec: float = 115) -> tuple[Candidate, dict]:
    started = time.monotonic()
    deadline = started + deadline_sec
    cache = Path(__file__).resolve().parents[1] / ".ocr_cache_v3"
    pages, cache_hit = scan(pdf, cache, dpi)
    obs = printed_observations(pdf, pages)
    crops = build_crops(pdf, pages)
    groups = {"QT": [], "GD": [], "NK": []}
    ocr_cv_rows = printed_cv_activities(pages)
    # Text OCR từng trang: dùng làm căn cứ đối chiếu chống bịa cho nhóm
    # Ngoại khoá (trang CV chữ IN — xem resolve._grounded).
    page_text = {p.number: p.text for p in pages}
    packet_dir = output_dir / "evidence_packets"
    packet_dir.mkdir(parents=True, exist_ok=True)
    client = Client(model, timeout, deadline) if use_vlm else None
    packet_errors = {}
    if client:
        printed_fields = {x.field for x in obs if x.confidence >= .88}
        packets = ["interview", "health"]
        if len(printed_fields & {
                "Họ tên", "Năm sinh", "Vị trí tuyển dụng", "Năm tốt nghiệp",
                "Bằng cấp chuyên môn", "Nơi đào tạo", "Ngoại ngữ", "Vi tính",
        }) < 6:
            packets.insert(0, "identity_education")
        valid_crop_ids = {x.crop_id for x in crops}
        for packet in packets:
            if time.monotonic() > deadline - 6:
                packet_errors[packet] = "deadline"
                continue
            sheet = contact_sheet(crops, packet)
            if sheet is None:
                continue
            sheet.save(packet_dir / f"{packet}.jpg", quality=90)
            try:
                result = client.call(sheet, packet)
                (packet_dir / f"{packet}.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                new_obs, new_groups = observations(
                    result, packet, valid_crop_ids=valid_crop_ids)
                obs.extend(new_obs)
                for group in groups:
                    groups[group].extend(new_groups[group])
            except Exception as exc:
                packet_errors[packet] = str(exc)

        # Nhóm lặp (QT/GD/NK): 1 lượt VLM cho MỖI crop, ảnh dpi=300 không gộp.
        # Khác hẳn cách cũ (gộp resume_history+family vào 1 contact sheet hạ
        # nét): prompt giờ chỉ hỏi đúng bảng đang có trong ảnh, nên model không
        # còn phải "trả lời cho có" phần không tồn tại -> bớt bịa; đồng thời
        # giữ nét đủ đọc dấu tiếng Việt. Trả giá bằng ~2 lượt VLM thêm/hồ sơ.
        for kind in GROUP_CROP_KINDS:
            # CV chữ in đã được Tesseract trích nguyên văn đủ hoạt động. Không
            # gọi VLM lại cùng vùng: vừa chậm nhất batch, vừa có thể diễn giải
            # sai tên chương trình. Chỉ fallback VLM khi OCR không lấy được
            # bất kỳ hoạt động nào.
            if kind == "cv_activity" and ocr_cv_rows:
                continue
            for crop in [x for x in crops if x.kind == kind]:
                if time.monotonic() > deadline - 6:
                    packet_errors[kind] = "deadline"
                    break
                image = crop_hires(pdf, crop)
                image.save(packet_dir / f"{crop.crop_id}.jpg", quality=90)
                try:
                    result = client.call(
                        image, kind,
                        extra_prompt=f'crop_id của ảnh này là "{crop.crop_id}".')
                    (packet_dir / f"{crop.crop_id}.json").write_text(
                        json.dumps(result, ensure_ascii=False, indent=2),
                        encoding="utf-8")
                    _, new_groups = observations(
                        result, crop.crop_id, valid_crop_ids=valid_crop_ids)
                    for group in groups:
                        # CV chữ in dùng OCR nguyên văn làm nguồn chính. Không
                        # trộn thêm bản VLM diễn giải lại vì dễ sinh hàng rác
                        # và làm méo tên chương trình.
                        if group != "NK" or not ocr_cv_rows:
                            groups[group].extend(new_groups[group])
                except Exception as exc:
                    packet_errors[crop.crop_id] = str(exc)

        # Footer reread độ nét cao — Khoa dự kiến + Người sơ vấn viết tay mà
        # contact sheet gộp (downscale) đọc không ra (đã đo 0%). 1 lượt riêng.
        if time.monotonic() < deadline - 8:
            footer_img = footer_hires(pdf, pages)
            if footer_img is not None:
                footer_img.save(packet_dir / "footer.jpg", quality=92)
                try:
                    result = client.call(footer_img, "footer")
                    (packet_dir / "footer.json").write_text(
                        json.dumps(result, ensure_ascii=False, indent=2),
                        encoding="utf-8")
                    if "single" not in result:  # model đôi khi bỏ wrapper
                        result = {"single": result}
                    new_obs, _ = observations(result, "footer", valid_crop_ids=None)
                    obs.extend(new_obs)
                except Exception as exc:
                    packet_errors["footer"] = str(exc)

        # One selective verifier call, never a second full extraction pass.
        candidate_preview = resolve(obs, groups, page_text)
        verify_fields = [
            field for field, status in candidate_preview.status.items()
            if status == "yellow" and field in candidate_preview.single
        ][:5]
        critical_crops = {
            "Khoa dự kiến tuyển dụng": "department",
            "Người sơ vấn": "interviewers",
            "Ngày sơ vấn": "interview_score_date",
            "Kết quả sơ vấn": "interview_score_date",
            "Sức khoẻ_Kết luận/Phân loại": "health",
        }
        for field in critical_crops:
            if field not in candidate_preview.single and field not in verify_fields:
                verify_fields.append(field)
        verify_fields = verify_fields[:6]
        crop_ids = {
            x.crop_id for x in obs
            if x.field in verify_fields and x.crop_id not in {"filename"}
        }
        for field in verify_fields:
            kind = critical_crops.get(field)
            if kind:
                crop_ids.update(x.crop_id for x in crops if x.kind == kind)
        if verify_fields and time.monotonic() < deadline - 14:
            sheet = review_sheet(crops, crop_ids)
            if sheet is not None:
                sheet.save(packet_dir / "verify.jpg", quality=92)
                current = {x: candidate_preview.single.get(x) for x in verify_fields}
                prompt = (
                    "Các trường cần kiểm tra: " +
                    json.dumps(current, ensure_ascii=False) +
                    ". Đọc lại độc lập; giữ value kể cả low."
                )
                try:
                    result = client.call(sheet, "verify", prompt)
                    (packet_dir / "verify.json").write_text(
                        json.dumps(result, ensure_ascii=False, indent=2),
                        encoding="utf-8")
                    verified, _ = observations(
                        result, "verify", valid_crop_ids=valid_crop_ids)
                    obs.extend(verified)
                except Exception as exc:
                    packet_errors["verify"] = str(exc)

    if ocr_cv_rows:
        groups["NK"] = ocr_cv_rows
    candidate = resolve(obs, groups, page_text)
    if client and os.environ.get("PV3_COMPLETENESS", "0") == "1":
        _completeness_pass(client, candidate, crops, pdf, packet_dir, deadline,
                           packet_errors)
    elapsed = time.monotonic() - started
    metrics = {
        "pdf": pdf.name, "pages": len(pages), "ocr_cache_hit": cache_hit,
        "total_sec": round(elapsed, 3), "within_deadline": elapsed <= deadline_sec,
        "packets": len(list(packet_dir.glob("*.json"))),
        "packet_errors": packet_errors,
        "white_fields": sum(x == "white" for x in candidate.status.values()),
        "yellow_fields": sum(x == "yellow" for x in candidate.status.values()),
        "green_fields": sum(x == "green" for x in candidate.status.values()),
        "vlm": client.stats.__dict__ if client else None,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "candidate.json").write_text(
        json.dumps(candidate.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "pages.json").write_text(json.dumps([
        {"number": p.number, "tags": p.tags, "text": p.text} for p in pages
    ], ensure_ascii=False, indent=2), encoding="utf-8")
    return candidate, metrics
