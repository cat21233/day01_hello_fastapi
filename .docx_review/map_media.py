import sys
import zipfile
from lxml import etree
from docx import Document
from docx.oxml.ns import qn

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
V = 'urn:schemas-microsoft-com:vml'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def main(path, outdir):
    doc = Document(path)
    body = doc.element.body
    rid_to_target = {}
    for rid, rel in doc.part.rels.items():
        if 'image' in rel.reltype:
            rid_to_target[rid] = rel.target_ref

    print('### 段落 -> 嵌入图片/OLE 映射')
    n_obj = 0
    for i, p in enumerate(body.iter(qn('w:p'))):
        txt = ''.join(t.text or '' for t in p.iter(qn('w:t')))[:34]
        objs = p.findall('.//' + qn('w:object'))
        imgs = p.findall('.//{%s}imagedata' % V)
        draws = p.findall('.//' + qn('w:drawing'))
        if not (objs or imgs or draws):
            continue
        rids = [im.get(qn('r:id')) for im in imgs]
        rids += [b.get(qn('r:embed')) for b in p.findall('.//' + qn('a:blip'))]
        targets = [rid_to_target.get(r, '?') for r in rids]
        tag = 'OLE' if objs else ''
        kind = 'drawing' if draws else ''
        print(f'  p#{i:4d} {tag:3s}{kind:8s} text={txt!r} -> {targets}')
        if objs:
            n_obj += 1
    print('OLE 段落数:', n_obj)

    print('\n### media 清单')
    with zipfile.ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if n.startswith('word/media/'):
                print('  ', n, z.getinfo(n).file_size, 'B')
        print('\n### embeddings 清单')
        for n in sorted(z.namelist()):
            if 'embeddings' in n:
                print('  ', n, z.getinfo(n).file_size, 'B')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
