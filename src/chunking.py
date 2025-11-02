import re
import json
from typing import List, Dict, Any, Tuple
from openai import OpenAI
from src.extract_index import *
from src.read_pdf import read_pdf_from_page
from dotenv import load_dotenv
import os
import json


DOCUMENT_NAME = "Dược Lý Học Lâm Sàng"
toc_list = extract_toc_bai_1_to_49("data/duoc_ly_hoc_lam_sang.pdf")
TOC_TEXT = "\n".join(toc_list)

full_text = read_pdf_from_page(
    "data/duoc_ly_hoc_lam_sang.pdf",
    start_page=11,
    limit=5000
)


load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def call_gpt_chunk(
    document_name: str,
    toc_text: str,
    input_text_500_words: str,
    model: str = "gpt-4.1"
) -> str:
    """
    Gọi GPT, yêu cầu chia semantic chunk cho đoạn ~500 từ.
    Yêu cầu output là JSON với:
    {
      "metadata": {
        "document_name": "...",
        "toc_section": "...",
        "subsection": "..."  # nếu có
      },
      "chunk_text": "...",
      "redundant_text": "..."
    }
    - "chunk_text": từ đầu input cho tới ngay trước dấu hiệu chuyển ý
    - "redundant_text": phần còn lại (giữ nguyên văn)
    """
    system_msg = (
        "Bạn là công cụ cắt văn bản theo ngữ nghĩa. "
        "Khi thấy dấu hiệu chuyển ý (chuyển mục, chuyển Bài, tiêu đề mới, đề mục, v.v.), "
        "hãy NGẮT chunk trước vị trí đó. Phần còn lại bỏ vào redundant_text, nguyên văn."
    )

    user_prompt = f"""
Bạn nhận được:
- Tên tài liệu: {document_name}
- Mục lục (dạng text, mỗi dòng là 1 mục): 
{toc_text}

- input_text (khoảng 500 từ):
<<<INPUT_TEXT_START>>>
{input_text_500_words}
<<<INPUT_TEXT_END>>>

YÊU CẦU:
1) Chia semantic chunk: 
   - Lấy "chunk_text" từ đầu input_text đến TRƯỚC dấu hiệu chuyển ý đầu tiên (nếu có).
   - Phần còn lại, giữ nguyên văn và bỏ vào "redundant_text".
2) metadata (bắt buộc) gồm:
   - document_name: đúng tên tài liệu
   - toc_section: ý tương ứng trong mục lục (gần nhất/đúng nhất với nội dung chunk)
   - subsection: ý con nếu có (thường là ý xuất hiện ngay đầu input_text do lần trước đã cắt trước khi chuyển ý)
3) TRẢ VỀ DUY NHẤT MỘT JSON hợp lệ, không thêm bình luận, không markdown. Mẫu:
{{
  "metadata": {{
    "document_name": "…",
    "toc_section": "…",
    "subsection": "…" 
  }},
  "chunk_text": "…",
  "redundant_text": "…"
}}
"""
    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_prompt.strip()}
        ]
    )
    return resp.choices[0].message.content.strip()

# TIỆN ÍCH XỬ LÝ TỪ
def split_words(text: str) -> List[str]:
    # Lấy token đơn giản theo khoảng trắng
    return re.findall(r"\S+", text)

def take_n_words(words: List[str], start: int, n: int) -> Tuple[str, int]:
    """
    Lấy từ 'start' -> 'start+n' từ list words, ghép lại thành text.
    Trả về (segment_text, actual_count).
    """
    seg = words[start:start+n]
    return " ".join(seg), len(seg)

# REGEX TRÍCH JSON FIELD

RE_META_OBJ = re.compile(r'"metadata"\s*:\s*(\{.*?\})', re.DOTALL)
RE_CHUNK_TEXT = re.compile(r'"chunk_text"\s*:\s*"(.*?)"', re.DOTALL)
RE_REDUNDANT = re.compile(r'"redundant_text"\s*:\s*"(.*?)"', re.DOTALL)

