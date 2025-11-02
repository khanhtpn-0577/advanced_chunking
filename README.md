# Semantic Chunking sử dụng LLM

## Giới thiệu
Dự án thực hiện semantic chunking cho tài liệu PDF bằng LLM (GPT). Thay vì cắt theo độ dài cố định, hệ thống dùng mô hình để phát hiện dấu hiệu chuyển ý và chỉ lấy phần văn bản trọn nghĩa làm `chunk_text`, phần dư sau điểm chuyển ý đưa vào `redundant_text`. Mỗi chunk kèm `metadata` gồm tên tài liệu, mục trong mục lục tương ứng và ý con (nếu có).

## Pipeline
1) Extract PDF → text  
2) Extract MỤC LỤC  
3) Chunking bằng LLM với input: (tên tài liệu, mục lục (text), đoạn ~500 từ)
   - Output mỗi lần gọi:
     ```
     {
       "metadata": { "document_name": "...", "toc_section": "...", "subsection": "..." },
       "chunk_text": "...",
       "redundant_text": "..."
     }
     ```
   - Regex lấy `metadata`, `chunk_text` để lưu kết quả; dựa vào `redundant_text` để xác định cửa sổ kế tiếp.
4) Lưu từng chunk ra `result/chunk_XXX.json`

## Hướng dẫn chạy

### 1) Cài đặt phụ thuộc
```bash
pip install -r requirements.txt
```

### 2) Tại folder gốc, chạy:
```bash
python -m src.chunking
```
