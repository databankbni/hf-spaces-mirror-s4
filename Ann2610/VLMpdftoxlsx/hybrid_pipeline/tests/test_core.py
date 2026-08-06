import unittest

from hybrid_pipeline.classifier import classify
from hybrid_pipeline.models import Evidence, PageResult, ReviewItem
from hybrid_pipeline.resolver import resolve


class ClassifierTests(unittest.TestCase):
    def test_assessment_beats_incidental_language_rows(self):
        text = "BẢNG ĐÁNH GIÁ ỨNG VIÊN SƠ TUYỂN\nTOEIC IELTS TOEFL"
        self.assertEqual(classify(text)[0], "danh_gia_so_tuyen")

    def test_checklist_beats_birth_certificate_row(self):
        text = "VỊ TRÍ DỰ TUYỂN\nTHÔNG TIN ỨNG VIÊN\nBản sao giấy khai sinh"
        self.assertEqual(classify(text)[0], "checklist")


class ResolverTests(unittest.TestCase):
    def test_consensus_beats_weak_first_page(self):
        evidence = [
            Evidence("Năm sinh", "2005", 1, "ocr", "assessment", .55),
            Evidence("Năm sinh", "2003", 9, "ocr", "degree", .95),
            Evidence("Năm sinh", "2003", 19, "ocr", "health", .91),
        ]
        candidate, flags = resolve(evidence)
        self.assertEqual(candidate["single"]["Năm sinh"], "2003")
        self.assertTrue(flags)


class SpecialtyTests(unittest.TestCase):
    def _bang_cap(self, text):
        # Bằng cấp/Xếp loại/Vị trí giờ trích ở tầng document (quét cả hồ sơ),
        # không còn per-page -> test qua extract_document.
        from hybrid_pipeline.extractors import extract_document
        ev = extract_document([PageResult(9, "bang_cap", .99, text)])
        out = {}
        for e in ev:  # lấy giá trị conf cao nhất mỗi field
            if e.field not in out:
                out[e.field] = e.value
        return out

    def test_dieu_duong_diploma(self):
        r = self._bang_cap("THE DEGREE OF BACHELOR BẰNG CỬ NHÂN\nNURSING ĐIỀU DƯỠNG")
        self.assertEqual(r.get("Bằng cấp chuyên môn"), "Cử nhân Điều dưỡng")
        self.assertEqual(r.get("Vị trí tuyển dụng"), "Điều dưỡng")

    def test_medical_imaging_diploma(self):
        r = self._bang_cap("BẰNG CỬ NHÂN\nMEDICAL IMAGING TECHNOLOGY KỸ THUẬT HÌNH ẢNH Y HỌC")
        self.assertEqual(r.get("Bằng cấp chuyên môn"), "Cử nhân Kỹ thuật hình ảnh y học")

    def test_gmhs_takes_nganh_not_chuyen_nganh(self):
        # "ngành Điều dưỡng chuyên ngành Gây mê hồi sức" -> bằng là Điều dưỡng,
        # KHÔNG phải "Cử nhân Gây mê hồi sức".
        r = self._bang_cap("hệ chính quy ngành Điều dưỡng\nBằng Cử nhân\n"
                           "Ngành học: Điều dưỡng chuyên ngành Gây mê hồi sức")
        self.assertEqual(r.get("Bằng cấp chuyên môn"), "Cử nhân Điều dưỡng")

    def test_no_false_hosinh_for_dieu_duong(self):
        # Không được gán nhầm "Hộ sinh" khi bằng là Điều dưỡng (bug cũ hardcode).
        r = self._bang_cap("BẰNG CỬ NHÂN NURSING ĐIỀU DƯỠNG")
        self.assertNotIn("Hộ sinh", r.get("Bằng cấp chuyên môn", ""))

    def test_chuyen_nganh_ho_sinh_beats_dieu_duong(self):
        # "Điều dưỡng chuyên ngành Hộ sinh" -> vị trí Hộ sinh (chuyên ngành là
        # 1 ngành khác -> thay thế ngành mẹ).
        from hybrid_pipeline.extractors import detect_position
        from hybrid_pipeline.classifier import normalize
        self.assertEqual(detect_position(normalize("Điều dưỡng chuyên ngành Hộ sinh")),
                         "Hộ sinh")

    def test_gmhs_position_combines_nganh_and_chuyen_nganh(self):
        # "Điều dưỡng chuyên ngành Gây mê hồi sức" -> vị trí ghép cả 2.
        from hybrid_pipeline.extractors import detect_position
        from hybrid_pipeline.classifier import normalize
        self.assertEqual(
            detect_position(normalize("ngành Điều dưỡng chuyên ngành Gây mê hồi sức")),
            "Điều dưỡng Gây mê hồi sức")

    def test_hang_tot_nghiep_label(self):
        # Bằng chính thức dùng "Hạng tốt nghiệp" thay vì "Xếp loại".
        r = self._bang_cap("Degree classification: Very Good Hạng tốt nghiệp: Giỏi")
        self.assertEqual(r.get("Xếp loại tốt nghiệp"), "Giỏi")


