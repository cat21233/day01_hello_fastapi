# -*- coding: utf-8 -*-
"""从修订版报告中抽取四段源程序，按实验分文件输出。"""
import os
import re
from docx import Document

SRC = r'C:\Users\yizihao\Desktop\数值计算方法B(I)实验报告_叶梓皓_修订.docx'
OUT = r'D:\untitled\数值计算方法'

doc = Document(SRC)

# 1) 先按“实验一~四”切分段落区间
bounds = []
for i, p in enumerate(doc.paragraphs):
    t = p.text.strip()
    m = re.match(r'^实验([一二三四])\s', t)
    if m:
        bounds.append((i, m.group(1)))
print('实验起点:', bounds)

# 2) 在每段区间内收集 Consolas 字体的行
def is_code(p):
    return any((r.font.name or '').lower() == 'consolas' and r.text.strip() for r in p.runs)

sections = []
for k, (start, cn) in enumerate(bounds):
    end = bounds[k + 1][0] if k + 1 < len(bounds) else len(doc.paragraphs)
    lines = []
    for p in doc.paragraphs[start:end]:
        if is_code(p):
            lines.append(p.text.replace('\u00a0', ' ').rstrip())
        elif lines and p.text.strip() and not is_code(p):
            # 代码块之间允许有空行/说明；遇到正文说明不打断，靠 is_code 判定
            pass
    sections.append((cn, lines))
    print(f'实验{cn}: {len(lines)} 行代码')

os.makedirs(OUT, exist_ok=True)

NAMES = {
    '一': ('实验1_方程组直接解法.py', '实验一  线性方程组求解直接解法实现'),
    '二': ('实验2_迭代解法.py', '实验二  线性方程组求解迭代解法实现'),
    '三': ('实验3_插值.py', '实验三  拉格朗日插值、牛顿插值实现'),
    '四': ('实验4_多项式拟合.py', '实验四  多项式拟合实现'),
}

for cn, lines in sections:
    fname, title = NAMES[cn]
    # 去掉可能混入的非代码行（以中文正文开头且不含 = ( ) 等）
    clean = []
    for ln in lines:
        s = ln.strip()
        if not s:
            clean.append('')
            continue
        clean.append(ln)
    # 去掉尾部空行、连续空行压缩为 1
    out = []
    for ln in clean:
        if ln == '' and out and out[-1] == '':
            continue
        out.append(ln)
    while out and out[-1] == '':
        out.pop()

    body = '\n'.join(out)
    header = f'# -*- coding: utf-8 -*-\n# {title}\n# 数值计算方法 B(I)  实验报告配套源码\n\n'
    with open(os.path.join(OUT, fname), 'w', encoding='utf-8') as f:
        f.write(header + body + '\n')
    print('写入', fname, len(out), '行')
