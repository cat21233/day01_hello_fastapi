"""Dump a .docx (paragraphs, tables, OMML math, embedded images) to readable text."""
import sys
import os
from docx import Document
from docx.oxml.ns import qn

M_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/math'


def omml_linear(el):
    """Flatten an oMath element into a readable linear string."""
    parts = []
    for node in el.iter():
        tag = node.tag
        if tag == f'{{{M_NS}}}t':
            parts.append(node.text or '')
        elif tag == f'{{{M_NS}}}f':
            pass
    return ''.join(parts).strip()


def dump(path, out_path):
    doc = Document(path)
    lines = []
    img_idx = 0
    body = doc.element.body

    for child in body.iterchildren():
        if child.tag == qn('w:p'):
            from docx.text.paragraph import Paragraph
            p = Paragraph(child, doc)
            text = p.text
            math = ''
            maths = child.findall(f'.//{{{M_NS}}}oMath')
            if maths:
                math = ' '.join('⟨' + omml_linear(m) + '⟩' for m in maths)
            # images in this paragraph
            blips = child.findall('.//' + qn('a:blip'))
            imgs = []
            for b in blips:
                rid = b.get(qn('r:embed'))
                if rid:
                    img_idx += 1
                    try:
                        part = doc.part.related_parts[rid]
                        imgs.append(f'[IMG#{img_idx} {os.path.basename(part.partname)} {len(part.blob)}B]')
                    except Exception:
                        imgs.append(f'[IMG#{img_idx} ?]')
            line = (p.style.name if p.style is not None else '?').ljust(14) + '| ' + text
            if math:
                line += '  ' + math
            if imgs:
                line += '  ' + ' '.join(imgs)
            if text.strip() or math or imgs:
                lines.append(line)
        elif child.tag == qn('w:tbl'):
            from docx.table import Table
            t = Table(child, doc)
            lines.append('[TABLE start] rows=%d cols=%d' % (len(t.rows), len(t.columns)))
            for r_i, row in enumerate(t.rows):
                cells = []
                for c in row.cells:
                    cells.append(' '.join(x.strip() for x in c.text.split('\n') if x.strip()))
                lines.append(f'  R{r_i}: ' + ' | '.join(cells))
            lines.append('[TABLE end]')

    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    # count inline shapes
    n_img = len(doc.inline_shapes)
    print(f'{os.path.basename(path)}: paragraphs={len(doc.paragraphs)}, tables={len(doc.tables)}, inline_shapes={n_img}, lines={len(lines)}')


if __name__ == '__main__':
    dump(sys.argv[1], sys.argv[2])
