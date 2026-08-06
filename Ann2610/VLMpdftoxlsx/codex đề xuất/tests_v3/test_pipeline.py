from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline_v3.document import classify  # noqa: E402
from pipeline_v3.extract import printed_cv_activities  # noqa: E402
from pipeline_v3.excel import write  # noqa: E402
from pipeline_v3.model import Candidate, Observation, Page  # noqa: E402
from pipeline_v3.resolve import resolve  # noqa: E402
from pipeline_v3.vlm import observations  # noqa: E402


class RoutingTests(unittest.TestCase):
    def test_multilabel_assessment_language(self):
        tags = classify("BẢNG ĐÁNH GIÁ ỨNG VIÊN SƠ TUYỂN IELTS")
        self.assertIn("assessment", tags)
        self.assertIn("language", tags)


class ResolutionTests(unittest.TestCase):
    def test_single_medium_is_kept_yellow(self):
        candidate = resolve([
            Observation("Ngày sơ vấn", "13/06/2026", "vlm_packet",
                        "interview_score_date_p02", .8, "13/06/2026", "medium")
        ], {"QT": [], "GD": [], "NK": []})
        self.assertEqual(candidate.single["Ngày sơ vấn"], "13/06/2026")
        self.assertEqual(candidate.status["Ngày sơ vấn"], "yellow")

    def test_two_sources_promote_to_white(self):
        candidate = resolve([
            Observation("Năm sinh", "2003", "ocr_print", "p1", .88, "2003", "medium"),
            Observation("Năm sinh", "2003", "vlm_packet", "p2", .88, "2003", "medium"),
        ], {"QT": [], "GD": [], "NK": []})
        self.assertEqual(candidate.status["Năm sinh"], "white")

    def test_vlm_keeps_low_value(self):
        obs, _ = observations({"single": {
            "Ngày sơ vấn": {
                "value": "13/03/2026", "raw_evidence": "13/03/2026",
                "crop_id": "date", "certainty": "low",
            }
        }}, "interview")
        self.assertEqual(obs[0].value, "13/03/2026")
        self.assertEqual(obs[0].certainty, "low")