class ExtractorTests(unittest.TestCase):
    def _ranks(self, text):
        from hybrid_pipeline.extractors import extract_document
        ev = extract_document([PageResult(9, "bang_cap", .99, text)])
        return [e.value for e in ev if e.field == "Xếp loại tốt nghiệp"]

    def test_xep_loai_tot_nghiep_from_ocr(self):
        # OCR đọc chữ IN "Xếp loại tốt nghiệp: Khá" (kèm nhiễu: dính chữ,
        # backtick) — phải trích đúng "Khá". Quét ở tầng document, mọi trang.
        self.assertIn("Khá", self._ranks(
            "GIẤY CHỨNG NHẬN TỐT NGHIỆP\nXếp loại tốtnghiệp `: Khá\nHình thức đào tạo : Chính quy"))

    def test_xep_loai_maps_gioi_variant(self):
        self.assertIn("Giỏi", self._ranks("Xếp loại tốt nghiệp: Giỏi"))


class VlmFillTests(unittest.TestCase):
    def _page(self, page, doc_type, text):
        return PageResult(page, doc_type, .99, text)

    def test_footer_page_selection_skips_scoring_page(self):
        # Đã gặp thực tế: 2 trang danh_gia — trang 1 là bảng điểm (crop cuối
        # trang dính chữ "chăm sóc" -> VLM đọc sai Khoa dự kiến), chỉ trang 2
        # có khối chữ ký "BAN SƠ TUYỂN". Phải chọn ĐÚNG trang 2.
        from hybrid_pipeline.vlm_fill import select_footer_pages
        pages = [
            self._page(1, "danh_gia_so_tuyen", "NANG LUC THUC HANH CHAM SOC NGUOI BENH"),
            self._page(2, "danh_gia_so_tuyen", "BAN SƠ TUYỂN\nKhoa dự kiến tuyển dụng"),
        ]
        reviews = [
            ReviewItem(1, "footer", "Khoa dự kiến tuyển dụng"),
            ReviewItem(2, "footer", "Khoa dự kiến tuyển dụng"),
            ReviewItem(2, "footer", "Người sơ vấn"),
        ]
        self.assertEqual(select_footer_pages(pages, reviews), [2])

    def test_footer_page_selection_falls_back_when_ocr_missed_anchor(self):
        # OCR đọc sót mỏ neo trên MỌI trang -> không được bỏ trống, phải lùi
        # về thử tất cả trang có review (thà gọi thừa còn hơn mất dữ liệu).
        from hybrid_pipeline.vlm_fill import select_footer_pages
        pages = [self._page(2, "danh_gia_so_tuyen", "chữ mờ OCR không đọc được mỏ neo")]
        reviews = [ReviewItem(2, "footer", "Khoa dự kiến tuyển dụng")]
        self.assertEqual(select_footer_pages(pages, reviews), [2])

    def test_fill_single_does_not_overwrite_real_ocr_value(self):
        from hybrid_pipeline.vlm_fill import _fill_single
        single = {"Người sơ vấn": "Đã có từ OCR"}
        stats = {"filled": [], "vlm_evidence": []}
        _fill_single(single, "Người sơ vấn", "Giá trị VLM khác", 2, stats)
        self.assertEqual(single["Người sơ vấn"], "Đã có từ OCR")
        self.assertEqual(stats["filled"], [])

    def test_fill_single_upgrades_can_kiem_tra_and_skips_empty(self):
        from hybrid_pipeline.vlm_fill import _fill_single
        single = {"Khoa dự kiến tuyển dụng": "Cần kiểm tra"}
        stats = {"filled": [], "vlm_evidence": []}
        _fill_single(single, "Khoa dự kiến tuyển dụng", "Gây mê - Hồi sức", 2, stats)
        self.assertEqual(single["Khoa dự kiến tuyển dụng"], "Gây mê - Hồi sức")
        # giá trị rỗng / "Cần kiểm tra" không được ghi đè giá trị thật
        _fill_single(single, "Khoa dự kiến tuyển dụng", "Cần kiểm tra", 3, stats)
        _fill_single(single, "Khoa dự kiến tuyển dụng", "", 3, stats)
        self.assertEqual(single["Khoa dự kiến tuyển dụng"], "Gây mê - Hồi sức")


if __name__ == "__main__":
    unittest.main()
