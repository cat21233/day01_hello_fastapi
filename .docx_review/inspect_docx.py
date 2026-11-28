import re
import zipfile
import sys
from lxml import etree
from docx import Document
from docx.shared import Pt

M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS = {'m': M, 'w': W}


def q(tag):
    p, t = tag.split(':')
    return '{%s}%s' % ({'m': M, 'w': W}[p], t)


def convert(el):
    """OMML -> LaTeX-ish linear text with structure preserved."""
    tag = etree.QName(el).localname if isinstance(el.tag, str) else ''
    if tag == 't':
        return el.text or ''
    if tag == 'r':
        return ''.join(convert(c) for c in el)
    if tag == 'f':
        num = el.find(q('m:num'))
        den = el.find(q('m:den'))
        return r'\frac{%s}{%s}' % (''.join(convert(c) for c in num) if num is not None else '',
                                   ''.join(convert(c) for c in den) if den is not None else '')
    if tag in ('sSup', 'sSub', 'sSubSup'):
        base = el.find(q('m:e'))
        sub = el.find(q('m:sub'))
        sup = el.find(q('m:sup'))
        s = ''.join(convert(c) for c in base) if base is not None else ''
        if tag == 'sSup':
            return '{%s}^{%s}' % (s, ''.join(convert(c) for c in sup) if sup is not None else '')
        if tag == 'sSub':
            return '{%s}_{%s}' % (s, ''.join(convert(c) for c in sub) if sub is not None else '')
        return '{%s}_{%s}^{%s}' % (
            s,
            ''.join(convert(c) for c in sub) if sub is not None else '',
            ''.join(convert(c) for c in sup) if sup is not None else '')
    if tag == 'nary':
        sub = el.find(q('m:sub'))
        sup = el.find(q('m:sup'))
        e = el.find(q('m:e'))
        pr = el.find(q('m:naryPr'))
        chr_ = '∑'
        if pr is not None:
            c = pr.find(q('m:chr'))
            if c is not None:
                chr_ = c.get(q('m:val'), '∑')
        return '%s_{%s}^{%s}{%s}' % (
            chr_,
            ''.join(convert(c) for c in sub) if sub is not None else '',
            ''.join(convert(c) for c in sup) if sup is not None else '',
            ''.join(convert(c) for c in e) if e is not None else '')
    if tag == 'd':
        e = el.find(q('m:e'))
        pr = el.find(q('m:dPr'))
        beg, end = '(', ')'
        if pr is not None:
            b = pr.find(q('m:begChr'))
            en = pr.find(q('m:endChr'))
            if b is not None:
                beg = b.get(q('m:val'), '(')
            if en is not None:
                end = en.get(q('m:val'), ')')
        return '%s%s%s' % (beg, ''.join(convert(c) for c in e) if e is not None else '', end)
    if tag == 'func':
        fn = el.find(q('m:fName'))
        e = el.find(q('m:e'))
        return '%s(%s)' % (''.join(convert(c) for c in fn) if fn is not None else '',
                           ''.join(convert(c) for c in e) if e is not None else '')
    if tag == 'rad':
        deg = el.find(q('m:deg'))
        e = el.find(q('m:e'))
        return r'\sqrt[%s]{%s}' % (''.join(convert(c) for c in deg) if deg is not None else '',
                                   ''.join(convert(c) for c in e) if e is not None else '')
    return ''.join(convert(c) for c in el)


def main(path):
    doc = Document(path)
    body = doc.element.body
    print('### 统计')
    xml = etree.tostring(body, encoding='unicode')
    print('oMath:', xml.count('<m:oMath'))
    print('oMathPara:', xml.count('<m:oMathPara'))
    print('OLE object (w:object):', xml.count('<w:object'))
    print('VML imagedata:', xml.count('<v:imagedata'))
    print('Drawing:', xml.count('<w:drawing'))
    print('numPr(列表编号):', xml.count('<w:numPr'))
    print()
    print('### 公式（含结构）')
    for i, omath in enumerate(body.iter(q('m:oMath'))):
        latex = convert(omath).strip()
        latex = re.sub(r'\s+', ' ', latex)
        print(f'[F{i:02d}] {latex}')
    print()
    print('### 节面设置')
    for s in doc.sections:
        print('page', s.page_width.cm, 'x', s.page_height.cm,
              'margins L/R/T/B', s.left_margin.cm, s.right_margin.cm, s.top_margin.cm, s.bottom_margin.cm)
    print()
    print('### 页眉页脚字段')
    for i, s in enumerate(doc.sections):
        for kind, part in (('footer', s.footer), ('header', s.header)):
            if part is None:
                continue
            txt = ' '.join(p.text for p in part.paragraphs)
            fld = len(part._element.findall('.//' + q('w:fldSimple'))) + \
                len(part._element.findall('.//' + q('w:instrText')))
            print(f'section{i} {kind}: text={txt!r} fields={fld}')
    print()
    print('### 字号/字体抽样（正文段）')
    seen = {}
    for p in doc.paragraphs:
        if not p.text.strip():
            continue
        for r in p.runs:
            if not r.text.strip():
                continue
            sz = r.font.size.pt if r.font.size else None
            key = (r.font.name, sz, p.style.name)
            seen[key] = seen.get(key, 0) + 1
    for (name, sz, style), cnt in sorted(seen.items(), key=lambda x: -x[1])[:12]:
        print(f'  font={name} size={sz} style={style} runs={cnt}')
    print()
    print('### 段落行距抽样')
    sp = {}
    for p in doc.paragraphs:
        if not p.text.strip():
            continue
        pf = p.paragraph_format
        key = (pf.line_spacing, pf.space_before.pt if pf.space_before else None,
               pf.space_after.pt if pf.space_after else None)
        sp[key] = sp.get(key, 0) + 1
    for k, v in sorted(sp.items(), key=lambda x: -x[1])[:8]:
        print(f'  line_spacing={k[0]} before={k[1]} after={k[2]} paras={v}')


if __name__ == '__main__':
    main(sys.argv[1])
