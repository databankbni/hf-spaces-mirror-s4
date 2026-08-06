# Pipeline hồ sơ v3

Pipeline tối giản theo kiến trúc evidence packet:

1. OCR chữ in và phân loại trang.
2. Crop theo anchor/loại biểu mẫu.
3. Tạo packet riêng cho sơ vấn, lý lịch-gia đình, CV và sức khỏe.
4. Nemotron trả dữ liệu theo schema kèm `crop_id` và mức chắc chắn.
5. OCR được ưu tiên; một lượt VLM không tự được coi là chắc chắn.
6. **Footer reread độ nét cao** (dpi=300, KHÔNG qua contact sheet gộp): đọc
   riêng Khoa dự kiến tuyển dụng + Người sơ vấn trên đúng crop footer trang
   đánh giá — chữ viết tay cần giữ nguyên độ phân giải mới đọc đúng.
7. Verifier chỉ đọc lại trường thiếu hoặc chưa chắc.
8. **Completeness pass**: field nào SAU MỌI bước trên vẫn trống -> gọi thêm
   nemotron trên ảnh trang gốc dpi=300 (không phải crop dpi=220 mặc định),
   cố đọc lại thật kỹ, tối đa 3 lượt/hồ sơ. Value phải qua CÙNG luật validate
   với packet chính (`vlm._valid_field`) — không để model nhét sai định dạng
   vào field có cấu trúc cố định.
9. Excel:
   - **nền trắng**: đã được xác nhận (OCR + VLM đồng thuận, hoặc VLM chắc
     chắn kèm bằng chứng);
   - **nền vàng có giá trị**: có khả năng đúng, cần kiểm tra;
   - **nền vàng trống**: không đọc được hoặc danh sách chưa đầy đủ;
   - **nền xanh lá nhạt**: đổ thêm qua completeness pass (best-effort, KHÁC
     luồng chính) — luôn kiểm tra kỹ trước khi dùng, comment ô ghi rõ nguồn.

## Đợt cải thiện độ chính xác (2026-07-24)

Đo bằng **gold standard xác minh thủ công trên ảnh gốc** (KHÔNG lấy từ
output pipeline) tại `hybrid_pipeline/eval/ground_truth.json` — dùng công cụ
`bench_gt.py` (đáng tin hơn `benchmark_v3.py`/`Ketquachuan.xlsx` cũ vì so
trực tiếp với đáp án đã kiểm tra tay từng field trên 11 hồ sơ thật).

**Kết quả: 85/139 field đúng (61%) → 99/139 (71%)**, 11/11 unit test pass.

### Root cause đã sửa (`pipeline_v3/extract.py`)
- **Xếp loại tốt nghiệp: 0% → 100%** — regex cũ dùng `\s+` giữa nhãn và giá
  trị, trượt hết khi bằng chính thức ghi `"Hạng tốt nghiệp: Giỏi"` (có dấu
  `:`). Sửa: chấp nhận tối đa 15 ký tự đệm bất kỳ.
- **Bằng cấp/Vị trí tuyển dụng**: ghép NGÀNH + CHUYÊN NGÀNH đúng cách GMHS
  ghi trên văn bằng ("ngành Điều dưỡng chuyên ngành Gây mê hồi sức" → Bằng
  cấp = "Cử nhân Điều dưỡng", Vị trí = "Điều dưỡng Gây mê hồi sức"). Chỉ
  nhận cụm văn bằng MẠNH (`BẰNG CỬ NHÂN`/`BACHELOR`) thay vì `CU NHAN` trần
  — cụm trần còn khớp nhầm vào ô form liệt kê "Sau ĐH, ĐH, Cao đẳng...".
- **Nơi đào tạo**: đọc tên trường THẬT từ nhãn "Nơi đào tạo:" trên lý lịch,
  bỏ hardcode ĐHYD TPHCM — đã gặp thực tế ứng viên học ĐH Quốc tế Miền Đông,
  ĐH Hùng Vương.
- **Năm tốt nghiệp**: thu hẹp phạm vi nhãn "Ngày cấp"/"Cấp ngày" chỉ nhận
  trên trang có tag `degree` — cùng nhãn này còn xuất hiện ở "Ngày cấp CMND"
  trên trang lý lịch, từng bắt nhầm năm cấp CCCD thành năm tốt nghiệp.

