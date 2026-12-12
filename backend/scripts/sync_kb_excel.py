"""Sync the Skincare RAG Knowledge Base (18 canonical kb_docs/*.md + crawl_log.csv) into:
  1. Multi-sheet Excel catalog (kb_sources_catalog.xlsx — 4 sheets including References table)
  2. Single unified Master Skincare Handbook (master_skincare_handbook.md)

Zero external dependencies (pure Python stdlib OpenXML .xlsx writer) so it runs identically
on Windows, Linux, and GitHub Codespaces.

Usage:
  1. Rebuild 4-sheet Excel + Master Handbook from current kb_docs/ and crawl_log.csv:
       python scripts/sync_kb_excel.py
  2. Log a newly crawled external source and rebuild automatically:
       python scripts/sync_kb_excel.py --log-crawl \
         --topic "Acne Guidelines 2024" \
         --doc-type science_mechanisms \
         --source "American Academy of Dermatology (AAD)" \
         --url "https://www.aad.org/..." \
         --summary "Tom tat noi dung cao..." \
         --file "03_acne_types_and_malassezia.md"
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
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
OUT_HANDBOOK = DATA_DIR / "master_skincare_handbook.md"

# Mapping each canonical chapter to the 8 official Web Concerns (models.Concern)
WEB_8_CONCERNS: list[tuple[str, str, str]] = [
    ("acne", "Mụn", "Mụn ẩn/đầu trắng, mụn viêm mức 1–2, mụn nấm Malassezia (FA-Safe); cờ đỏ mụn bọc/nang mức 3"),
    ("pores", "Lỗ chân lông, mụn đầu đen", "Lỗ chân lông to do dầu thừa/lão hóa, mụn đầu đen hở miệng, phân biệt sợi bã nhờn sinh lý"),
    ("dark_spots", "Thâm, sạm", "Thâm đỏ PIE, thâm đen/nâu PIH, tàn nhang, nám nông/nám mảng (cờ đỏ nám chân sâu/Bớt Hori)"),
    ("dullness", "Da xỉn màu", "Da kém rạng rỡ, xỉn vàng do oxy hóa/đường hóa (Glycation), dày sừng bề mặt"),
    ("dehydration", "Thiếu nước, bong tróc", "Da khô thiếu dầu, da thiếu nước tiết dầu bù (TEWL), bong vảy hanh khô/điều hòa"),
    ("aging", "Lão hoá, nếp nhăn", "Quang lão hóa (Photoaging/UVA/MMPs), suy giảm collagen sau tuổi 25, nếp nhăn mảnh"),
    ("redness", "Đỏ, dễ kích ứng", "Da nhạy cảm bẩm sinh (IFSI), vỡ hàng rào mắc phải, viêm da tiếp xúc; cờ đỏ Rosacea/corticoid"),
    ("oiliness", "Bóng dầu", "Tuyến bã nhờn hoạt động mạnh, phân biệt da dầu thật vs thiếu nước, chọn kết cấu kiềm dầu"),
]

CHAPTER_WEB_CONCERNS: dict[str, str] = {
    "KB-SCI-01": "dehydration, redness, aging, dullness",
    "KB-SCI-02": "oiliness, pores, dark_spots, aging, redness",
    "KB-SCI-03": "acne, pores, oiliness",
    "KB-SCI-04": "dark_spots, dullness, redness",
    "KB-DIAG-01": "oiliness, dehydration, redness",
    "KB-DIAG-02": "acne, pores, dark_spots, dullness, dehydration, aging, redness, oiliness",
    "KB-ACT-01": "aging, acne, pores, dark_spots",
    "KB-ACT-02": "acne, pores, dark_spots, dullness, oiliness",
    "KB-ACT-03": "dark_spots, dullness, aging, oiliness",
    "KB-ACT-04": "dehydration, redness, aging",
    "KB-ACT-05": "acne, oiliness, pores, redness",
    "KB-ACT-06": "aging, dullness, redness, dehydration",
    "KB-RTN-01": "acne, oiliness, dehydration, redness, dark_spots",
    "KB-RTN-02": "acne, pores, dark_spots, dullness, dehydration, aging, redness, oiliness",
    "KB-RTN-03": "dehydration, oiliness, redness, dark_spots",
    "KB-RTN-04": "acne, pores, dark_spots, dullness, dehydration, aging, redness, oiliness",
    "KB-TRBL-01": "acne, redness, dehydration, oiliness",
    "KB-TRBL-02": "acne, redness, dark_spots, dullness",
    "KB-LIFE-01": "acne, oiliness, dehydration, dark_spots, dullness, aging, redness",
    "KB-LIFE-02": "acne, redness, dehydration, dullness, dark_spots, aging",
}

# Canonical 18-chapter provenance fallback descriptions
CURATED_PROVENANCE: dict[str, tuple[str, str]] = {
    "KB-SCI-01": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/PMC)", "Cấu trúc 3 tầng da, TEWL, Acid Mantle, Microbiome & Cơ chế Lão hóa"),
    "KB-SCI-02": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD/FDA)", "Khoa học Làm sạch (Double Cleansing, Syndet) & Quang bảo vệ UV"),
    "KB-SCI-03": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD/DermNet)", "Phân loại Mụn theo AAD 2024 & Viêm nang lông nấm Malassezia"),
    "KB-SCI-04": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/DermNet)", "Sắc tố da châu Á: Thâm đỏ PIE, Thâm đen PIH & Nám mảng/chân sâu"),
    "KB-DIAG-01": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/IFSI)", "Nhận diện 4 loại da gốc, Da thiếu nước, Hội chứng Da nhạy cảm IFSI & Dung nạp"),
    "KB-DIAG-02": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD)", "Cây nhận diện 6 dạng Mụn, 5 dạng Đốm sắc tố & Cờ đỏ Y khoa"),
    "KB-ACT-01": ("Biên soạn kiểm chứng học thuật (Curated + PubMed)", "Họ Retinoids (Retinol, Retinal, Bakuchiol, Liposome) & Ranh giới thuốc kê đơn Rx"),
    "KB-ACT-02": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/Cochrane)", "Họ Acid Tẩy TBC (BHA, LHA, AHA, PHA, Enzyme) & Azelaic Acid"),
    "KB-ACT-03": ("Biên soạn kiểm chứng học thuật (Curated + PubMed)", "Họ Dưỡng sáng & Chống oxy hóa (Vit C, Ferulic, B3, NAG, Arbutin, Kojic, Thiamidol, TXA, Melasyl, Glutathione)"),
    "KB-ACT-04": ("Biên soạn kiểm chứng học thuật (Curated + PubMed)", "Họ Phục hồi, Lipid 3:1:1, B5, Ectoin, Beta-Glucan, Squalane & Peptides"),
    "KB-ACT-05": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD)", "Họ Trị mụn OTC (BPO 2.5%, Sulfur, HOCl, IPPN), Làm dịu Cica & Kiềm dầu"),
    "KB-ACT-06": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/FDA)", "Công nghệ Biotech (Spicule, PDRN, Exosome, Lên men) & Giải mã Full INCI"),
    "KB-RTN-01": ("Biên soạn kiểm chứng học thuật (Curated + PubMed)", "Thứ tự thoa 7 Tầng (LT01–LT19), Mặt nạ, Chấm/Dán mụn, Slugging, KCN–Makeup, Thiết bị & Kết cấu"),
    "KB-RTN-02": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD)", "Lộ trình Onboarding 4 đợt, Patch Test (AAD/ROAT), Sandwich, Short-Contact & Khung thời gian kỳ vọng"),
    "KB-RTN-03": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD)", "Điều chỉnh Routine theo 2 mùa khí hậu VN & Chăm sóc Sau Thủ thuật Clinic"),
    "KB-RTN-04": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD)", "Hướng dẫn Cách sử dụng chuẩn 19 Loại sản phẩm (LT01–LT19) & An toàn Mắt–Mi–Môi"),
    "KB-TRBL-01": ("Biên soạn kiểm chứng học thuật (Curated + PubMed)", "Đẩy mụn Purging vs Breakout vs Kích ứng, Cấp cứu Hàng rào & Khắc phục Vón cục Pilling"),
    "KB-TRBL-02": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD/FDA)", "Xử lý Dị ứng 72h, Mụn vỡ & Chấm mụn, Sẹo rỗ/Tam giác nguy hiểm, Hạn PAO & Bảo quản"),
    "KB-LIFE-01": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/AAD)", "Bối cảnh Lối sống VN (Ăn uống, Ngủ/Stress, Maskne, Gym, Điều hòa), Mắt/Môi/Cổ, KP & 10 Lầm tưởng"),
    "KB-LIFE-02": ("Biên soạn kiểm chứng học thuật (Curated + PubMed/JAAD)", "Giải mã Nhãn mác Marketing (Non-comedogenic, Hypoallergenic, Paraben-free, Clean Beauty) & Bụi mịn PM2.5, Ánh sáng xanh màn hình, Đi bơi hồ Clo"),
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

_REF_ID_RE = re.compile(r"\b(PMID:\d+|PMC\d+)\b")
_DOI_RE = re.compile(r"\bDOI:([^\s|,;]+)", re.IGNORECASE)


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


def _classify_source_type(url: str, source_org: str) -> str:
    u = (url or "").lower()
    s = (source_org or "").lower()
    if "pubmed.ncbi.nlm.nih.gov" in u or "pmid:" in s:
        return "PubMed (Peer-Reviewed)"
    if "pmc.ncbi.nlm.nih.gov" in u or "pmc" in s:
        return "PubMed Central / NIH (Open Access)"
    if "aad.org" in u or "jaad" in u or "american academy of dermatology" in s:
        return "AAD Clinical Guideline / Education"
    if "fda.gov" in u or "food and drug administration" in s:
        return "US FDA Regulatory / Safety"
    if "dermnetnz.org" in u or "dermnet" in s:
        return "DermNet NZ Dermatology Reference"
    return "Tài liệu chuyên ngành"


def _extract_ref_key(url: str, source_org: str) -> tuple[str, str]:
    """Return (dedup_key, display_id_string) for a reference row."""
    m_pmid = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", url or "")
    m_pmc = re.search(r"pmc\.ncbi\.nlm\.nih\.gov/articles/(PMC\d+)", url or "", re.IGNORECASE)
    m_doi = _DOI_RE.search(source_org or "")
    parts: list[str] = []
    key = (url or "").strip().rstrip("/").lower()
    if m_pmid:
        pmid = f"PMID:{m_pmid.group(1)}"
        parts.append(pmid)
        key = pmid
    elif m_pmc:
        pmc = m_pmc.group(1).upper()
        parts.append(pmc)
        key = pmc
    if m_doi:
        parts.append(f"DOI:{m_doi.group(1)}")
    return key, " | ".join(parts) if parts else "—"


def _license_note(source_type: str, status: str) -> str:
    if "PubMed" in source_type:
        return f"{status} • Trích dẫn metadata/abstract theo NCBI/PubMed Disclaimer & Policies"
    if "FDA" in source_type:
        return f"{status} • Tài liệu an toàn công cộng US FDA"
    if "AAD" in source_type:
        return f"{status} • Tóm tắt & đối chiếu chuẩn lâm sàng AAD"
    if "DermNet" in source_type:
        return f"{status} • Tóm tắt biên tập (CC BY-NC-ND DermNet)"
    return status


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
        '<fonts count="2">'
        '<font><sz val="10"/><name val="Segoe UI"/></font>'
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Segoe UI"/></font>'
        "</fonts>"
        '<fills count="4">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF4F7FB"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        "<border>"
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


def build_excel_and_handbook() -> tuple[int, int, int, int]:
    today = dt.date.today().isoformat()
    doc_rows: list[list[str]] = [[
        "STT",
        "doc_id",
        "Nhóm (doc_type)",
        "8 Vấn đề da liên quan (Web Concerns)",
        "Chủ đề / Tiêu đề",
        "Loại nguồn",
        "Nguồn tham khảo / Căn cứ",
        "URL đại diện",
        "Tags",
        "Số chunks",
        "Số trích dẫn inline",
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
        "Tiêu đề chương",
        "Mục (Section)",
        "Độ dài (ký tự)",
        "Trích dẫn inline (PMID/PMC)",
        "Nội dung Chunk",
        "Khối Lưu ý an toàn (Parent Safety)",
    ]]

    # Maps for cross-linking References -> Chapters & ## Sections
    file_to_doc_id: dict[str, str] = {}
    ref_to_chapters: dict[str, set[str]] = {}
    ref_to_sections: dict[str, list[str]] = {}
    handbook_chapters: list[tuple[str, str, str, str, str]] = []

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
        file_to_doc_id[path.name] = doc_id

        default_kind, default_src = CURATED_PROVENANCE.get(
            doc_id, ("Biên soạn chuẩn hóa (Curated)", "Tài liệu tri thức nội bộ dự án")
        )
        source_url = str(fm.get("source_url", "")).strip()
        source_id = str(fm.get("source_id", "")).strip()
        source_kind = str(fm.get("source_type", "Cào web (Crawled)" if source_url else default_kind))
        source_ref = str(fm.get("source", default_src))
        if source_id and source_id not in source_ref:
            source_ref = f"{source_ref} [{source_id}]"
        updated_at = str(fm.get("updated_at", today))

        doc_inline_refs = sorted(set(_REF_ID_RE.findall(body)))
        section_summary = " • ".join(h for h, _ in sections)
        doc_stt += 1
        doc_rows.append([
            str(doc_stt),
            doc_id,
            doc_type,
            CHAPTER_WEB_CONCERNS.get(doc_id, "—"),
            title,
            source_kind,
            source_ref,
            source_url or "—",
            tags,
            str(len(sections)),
            str(len(doc_inline_refs)),
            section_summary,
            body,
            path.name,
            updated_at,
        ])
        handbook_chapters.append((doc_id, doc_type, title, source_ref, body))

        safety_blocks = [
            f"## {h}\n{txt}"
            for h, txt in sections
            if any(kw in h.lower() for kw in ("lưu ý", "an toàn", "cảnh báo", "cờ đỏ", "y khoa", "cấm"))
        ]
        parent_safety = "\n".join(safety_blocks).strip()
        for idx, (sec_title, sec_body) in enumerate(sections, 1):
            sec_refs = sorted(set(_REF_ID_RE.findall(sec_body)))
            for rkey in sec_refs:
                ref_to_chapters.setdefault(rkey, set()).add(doc_id)
                label = f"{doc_id}: {sec_title}"
                if label not in ref_to_sections.setdefault(rkey, []):
                    ref_to_sections[rkey].append(label)
            chunk_stt += 1
            chunk_rows.append([
                str(chunk_stt),
                f"{doc_id}#s{idx}",
                doc_id,
                doc_type,
                title,
                sec_title,
                str(len(sec_body)),
                ", ".join(sec_refs) if sec_refs else "—",
                sec_body,
                parent_safety,
            ])

    # Build deduplicated Sheet 3: References Table (R01..Rxx) from crawl_log.csv + inline mappings
    crawl_entries = _ensure_crawl_log()
    ref_registry: dict[str, dict[str, Any]] = {}
    ref_order: list[str] = []

    for row in crawl_entries:
        if len(row) < 9:
            continue
        _, _, topic, _, source_org, url, summary, target_files, status = row[:9]
        url_clean = (url or "").strip()
        if not url_clean:
            continue
        rkey, id_display = _extract_ref_key(url_clean, source_org)
        stype = _classify_source_type(url_clean, source_org)

        # Map target filenames -> canonical doc_ids
        chapters: set[str] = set(ref_to_chapters.get(rkey, set()))
        for tf in [x.strip() for x in (target_files or "").split(";") if x.strip()]:
            if tf in file_to_doc_id:
                chapters.add(file_to_doc_id[tf])

        sections_applied = list(ref_to_sections.get(rkey, []))

        if rkey not in ref_registry:
            ref_order.append(rkey)
            citation_text = f"{source_org} — {topic}" if topic and topic not in source_org else (source_org or topic)
            ref_registry[rkey] = {
                "source_type": stype,
                "citation": citation_text,
                "ids": id_display,
                "url": url_clean,
                "summary": summary,
                "chapters": chapters,
                "sections": sections_applied,
                "note": _license_note(stype, status),
            }
        else:
            rec = ref_registry[rkey]
            rec["chapters"].update(chapters)
            for s_lbl in sections_applied:
                if s_lbl not in rec["sections"]:
                    rec["sections"].append(s_lbl)
            # Prefer richer PubMed citation (with authors/journal/DOI) over generic stub
            if len(source_org) > len(rec["citation"].split(" — ")[0]):
                rec["citation"] = f"{source_org} — {topic}"
            if id_display != "—" and len(id_display) > len(rec["ids"]):
                rec["ids"] = id_display
            if len(summary) > len(rec["summary"]):
                rec["summary"] = summary

    ref_rows: list[list[str]] = [[
        "Mã Ref",
        "Loại nguồn",
        "Trích dẫn chuẩn (Tác giả / Tổ chức / Tiêu đề)",
        "PMID / PMC / DOI",
        "URL gốc",
        "Tóm tắt bằng chứng chính",
        "Áp dụng tại Chương (doc_id)",
        "Áp dụng tại Mục (## Section)",
        "Ghi chú bản quyền & kiểm duyệt",
    ]]
    for idx, rkey in enumerate(ref_order, 1):
        rec = ref_registry[rkey]
        ref_code = f"R{idx:02d}"
        ch_list = ", ".join(sorted(rec["chapters"])) if rec["chapters"] else "—"
        sec_list = " | ".join(rec["sections"]) if rec["sections"] else "Tham chiếu tổng quát chương"
        ref_rows.append([
            ref_code,
            rec["source_type"],
            rec["citation"],
            rec["ids"],
            rec["url"],
            rec["summary"],
            ch_list,
            sec_list,
            rec["note"],
        ])

    crawl_rows = [CRAWL_LOG_HEADERS, *crawl_entries]

    write_xlsx(
        OUT_XLSX,
        [
            ("Danh Muc 20 Chuong KB", doc_rows, [6, 13, 24, 34, 42, 28, 44, 34, 34, 11, 14, 46, 75, 36, 14]),
            ("Chi Tiet Chunks RAG", chunk_rows, [6, 16, 13, 24, 36, 36, 13, 24, 72, 48]),
            ("Tai Lieu Tham Khao (Refs)", ref_rows, [9, 26, 50, 28, 42, 52, 24, 42, 38]),
            ("Nhat Ky Cao Nguon (Crawl Log)", crawl_rows, [6, 14, 34, 24, 32, 44, 58, 36, 22]),
        ],
    )

    # Generate Single Master Skincare Handbook (.md) stitched from the 18 canonical chapters + References
    hb_lines: list[str] = [
        "# SỔ TAY KIẾN THỨC SKINCARE CHUẨN KHOA HỌC (20 CHƯƠNG CANONICAL RAG — ĐỒNG BỘ 8 VẤN ĐỀ DA)",
        "",
        f"> **Phiên bản biên soạn chuẩn hóa**: `{today}` • **Khung vấn đề da**: `8 vấn đề chính thức trên Web` • **Số chương**: `{doc_stt}` • **Tổng số mục (Chunks RAG)**: `{chunk_stt}` • **Tài liệu tham khảo duy nhất (References)**: `{len(ref_order)}`",
        "> **Phạm vi an toàn**: Kiến thức giáo dục & chăm sóc da mỹ phẩm không kê đơn (OTC). Không thay thế chẩn đoán hay kê đơn của bác sĩ da liễu.",
        "",
        "## Bản đồ 8 Vấn đề da chính thức trên Web",
        "",
        "| STT | Mã Web (`Concern`) | Tên hiển thị | Phạm vi nhánh lâm sàng & Cờ đỏ |",
        "|---|---|---|---|",
        *[f"| {i} | `{code}` | **{label}** | {desc} |" for i, (code, label, desc) in enumerate(WEB_8_CONCERNS, 1)],
        "",
        "## Mục lục 20 Chương Chuẩn hóa",
        "",
    ]
    for i, (did, dtype, title, _, _) in enumerate(handbook_chapters, 1):
        hb_lines.append(f"{i}. **`{did}`** (*{dtype}*) — {title}")
    hb_lines.append("")
    hb_lines.append("---")
    hb_lines.append("")

    for i, (did, dtype, title, src_ref, body) in enumerate(handbook_chapters, 1):
        hb_lines.append(f"# Chương {i:02d} [{did}]: {title}")
        hb_lines.append("")
        hb_lines.append(f"- **Nhóm (`doc_type`)**: `{dtype}`")
        hb_lines.append(f"- **Nguồn kiểm chứng chính**: {src_ref}")
        hb_lines.append("")
        hb_lines.append(body)
        hb_lines.append("")
        hb_lines.append("---")
        hb_lines.append("")

    hb_lines.append("# PHỤ LỤC: BẢNG TÀI LIỆU THAM KHẢO (REFERENCES)")
    hb_lines.append("")
    hb_lines.append("| Mã | Loại nguồn | Trích dẫn & ID | Chương áp dụng | URL |")
    hb_lines.append("|---|---|---|---|---|")
    for row in ref_rows[1:]:
        code, stype, cite, ids, url, _, chs, _, _ = row
        cite_short = cite.replace("|", "/")
        ids_clean = ids.replace("|", "•")
        hb_lines.append(f"| **{code}** | {stype} | {cite_short} (`{ids_clean}`) | `{chs}` | {url} |")
    hb_lines.extend([
        "",
        "---",
        "",
        "**Tuyên bố nguồn dữ liệu học thuật (NCBI / PubMed)**: Các thông tin thư mục và tóm tắt nghiên cứu PubMed/PMC được đối chiếu từ hệ thống NCBI/NLM và tuân thủ [PubMed Disclaimer](https://pubmed.ncbi.nlm.nih.gov/disclaimer/) cùng [NCBI Policies & Disclaimers](https://www.ncbi.nlm.nih.gov/home/about/policies/).",
        "",
    ])
    OUT_HANDBOOK.write_text("\n".join(hb_lines), encoding="utf-8")

    return doc_stt, chunk_stt, len(ref_order), len(crawl_entries)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync Skincare RAG KB (18 chapters) & Crawl Log to 4-sheet Excel + Master Handbook")
    parser.add_argument("--log-crawl", action="store_true", help="Append a new crawled web source before rebuilding")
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

    n_docs, n_chunks, n_refs, n_crawls = build_excel_and_handbook()
    print(
        f"Synced {OUT_XLSX} & {OUT_HANDBOOK}: "
        f"{n_docs} KB chapters, {n_chunks} RAG chunks, {n_refs} unique references, {n_crawls} crawl-log entries."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
