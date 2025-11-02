import pdfplumber
import re

def extract_toc_bai_1_to_49(pdf_path: str):
    toc_items = []
    in_toc = False

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            lines = [l.strip() for l in text.splitlines() if l.strip()]

            for line in lines:
                # Tìm điểm bắt đầu "MỤC LỤC"
                if not in_toc and re.search(r"\bMỤC\s*LỤC\b", line, re.IGNORECASE):
                    in_toc = True
                    continue

                # Nếu đang ở trong phần Mục lục
                if in_toc:
                    # Nếu dòng bắt đầu bằng "Bài" + số
                    m = re.match(r"^Bài\s+(\d+)", line, re.IGNORECASE)
                    if m:
                        bai_num = int(m.group(1))
                        # Làm sạch: bỏ dấu chấm và số trang ở cuối
                        clean_line = re.sub(r"\.{2,}\s*\d+$", "", line).strip()
                        toc_items.append(clean_line)

                        # Dừng nếu đến "Bài 49"
                        if bai_num == 49:
                            return toc_items

                    # Nếu gặp tiêu đề khác (phần sau mục lục)
                    elif re.search(r"^(TÀI LIỆU THAM KHẢO|KẾT LUẬN|PHỤ LỤC)", line, re.IGNORECASE):
                        return toc_items

    return toc_items
