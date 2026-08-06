# Ground truth — thước đo độ chính xác

`ground_truth.json` chứa đáp án chuẩn của 11 hồ sơ mẫu trong
`~/Downloads/các hồ sơ ứng tuyển/`, **xác minh thủ công trên ảnh gốc**
(KHÔNG lấy từ output pipeline) — dùng để đo % đúng của pipeline qua các lần
sửa, không phải để lấy làm dữ liệu training.

## Quy ước trong file

- `null` = field thật sự không có trên hồ sơ (khác hẳn "chưa xác minh").
- `"?"` hoặc `"(chưa xác minh tay)"` = có trên hồ sơ nhưng chưa/không đọc
  chắc được bằng mắt — ĐỪNG tính field này vào tử số/mẫu số khi so sánh.
- `"_lưu_ý"` (nếu có trong 1 hồ sơ) = ghi chú quan trọng về hồ sơ đó, đọc
  trước khi dùng — VD hồ sơ Hộ lý dùng mẫu đánh giá khác hẳn, thang điểm
  khác, bảng gia đình có cấu trúc mở rộng.

## Đã biết trước — không phải bug pipeline

- **HL - Nguyễn Lê Khánh**: dùng mẫu "BẢNG ĐÁNH GIÁ SƠ TUYỂN HỘ LÝ" hoàn
  toàn khác các hồ sơ khác — không có Năm tốt nghiệp/Khoa dự kiến/Người sơ
  vấn, thang điểm 0-100 (không phải 0-450), bảng gia đình có cả cha mẹ vợ +
  vợ + anh chị em ruột. Bằng cấp gốc là Cao đẳng CNTT (không phải ngành y).
- **ĐD - Lê Nguyễn Hoài Thương**: Nơi đào tạo là **Đại học Quốc tế Miền
  Đông**, KHÔNG PHẢI ĐHYD TPHCM — nếu code có rule hardcode "chỉ nhận ĐHYD"
  ở đâu đó thì hồ sơ này sẽ bị bỏ sót field Nơi đào tạo.

## Cách dùng

So khớp `candidate.json` (hoặc `result["candidate"]` từ `pipeline.process()`)
của từng hồ sơ với entry tương ứng trong `ground_truth.json` theo tên field.
Bỏ qua field có giá trị `"?"`/`"(chưa xác minh tay)"` khi tính % đúng.
