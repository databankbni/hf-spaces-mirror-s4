---
title: Trich Xuat Ho So Ung Tuyen
emoji: 📄
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Trích xuất hồ sơ ứng tuyển (PDF) → Excel

Bệnh viện Đại học Y Dược TPHCM tuyển dụng — pipeline đọc PDF scan hồ sơ ứng
viên (20–30 trang/hồ sơ, có chữ viết tay) bằng VLM (Vision-Language Model),
điền vào `Template.xlsx`. Có web app cho nhiều người dùng upload/xử lý/tải
kết quả.

> Khối YAML ở đầu file này là bắt buộc để Hugging Face Spaces nhận diện
> cấu hình (SDK Docker, cổng 7860) — xem mục "Deploy lên Hugging Face
> Spaces" bên dưới. Không ảnh hưởng gì khi đọc README bình thường trên
> GitHub/editor.

## Cấu trúc thư mục

```
3.PDFtoxlsx/
├── dossier_pipeline_v2/
│   ├── vlm_pipeline.py   # Lõi xử lý: PDF -> VLM (phân loại + trích xuất
│   │                     # gộp 1 lượt gọi/trang) -> CandidateRecord.
│   │                     # Có RateLimiter dùng chung chống lỗi 429.
│   └── writer.py         # Ghi CandidateRecord vào bản sao Template.xlsx
│                         # (đọc tên cột động từ hàng tiêu đề, không hard-code).
│                         # Mỗi ứng viên 1 dòng; 3 khối lặp (Quá trình/Gia
│                         # đình/Ngoại khoá) gộp thành text nhiều dòng trong
│                         # đúng 1 ô "Tóm tắt...".
├── webapp/
│   ├── app.py             # FastAPI: upload, hàng đợi xử lý (tối đa 2 PDF
│   │                      # song song), xem/sửa trước khi xuất Excel, tải
│   │                      # về, xoá dữ liệu. KHÔNG có đăng nhập — job_id
│   │                      # ngẫu nhiên đóng vai trò link bí mật.
│   ├── static/index.html   # Giao diện chính (upload + review/edit + tải).
│   ├── template/Template.xlsx  # Template dùng chung cho mọi job.
│   ├── Dockerfile
│   ├── requirements.txt
│   └── run_dev.sh          # Script chạy dev cục bộ.
├── deploy/
│   ├── docker-compose.yml  # app + Caddy (HTTPS tự động), volume bền vững.
│   ├── Caddyfile
│   └── .env.example
└── .claude/launch.json     # Cấu hình chạy dev qua Claude Code preview.
```

## Cách hoạt động (vlm_pipeline.py)

Mỗi trang PDF được gửi **1 lượt gọi VLM duy nhất**, model tự:
1. Xác định loại trang (`doc_type`) trong 1 danh sách cố định (đánh giá sơ
   tuyển, checklist, lý lịch, bằng cấp, chứng chỉ ngoại ngữ/tin học, CV, khám
   sức khỏe, hoặc "khác").
2. Nếu loại trang cần trích xuất, trả luôn dữ liệu JSON theo đúng schema của
   loại đó trong CÙNG lượt gọi (không qua tesseract classify riêng như bản
   cũ đã bỏ).

**Chống bịa**: prompt yêu cầu model trả chuỗi `"Cần kiểm tra"` cho field
không chắc chắn/khó đọc thay vì đoán — hiển thị trực tiếp cho người duyệt
thấy (tô vàng trên web app) thay vì âm thầm sai hoặc bỏ trống.

**Đối chiếu chéo**: `Họ tên`/`Năm sinh` xuất hiện trên nhiều trang — nếu
trang sau đọc ra giá trị khác trang trước, ghi vào `flags` (không tự ý ghi
đè), hiển thị cảnh báo trên web app.

