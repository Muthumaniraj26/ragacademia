import re
from typing import List, Dict, Any
from pypdf import PdfReader


class PDFParsingError(Exception):
    """Custom exception for PDF parsing failures."""
    pass


def extract_text_and_pages(pdf_path: str) -> List[Dict[str, Any]]:
    """
    Extracts text page by page from a PDF file.
    Returns a list of dicts with keys 'page_number' (1-based) and 'text'.
    Raises PDFParsingError if the PDF is empty, unreadable, or invalid.
    """
    try:
        reader = PdfReader(pdf_path)
    except Exception as e:
        raise PDFParsingError(f"Failed to read PDF file structure: {str(e)}")

    num_pages = len(reader.pages)
    if num_pages == 0:
        raise PDFParsingError("The PDF document has 0 pages.")

    pages_data = []
    total_extracted_length = 0

    for idx in range(num_pages):
        try:
            page = reader.pages[idx]
            text = page.extract_text() or ""
            # Clean up whitespace issues
            text = re.sub(r'\s+', ' ', text).strip()
            if text:
                pages_data.append({
                    "page_number": idx + 1,
                    "text": text
                })
                total_extracted_length += len(text)
        except Exception as e:
            # Continue reading other pages but note the error if needed
            continue

    if total_extracted_length == 0:
        raise PDFParsingError(
            "No readable text could be extracted from the PDF. It might be scanned/image-only or encrypted."
        )

    return pages_data


def chunk_text(pages_data: List[Dict[str, Any]], chunk_size: int = 2400, overlap: int = 400) -> List[Dict[str, Any]]:
    """
    Chunks the extracted text using a sliding window across the entire document.
    Maintains a mapping of characters to pages to track which pages contain each chunk.
    
    Args:
        pages_data: List of dicts with 'page_number' and 'text'.
        chunk_size: Target size of each chunk in characters.
        overlap: Character overlap between consecutive chunks.
        
    Returns:
        A list of dictionaries representing chunks:
        {
            "chunk_index": int,
            "text": str,
            "pages": List[int],  # List of page numbers this chunk spans
            "page_label": str    # User-friendly label (e.g. "Page 3" or "Pages 4-5")
        }
    """
    if not pages_data:
        return []

    # Assemble full text and build a map of character indices to page numbers
    full_text_parts = []
    char_page_map = []  # List of tuples (start_char_idx, end_char_idx, page_number)
    
    current_char_idx = 0
    for page in pages_data:
        text = page["text"]
        page_num = page["page_number"]
        if not text:
            continue
            
        # Add a space as separator between pages if there's existing text
        if current_char_idx > 0:
            full_text_parts.append(" ")
            current_char_idx += 1
            
        start_idx = current_char_idx
        full_text_parts.append(text)
        current_char_idx += len(text)
        end_idx = current_char_idx
        
        char_page_map.append((start_idx, end_idx, page_num))
        
    full_text = "".join(full_text_parts)
    text_len = len(full_text)
    
    chunks = []
    chunk_index = 0
    start = 0
    
    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunk_text_slice = full_text[start:end].strip()
        
        if chunk_text_slice:
            # Find which pages are covered by this character slice [start, end]
            covered_pages = []
            for page_start, page_end, page_num in char_page_map:
                # Check for overlap between [start, end] and [page_start, page_end]
                if max(start, page_start) < min(end, page_end):
                    covered_pages.append(page_num)
            
            # Format page label
            if not covered_pages:
                page_label = "Unknown"
            elif len(covered_pages) == 1:
                page_label = f"Page {covered_pages[0]}"
            else:
                page_label = f"Pages {covered_pages[0]}-{covered_pages[-1]}"
                
            chunks.append({
                "chunk_index": chunk_index,
                "text": chunk_text_slice,
                "pages": covered_pages,
                "page_label": page_label
            })
            chunk_index += 1
            
        # Move start window forward
        if end == text_len:
            break
        start += (chunk_size - overlap)
        
    return chunks
