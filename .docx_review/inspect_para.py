import sys
from docx import Document
from docx.oxml.ns import qn
from lxml import etree

M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def para_info(p, i):
    has_math = len(p._p.findall('.//' + M + 'oMath')) > 0
    print(f'[p{i}] style={p.style.name!r} math={has_math} runs={len(p.runs)}')
    print('   text:', p.text[:160].replace('\n', ' '))
    for j, r in enumerate(p.runs):
        sz = r.font.size.pt if r.font.size else None
        print(f'     run{j}: {r.text!r} font={r.font.name} size={sz} bold={r.bold}')


def main(path, needles):
    d = Document(path)
    for n in needles:
        for i, p in enumerate(d.paragraphs):
            if n in p.text:
                para_info(p, i)
                break


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
