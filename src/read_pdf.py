from PyPDF2 import PdfReader

def read_pdf_from_page(path: str, start_page: int = 11, limit: int = 10000) -> str:
    reader = PdfReader(path)
    out = []
    total = 0

    start_idx = start_page - 1

    for i in range(start_idx, len(reader.pages)):
        page = reader.pages[i]
        txt = page.extract_text() or ""

        need = limit - total
        if need <= 0:
            break

        out.append(txt[:need])
        total += len(txt[:need])

        if total >= limit:
            break

    return "".join(out)

