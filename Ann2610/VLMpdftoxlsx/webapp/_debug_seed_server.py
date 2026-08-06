"""CHỈ DÙNG DEBUG cục bộ — seed sẵn 1 job có 11 ứng viên giả (không gọi VLM
thật) rồi chạy server, để test luồng xác nhận/xuất Excel trên trình duyệt
thật với quy mô 11 ứng viên mà không cần chờ xử lý PDF thật."""
import os
os.environ.setdefault("VLM_API_KEY", "dummy-debug-key")

import uvicorn
import app as appmod

job_id = "seedjob11"
job_dir = appmod.JOBS_DIR / job_id
job_dir.mkdir(parents=True, exist_ok=True)
job = appmod.Job(id=job_id, output_path=job_dir / "KetQua.xlsx")

real_names = [
    "CĐHA - Nguyễn Ngọc Hân.pdf", "CĐHA - Nguyễn Đức Minh Nhiên.pdf", "CĐHA - Đặng Thái Ngọc.pdf",
    "GMHS - Nguyễn Võ Toàn Thắng.pdf", "HL - Nguyễn Lê Khánh.pdf", "HS - Nguyễn Noel Thiên Ân.pdf",
    "ĐD - Hoàng Thị Nguyệt.pdf", "ĐD - Hồ Nguyễn Anh Thư.pdf", "ĐD - Hồ Thị Ngọc Phương.pdf",
    "ĐD - Lê Nguyễn Hoài Thương.pdf", "ĐD - Trần Thị Ngọc Lợi.pdf",
]
LONG_HEALTH_TEXT = (
    "2. Các bệnh tật:\n"
    "- Theo dõi Tăng huyết áp- Gan nhiễm mỡ- Thừa cân\n"
    "- Pro/Cre: 33.9- Nang thận phải.\n"
    "- Cận ngước [S03.2 ]- Răng không lệch, sâu [K00.6 ]- Mắt phải: U sắc tố cực lệ [D31 ]\n"
    "3. Đề nghị khám chuyên khoa: (nếu có)\n"
    "4. Tư vấn\n"
    "- Định kỳ kiểm tra: Tim mạch. Tiết niệu, Tai mũi họng. Mắt, Răng hàm mặt\n"
    "- Tập thể dục thường xuyên, chế độ ăn giảm cân - Hạn chế: Ăn mặn, mỡ động vật"
)

for i, fname in enumerate(real_names):
    n_qt = 3 + i % 7   # 3..9 dòng, giống thật (có ứng viên nhiều quá trình làm việc)
    n_gd = 2 + i % 6   # 2..7 dòng
    candidate = {
        "single": {
            "Họ tên": f"ỨNG VIÊN SỐ {i + 1}", "Năm sinh": str(1990 + i),
            "Vị trí tuyển dụng": "Điều dưỡng", "Sức khoẻ_Kết luận/Phân loại": "II" if i % 2 else "III",
            "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị": LONG_HEALTH_TEXT,
            "Thông tin ứng viên": "Thực tập lao, Hô hấp, NgTK\nĐH Huỳnh Vương => CD CNTT\nĐD Nhựt Nguyệt - Khoa GMHS (Vợ)",
            "Người sơ vấn": "Nguyễn Đức Nguyệt Quỳnh, Hồ Thị Quỳnh Diễm, Nguyễn Thị Ánh Nhung, Nguyễn Thị Hồng Minh",
        },
        "QT": [{"Quá trình_Loại": "Học tập" if j % 2 else "Làm việc",
                "Quá trình_Từ": str(2000 + j), "Quá trình_Đến": str(2001 + j),
                "Quá trình_Đơn vị/Trường/Cơ quan": f"Đơn vị test {j}",
                "Quá trình_Ngành/Vị trí/Nội dung": f"Vị trí test {j}"} for j in range(n_qt)],
        "GD": [{"Gia đình_Quan hệ": "Cha" if j == 0 else ("Mẹ" if j == 1 else "Anh/chị/em"),
                "Gia đình_Họ tên": f"Người thân {j}", "Gia đình_Năm sinh": str(1960 + j),
                "Gia đình_Nghề nghiệp": "Test nghề", "Gia đình_Địa chỉ": "Địa chỉ test rất dài " * 3}
               for j in range(n_gd)],
        "NK": [{"Ngoại khoá_Thời gian": "08/2023 - 05/2025", "Ngoại khoá_Nội dung hoạt động": "Thực tập",
                "Ngoại khoá_Vai trò/Kết quả": "Sinh viên"}] if i % 3 == 0 else [],
        "flags": [f"[Trang 3] Họ tên lệch: đã có 'ỨNG VIÊN SỐ {i + 1}', trang này đọc 'ỨNG VIÊN SÔ {i + 1}'"]
                 if i % 2 == 0 else [],
    }
    job.files[fname] = appmod.FileStatus(filename=fname, status="done", candidate=candidate)

with appmod._jobs_lock:
    appmod._jobs[job_id] = job

print(f"Đã seed job '{job_id}' với {len(real_names)} ứng viên giả.")
uvicorn.run(appmod.app, host="127.0.0.1", port=8000)
