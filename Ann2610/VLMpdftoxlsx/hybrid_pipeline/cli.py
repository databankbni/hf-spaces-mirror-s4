from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pipeline import process, write_outputs


def _write_excel(candidate: dict, template: Path, output: Path) -> None:
    pipeline_dir = Path(__file__).resolve().parents[1] / "dossier_pipeline_v2"
    sys.path.insert(0, str(pipeline_dir))
    import writer  # type: ignore

    wb, ws = writer._open_or_create(output, template)
    columns = writer._load_column_index(ws)
    writer.write_candidate(ws, columns, candidate, writer.FIRST_DATA_ROW, 1)
    wb.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Hybrid OCR-first PDF -> candidate JSON/Excel")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("output_hybrid"))
    parser.add_argument("--template", type=Path, help="Nếu đặt, sinh thêm KetQua.xlsx")
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--pages", help="VD 1-3,6-9,23 (đánh số từ 1)")
    parser.add_argument("--use-vlm", action="store_true",
                        help="Gọi VLM lấp các ô viết tay + bảng OCR bỏ trống "
                             "(cần VLM_API_KEY). Không đặt cờ này = OCR thuần, 0 lượt VLM.")
    parser.add_argument("--vlm-model",
                        help="Model VLM cho tầng fallback (mặc định lấy từ "
                             "HYBRID_VLM_MODEL trong vlm_fill.py)")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    if not args.pdf.exists():
        parser.error(f"Không tìm thấy PDF: {args.pdf}")
    if args.template and not args.template.exists():
        parser.error(f"Không tìm thấy template: {args.template}")

    result = process(args.pdf, dpi=args.dpi, page_spec=args.pages, verbose=args.verbose,
                     use_vlm=args.use_vlm, vlm_model=args.vlm_model)
    write_outputs(result, args.output_dir)
    if args.template:
        _write_excel(result["candidate"], args.template, args.output_dir / "KetQua.xlsx")

    print(f"Xong: {len(result['pages'])} trang")
    print(f"- Candidate: {args.output_dir / 'candidate.json'}")
    print(f"- Evidence:  {args.output_dir / 'evidence.json'}")
    print(f"- Review:    {args.output_dir / 'review.json'}")
    if args.template:
        print(f"- Excel:     {args.output_dir / 'KetQua.xlsx'}")


if __name__ == "__main__":
    main()