def unescape_json_str(s: str) -> str:
    # Bỏ escape JSON kiểu \" \n ...
    try:
        return json.loads(f'"{s}"')
    except Exception:
        # fallback thô
        return s.replace('\\"', '"').replace("\\n", "\n")

# VÒNG LẶP CHÍNH
def semantic_chunk_loop(
    document_name: str,
    toc_text: str,
    full_text: str,
    window_words: int = 500,
    max_iters: int = 10_000
) -> List[Dict[str, Any]]:
    """
    - Lặp qua full_text theo cửa sổ 500 từ.
    - Mỗi vòng gọi GPT -> nhận JSON (metadata, chunk_text, redundant_text).
    - Regex lấy metadata & chunk_text; lưu mảng kết quả.
    - Dựa vào redundant_text để cập nhật vị trí tiếp theo (tránh lặp).
    """
    results: List[Dict[str, Any]] = []

    words = split_words(full_text)
    i = 0
    iters = 0

    while i < len(words) and iters < max_iters:
        iters += 1

        # 1) Lấy 500 từ
        segment, count = take_n_words(words, i, window_words)
        if count == 0:
            break

        # 2) Gọi LLM để chia semantic chunk
        print(f"Iteration {iters}: processing words {i} to {i+count}...")
        raw = call_gpt_chunk(document_name, toc_text, segment)

        # 3) REGEX metadata & chunk_text & redundant_text
        meta_obj = RE_META_OBJ.search(raw)
        chunk_match = RE_CHUNK_TEXT.search(raw)
        redun_match = RE_REDUNDANT.search(raw)

        # (a) metadata
        metadata = {}
        if meta_obj:
            meta_str = meta_obj.group(1)
            try:
                metadata = json.loads(meta_str)
            except Exception:
                # Nếu JSON lỗi, giữ raw (regex theo yêu cầu)
                metadata = {"raw": meta_str}

        # (b) chunk_text
        chunk_text = ""
        if chunk_match:
            chunk_text = unescape_json_str(chunk_match.group(1)).strip()

        # (c) redundant_text
        redundant_text = ""
        if redun_match:
            redundant_text = unescape_json_str(redun_match.group(1)).strip()

        # Lưu kết quả (theo yêu cầu: lưu metadata + chunk_text)
        results.append({
            "metadata": metadata,
            "chunk_text": chunk_text
        })

        # 4) Xác định bước nhảy con trỏ dựa vào redundant_text
        #    - Nếu LLM cắt tại dấu hiệu chuyển ý, redundant_text sẽ là phần sau dấu hiệu đó.
        #    - Ta tìm vị trí redundant_text trong "segment" để biết đã tiêu thụ bao nhiêu từ.
        if redundant_text:
            idx = segment.find(redundant_text)
            if idx > 0:
                consumed_sub = segment[:idx]
                consumed_words = len(consumed_sub.split())
            elif idx == 0:
                # Nếu redundant_text trùng đầu segment (trường hợp hiếm), tránh kẹt vòng lặp
                consumed_words = max(1, len(chunk_text.split()))
            else:
                # Không tìm thấy trong segment => tiêu thụ trọn 500 từ hiện tại
                consumed_words = count
        else:
            # Không có redundant_text => đã ăn hết segment
            consumed_words = count

        # Trường hợp LLM trả chunk_text quá ngắn -> ít nhất cũng nhích 50 từ để tránh kẹt
        if consumed_words <= 0:
            consumed_words = min(50, count)

        i += consumed_words

    return results

if __name__ == "__main__":
    print(f"Full text: ", full_text)
    chunks = semantic_chunk_loop(
        document_name=DOCUMENT_NAME,
        toc_text=TOC_TEXT,
        full_text=full_text,
        window_words=500
    )

    os.makedirs("result", exist_ok=True)

    for k, item in enumerate(chunks, 1):
        file_path = os.path.join("result", f"chunk_{k:03d}.json")
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(item, f, ensure_ascii=False, indent=2)
        print(f"Đã ghi {file_path}")

    for k, item in enumerate(chunks[:3], 1):
        print(f"\n=== CHUNK {k} ===")
        print("Metadata:", item["metadata"])
        print("Chunk_text preview:", item["chunk_text"][:200], "...")
