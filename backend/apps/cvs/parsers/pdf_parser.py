from pypdf import PdfReader
from pypdf.errors import PdfReadError

from . import CVParseError, ExtractedText

MAX_PAGES = 20

PASSWORD_MESSAGE = 'File PDF được đặt mật khẩu. Vui lòng tải lên bản không có mật khẩu.'
BROKEN_MESSAGE = 'Không đọc được file PDF (file hỏng hoặc cấu trúc không được hỗ trợ).'


def extract_text(file) -> ExtractedText:
    try:
        reader = PdfReader(file)
        if reader.is_encrypted and not reader.decrypt(''):
            raise CVParseError(PASSWORD_MESSAGE)
        page_count = len(reader.pages)
        texts = [page.extract_text() or '' for page in reader.pages[:MAX_PAGES]]
    except CVParseError:
        raise
    except PdfReadError as exc:
        message = PASSWORD_MESSAGE if 'decrypt' in str(exc).lower() else BROKEN_MESSAGE
        raise CVParseError(message) from exc
    except Exception as exc:
        raise CVParseError(BROKEN_MESSAGE) from exc
    return ExtractedText(text='\n'.join(texts), page_count=page_count)