**Trường ổn định hơn khi hỏi gián tiếp**: một số field (VD "Vị trí tuyển
dụng") không hỏi thẳng model — bắt model chép nguyên văn dòng tiêu đề rồi
tách bằng luật Python tất định, đáng tin cậy hơn nhiều so với để model tự
phán đoán (đã kiểm chứng qua nhiều vòng test thực tế).

## Chạy dev cục bộ

```bash
cd webapp
python3 -m venv .venv && source .venv/bin/activate   # hoặc dùng venv có sẵn
pip install -r requirements.txt
VLM_API_KEY=nvapi-... uvicorn app:app --reload --port 8000
```

Truy cập `http://127.0.0.1:8000`.

## Chính sách kết quả nghiêm ngặt (pipeline V4)

- Giá trị nền trắng chỉ được xuất khi có bằng chứng/đồng thuận đủ mạnh.
- Giá trị VLM một nguồn, completeness best-effort và các nhóm lặp chưa được
  xác minh độc lập không được ghi như dữ liệu thật: Excel ghi
  `Cần kiểm tra`, tô vàng và lưu gợi ý máy trong comment.
- Ô không đọc được cũng ghi `Cần kiểm tra`, không để trống và không đoán.
- Ngoại khoá CV chữ in lấy nguyên văn từ OCR; không gọi VLM diễn giải lại.
- VLM timeout/429/503 được retry một lần trong deadline hồ sơ.
- `MAX_PDF_WORKERS=1` trên Hugging Face để các PDF không tranh quota/deadline.

Batch 11 hồ sơ ngày 2026-07-27:

- 11/11 hồ sơ hoàn tất, 0 packet bị mất.
- 90 lượt gọi; 1 timeout được retry thành công.
- Trung bình 128,9 giây/hồ sơ; cao nhất 287 giây, dưới deadline 420 giây.
- 57/57 trường trạng thái trắng khớp ground truth kiểm tra từ PDF
  (precision trắng 100%).
- Toàn bộ gợi ý đã điền: precision 83,46%, recall 73,61%; vì vậy gợi ý vàng
  bắt buộc review và không được coi là dữ liệu chính thức.
- File strict có 0 ô dữ liệu trống; các ô chưa chắc ghi `Cần kiểm tra`.

Evaluator:

```bash
.venv/bin/python "codex đề xuất/evaluate_ground_truth.py" \
  "codex đề xuất/ketqua_v4_strict" \
  --ground-truth hybrid_pipeline/eval/ground_truth.json
```

## Biến môi trường

| Biến | Bắt buộc | Mặc định | Ghi chú |
|---|---|---|---|
| `VLM_API_KEY` | có | — | API key NVIDIA NIM |
| `VLM_MODEL` | không | `nvidia/nemotron-nano-12b-v2-vl` | model VLM dùng cho vùng khó |
| `VLM_FALLBACK_MODEL` | không | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | model dự phòng khi model chính không phản hồi — để rỗng để tắt hẳn (xem mục "Model dự phòng tự động") |
| `VLM_MAX_CONCURRENT` | không | `3` | số lượt gọi VLM đồng thời tối đa (đo thực tế: >~4-10 đồng thời hay dính lỗi 429) |
| `VLM_MIN_INTERVAL_SEC` | không | `0.5` | giãn cách tối thiểu giữa các lượt gọi (~2 req/s) |
| `VLM_RETRIES` | không | `1` | retry packet khi timeout/lỗi tạm thời |
| `PV3_DEADLINE_SEC` | không | `420` | ngân sách tối đa mỗi hồ sơ |
| `PV3_COMPLETENESS` | không | `0` | để `0` trong strict mode, tránh best-effort bị coi là dữ liệu |
| `MAX_PDF_WORKERS` | không | `1` | số PDF xử lý đồng thời trong 1 job |
| `JOBS_DIR` | không | `./jobs` | nơi lưu PDF upload + Excel tạm |
| `TEMPLATE_PATH` | không | `./template/Template.xlsx` | Template dùng chung |

## Deploy lên Hugging Face Spaces (đơn giản, free)

1. Vào [huggingface.co/new-space](https://huggingface.co/new-space) → chọn
   SDK **Docker** → tạo Space.
2. Push code lên git remote của Space đó (HF cho lệnh git cụ thể ngay trang
   Space sau khi tạo — dạng `git remote add hf https://huggingface.co/spaces/<user>/<space> && git push hf main`).
   Dockerfile ở **gốc repo** (`Dockerfile`, khác với `webapp/Dockerfile`
   dùng cho Oracle/VPS) — HF tự nhận diện, không cần cấu hình thêm.
3. Vào Space → Settings → **Repository secrets**, thêm `VLM_API_KEY` = key
   NVIDIA NIM.
4. Space tự build & chạy, có sẵn URL dạng `https://<user>-<space>.hf.space`
   kèm HTTPS, không cần tự cấu hình domain/Caddy như Oracle Cloud.

**Đánh đổi so với Oracle Cloud** (đọc kỹ trước khi chọn hướng này):
- **Gói free bị ngủ sau ~48h không ai truy cập** — người dùng đầu tiên sau
  đó phải đợi Space khởi động lại (vài chục giây). Không có giới hạn thời
  gian xử lý mỗi request như Vercel (khác hẳn Vercel — đây là container
  chạy liên tục, không phải serverless), nên xử lý PDF ~100s vẫn chạy bình
  thường một khi Space đã thức.
- **Không có ổ đĩa bền ở gói free** — thư mục job (PDF/Excel tạm) bị xoá mỗi
  lần Space khởi động lại; đây vốn đã khớp thiết kế "xoá sau khi tải về" nên
  không phải vấn đề, TRỪ trường hợp Space ngủ/deploy lại đúng lúc có job
  đang xử lý dở (job đó mất, người dùng upload lại).
- **KHÔNG có đăng nhập** — job_id (chuỗi ngẫu nhiên trong URL) là thứ duy
  nhất bảo vệ dữ liệu 1 lượt xử lý. Kết hợp với **Space mặc định công khai**
  (ai có URL Space gốc đều vào được trang upload) — nên đặt Space ở chế độ
  **private** trong Settings nếu dữ liệu ứng viên nhạy cảm, vì hiện KHÔNG có
  lớp xác thực nào chặn người lạ tự upload/xem job của người khác nếu đoán
  được job_id (khó đoán nhưng không phải không thể).

## Deploy production (Oracle Cloud / VPS — luôn thức, không sleep)

Xem [`deploy/`](deploy/) — `docker-compose.yml` chạy app + Caddy (tự động
HTTPS qua Let's Encrypt, cần tên miền thật trỏ vào server, VD subdomain free
từ [duckdns.org](https://www.duckdns.org)).

```bash
cd deploy
cp .env.example .env   # điền VLM_API_KEY
# sửa Caddyfile: thay your-domain.example.com bằng domain thật
docker compose up -d --build
```

**QUAN TRỌNG**: `webapp/app.py` phải chạy **đúng 1 uvicorn worker process**
— `RateLimiter` (chống 429) trong `vlm_pipeline.py` lưu trong bộ nhớ process,
chạy nhiều worker sẽ làm mất tác dụng rate limit.

**KHÔNG có đăng nhập** (xem mục Hugging Face phía trên) — nếu deploy công
khai trên Oracle Cloud/VPS, cân nhắc thêm xác thực ở tầng reverse proxy
(Caddy hỗ trợ `basicauth`) nếu dữ liệu ứng viên cần bảo vệ kỹ hơn job_id
ngẫu nhiên trong URL.

Hạ tầng khuyến nghị: **Oracle Cloud Always Free** (VM luôn bật 24/7, miễn
phí vĩnh viễn) — xem lý do chọn ở mục "Quyết định & lý do" bên dưới.

---

## Quyết định & lý do (context tính đến 2026-07-02)

Ghi lại để không phải giải thích lại từ đầu trong các phiên làm việc sau.

### Model VLM
- `qwen/qwen3.5-397b-a17b` qua NVIDIA NIM: **xác nhận KHÔNG dùng được** —
  timeout hoàn toàn (kể cả streaming, kể cả 2 API key khác nhau, tới 240s).
  Không phải cold-start chậm — server không xử lý request.
- `meta/llama-4-maverick-17b-128e-instruct` (cùng endpoint NIM): **đang
  dùng chính thức** — đọc tốt tiếng Việt viết tay, ~3s/lượt ảnh, đã test
  nhiều hồ sơ thật.

### Kiến trúc pipeline
- Bản đầu dùng tesseract (từ khóa) phân loại trang + nemotron trích xuất
  riêng (2 tầng, chỉ gọi VLM cho trang cần) — **đã bỏ hoàn toàn**, thay bằng
  `vlm_pipeline.py` gộp phân loại + trích xuất vào 1 lượt gọi/trang (gọi VLM
  cho MỌI trang, đổi lấy độ chính xác/độ bền cao hơn trước layout lạ).
- Đã xoá: `page_classifier_v1/` (bản v1 cũ), `classify.py`, `extract.py`,
  `preprocess.py` (bản tesseract), `run_classify.py`, `quick_test.py`,
  `PLAN_VLM_CLASSIFY.md` (kế hoạch đã thực thi xong).
- Không xuất ảnh trang ra đĩa nữa (bản đầu có xuất để debug, đã bỏ khi ghép
  vào web app) — chạy thẳng PDF → dữ liệu trong bộ nhớ → Excel.

### Các lỗi đã phát hiện & sửa (so ảnh gốc, không chỉ đọc code)
- **Người sơ vấn** thiếu người ký trong khối "Ban Sơ Tuyển" (model dừng ở
  đúng 2 nhãn "Thành viên 1/2" in sẵn dù có thể nhiều người ký hơn) → sửa
  hint: đọc HẾT mọi chữ ký trong khối, không giới hạn theo số nhãn in sẵn.
- **Ngày sơ vấn** hay bịa năm (nguồn cũ: "LỊCH SƠ VẤN" trên checklist, chữ
  viết tay kiểu "13g30 T4 09/7" không có năm) → đổi nguồn sang ngày ký in ở
  trang đánh giá sơ tuyển cạnh chữ ký Trưởng Phòng (có năm rõ ràng).
- **Họ tên** bị gán nhầm tên người ký (VD lấy tên thành viên hội đồng thay
  vì tên ứng viên) → sửa hint chỉ lấy khi có nhãn "Họ tên" ứng viên rõ ràng,
  tuyệt đối không lấy tên trong khối chữ ký.
- **Ngoại khoá (NK)** thiếu nhiều mục dù CV ghi rõ (model tóm tắt gộp thay
  vì liệt kê từng gạch đầu dòng) → sửa hint liệt kê đầy đủ từng mục riêng lẻ.
- **Khám sức khỏe** bị gắn nhãn "kết luận" cho cả 4-5 trang của tờ khám (chỉ
  1 trang có mục thật) → field bị trang sai trả lời trước và khoá mất giá
  trị đúng → sửa: mô tả doc_type chỉ khớp đúng trang có in "IV. KẾT LUẬN",
  chỉ đọc nội dung từ dòng đó trở xuống.
- **"Thông tin ứng viên"** (ghi chú viết tay, nhiều viết tắt) đọc sai nhiều
  → thêm: (1) crop riêng vùng này gửi lượt gọi API riêng ở độ phân giải cao
  hơn hẳn thay vì dùng ảnh cả trang đã nén, (2) bảng từ viết tắt thường gặp
  (GMHS, DVCSNB, ĐD, CNTT...) để model nhận đúng từ thay vì đoán ký tự.
- **"Khoa dự kiến tuyển dụng"** đọc sai (VD ảnh gốc ghi "Khám bệnh", model
  trả "chăm sóc") — nguyên nhân kép: (1) trang có chữ "chăm sóc" lặp lại rất
  nhiều lần trong bảng chấm điểm phía trên cùng trang, dễ gây nhiễu khi gặp
  chữ viết tay khó ở dòng này; (2) quan trọng hơn — lượt sửa đầu tiên (crop
  riêng vùng dưới trang) vẫn dùng chung `long_edge=1600` với "Thông tin ứng
  viên", trong khi crop này gần bằng bề rộng cả trang (~2475px ở 300 DPI) →
  bị resize xuống gần như KHÔNG tăng độ phân giải hiệu dụng so với ảnh cả
  trang, vẫn đọc sai (ra "Chăm lệnh" ở lần thử thứ 2). Sửa dứt điểm bằng
  cách đặt `long_edge` cao hơn hẳn kích thước crop thật (`KHOA_LONG_EDGE=3000`)
  để không bị resize, giữ đúng độ nét gốc — đọc đúng "Khám bệnh" sau khi sửa.
  **Bài học chung**: khi thêm crop-riêng-độ-phân-giải-cao cho 1 field, phải
  kiểm tra kích thước crop thật so với `long_edge` đang dùng — crop gần bằng
  kích thước gốc mà vẫn resize xuống cùng ngưỡng với 1 crop nhỏ hơn nhiều
  (như "Thông tin ứng viên") thì gần như không có tác dụng.
- **Lỗi parse JSON "Extra data"** xảy ra thật (không phải giả định) trên
  trang khám sức khỏe có nội dung dài — model thỉnh thoảng trả JSON hợp lệ
  nhưng THỪA 1 dấu `}` ở cuối (đếm nhầm độ sâu ngoặc khi sinh nội dung dài
  nhiều mục). `_extract_json()` cũ (json.loads thẳng, rồi fallback cắt theo
  `rfind("}")`) không xử lý được vì dấu `}` thừa đó chính là dấu cuối cùng
  trong chuỗi. Sửa bằng `json.JSONDecoder().raw_decode()` — parse đúng 1 JSON
  value đầu tiên, tự động bỏ qua rác thừa phía sau, đúng chuẩn cho lỗi này.
- **"Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị" gần như trống trên nhiều hồ sơ**
  (báo cáo từ batch 8 hồ sơ thật chạy trên HF). Nghi ngờ ban đầu (của người
  dùng): do prompt giới hạn "chỉ đọc từ mục IV. KẾT LUẬN" khiến trang tiếp
  theo (chứa danh sách bệnh tật, không lặp lại tiêu đề "IV. KẾT LUẬN") bị
  phân loại nhầm thành "khac" và mất dữ liệu. **Đã kiểm tra bằng dữ liệu
  thật — KHÔNG PHẢI nguyên nhân chính**: trang chứa bệnh tật vẫn được phân
  loại ĐÚNG là `kham_suc_khoe_ket_luan`. Nguyên nhân THẬT là 1 lỗi parse JSON
  khác, nghiêm trọng hơn: model tự escape ký tự tiếng Việt thành `\uXXXX`
  nhưng thỉnh thoảng gõ sai 1 ký tự hex (VD `\u00em` thay vì `ê`/"ê"),
  làm cả `json.loads` lẫn `raw_decode` crash ngay tại đó → MẤT SẠCH dữ liệu
  cả trang (không chỉ riêng field bệnh lý). Sửa 2 lớp:
  1. Prompt: dặn model viết TRỰC TIẾP ký tự Unicode có dấu, không tự escape
     `\uXXXX` (`JSON_OUTPUT_RULE`, áp dụng cho cả 3 system prompt trong file).
  2. Phòng thủ trong `_extract_json()`: dò `\u` KHÔNG theo sau bởi đúng 4 ký
     tự hex, tự escape lại dấu `\` để JSON coi là text thường thay vì crash
     (`_BAD_U_ESCAPE_RE`) — chấp nhận 1 từ hiển thị hơi lỗi (VD còn sót
     "Vi\\u00em" thay vì "Viêm") còn hơn mất sạch cả đoạn văn bản dài.
  Đã verify lại bằng 2 hồ sơ thật từng bị lỗi (Đặng Thái Ngọc, Nguyễn Ngọc
  Hân) — cả 2 đều lấy đủ nội dung bệnh tật/tư vấn sau khi sửa, 0 lỗi trang.
- **"Người sơ vấn"** cùng vấn đề như "Khoa dự kiến tuyển dụng" (chữ ký khó
  đọc trên ảnh cả trang đã nén) → gộp chung 1 lượt gọi crop-độ-phân-giải-gốc
  đọc CẢ 2 field cùng lúc (`reread_danh_gia_footer()`, thay cho
  `reread_khoa_du_kien()` cũ) — cả 2 field đều nằm trong cùng vùng cuối
  trang nên không cần 2 lượt gọi riêng. Test thật (Trần Thị Ngọc Lợi): từ 2-4
  tên trước đây lên đủ 6 người ký (5 Ban Sơ Tuyển + 1 Trưởng Phòng).
- **Cờ "Họ tên lệch" xuất hiện quá nhiều**, đa phần là nhiễu chính tả (đọc
  chữ viết tay ở nhiều trang, không phải lỗi thật) hơn là cảnh báo hữu ích →
  bỏ "Họ tên" khỏi `CROSS_CHECK_FIELDS` theo yêu cầu người dùng (giữ lại
  "Năm sinh"). Giờ "Họ tên" khoá theo giá trị ĐẦU TIÊN đọc được (luôn từ
  trang 1, có nhãn rõ ràng) và KHÔNG hỏi lại ở các trang sau nữa.
- **"Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị" trả "Cần kiểm tra" dù trang thật
  có đầy đủ nội dung** (báo cáo với hồ sơ Nguyễn Đức Minh Nhiên, sau khi đã
  sửa lỗi phân loại quá rộng tay trước đó). Nguyên nhân THẬT (đã kiểm tra
  bằng ảnh gốc): trang "Câu hỏi khác" (không phải trang kết luận, chỉ hỏi
  "đang điều trị bệnh gì") vẫn thỉnh thoảng bị model gắn nhầm nhãn
  `kham_suc_khoe_ket_luan` (model phân loại không hoàn hảo 100% dù đã mô tả
  rõ) và trả "Cần kiểm tra" cho field này — vì được xử lý TRƯỚC trang kết
  luận thật (thứ tự trang trong file), "Cần kiểm tra" bị KHOÁ LẠI vĩnh viễn,
  chặn mất câu trả lời đúng từ trang thật đến sau. **Sửa gốc cơ chế khoá**
  (`CandidateRecord.apply_single`/`still_needs`): "Cần kiểm tra" không còn
  được coi là câu trả lời cuối — 1 trang sau có câu trả lời THẬT (khác "Cần
  kiểm tra") vẫn được phép ghi đè lên, nhưng chiều ngược lại thì KHÔNG (câu
  trả lời thật không bao giờ bị hạ cấp thành "Cần kiểm tra"). Áp dụng cho
  mọi field đơn, không riêng sức khỏe. Verify: unit test trực tiếp cơ chế
  khoá (Cần kiểm tra → thật → thử hạ cấp lại → vẫn giữ nguyên câu trả lời
  thật) + chạy lại hồ sơ thật, lấy đủ nội dung bệnh tật, `flags: []`.
- **"Khoa dự kiến tuyển dụng" tái phát lỗi "chăm sóc"** ở 1 hồ sơ khác (Nguyễn
  Đức Minh Nhiên) dù đã sửa lần trước — lần này đọc nhầm "Chẩn đoán hình ảnh"
  thành "Chăm sóc hình ảnh" (xác nhận bằng ảnh gốc phóng to). Cùng gốc rễ:
  từ "chăm sóc" quá phổ biến trong các form này khiến model thiên vị về nó
  khi chữ viết tay không hoàn toàn rõ. Thêm cảnh báo cụ thể vào prompt: nếu
  định trả lời có chữ "chăm sóc", phải nhìn lại thật kỹ xem có phải "Chẩn
  đoán" bị đọc nhầm không, nếu không chắc 100% thì trả "Cần kiểm tra" thay
  vì đoán liều. Verify: 3 lần gọi lặp lại cho đúng hồ sơ này đều ra đúng
  "Chẩn đoán hình ảnh".
- **"Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị" lấy nhầm hẳn nội dung khác**
  (hồ sơ GMHS - Nguyễn Võ Toàn Thắng — đúng hồ sơ đầu tiên phát hiện bug
  "Không" từ lúc mới xây pipeline). Lần này KHÔNG phải "Cần kiểm tra" (đã
  sửa ở mục trên) mà lấy nhầm hẳn nội dung KHÔNG liên quan (ngày ký + chữ ký
  từ trang "Câu hỏi khác"/"Tiền sử thai sản") làm câu trả lời — vì đây là
  giá trị "thật" (không phải "Cần kiểm tra") nên cơ chế nâng cấp ở mục trên
  KHÔNG áp dụng được, vẫn khoá sai. Gốc rễ chung của TẤT CẢ các lần lỗi
  "Sức khoẻ_..." từ đầu tới giờ: lượt phân loại GỘP 9 loại trong 1 lần gọi
  không đủ tin cậy để tự xác định đúng trang có mục "IV. KẾT LUẬN" hay
  không — quyết định phân loại bị pha loãng giữa quá nhiều lựa chọn cùng lúc.
  **Sửa triệt để**: bỏ hẳn 2 field sức khỏe khỏi lượt phân loại gộp
  (`SINGLE_FIELD_SPECS["kham_suc_khoe_ket_luan"] = []`), thay bằng
  `reread_kham_suc_khoe_ket_luan()` — lượt gọi RIÊNG cho mọi trang được tạm
  gắn nhãn `kham_suc_khoe_ket_luan`, CHỈ làm đúng 1 việc: tự xác minh có
  THẬT SỰ nhìn thấy dòng in "IV. KẾT LUẬN" trên trang hay không trước khi
  trích xuất — nếu không thấy thì trả `null` dứt khoát, không đoán. Không
  crop theo vị trí cố định được (khác "Khoa dự kiến tuyển dụng") vì mục
  "IV. KẾT LUẬN" nằm ở vị trí khác nhau tùy hồ sơ (tùy có bao nhiêu nội
  dung khám/xét nghiệm phía trên) — dùng nguyên ảnh cả trang nhưng tách
  biệt khỏi việc phân loại 9 loại khác. Verify: hồ sơ Nguyễn Võ Toàn Thắng
  (trang 22 sai bị từ chối đúng, trang 24 thật được xác minh + lấy đủ "Mổ
  gãy xương cánh tay trái, Hen suyễn, Tật khúc xạ khác, Răng khôn lệch") +
  hồi quy lại hồ sơ Nguyễn Đức Minh Nhiên (vẫn đúng, không hỏng lại).
- **`Quá trình_Từ`/`Quá trình_Đến`** (số năm) từng bị Excel hiển thị thành
  ngày rác (VD 2013 → "1905-07-05") vì cell có sẵn `number_format=mm/yyyy`
  trong khi model trả số nguyên → sửa: luôn ép kiểu chuỗi text trước khi ghi
  (`YEAR_ONLY_COLUMNS` trong `vlm_pipeline.py`), không phụ thuộc định dạng
  cell hay kiểu dữ liệu model trả về.
  **CHƯA XÁC NHẬN**: bug này nhiều khả năng cũng làm sai lệch cột
  Quá trình_Từ/Đến trong `KetQua_TatCa.xlsx` (11 hồ sơ đã chạy bằng pipeline
  cũ trước khi phát hiện bug) — chưa kiểm tra/sửa lại file đó, cần hỏi người
  dùng trước khi đụng vào nếu có nhu cầu.

### Template.xlsx
- Người dùng đã đổi tên cột: `QT_*` → `Quá trình_*`, `GD_*` → `Gia đình_*`,
  `NK_*` → `Ngoại khoá_*`, `SK_*` → `Sức khoẻ_*`, bỏ 2 cột `QT_Ghi chú` /
  `GD_Ghi chú`. `vlm_pipeline.py` đã cập nhật khớp tên cột mới.
- `writer.py` đọc tên cột **động** từ hàng tiêu đề của chính Template.xlsx
  đang dùng — đổi tên/xoá cột trong Template không cần sửa code, chỉ cần
  đảm bảo tên cột trong `vlm_pipeline.py` (SINGLE_FIELD_SPECS/REPEATING_GROUPS)
  khớp đúng.
- **Đổi tiếp (sau đó)**: 3 khối lặp Quá trình/Gia đình/Ngoại khoá không còn
  trải nhiều cột x nhiều dòng nữa — Template.xlsx giờ chỉ có 3 cột "Tóm tắt
  quá trình" / "Tóm tắt thông tin gia đình" / "Tóm tắt thông tin ngoại khoá /
  nghiên cứu khoa học", mỗi ứng viên **đúng 1 dòng Excel**. `vlm_pipeline.py`
  (trích xuất) và giao diện xem/sửa trên web KHÔNG đổi — vẫn giữ dữ liệu có
  cấu trúc (từng phần tử/dòng riêng) để sửa cho dễ; chỉ `writer.py` đổi cách
  ghi: gộp mỗi phần tử thành 1 dòng text (`Loại | Từ-Đến | Đơn vị | Nội
  dung`, nối bằng `\n` giữa các phần tử) rồi ghi cả khối vào 1 ô, bật
  `wrap_text` để hiện đủ nhiều dòng trong ô. Tác dụng phụ tốt: bug ngày-tháng
  cũ ở `Quá trình_Từ`/`Quá trình_Đến` (Excel hiểu số năm thành serial-date)
  giờ không còn khả năng xảy ra nữa vì 2 giá trị này chỉ còn tồn tại bên
  trong 1 chuỗi text gộp, không phải ô số độc lập.

### Rate limit API (đo thực tế, không phải suy đoán)
- Bắn 20 request đồng thời vào endpoint NVIDIA NIM: 3/20 lỗi 429. Thử lại ở
  4-10 request đồng thời vẫn dính 429 không đều — API không công bố ngưỡng
  chính xác (không header `Retry-After`/`X-RateLimit-*`).
- Đã thêm `RateLimiter` (token-bucket + giới hạn số request đồng thời) dùng
  chung cho toàn app trong `vlm_pipeline.py` — test lại 20 request đồng thời
  qua rate limiter: 20/20 thành công.

### Web app
- FastAPI, upload nhiều PDF cùng lúc, xử lý **tối đa 2 PDF đồng thời** (đã
  test: file thứ 3 tự chờ, bắt đầu ngay khi 1 trong 2 file đầu xong).
- Sau khi xử lý xong, hiển thị **bảng xem/sửa trực tiếp trên web** (field
  đơn dạng form, 3 khối lặp Quá trình/Gia đình/Ngoại khoá dạng bảng sửa được,
  thêm/xoá dòng được) — bấm "Xác nhận đúng hết & Tạo Excel" mới thực sự sinh
  file (idempotent — sửa rồi xác nhận lại không bị trùng dòng).
- Nút "Xoá dữ liệu trên server" sau khi tải về — xoá cả PDF gốc lẫn Excel.
- Đã test toàn bộ luồng qua API thật + browser preview thật (không chỉ đọc
  code): xử lý song song đúng giới hạn, sửa field qua UI thật rồi xác nhận,
  giá trị sửa xuất hiện đúng trong Excel tải về, xoá dữ liệu xong không còn
  truy cập được job đó.
- **Có đăng nhập ở bản đầu (bcrypt + session cookie, `auth.py`), sau đó BỎ
  HẲN theo yêu cầu người dùng** ("chỉ cần đơn giản") — không còn `auth.py`,
  `login.html`, hay bất kỳ route `/login`/`/api/login` nào. `job_id` (chuỗi
  ngẫu nhiên) là lớp bảo vệ duy nhất còn lại — xem cảnh báo riêng tư trong
  mục "Deploy lên Hugging Face Spaces" phía trên nếu cần deploy công khai.
- **Bug đã sửa (phát hiện qua test)**: field đơn nhiều dòng/dài (VD "Sức
  khoẻ_Bệnh lý kèm theo/Khuyến nghị", "Thông tin ứng viên") dùng `<input>`
  để sửa trên bảng review — `<input>` tự XOÁ ký tự xuống dòng khi set
  `.value` bằng JS, làm mất định dạng nhiều dòng ngay khi người dùng mở
  bảng xem/sửa (dù không sửa gì). Sửa: tự động dùng `<textarea>` cho field
  có `\n` hoặc dài > 60 ký tự.
- **Bug người dùng báo (`đã xác nhận` nhưng không hiện nút tải Excel) —
  CHƯA TÁI HIỆN ĐƯỢC** dù đã thử 2 kịch bản giả lập 11 ứng viên thật quy mô
  (dữ liệu đơn giản và dữ liệu nặng — nhiều dòng Quá trình/Gia đình, text
  dài, có cờ cảnh báo) qua `webapp/_debug_seed_server.py` (script debug: seed
  sẵn job giả không cần gọi VLM thật, xem docstring trong file). Cả 2 lần
  đều xác nhận + tải thành công bình thường. Đã thêm phòng thủ: sau khi
  `/finalize` trả 200, gọi thêm `GET /api/jobs/{id}` xác nhận lại
  `download_ready` trước khi hiện nút tải — nếu có bất thường sẽ báo lỗi rõ
  ràng thay vì im lặng hiện "Đã xác nhận" mà không có nút tải. **Cần thêm
  thông tin để tìm tiếp**: trình duyệt đang dùng (Safari/Chrome...), có lỗi
  gì trong Console (F12 hoặc mở DevTools) không, có tái hiện lại được khi
  thử lần 2 không.

### Hạ tầng deploy
- **Đã loại**: Vercel/Firebase Cloud Functions-Cloud Run/Render free/Railway
  free/Streamlit Community Cloud — tất cả đều sleep-on-idle hoặc cold-start
  ở gói free, không đạt yêu cầu "luôn thức". Vercel còn có vấn đề sâu hơn:
  giới hạn thời gian chạy mỗi lượt gọi (khoảng chục giây ở gói free) ngắn
  hơn nhiều thời gian xử lý 1 PDF (~100s) — không chỉ chậm mà sẽ timeout,
  cần viết lại toàn bộ kiến trúc (tách theo trang + queue + DB/blob storage
  ngoài) mới chạy được, không phải "đẩy Docker lên là xong".
- **Đã chọn ban đầu**: Oracle Cloud Always Free — VM luôn bật 24/7, miễn phí
  vĩnh viễn, dùng thẳng Dockerfile/docker-compose đã có, không cần viết lại
  code. Đã chuẩn bị `deploy/docker-compose.yml` (app + Caddy tự động HTTPS)
  + hướng dẫn từng bước setup VM (xem mục "Deploy production" phía trên) —
  **chưa test bằng Docker thật** (máy dev không có Docker).
- **Đổi hướng sang Hugging Face Spaces (SDK Docker)** — người dùng ưu tiên
  đơn giản hơn, chấp nhận đánh đổi sleep-sau-48h (khác Vercel: HF Spaces là
  container chạy liên tục, không giới hạn thời gian mỗi request, nên KHÔNG
  bị timeout xử lý PDF giữa chừng như Vercel). Đã thêm `Dockerfile` ở gốc
  repo (cổng 7860, riêng cho HF) + frontmatter YAML bắt buộc ở đầu
  `README.md`. Job data (PDF/Excel tạm) bị xoá mỗi lần Space khởi động lại
  — vốn đã thiết kế xoá sau khi tải nên chấp nhận mất nếu Space restart
  giữa chừng.
- **Đã deploy thật lên HF Space** `Ann2610/VLMpdftoxlsx` (private). Gặp lỗi
  push đầu tiên: HF chặn push vì lịch sử git cục bộ (từ kiến trúc cũ đã xoá)
  vẫn còn 1 file PDF fixture nhị phân ở commit cũ dù đã xoá ở HEAD — sửa
  bằng cách gộp lại lịch sử local thành 1 commit sạch (orphan branch) rồi
  mới push, `master` cục bộ hiện chỉ còn đúng 1 commit khớp với HF.
- **Bỏ hẳn tính năng đăng nhập** sau khi deploy — xem mục "Web app" phía
  trên.

### Sự cố "API treo" sau khi Space ngủ lâu ngày (2026-07-02)
- **Người dùng báo**: sau khi HF Space ngủ lâu ngày rồi khởi động lại, xử lý
  PDF bị lỗi `Gọi VLM thất bại sau 5 lần: ... Read timed out (timeout=90)`
  ngay từ trang 1.
- **Điều tra bằng test trực tiếp (không đoán)**: gọi thẳng model khác
  (`meta/llama-3.1-8b-instruct`) → phản hồi tức thì 0.7s bình thường. Gọi
  đúng model đang dùng (`meta/llama-4-maverick-17b-128e-instruct`, model
  400B tham số MoE) → timeout liên tục nhiều lần, thử chờ tới 480s (8 phút)
  thì nhận về lỗi 504 (Gateway Timeout) từ phía server NVIDIA — tức đây LÀ
  sự cố thật đang diễn ra ở phía NVIDIA với riêng model này (có thể do
  model rất lớn bị "giải phóng" tài nguyên khi không ai dùng trong thời gian
  dài, cần thời gian "khởi động lại" lâu hơn nhiều so với bình thường, hoặc
  đang quá tải/gặp sự cố) — **không phải lỗi trong code**, không thể "sửa"
  triệt để từ phía mình.
- **Vấn đề thật SỰ nằm ở code**: pipeline KHÔNG có cơ chế dừng sớm khi gặp
  tình huống này — mỗi trang tự thử lại nhiều lần rồi mới bỏ cuộc, 1 hồ sơ
  30 trang có thể "treo" HÀNG GIỜ thay vì báo lỗi nhanh gọn. Đây là phần đã
  sửa và test kỹ:
  1. **Circuit breaker** trong `vlm_pipeline.py` (`MAX_CONSECUTIVE_API_FAILURES`,
     mặc định 3): nếu 3 lượt gọi API LIÊN TIẾP (tính chung cả lượt phân
     loại chính lẫn 3 lượt đọc-lại riêng) đều thất bại sau khi hết retry,
     DỪNG xử lý phần còn lại của PDF đó ngay, ghi lỗi rõ ràng thay vì tiếp
     tục thử từng trang. Giảm `MAX_RETRIES` từ 4 xuống 2 (không phải "thử
     càng nhiều càng chắc" — dừng sớm ở tầng file quan trọng hơn).
  2. **Kiểm tra API còn sống TRƯỚC khi nhận upload** (`check_api_reachable()`
     trong `vlm_pipeline.py`, gọi từ `POST /api/jobs` trong `app.py` qua
     `run_in_threadpool` để không chặn event loop): 1 lượt gọi nhẹ, KHÔNG
     retry, timeout riêng dài hơn hẳn (`WARMUP_TIMEOUT=150s`) để chịu được
     cold-start thật — nếu không phản hồi, trả lỗi 503 rõ ràng ngay lập
     tức, KHÔNG nhận file để rồi xử lý dở dang mới phát hiện.
  3. Verify bằng test giả lập (mock, không cần đợi API thật): circuit
     breaker dừng đúng ở 3/24 trang khi lỗi liên tục; xử lý HẾT 24/24 trang
     khi lỗi chỉ rời rạc (không đủ 3 liên tiếp) — không bị dừng oan; endpoint
     `/api/jobs` trả 503 ngay khi API chết, trả 200 bình thường khi API sống;
     `check_api_reachable()` với key sai trả lỗi nhanh (0.6s, HTTP 403),
     không chờ hết timeout.
- **CHƯA GIẢI QUYẾT ĐƯỢC bằng code** (sự cố phía NVIDIA, không phải bug):
  tại thời điểm ghi chú này, model `meta/llama-4-maverick-17b-128e-instruct`
  **vẫn đang timeout** khi test trực tiếp. Không ai (kể cả code) đảm bảo
  được model catalog dùng chung của NVIDIA luôn phản hồi — xem mục "Model
  dự phòng tự động" ngay dưới đây để biết cách giảm tác động khi việc này
  xảy ra lại.

### Model dự phòng tự động khi model chính không phản hồi (2026-07-21)
- **Vấn đề**: sự cố `llama-4-maverick` ở mục trên KHÔNG tự hồi phục sau
  nhiều giờ — người dùng hỏi "làm sao để không lặp lại tình trạng này". Vì
  đây là hạ tầng của NVIDIA (model catalog dùng chung, không phải hạ tầng
  riêng có SLA), không có cách nào đảm bảo model chính luôn phản hồi từ
  phía code.
- **Giải pháp**: thêm model dự phòng cùng NVIDIA NIM catalog, có hỗ trợ ảnh
  (vision) — `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` (env
  `VLM_FALLBACK_MODEL`, để rỗng để tắt hẳn cơ chế này). `check_api_reachable()`
  (gọi ở `POST /api/jobs` trước khi nhận file, xem mục trên) giờ thử model
  chính trước; nếu không phản hồi, thử tiếp model dự phòng — nếu dự phòng
  sống, job vẫn được nhận (kèm cảnh báo hiển thị trên web) thay vì trả lỗi
  503 và chặn đứng hoàn toàn. Toàn bộ lượt gọi VLM sau đó (`call_vlm` + 3 hàm
  `reread_*`) đọc model đang dùng qua `get_active_model()` (biến toàn cục
  trong process, khớp phạm vi `RateLimiter` sẵn có) thay vì hard-code model
  chính. Mỗi lần có job mới, model chính được thử lại trước — tự quay về
  model chính ngay khi NVIDIA hết sự cố, không cần khởi động lại server.
- **Test đã chạy**:
  1. Mock 5 kịch bản (`unittest.mock.patch.object` trên `_ping_model`):
     model chính sống (không đổi model); model chính chết + dự phòng sống
     (chuyển active model, giữ nguyên lỗi model chính trong `err` để log);
     cả 2 đều chết (báo lỗi rõ cả 2, không đổi model); lần check SAU đó model
     chính sống lại (tự quay về); thiếu API key (báo lỗi ngay, không gọi
     mạng). Riêng `call_vlm()` được test xác nhận THẬT SỰ gửi đúng model
     đang active trong payload, không hard-code model chính.
  2. Gọi THẬT với key thật (không mock): `check_api_reachable()` xác nhận
     model chính vẫn timeout sau 150s như mục trên, model dự phòng phản hồi
     nhanh (~1-2s) → `used_fallback=True`, active model chuyển đúng sang
     `nemotron-3-nano-omni`.
  3. Gọi THẬT `call_vlm()` bằng model dự phòng trên 3 trang đầu hồ sơ thật
     ("HS - Nguyễn Noel Thiên Ân.pdf") — đọc đúng Họ tên, Năm sinh, Kết quả
     sơ vấn, Ngày sơ vấn, phân loại đúng doc_type (`danh_gia_so_tuyen`,
     `checklist`), JSON hợp lệ đúng schema — model dự phòng THẬT SỰ đọc
     được ảnh và theo đúng prompt/schema phức tạp của dự án, không chỉ
     "hỗ trợ vision" trên giấy.
- **HẠN CHẾ ĐÃ ĐO ĐƯỢC của model dự phòng** (chạy thật trọn vẹn 1 hồ sơ 24
  trang qua web app, model chính vẫn đang chết):
  - **Làm được**: phân loại trang đúng, và đọc đúng phần lớn trường —
    Họ tên, Năm sinh, Năm tốt nghiệp, Kết quả sơ vấn, Ngày sơ vấn, Vị trí
    tuyển dụng, Tình trạng hôn nhân, Bằng cấp, Nơi đào tạo, Vi tính, cả 3
    khối lặp (Quá trình/Gia đình/Ngoại khoá), và **toàn bộ mục khám sức
    khỏe** (Phân loại III + danh sách bệnh tật/tư vấn dài, chép khá đầy đủ).
  - **KHÔNG làm được**: `reread_danh_gia_footer()` trả `null` cho CẢ 2
    trường **"Khoa dự kiến tuyển dụng"** và **"Người sơ vấn"**. Đã kiểm
    chứng bằng cách xem ẢNH GỐC crop đúng vùng đó: dữ liệu hiện rõ ràng
    trên trang ("Gây mê - Hồi sức Sản Phụ khoa" + 5 chữ ký đọc được) →
    đây là model dự phòng ĐỌC KHÔNG RA, không phải trang thiếu dữ liệu.
    Đúng 2 trường chữ viết tay khó nhất — cũng chính là 2 trường đã tốn
    nhiều công nhất để làm cho `llama-4-maverick` đọc đúng.
  - **Chậm hơn nhiều**: ~24 trang mất khoảng 20-25 phút (model dự phòng là
    model *reasoning*, sinh thêm token suy luận mỗi lượt), so với vài phút
    của model chính.
  → Kết luận: model dự phòng là phương án **"vẫn chạy được, đỡ hơn là tắc
  hoàn toàn"**, KHÔNG phải thay thế tương đương. Khi cảnh báo vàng hiện
  trên web, phải kiểm tra tay 2 trường trên (và nên soát kỹ hơn bình
  thường các trường còn lại) trước khi xuất Excel.

### Việc còn tồn đọng / cần quyết định tiếp
1. `KetQua_TatCa.xlsx` (batch 11 hồ sơ cũ) có thể vẫn còn bug ngày-tháng ở
   cột Quá trình_Từ/Đến — chưa kiểm tra lại.
2. Chưa có cơ chế tự dọn job cũ bị bỏ quên (không bấm xoá) — hiện chỉ xoá
   thủ công qua nút trên web.
3. Deploy thật lên Oracle Cloud chưa thực hiện — đang chờ người dùng tự làm
   theo hướng dẫn, báo lại nếu vướng bước nào.
4. Model `llama-4-maverick` đang gặp sự cố phía NVIDIA — chưa xác nhận đã
   hồi phục hay chưa (mỗi job mới sẽ tự thử lại, xem mục "Model dự phòng tự
   động" ở trên). Model dự phòng mới thêm, chưa được kiểm chứng độ chính
   xác kỹ như model chính — cần theo dõi thêm nếu thực sự dùng đến.
