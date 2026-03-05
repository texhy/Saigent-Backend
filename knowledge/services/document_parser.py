"""
Document Parser Service

Parses various document formats (PDF, DOCX, TXT, etc.) and extracts text content.
"""

import os
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Supported file extensions and their MIME types
SUPPORTED_EXTENSIONS = {
    '.pdf': 'application/pdf',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.doc': 'application/msword',
    '.txt': 'text/plain',
    '.md': 'text/markdown',
    '.csv': 'text/csv',
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


class DocumentParser:
    """Parse various document formats and extract text content."""
    
    def __init__(self):
        self.supported_extensions = SUPPORTED_EXTENSIONS
    
    def parse(self, file_path: str) -> str:
        """
        Parse a document and return its text content.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Extracted text content
            
        Raises:
            ValueError: If file type is not supported
            FileNotFoundError: If file doesn't exist
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        ext = path.suffix.lower()
        
        if ext not in self.supported_extensions:
            raise ValueError(f"Unsupported file type: {ext}. Supported: {list(self.supported_extensions.keys())}")
        
        # Check file size
        file_size = path.stat().st_size
        if file_size > MAX_FILE_SIZE:
            raise ValueError(f"File too large: {file_size / (1024*1024):.1f}MB. Maximum: {MAX_FILE_SIZE / (1024*1024)}MB")
        
        logger.info(f"📄 Parsing document: {path.name} ({ext})")
        
        # Route to appropriate parser
        if ext == '.pdf':
            return self._parse_pdf(file_path)
        elif ext == '.docx':
            return self._parse_docx(file_path)
        elif ext == '.doc':
            return self._parse_doc(file_path)
        elif ext in ['.txt', '.md']:
            return self._parse_text(file_path)
        elif ext == '.csv':
            return self._parse_csv(file_path)
        else:
            raise ValueError(f"No parser available for: {ext}")
    
    def _parse_pdf(self, file_path: str) -> str:
        """Parse PDF file and extract text."""
        try:
            from PyPDF2 import PdfReader
            
            reader = PdfReader(file_path)
            text_parts = []
            
            for page_num, page in enumerate(reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                except Exception as e:
                    logger.warning(f"⚠️ Error extracting text from page {page_num}: {e}")
                    continue
            
            text = "\n\n".join(text_parts)
            logger.info(f"✅ Extracted {len(text)} characters from PDF ({len(reader.pages)} pages)")
            return text
            
        except ImportError:
            raise ImportError("PyPDF2 is required for PDF parsing. Install with: pip install PyPDF2")
        except Exception as e:
            logger.error(f"❌ Error parsing PDF: {e}")
            raise ValueError(f"Failed to parse PDF: {e}")
    
    def _parse_docx(self, file_path: str) -> str:
        """Parse DOCX file and extract text."""
        try:
            from docx import Document
            
            doc = Document(file_path)
            text_parts = []
            
            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = [cell.text for cell in row.cells if cell.text.strip()]
                    if row_text:
                        text_parts.append(" | ".join(row_text))
            
            text = "\n\n".join(text_parts)
            logger.info(f"✅ Extracted {len(text)} characters from DOCX")
            return text
            
        except ImportError:
            raise ImportError("python-docx is required for DOCX parsing. Install with: pip install python-docx")
        except Exception as e:
            logger.error(f"❌ Error parsing DOCX: {e}")
            raise ValueError(f"Failed to parse DOCX: {e}")
    
    def _parse_doc(self, file_path: str) -> str:
        """Parse legacy DOC file.
        
        Note: For full .doc support, antiword or similar tool is needed.
        This is a basic fallback that may not work for all .doc files.
        """
        logger.warning("⚠️ Legacy .doc format - attempting basic text extraction")
        
        try:
            # Try to read as binary and extract text
            with open(file_path, 'rb') as f:
                content = f.read()
            
            # Simple extraction - look for text between null bytes
            # This is a basic fallback and may not work perfectly
            text = content.decode('utf-8', errors='ignore')
            
            # Clean up the text
            import re
            text = re.sub(r'[^\x20-\x7E\n\r\t]', ' ', text)
            text = re.sub(r'\s+', ' ', text)
            
            if len(text.strip()) < 100:
                raise ValueError("Could not extract meaningful text from .doc file. Please convert to .docx format.")
            
            logger.info(f"✅ Extracted {len(text)} characters from DOC (basic extraction)")
            return text.strip()
            
        except Exception as e:
            logger.error(f"❌ Error parsing DOC: {e}")
            raise ValueError(f"Failed to parse .doc file. Please convert to .docx format. Error: {e}")
    
    def _parse_text(self, file_path: str) -> str:
        """Parse plain text or markdown file."""
        try:
            # Try to detect encoding
            try:
                import chardet
                with open(file_path, 'rb') as f:
                    raw_data = f.read()
                detected = chardet.detect(raw_data)
                encoding = detected.get('encoding', 'utf-8') or 'utf-8'
            except ImportError:
                encoding = 'utf-8'
            
            with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                text = f.read()
            
            logger.info(f"✅ Read {len(text)} characters from text file")
            return text
            
        except Exception as e:
            logger.error(f"❌ Error parsing text file: {e}")
            raise ValueError(f"Failed to parse text file: {e}")
    
    def _parse_csv(self, file_path: str) -> str:
        """Parse CSV file and convert to text representation."""
        try:
            import csv
            
            # Detect encoding
            try:
                import chardet
                with open(file_path, 'rb') as f:
                    raw_data = f.read()
                detected = chardet.detect(raw_data)
                encoding = detected.get('encoding', 'utf-8') or 'utf-8'
            except ImportError:
                encoding = 'utf-8'
            
            text_parts = []
            
            with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                reader = csv.reader(f)
                headers = None
                
                for row_num, row in enumerate(reader):
                    if row_num == 0:
                        headers = row
                        text_parts.append("Headers: " + " | ".join(row))
                    else:
                        if headers:
                            # Create key-value pairs
                            pairs = [f"{headers[i]}: {row[i]}" for i in range(min(len(headers), len(row))) if row[i].strip()]
                            if pairs:
                                text_parts.append(", ".join(pairs))
                        else:
                            text_parts.append(" | ".join(row))
                    
                    # Limit rows to prevent huge files
                    if row_num > 1000:
                        text_parts.append(f"... (truncated, {row_num}+ rows)")
                        break
            
            text = "\n".join(text_parts)
            logger.info(f"✅ Converted CSV to {len(text)} characters of text")
            return text
            
        except Exception as e:
            logger.error(f"❌ Error parsing CSV: {e}")
            raise ValueError(f"Failed to parse CSV: {e}")
    
    def get_file_info(self, file_path: str) -> dict:
        """Get information about a file."""
        path = Path(file_path)
        
        return {
            'name': path.name,
            'extension': path.suffix.lower(),
            'size_bytes': path.stat().st_size if path.exists() else 0,
            'size_mb': round(path.stat().st_size / (1024 * 1024), 2) if path.exists() else 0,
            'supported': path.suffix.lower() in self.supported_extensions,
        }


def get_supported_extensions() -> list:
    """Return list of supported file extensions."""
    return list(SUPPORTED_EXTENSIONS.keys())


def get_supported_mime_types() -> list:
    """Return list of supported MIME types."""
    return list(SUPPORTED_EXTENSIONS.values())

