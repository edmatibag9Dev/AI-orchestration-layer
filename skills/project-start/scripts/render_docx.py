# render_docx.py — skills/project-start/scripts, version 1.1.0
"""Render a Markdown report into a branded Word document."""

import re
import sys
import site
from pathlib import Path

sys.path.insert(0, site.getusersitepackages())

from docx import Document
from docx.shared import RGBColor, Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

NAVY = RGBColor(0x2B, 0x4C, 0x7E)
TEAL_HEX = '2C7A6B'
SHADE_HEX = 'DCE3ED'
CODE_SHADE_HEX = 'F2F4F7'
SCHEMES = ('https', 'http', 'mailto')

TOKEN_RE = re.compile(
    r'`([^`]+)`'
    r'|\*\*(.+?)\*\*'
    r'|\*(.+?)\*'
    r'|\[([^\]]*)\]\(([^)]*)\)'
)


def add_inline(paragraph, text):
    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            paragraph.add_run(text[pos:m.start()])
        g1, g2, g3, g4, g5 = m.groups()
        if g1 is not None:
            r = paragraph.add_run(g1)
            r.font.name = 'IBM Plex Mono'
        elif g2 is not None:
            r = paragraph.add_run(g2)
            r.bold = True
        elif g3 is not None:
            r = paragraph.add_run(g3)
            r.italic = True
        elif g4 is not None:
            add_link(paragraph, g4, g5)
        pos = m.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def add_link(paragraph, text, url):
    scheme = url.split(':')[0].lower() if ':' in url else ''
    if scheme in SCHEMES:
        r_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
        hyperlink = OxmlElement('w:hyperlink')
        hyperlink.set(qn('r:id'), r_id)
        run = OxmlElement('w:r')
        rPr = OxmlElement('w:rPr')
        color = OxmlElement('w:color')
        color.set(qn('w:val'), TEAL_HEX)
        rPr.append(color)
        u = OxmlElement('w:u')
        u.set(qn('w:val'), 'single')
        rPr.append(u)
        run.append(rPr)
        t = OxmlElement('w:t')
        t.text = text
        t.set(qn('xml:space'), 'preserve')
        run.append(t)
        hyperlink.append(run)
        paragraph._p.append(hyperlink)
    else:
        paragraph.add_run(text)


def shade_cell(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:fill'), SHADE_HEX)
    tcPr.append(shd)


def parse_row(line):
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]


def is_separator(cells):
    return all(re.match(r'^[-:]+$', c) for c in cells) if cells else False


def list_type(line):
    stripped = line.lstrip()
    indent = len(line) - len(stripped)
    if stripped.startswith('- ') or stripped.startswith('* '):
        return 'bullet', indent, stripped[2:]
    if re.match(r'\d+\.\s+', stripped):
        return 'number', indent, re.sub(r'^\d+\.\s+', '', stripped)
    return None, indent, line


def set_cell(cell, content, doc, bold=False):
    p0 = cell.paragraphs[0]
    for child in list(p0._p):
        tag = child.tag
        if tag.endswith('}r') or tag.endswith('}hyperlink'):
            p0._p.remove(child)
    parts = content.split('<br>')
    for i, part in enumerate(parts):
        part = part.strip()
        if i == 0:
            p = p0
        else:
            p = cell.add_paragraph()
        text = part
        if part.startswith('- ') or part.startswith('* '):
            text = part[2:]
            try:
                p.style = doc.styles['List Bullet']
            except KeyError:
                pass
        add_inline(p, text)
    if bold:
        for cp in cell.paragraphs:
            for r in cp.runs:
                r.bold = True


def process_table(doc, table_lines):
    rows = [parse_row(line) for line in table_lines]
    if len(rows) > 1 and is_separator(rows[1]):
        header = rows[0]
        data = rows[2:]
    else:
        header = None
        data = rows
    n_cols = max(len(r) for r in rows) if rows else 1
    total = (1 if header else 0) + len(data)
    table = doc.add_table(rows=total, cols=n_cols)
    try:
        table.style = doc.styles['Table Grid']
    except KeyError:
        pass
    ri = 0
    if header:
        for j, c in enumerate(header[:n_cols]):
            cell = table.rows[ri].cells[j]
            set_cell(cell, c, doc, bold=True)
            shade_cell(cell)
        ri += 1
    for row in data:
        for j, c in enumerate(row[:n_cols]):
            set_cell(table.rows[ri].cells[j], c, doc)
        ri += 1


