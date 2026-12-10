"""Sync the Skincare RAG Knowledge Base (kb_docs/*.md + crawl_log.csv) into a clean, multi-sheet Excel catalog.

Zero external dependencies (pure Python stdlib OpenXML .xlsx writer) so it runs identically
on Windows, Linux, and GitHub Codespaces.

Usage:
  1. Rebuild Excel from current kb_docs/ and crawl_log.csv:
       python scripts/sync_kb_excel.py
  2. Log a newly crawled external source and rebuild Excel automatically:
       python scripts/sync_kb_excel.py --log-crawl \
         --topic "Acne Guidelines 2024" \
         --doc-type science_mechanisms \
         --source "American Academy of Dermatology (AAD)" \
         --url "https://www.aad.org/..." \
         --summary "Tom tat noi dung cao..." \
         --file "31_aad_2024_acne.md"
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "app" / "ai" / "data"
KB_DOCS_DIR = DATA_DIR / "kb_docs"
CRAWL_LOG_CSV = DATA_DIR / "crawl_log.csv"
OUT_XLSX = DATA_DIR / "kb_sources_catalog.xlsx"

# Honest provenance mapping for curated baseline documents (clearly marked as Curated vs Web-Crawled)
CURATED_PROVENANCE: dict[str, tuple[str, str]] = {
    "DOC-TRBL-01": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp chuyên môn da liễu — chu kỳ thay da & cơ chế purging/breakout"),
    "DOC-TRBL-02": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp chuyên môn da liễu — phục hồi hàng rào lipid (Ceramide 3:1:1, B5, Ectoin)"),
    "DOC-SCI-03": ("Biên soạn chuẩn hóa (Curated)", "Tham chiếu AAD 2024 Acne Clinical Guideline (JAAD 2024) & y văn Malassezia folliculitis"),
    "DOC-SCI-04": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp y văn sắc tố da châu Á (Fitzpatrick III–V: PIE, PIH, Melasma)"),
    "DOC-RTN-05": ("Biên soạn chuẩn hóa (Curated)", "Quy chuẩn hệ thống 7 Tầng (LT01–LT19) & Skin Cycling nội bộ dự án"),
    "DOC-INCI-06": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp hóa mỹ phẩm & phân loại chất kích ứng INCI / whitelist"),
    "DOC-TRBL-07": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp công thức nền mỹ phẩm & thích nghi khí hậu Việt Nam"),
    "DOC-LIFE-08": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp FAQ thực tế bối cảnh khí hậu & sinh hoạt Việt Nam"),
    "DOC-RTN-09": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp chu kỳ sinh học biểu bì (28 ngày – 12 tuần) & tiến độ hoạt chất"),
    "DOC-DIAG-10": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp tiêu chí nhận diện loại da & phân biệt dầu thừa vs thiếu nước"),
    "DOC-SUN-11": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp quang bảo vệ UV (SPF/PA/PPD/UVA dài) & màng lọc thế hệ mới"),
    "DOC-CLN-12": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp hóa học chất hoạt động bề mặt (surfactants), pH sinh lý & làm sạch kép"),
    "DOC-CMP-13": ("Biên soạn chuẩn hóa (Curated)", "Đối chiếu từ bộ dữ liệu chuẩn 55 hoạt chất & ma trận 55×55 dự án"),
    "DOC-ONB-14": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp phác đồ làm quen hoạt chất (Onboarding, Patch Test, Sandwich, Short-Contact)"),
    "DOC-ACNE-15": ("Biên soạn chuẩn hóa (Curated)", "Tham chiếu AAD 2024 & hướng dẫn xử lý tổn thương mụn an toàn OTC"),
    "DOC-MYTH-16": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp giáo dục sức khỏe da liễu phổ thông & giải ảo lầm tưởng VN"),
    "DOC-SCI-17": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp giải phẫu sinh lý da (Stratum Corneum, TEWL, Acid Mantle, Microbiome)"),
    "DOC-SCI-18": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp cơ chế quang lão hóa (Photoaging/MMPs) & đường hóa (AGEs/Glycation)"),
    "DOC-ACT-19": ("Biên soạn chuẩn hóa (Curated)", "Hồ sơ chuyên sâu họ Retinoids đối chiếu ma trận 55×55 & phạm vi OTC/Rx"),
    "DOC-ACT-20": ("Biên soạn chuẩn hóa (Curated)", "Hồ sơ chuyên sâu họ Acid tẩy TBC đối chiếu AAD 2024 & ma trận 55×55"),
    "DOC-ACT-21": ("Biên soạn chuẩn hóa (Curated)", "Hồ sơ chuyên sâu họ Dưỡng sáng & 4 cửa ức chế Melanin đối chiếu 55×55"),
    "DOC-ACT-22": ("Biên soạn chuẩn hóa (Curated)", "Hồ sơ chuyên sâu họ Phục hồi, Lipid 3:1:1 & Peptides (Signal vs GHK-Cu)"),
    "DOC-ACT-23": ("Biên soạn chuẩn hóa (Curated)", "Hồ sơ chuyên sâu họ Trị mụn & Làm dịu OTC đối chiếu AAD 2024 & 55×55"),
    "DOC-ACT-24": ("Biên soạn chuẩn hóa (Curated)", "Hồ sơ chuyên sâu họ Biotech (Ferment, Liposome, Spicule, PDRN, Exosome, NAD+)"),
    "DOC-DIAG-25": ("Biên soạn chuẩn hóa (Curated)", "Tiêu chí nhận diện 4 loại da gốc & phân biệt nhạy cảm bẩm sinh vs vỡ hàng rào"),
    "DOC-DIAG-26": ("Biên soạn chuẩn hóa (Curated)", "Cây nhận diện 6 dạng mụn & bài test ấn ngón tay (Diascopy) phân biệt sắc tố"),
    "DOC-RTN-27": ("Biên soạn chuẩn hóa (Curated)", "Hướng dẫn chỉnh routine theo 2 mùa khí hậu VN & chăm sóc hậu thủ thuật clinic"),
    "DOC-TRBL-28": ("Biên soạn chuẩn hóa (Curated)", "Playbook xử lý kích ứng/dị ứng 72h & quy chuẩn đọc hạn PAO / bảo quản mỹ phẩm"),
    "DOC-LIFE-29": ("Biên soạn chuẩn hóa (Curated)", "Tham chiếu AAD 2024 về chỉ số đường huyết GI cao, sữa/whey & tác động cortisol"),
    "DOC-LIFE-30": ("Biên soạn chuẩn hóa (Curated)", "Tổng hợp xử lý mụn cơ thể (lưng/ngực), viêm nang lông & dày sừng nang lông KP"),
}

CRAWL_LOG_HEADERS = [
    "STT",
    "Ngày cào",
    "Chủ đề",
    "Nhóm (doc_type)",
    "Tên nguồn / Tổ chức",
    "URL gốc",
    "Tóm tắt nội dung trích xuất",
    "File .md đích",
    "Trạng thái kiểm duyệt",
]


def _col_letter(idx: int) -> str:
    """1-based column index -> Excel column letters (1 -> A, 27 -> AA)."""
    out = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        out.append(chr(65 + rem))
    return "".join(reversed(out))


def _parse_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) != 3:
        return {}, raw
    meta: dict[str, Any] = {}
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [item.strip() for item in v[1:-1].split(",") if item.strip()]
        else:
            meta[k] = v
    return meta, parts[2].strip()


def _parse_sections(body: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    cur_heading = "Tổng quan"
    cur_lines: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            if cur_lines:
                sections.append((cur_heading, "\n".join(cur_lines).strip()))
            cur_heading = line[3:].strip()
            cur_lines = []
        else:
            cur_lines.append(line)
    if cur_lines:
        sections.append((cur_heading, "\n".join(cur_lines).strip()))
    return [(h, b) for h, b in sections if b]


def _ensure_crawl_log() -> list[list[str]]:
    if not CRAWL_LOG_CSV.exists():
        with open(CRAWL_LOG_CSV, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerow(CRAWL_LOG_HEADERS)
        return []
    with open(CRAWL_LOG_CSV, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return rows[1:] if len(rows) > 1 else []


def append_crawl_log(
    *,
    topic: str,
    doc_type: str,
    source: str,
    url: str,
    summary: str,
    target_file: str,
    status: str = "Đã nạp KB",
) -> None:
    existing = _ensure_crawl_log()
    next_stt = str(len(existing) + 1)
    today = dt.date.today().isoformat()
    row = [next_stt, today, topic, doc_type, source, url, summary, target_file, status]
    with open(CRAWL_LOG_CSV, "a", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerow(row)


def _sheet_xml(rows: list[list[str]], col_widths: list[int]) -> str:
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths, 1)
    )
    row_xml_parts: list[str] = []
    for r_idx, row in enumerate(rows, 1):
        style_id = "1" if r_idx == 1 else ("2" if r_idx % 2 == 0 else "3")
        ht = ' ht="26" customHeight="1"' if r_idx == 1 else ""
        cells: list[str] = []
        for c_idx, val in enumerate(row, 1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            # Excel cell character limit is 32,767 chars; cap safely
            txt = str(val or "")[:32000]
            cells.append(
                f'<c r="{ref}" t="inlineStr" s="{style_id}"><is><t xml:space="preserve">{escape(txt)}</t></is></c>'
            )
        row_xml_parts.append(f'<row r="{r_idx}"{ht}>{"".join(cells)}</row>')

    last_col = _col_letter(len(col_widths))
    last_row = max(1, len(rows))
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        '<sheetFormatPr defaultRowHeight="20"/>'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        f'<autoFilter ref="A1:{last_col}{last_row}"/>'
        "</worksheet>"
    )


def write_xlsx(path: Path, sheets: list[tuple[str, list[list[str]], list[int]]]) -> None:
    content_types_sheets = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, len(sheets) + 1)
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        f"{content_types_sheets}"
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    wb_sheets = "".join(
        f'<sheet name="{escape(name[:31])}" sheetId="{i}" r:id="rId{i}"/>'
        for i, (name, _, _) in enumerate(sheets, 1)
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{wb_sheets}</sheets>"
        "</workbook>"
    )
    wb_rels_items = "".join(
        f'<Relationship Id="rId{i}" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(sheets) + 1)
    ) + (
        f'<Relationship Id="rId{len(sheets) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{wb_rels_items}"
        "</Relationships>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<fonts count=\"2\">"
        '<font><sz val="10"/><name val="Segoe UI"/></font>'
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Segoe UI"/></font>'
        "</fonts>"
        "<fills count=\"4\">"
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF4F7FB"/></patternFill></fill>'
        "</fills>"
        "<borders count=\"2\">"
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        '<border>'
        '<left style="thin"><color rgb="FFD9E1EC"/></left>'
        '<right style="thin"><color rgb="FFD9E1EC"/></right>'
        '<top style="thin"><color rgb="FFD9E1EC"/></top>'
        '<bottom style="thin"><color rgb="FFD9E1EC"/></bottom>'
        "<diagonal/></border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="4">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1">'
        '<alignment vertical="top" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">'
        '<alignment vertical="top" wrapText="1"/></xf>'
        "</cellXfs>"
        "</styleSheet>"
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", styles)
        for i, (_, rows, widths) in enumerate(sheets, 1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(rows, widths))


def build_excel() -> tuple[int, int, int]:
    today = dt.date.today().isoformat()
    doc_rows: list[list[str]] = [[
        "STT",
        "doc_id",
        "Nhóm (doc_type)",
        "Chủ đề / Tiêu đề",
        "Loại nguồn",
        "Nguồn tham khảo / Căn cứ",
        "URL gốc (nếu cào web)",
        "Tags",
        "Số chunks",
        "Tóm tắt các mục",
        "Nội dung đầy đủ (.md)",
        "File đích",
        "Ngày cập nhật",
    ]]
    chunk_rows: list[list[str]] = [[
        "STT",
        "chunk_id",
        "doc_id",
        "Nhóm (doc_type)",
        "Tiêu đề bài",
        "Mục (Section)",
        "Nội dung Chunk",
        "Khối Lưu ý an toàn (Parent Safety)",
    ]]

    doc_stt = 0
    chunk_stt = 0
    for path in sorted(KB_DOCS_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        fm, body = _parse_frontmatter(raw)
        doc_id = str(fm.get("doc_id", path.stem))
        doc_type = str(fm.get("doc_type", "general"))
        title = str(fm.get("title", path.stem))
        tags = ", ".join(fm.get("tags", [])) if isinstance(fm.get("tags"), list) else str(fm.get("tags", ""))
        sections = _parse_sections(body)

        default_kind, default_src = CURATED_PROVENANCE.get(
            doc_id, ("Biên soạn chuẩn hóa (Curated)", "Tài liệu tri thức nội bộ dự án")
        )
        source_url = str(fm.get("source_url", "")).strip()
        source_kind = str(fm.get("source_type", "Cào web (Crawled)" if source_url else default_kind))
        source_ref = str(fm.get("source", default_src))
        updated_at = str(fm.get("updated_at", today))

        section_summary = " • ".join(h for h, _ in sections)
        doc_stt += 1
        doc_rows.append([
            str(doc_stt),
            doc_id,
            doc_type,
            title,
            source_kind,
            source_ref,
            source_url or "— (Chưa cào URL ngoài)",
            tags,
            str(len(sections)),
            section_summary,
            body,
            path.name,
            updated_at,
        ])

        safety_blocks = [
            f"## {h}\n{txt}"
            for h, txt in sections
            if any(kw in h.lower() for kw in ("lưu ý", "an toàn", "cảnh báo", "cờ đỏ", "y khoa", "cấm"))
        ]
        parent_safety = "\n".join(safety_blocks).strip()
        for idx, (sec_title, sec_body) in enumerate(sections, 1):
            chunk_stt += 1
            chunk_rows.append([
                str(chunk_stt),
                f"{doc_id}#s{idx}",
                doc_id,
                doc_type,
                title,
                sec_title,
                sec_body,
                parent_safety,
            ])

    crawl_rows = [CRAWL_LOG_HEADERS, *_ensure_crawl_log()]

    write_xlsx(
        OUT_XLSX,
        [
            ("Danh Muc 30 Tai Lieu KB", doc_rows, [6, 15, 24, 42, 26, 44, 34, 34, 11, 46, 75, 34, 14]),
            ("Chi Tiet Chunks RAG", chunk_rows, [6, 18, 15, 24, 38, 34, 72, 48]),
            ("Nhat Ky Cao Web (Crawl Log)", crawl_rows, [6, 14, 32, 24, 30, 44, 60, 32, 20]),
        ],
    )
    return doc_stt, chunk_stt, len(crawl_rows) - 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync Skincare RAG KB & Crawl Log to Excel (.xlsx)")
    parser.add_argument("--log-crawl", action="store_true", help="Append a new crawled web source before rebuilding Excel")
    parser.add_argument("--topic", default="", help="Topic / title of the crawled source")
    parser.add_argument("--doc-type", default="science_mechanisms", help="Canonical doc_type namespace")
    parser.add_argument("--source", default="", help="Source organization / website name")
    parser.add_argument("--url", default="", help="Original crawled URL")
    parser.add_argument("--summary", default="", help="Extracted content summary")
    parser.add_argument("--file", default="", help="Target .md file inside kb_docs/")
    parser.add_argument("--status", default="Đã nạp KB", help="Review status")
    args = parser.parse_args(argv)

    if args.log_crawl:
        if not args.topic or not args.url:
            print("Error: --log-crawl requires --topic and --url", file=sys.stderr)
            return 2
        append_crawl_log(
            topic=args.topic,
            doc_type=args.doc_type,
            source=args.source or "Web Source",
            url=args.url,
            summary=args.summary,
            target_file=args.file,
            status=args.status,
        )

    n_docs, n_chunks, n_crawls = build_excel()
    print(f"Synced {OUT_XLSX}: {n_docs} KB docs, {n_chunks} chunks, {n_crawls} crawl-log entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