class AntiFabricationTests(unittest.TestCase):
    """Khoá lại 4 kiểu bịa đã đo được trên hồ sơ thật (xem resolve.py)."""

    @staticmethod
    def _gd(**over):
        row = {"Gia đình_Quan hệ": "Em ruột", "Gia đình_Họ tên": "Nguyễn Võ Tấn Thành",
               "Gia đình_Năm sinh": "2006", "Gia đình_Nghề nghiệp": "Sinh viên",
               "Gia đình_Địa chỉ": "185/45 Gò Dầu", "_crop_id": "family_p07"}
        row.update(over)
        return row

    def test_duplicate_rows_collapse(self):
        row = self._gd()
        candidate = resolve([], {"QT": [], "GD": [dict(row), dict(row)], "NK": []})
        self.assertEqual(len(candidate.groups["GD"]), 1)

    def test_printed_label_as_value_is_cleared(self):
        candidate = resolve([], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Địa chỉ": "Địa chỉ thường trú"})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Địa chỉ"], "")

    def test_label_prefix_stripped_from_value(self):
        candidate = resolve([], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Nghề nghiệp": "Trước 1975: Lao động tự do"})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Nghề nghiệp"],
                         "Lao động tự do")

    def test_family_row_without_name_dropped(self):
        candidate = resolve([], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Họ tên": ""})]})
        self.assertEqual(candidate.groups["GD"], [])

    def test_family_birth_year_from_full_date(self):
        candidate = resolve([], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Năm sinh": "20/05/1940"})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Năm sinh"], "1940")

    def test_graduation_before_birth_is_flagged(self):
        candidate = resolve([
            Observation("Năm sinh", "2003", "ocr_print", "p1", .92),
            Observation("Năm tốt nghiệp", "2001", "ocr_print", "p2", .92),
        ], {"QT": [], "GD": [], "NK": []})
        self.assertEqual(candidate.status["Năm tốt nghiệp"], "yellow")
        self.assertIn("Mâu thuẫn logic", candidate.review["Năm tốt nghiệp"])
        self.assertEqual(candidate.status["Năm sinh"], "yellow")

    def test_family_parent_younger_than_candidate_year_is_removed(self):
        candidate = resolve([
            Observation("Năm sinh", "2000", "ocr_print", "p1", .92),
        ], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Quan hệ": "Mẹ",
                        "Gia đình_Năm sinh": "2005"})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Năm sinh"], "")
        self.assertIn("Mâu thuẫn logic", candidate.review["GD"])

    def test_younger_sibling_must_be_born_later(self):
        candidate = resolve([
            Observation("Năm sinh", "2000", "ocr_print", "p1", .92),
        ], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Quan hệ": "Em ruột",
                        "Gia đình_Năm sinh": "1998"})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Năm sinh"], "")

    def test_generic_sibling_relation_does_not_guess_direction(self):
        candidate = resolve([
            Observation("Năm sinh", "2000", "ocr_print", "p1", .92),
        ], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Quan hệ": "Anh/chị/em ruột",
                        "Gia đình_Năm sinh": "1998"})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Năm sinh"], "1998")

    def test_study_period_start_after_end_is_flagged(self):
        candidate = resolve([
            Observation("Năm sinh", "2000", "ocr_print", "p1", .92),
        ], {"GD": [], "NK": [], "QT": [{
            "Quá trình_Loại": "Học tập", "Quá trình_Từ": "2024",
            "Quá trình_Đến": "2020",
            "Quá trình_Đơn vị/Trường/Cơ quan": "Đại học Y",
            "Quá trình_Ngành/Vị trí/Nội dung": "Sinh viên",
        }]})
        self.assertIn("Mâu thuẫn logic", candidate.review["QT"])

    def test_graduation_must_match_higher_education_end(self):
        candidate = resolve([
            Observation("Năm sinh", "2000", "ocr_print", "p1", .92),
            Observation("Năm tốt nghiệp", "2020", "ocr_print", "p2", .92),
        ], {"GD": [], "NK": [], "QT": [{
            "Quá trình_Loại": "Học tập", "Quá trình_Từ": "2020",
            "Quá trình_Đến": "2024",
            "Quá trình_Đơn vị/Trường/Cơ quan": "Đại học Y",
            "Quá trình_Ngành/Vị trí/Nội dung": "Sinh viên",
        }]})
        self.assertIn("không khớp năm kết thúc đào tạo",
                      candidate.review["Năm tốt nghiệp"])

    def test_family_future_year_removed_even_without_candidate_birth(self):
        from datetime import date
        future = str(date.today().year + 1)
        candidate = resolve([], {"QT": [], "NK": [], "GD": [
            self._gd(**{"Gia đình_Quan hệ": "Mẹ",
                        "Gia đình_Năm sinh": future})]})
        self.assertEqual(candidate.groups["GD"][0]["Gia đình_Năm sinh"], "")

    def test_activity_not_backed_by_page_ocr_dropped(self):
        rows = [{"Ngoại khoá_Thời gian": "2022",
                 "Ngoại khoá_Nội dung hoạt động": "Hội thám thảo Sắc thức",
                 "Ngoại khoá_Vai trò/Kết quả": "Thành viên",
                 "_crop_id": "cv_activity_p07"}]
        page_text = {7: "Tham gia chương trình tình nguyện “Sắc thu”"}
        candidate = resolve([], {"QT": [], "GD": [], "NK": rows}, page_text)
        self.assertEqual(candidate.groups["NK"], [])

    def test_activity_backed_by_page_ocr_kept(self):
        rows = [{"Ngoại khoá_Thời gian": "2022",
                 "Ngoại khoá_Nội dung hoạt động": "Tình nguyện Sắc thu",
                 "Ngoại khoá_Vai trò/Kết quả": "Thành viên",
                 "_crop_id": "cv_activity_p07"}]
        page_text = {7: "Tham gia chương trình tình nguyện “Sắc thu”"}
        candidate = resolve([], {"QT": [], "GD": [], "NK": rows}, page_text)
        self.assertEqual(len(candidate.groups["NK"]), 1)

    def test_cv_activity_uses_printed_ocr_verbatim(self):
        page = Page(
            7, 100, 100,
            "THÀNH TÍCH NỔI BẬT\n"
            "• Đạt danh hiệu “Sinh viên 5 tốt” cấp trường 2023-2024\n"
            "HOẠT ĐỘNG NGOẠI KHOÁ\n"
            "• Tham gia chương trình tình nguyện “Sắc thu”\n"
            "• Tham gia hiến máu nhân đạo",
            [], ["cv"])
        rows = printed_cv_activities([page])
        values = [x["Ngoại khoá_Nội dung hoạt động"] for x in rows]
        self.assertTrue(any("Sắc thu" in x for x in values))
        self.assertFalse(any("Sắc thức" in x for x in values))


class ValidateFieldTests(unittest.TestCase):
    """Completeness pass ghi thẳng vào candidate.single, PHẢI qua cùng luật
    validate với packet chính — đã gặp thực tế: model nhét tên bệnh viện vào
    field Phân loại sức khỏe (chỉ nhận I/II/III/IV/V), lọt vì completeness
    pass ban đầu bỏ qua bước validate này."""

    def test_health_classification_rejects_non_roman_value(self):
        from pipeline_v3.vlm import _valid_field
        self.assertEqual(_valid_field(
            "Sức khoẻ_Kết luận/Phân loại",
            "Bệnh viện Đại học Y Dược TP.Hồ Chí Minh"), "")

    def test_health_classification_accepts_roman_value(self):
        from pipeline_v3.vlm import _valid_field
        self.assertEqual(_valid_field("Sức khoẻ_Kết luận/Phân loại", "III"), "III")

    def test_interview_score_rejects_non_numeric(self):
        from pipeline_v3.vlm import _valid_field
        self.assertEqual(_valid_field("Kết quả sơ vấn", "khoảng 200 điểm"), "")
        self.assertEqual(_valid_field("Kết quả sơ vấn", "215"), "215")