def is_fence(line):
    # Same rule as check_output.py: a line whose stripped text starts with ``` opens or closes a block.
    return line.strip().startswith('```')


def add_code_block(doc, code_lines):
    """One shaded paragraph in IBM Plex Mono; lines kept verbatim (no Markdown parsing), joined by
    line breaks so the block stays together."""
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:fill'), CODE_SHADE_HEX)
    pPr.append(shd)
    p.paragraph_format.left_indent = Inches(0.2)
    for n, code_line in enumerate(code_lines):
        r = p.add_run(code_line.rstrip('\r'))
        r.font.name = 'IBM Plex Mono'
        r.font.size = Pt(9)
        if n < len(code_lines) - 1:
            r.add_break()
    return p


def setup_styles(doc):
    try:
        doc.styles['Normal'].font.name = 'Inter'
    except KeyError:
        pass
    for i in range(1, 5):
        try:
            s = doc.styles['Heading %d' % i]
            s.font.name = 'Fraunces'
            s.font.color.rgb = NAVY
        except KeyError:
            pass


def render(text, out_path):
    doc = Document()
    setup_styles(doc)
    lines = text.split('\n')
    h2_count = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if is_fence(line):
            i += 1
            code_lines = []
            while i < len(lines) and not is_fence(lines[i]):
                code_lines.append(lines[i])
                i += 1
            i += 1  # the closing fence; an unclosed block runs to the end, as in check_output.py
            while code_lines and code_lines[-1].strip() == '':
                code_lines.pop()
            add_code_block(doc, code_lines or [''])
            continue
        if stripped == '':
            i += 1
            continue
        m = re.match(r'^(#{1,4})\s+(.*)', line)
        if m:
            level = len(m.group(1))
            htext = m.group(2).strip()
            p = doc.add_paragraph(style='Heading %d' % level)
            add_inline(p, htext)
            if level == 2:
                h2_count += 1
                if h2_count > 1:
                    p.paragraph_format.page_break_before = True
            i += 1
            continue
        if stripped.startswith('|'):
            tbl_lines = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                tbl_lines.append(lines[i])
                i += 1
            process_table(doc, tbl_lines)
            continue
        lt, indent, content = list_type(line)
        if lt is not None:
            while i < len(lines):
                ll = lines[i]
                if ll.strip() == '':
                    break
                llt, lindent, lcontent = list_type(ll)
                if llt is None:
                    break
                p = doc.add_paragraph()
                if llt == 'bullet':
                    style_name = 'List Bullet 2' if lindent >= 2 else 'List Bullet'
                else:
                    style_name = 'List Number'
                try:
                    p.style = doc.styles[style_name]
                except KeyError:
                    fallback = 'List Bullet' if llt == 'bullet' else 'List Number'
                    try:
                        p.style = doc.styles[fallback]
                    except KeyError:
                        pass
                    if lindent >= 2:
                        p.paragraph_format.left_indent = Inches(0.5)
                add_inline(p, lcontent.strip())
                i += 1
            continue
        para_lines = []
        while i < len(lines):
            ll = lines[i]
            if ll.strip() == '':
                break
            if re.match(r'^#{1,4}\s+', ll) or ll.strip().startswith('|') or is_fence(ll):
                break
            lt2, _, _ = list_type(ll)
            if lt2 is not None:
                break
            para_lines.append(ll)
            i += 1
        ptext = ' '.join(para_lines).strip()
        if ptext:
            p = doc.add_paragraph()
            add_inline(p, ptext)
    doc.save(str(out_path))


def main():
    if len(sys.argv) != 3:
        print("usage: render_docx.py <in.md> <out.docx>", file=sys.stderr)
        return 2
    md_path = Path(sys.argv[1])
    out_path = sys.argv[2]
    if not md_path.exists():
        print(f"render_docx: input not found: {md_path}", file=sys.stderr)
        return 2
    text = md_path.read_text()
    has_h1, in_code = False, False
    for line in text.split('\n'):
        if is_fence(line):
            in_code = not in_code
        elif not in_code and re.match(r'^#\s', line):
            has_h1 = True  # a "# " line inside a code block is not a title
    if not has_h1:
        print(f"render_docx: {md_path} has no '# ' title (H1)", file=sys.stderr)
        return 1
    render(text, out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())