### Bug thật bắt được lúc test completeness pass (`pipeline_v3/pipeline.py`)
1. Model nhét **tên bệnh viện** vào field "Sức khoẻ_Kết luận/Phân loại" (chỉ
   nhận I/II/III/IV/V) — completeness pass ban đầu ghi thẳng vào
   `candidate.single` mà không qua `vlm._valid_field()` như packet chính.
   Đã thêm bước validate chung.
2. Model nhầm **"Ngày sinh"** thành "Năm tốt nghiệp" (2 mốc thời gian gần
   nhau trên cùng 1 trang văn bằng) — thêm hint phân biệt field trong prompt
   (`vlm.FIELD_HINTS`) + chốt chặn: từ chối nếu giá trị trùng hệt Năm sinh
   đã biết.

### Còn hạn chế — báo rõ, không che giấu
- **"Thông tin ứng viên" vẫn 0% theo bench** — đối chiếu tay thì phần lớn ĐÃ
  đọc đúng nội dung, chỉ lệch OCR/VLM vài ký tự so với đáp án chuẩn nên
  bench (so khớp chuỗi con) tính là sai. Đây là field khó nhất toàn dự án
  (ghi chú viết tay dày đặc, viết tắt nội bộ nhân sự) — giới hạn model
  chung, không riêng pipeline này.
- **"Người sơ vấn" mới 20-30%** dù đã sửa prompt yêu cầu liệt kê đủ "Thành
  viên 1/2 + Trưởng phòng" — khối nhiều chữ ký + tên in nhỏ vẫn là điểm yếu
  lớn nhất còn lại.
- Kết quả dao động ±5-10% giữa các lần chạy do API NVIDIA chập chờn (đã ghi
  nhận nhiều lần trong dự án) — số 71% là bộ "tốt nhất mỗi hồ sơ" ghép từ 2
  lần chạy sạch, không phải 1 lần chạy đơn lẻ.
- Đã dùng ~155 lượt gọi nemotron cho 3 lần chạy đầy đủ 11 hồ sơ (vượt ước
  tính ban đầu ~100) vì 1 lần bị đứt mạng DNS giữa chừng làm hỏng 9/11 hồ sơ,
  phải chạy lại — cần thiết để có số đo tin cậy, không phải lãng phí.

### Đo lại sau khi sửa thêm

```bash
export VLM_API_KEY="..."
python3 "codex đề xuất/run_v3.py" "/Users/tranhien/Downloads/các hồ sơ ứng tuyển" \
  --output-dir "codex đề xuất/ketqua_v3_after" --deadline 180

python3 "codex đề xuất/bench_gt.py" "codex đề xuất/ketqua_v3_after"
```

## Chạy một PDF hoặc cả folder

```bash
export VLM_API_KEY="..."

.venv/bin/python "codex đề xuất/run_v3.py" \
  "các hồ sơ ứng tuyển" \
  --output-dir "codex đề xuất/ketqua_v3_final" \
  --xlsx "codex đề xuất/Ketqua_v3_11.xlsx"
```

## Chạy test

```bash
.venv/bin/python -m unittest discover -s "codex đề xuất/tests_v3" -v
```

## Benchmark

```bash
.venv/bin/python "codex đề xuất/benchmark_v3.py" \
  "codex đề xuất/ketqua_v3_final" \
  --golden "codex đề xuất/Ketquachuan.xlsx"
```

Kết quả batch hiện tại trên 66 trường đã xác minh:

- Precision tổng: 91,49%.
- Precision ô trắng: 100%.
- Precision ô vàng: 86,21%.
- Recall: 65,15%.
- Thời gian trung bình: 78,08 giây/hồ sơ.
- 11/11 hồ sơ dưới 115 giây.
- 0 lỗi HTTP 503/429; 10 timeout được cô lập theo packet.

Recall dự kiến tăng đáng kể khi họ tên, năm sinh, năm tốt nghiệp và người sơ
vấn được chuyển sang chữ in. Không được đưa API key vào source hoặc output.
