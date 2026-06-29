from PyPDF2 import PdfReader
from docx import Document
import markdown
import os
from html.parser import HTMLParser

class MLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs= True
        self.text = []
    def handle_data(self, d):
        self.text.append(d)
    def get_data(self):
        return ''.join(self.text)

def strip_tags(html):
    s = MLStripper()
    s.feed(html)
    return s.get_data()

class FileParser:
    @staticmethod
    def parse_file(file_path: str) -> str:
        """解析不同格式文件提取文本"""
        ext = os.path.splitext(file_path)[1].lower()
        try:
            if ext == '.pdf':
                return FileParser._parse_pdf(file_path)
            elif ext == '.docx':
                return FileParser._parse_docx(file_path)
            elif ext == '.md':
                return FileParser._parse_md(file_path)
            elif ext == '.txt':
                return FileParser._parse_txt(file_path)
            else:
                return ""
        except Exception as e:
            print(f"文件解析错误: {e}")
            return ""

    @staticmethod
    def _parse_pdf(file_path: str) -> str:
        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text

    @staticmethod
    def _parse_docx(file_path: str) -> str:
        doc = Document(file_path)
        text = ""
        for para in doc.paragraphs:
            text += para.text + "\n"
        return text

    @staticmethod
    def _parse_md(file_path: str) -> str:
        with open(file_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        html = markdown.markdown(md_content)
        return strip_tags(html)

    @staticmethod
    def _parse_txt(file_path: str) -> str:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
