import sys
from lxml import etree
from docx import Document
from docx.oxml.ns import qn

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def text_of(p):
    return ''.join(t.text or '' for t in p.iter(qn('w:t')))


def main(path):
    doc = Document(path)

    # 1) 分页与页码设置
    sect = doc.sections[0]
    sp = sect._sectPr
    title_pg = sp.find(qn('w:titlePg'))
    pg = sp.find(qn('w:pgNumType'))
    print('titlePg(首页不同):', title_pg is not None)
    print('pgNumType:', etree.tostring(pg, encoding='unicode') if pg is not None else None)
    print('节数:', len(doc.sections))

    # 2) 分页符位置
    body = doc.element.body
    print('\n### 分页符 / 分节符所在段落:')
    for i, p in enumerate(body.iter(qn('w:p'))):
        brs = [b for b in p.iter(qn('w:br')) if b.get(qn('w:type')) == 'page']
        ppr = p.find(qn('w:pPr'))
        pbb = ppr.find(qn('w:pageBreakBefore')) if ppr is not None else None
        if brs or pbb is not None:
            t = text_of(p)[:40]
            print(f'  p#{i} {"pageBreakBefore" if pbb is not None else ""} {"br-page" if brs else ""} 文本={t!r}')

    # 3) 10.5pt 的 run 在哪
    print('\n### 10.5pt(五号) 的 run 文本抽样:')
    shown = 0
    for p in doc.paragraphs:
        for r in p.runs:
            if r.font.size and abs(r.font.size.pt - 10.5) < 0.01 and r.text.strip():
                print(f'  {r.font.name}: {r.text[:60]!r}')
                shown += 1
                break
        if shown >= 10:
            break

    # 4) 行距 1.0 的段落抽样
    print('\n### 单倍行距段落抽样:')
    shown = 0
    for p in doc.paragraphs:
        if p.paragraph_format.line_spacing == 1.0 and p.text.strip():
            print(f'  [{p.style.name}] {p.text[:50]!r}')
            shown += 1
        if shown >= 12:
            break

    # 5) 图表标题与题注
    print('\n### 图/表题注:')
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith('图 ') or t.startswith('表 '):
            print(f'  [{p.style.name}] {t[:60]}  align={p.alignment}')


if __name__ == '__main__':
    main(sys.argv[1])