class ExcelTests(unittest.TestCase):
    def test_green_completeness_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            template = Path(tmp) / "template.xlsx"
            output = Path(tmp) / "out.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "01_NhapLieu_1Sheet"
            for col, value in enumerate(["STT", "Họ tên", "Bằng cấp chuyên môn"], 1):
                ws.cell(2, col, value)
            wb.save(template)
            candidate = Candidate(
                single={"Họ tên": "Nguyễn A", "Bằng cấp chuyên môn": "Cử nhân Hộ sinh"},
                status={"Họ tên": "white", "Bằng cấp chuyên môn": "green"},
                review={"Bằng cấp chuyên môn": "Đổ thêm qua completeness pass"},
            )
            write([candidate], template, output)
            ws = load_workbook(output)["01_NhapLieu_1Sheet"]
            self.assertEqual(ws["C3"].value, "Cần kiểm tra")
            self.assertIn("Cử nhân Hộ sinh", ws["C3"].comment.text)
            self.assertEqual(ws["C3"].fill.fgColor.rgb, "00C6EFCE")

    def test_yellow_value_and_missing_blank(self):
        with tempfile.TemporaryDirectory() as tmp:
            template = Path(tmp) / "template.xlsx"
            output = Path(tmp) / "out.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "01_NhapLieu_1Sheet"
            for col, value in enumerate(
                    ["STT", "Họ tên", "Ngày sơ vấn", "Năm sinh"], 1):
                ws.cell(2, col, value)
            wb.save(template)
            candidate = Candidate(
                single={"Họ tên": "Nguyễn A", "Ngày sơ vấn": "13/03/2026"},
                status={"Họ tên": "white", "Ngày sơ vấn": "yellow"},
                review={"Ngày sơ vấn": "Chữ số tháng chưa chắc"},
            )
            write([candidate], template, output)
            ws = load_workbook(output)["01_NhapLieu_1Sheet"]
            self.assertEqual(ws["C3"].value, "Cần kiểm tra")
            self.assertIn("13/03/2026", ws["C3"].comment.text)
            self.assertEqual(ws["C3"].fill.fgColor.rgb, "00FFFF00")
            self.assertEqual(ws["D3"].value, "Cần kiểm tra")
            self.assertEqual(ws["D3"].fill.fgColor.rgb, "00FFFF00")


if __name__ == "__main__":
    unittest.main()


class FamilyKeyedSchemaTests(unittest.TestCase):
    """Quan hệ PHẢI lấy từ khoá JSON (nhãn in trên mẫu), không từ model.
    A/B đo được: schema mảng làm cả 2 model gán tên em ruột thành Cha/Mẹ."""

    RESULT = {
        "Cha": None,
        "Mẹ": {"Họ tên": "", "Năm sinh": "1975"},
        "Vợ_Chồng": None,
        "Con": [],
        "Anh_chị_em_ruột": [
            {"Họ tên": "NGUYỄN VÕ TẤN THÀNH", "Năm sinh": "2006",
             "Nghề nghiệp": "Sinh viên - Đại học", "Địa chỉ": "185/45 Gò Dầu"},
            {"Họ tên": "NGUYỄN VÕ THIÊN PHÚ", "Năm sinh": "2015",
             "Nghề nghiệp": "Học sinh - Trường tiểu học", "Địa chỉ": "185/45 Gò Dầu"},
        ],
    }

    def test_empty_blocks_produce_no_rows(self):
        candidate = resolve([], {"QT": [], "NK": [], "GD": observations(
            self.RESULT, "family_p07")[1]["GD"]})
        # Cha=null, Vợ=null, Con=[] -> không hàng nào; Mẹ có năm nhưng KHÔNG
        # có tên -> bị loại bởi luật "hàng người thân phải có họ tên".
        self.assertEqual(len(candidate.groups["GD"]), 2)

    def test_relation_comes_from_json_key(self):
        candidate = resolve([], {"QT": [], "NK": [], "GD": observations(
            self.RESULT, "family_p07")[1]["GD"]})
        relations = {r["Gia đình_Quan hệ"] for r in candidate.groups["GD"]}
        self.assertEqual(relations, {"Anh/chị/em ruột"})
        names = [r["Gia đình_Họ tên"] for r in candidate.groups["GD"]]
        self.assertIn("NGUYỄN VÕ TẤN THÀNH", names)
        self.assertIn("NGUYỄN VÕ THIÊN PHÚ", names)
