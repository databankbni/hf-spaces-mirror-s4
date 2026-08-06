# Hybrid PDF pipeline (thử nghiệm)

Pipeline độc lập để thử hướng **OCR/rule trước, VLM chỉ fallback**. Thư mục
này không thay đổi pipeline production trong `dossier_pipeline_v2/`.

## Yêu cầu

- Python 3.11+
- Tesseract có language pack `vie` và `eng`
- Các package Python đã có trong `webapp/requirements.txt`: `pymupdf`,
  `pillow`, `openpyxl`

macOS:

```bash
brew install tesseract tesseract-lang
```

## Chạy

Từ thư mục gốc repository:

```bash
source .venv/bin/activate
python -m hybrid_pipeline.cli "/path/to/hoso.pdf" --output-dir output_hybrid
```

Kết quả:

- `candidate.json`: dữ liệu tương thích với writer hiện tại (`single/QT/GD/NK/flags`).
- `evidence.json`: mọi bằng chứng, trang nguồn, phương pháp và confidence.
- `pages.json`: loại trang, anchor và OCR text của từng trang.
- `review.json`: trường/crop cần người kiểm tra hoặc VLM fallback.
- `KetQua.xlsx`: chỉ sinh khi thêm `--template`.

```bash
python -m hybrid_pipeline.cli input.pdf \
  --output-dir output_hybrid \
  --template webapp/template/Template.xlsx
```

Tuỳ chọn hữu ích:

```bash
# OCR nhanh hơn để thử classifier
python -m hybrid_pipeline.cli input.pdf --dpi 150 --output-dir output_hybrid

# Chỉ xử lý một số trang (đánh số từ 1)
python -m hybrid_pipeline.cli input.pdf --pages 1-3,6-9,23 --output-dir output_hybrid

# In log chi tiết
python -m hybrid_pipeline.cli input.pdf --verbose --output-dir output_hybrid
```

## Tầng VLM fallback (`--use-vlm`)

Mặc định pipeline chạy **OCR/rule thuần, 0 lượt gọi VLM**. Thêm `--use-vlm` để
gọi VLM lấp đúng phần OCR bó tay:

```bash
VLM_API_KEY=nvapi-... python -m hybrid_pipeline.cli input.pdf \
  --use-vlm --output-dir output_hybrid --template webapp/template/Template.xlsx
```

- **Chỉ gọi VLM cho phần viết tay + bảng lặp** OCR không đọc nổi:
  - Khoa dự kiến tuyển dụng, Người sơ vấn (crop footer chống nhiễu "chăm sóc");
  - Kết quả sơ vấn (số khoanh tay), Ngày sơ vấn (ngày viết tay) — full-page
    trên trang danh_gia vì OCR không đọc nổi;
  - Thông tin ứng viên (khung ghi chú viết tay — khó nhất, best-effort);
  - 3 bảng Quá trình/Gia đình (call_vlm cả trang ly_lich) + Ngoại khoá
    (prompt CV riêng vì model hay classify nhầm trang CV thiết kế).

  Một hồ sơ 24 trang chỉ còn **~5 lượt VLM** thay vì ~24-30 như pipeline cũ →
  ít chạm lỗi 503/429/timeout hơn hẳn. Còn Xếp loại tốt nghiệp, Bằng cấp, Nơi
  đào tạo, Vi tính, mục IV.KẾT LUẬN sức khỏe... là chữ IN → OCR/rule lo, 0 VLM.
- **Model mặc định `nvidia/nemotron-nano-12b-v2-vl`** (env `HYBRID_VLM_MODEL`
  hoặc cờ `--vlm-model` để đổi). Chọn bằng test thực tế trên đúng crop khó
  nhất: đọc đúng "Khoa dự kiến tuyển dụng" (mà các model khác đọc nhầm thành
  "chăm sóc"), 5-7s/lượt, 0 lỗi — trong khi bản reasoning
  `nemotron-3-nano-omni` timeout 277s/lượt và 503 liên tục ở đúng crop này.
- **Không bao giờ tắc hoàn toàn**: nếu VLM lỗi (503/timeout/JSON hỏng), field
  đó ở lại `review.json`, pipeline vẫn trả toàn bộ kết quả OCR. Chạy không đặt
  `VLM_API_KEY` (hoặc bỏ `--use-vlm`) vẫn ra kết quả OCR bình thường.
- **Định vị trang bằng OCR trước khi gọi VLM**: 1 hồ sơ có thể có nhiều trang
  `danh_gia_so_tuyen` (trang bảng điểm + trang có chữ ký). Chỉ gọi footer
  reread trên trang có mỏ neo OCR `BAN SƠ TUYỂN` (khối chữ ký thật) — tránh
  gọi nhầm trang bảng điểm rồi khóa phải đáp án "chăm sóc" sai.

## Phạm vi bản thử nghiệm

Bản đầu ưu tiên phần chắc chắn và dễ kiểm chứng:

- phân loại trang bằng anchor OCR;
- bỏ các trang không liên quan;
- trích họ tên/ngày sinh từ nhiều nguồn;
- trích bằng cấp, nơi đào tạo, năm tốt nghiệp;
- nhận diện chứng chỉ CNTT cơ bản/nâng cao;
- trích mục `IV. KẾT LUẬN` sức khỏe;
- hợp nhất bằng evidence/confidence thay vì khoá giá trị đầu tiên;
- đưa trường chưa chắc vào `review.json`, `--use-vlm` sẽ lấp bằng VLM.

Checkbox và một số rule (bằng cấp, vị trí) hiện còn hardcode theo hồ sơ mẫu
đầu tiên — cần thêm PDF mẫu khác để tổng quát hoá, thay vì rule cứng dựa trên
duy nhất một hồ sơ.
