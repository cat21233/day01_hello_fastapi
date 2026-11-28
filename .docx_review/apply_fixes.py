# -*- coding: utf-8 -*-
"""按核查清单修订实验报告，输出为新文件。"""
import copy
import os
import shutil
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from lxml import etree

M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M_ = '{%s}' % M
W_ = '{%s}' % W

SRC = r'C:\Users\yizihao\Desktop\数值计算方法B(I)实验报告_叶梓皓.docx'
DST = os.environ.get('DST_OUT') or r'C:\Users\yizihao\Desktop\数值计算方法B(I)实验报告_叶梓皓_修订.docx'
SKIP_CAP = os.environ.get('SKIP_CAP') == '1'

log = []


def note(msg):
    log.append(msg)
    print(msg)


def replace_in_paragraph(p, old, new):
    """跨 run 的文本替换，保留各 run 的格式。"""
    runs = p.runs
    full = ''.join(r.text for r in runs)
    idx = full.find(old)
    if idx < 0:
        return False
    end = idx + len(old)

    pos = 0
    spans = []
    for r in runs:
        spans.append((pos, pos + len(r.text)))
        pos += len(r.text)

    first = last = None
    for i, (s, e) in enumerate(spans):
        if first is None and s <= idx < e:
            first = i
        if s < end <= e:
            last = i
            break
    if first is None or last is None:
        return False

    s0, e0 = spans[first]
    s1, e1 = spans[last]
    head = runs[first].text[:idx - s0]
    tail = runs[last].text[end - s1:]

    if first == last:
        runs[first].text = head + new + tail
    else:
        runs[first].text = head + new
        for i in range(first + 1, last):
            runs[i].text = ''
        runs[last].text = tail
    return True


def para_by(fragment, start=0):
    for i, p in enumerate(doc.paragraphs[start:], start):
        if fragment in p.text:
            return i, p
    return None, None


def edit(fragment, old, new):
    i, p = para_by(fragment)
    if p is None:
        note(f'!! 未找到段落: {fragment}')
        return
    if replace_in_paragraph(p, old, new):
        note(f'[p{i}] 文本已改: {old[:24]}… -> {new[:24]}…')
    else:
        note(f'!! [p{i}] 未匹配: {old[:40]}')


doc = Document(SRC)

# ---------- 1. 实验一：成因表述 ----------
edit('本实验所给系数矩阵有一个关键特征',
     '第 2 行与第 1 行几乎成比例。由于 a21/a11=−0.3',
     '前 2 阶主子式几乎为零（10×2.099999−(−7)×(−3)=−1×10⁻⁵），矩阵离奇异只差一点点。由于 a21/a11=−0.3')

# 实验一：复杂度表述
edit('因此结论是：当系数矩阵存在小主元或接近奇异时',
     '列主元消元只增加了一次比较与一次换行，代价是 O(n) 的',
     '列主元消元每步只多做 O(n) 次比较和一次换行，整体代价 O(n²)')

# 实验一：表 1-4 注
edit('L 与 U 的乘积与 A 的差为 0',
     'L 与 U 的乘积与 A 的差为 0，分解正确。',
     'L 与 U 的乘积与 A 的差为 1.1×10⁻⁹（浮点舍入量级），分解正确。')

# ---------- 2. 实验二：谱半径推论 ----------
edit('理论上对这类三对角',
     '理论上对这类三对角、对角占优矩阵，赛德尔迭代矩阵的谱半径约为雅可比的平方，本题雅可比的谱半径 ρ(B_J)=0.506，平方后约 0.256，收敛速度大致翻倍，与实测的 14 次对 7 次吻合。',
     '课本上 ρ(GS)=ρ(B_J)² 的关系只对相容次序矩阵（典型如三对角阵）成立，本题 A 是满矩阵，该关系不适用：实测 ρ(B_J)=0.506，而 ρ(B_GS)=0.200，并不等于 0.506²=0.256。不过迭代次数之比 14:7 仍接近 2，说明本矩阵上赛德尔确实快一倍左右，只是不能直接用这个公式解释。')

# ---------- 3. 实验三：差商表表述 ----------
edit('先看差商表',
     '第一行即为牛顿插值的系数，对角线上的值依次是',
     '第一行即为牛顿插值的系数，第一行其余各值依次是')

# ---------- 4. 实验四：三处 ----------
edit('但把三张图并排看',
     '谷底在 x≈0.25 附近',
     '谷底在 x≈0.21 附近')
edit('但把三张图并排看',
     'x=0 处曲线冲到 1.25（数据是 1.00）',
     '绘图区间左端 x=−0.02 处外推到 1.25（x=0 处拟合值 0.995，数据为 1.00）')
edit('但把三张图并排看',
     '（数据是2.46）',
     '（数据是 2.46）')
edit('另一个角度是自由度',
     '只剩 2 个自由度',
     '只剩 1 个自由度')

# ---------- 5. 实验四标题与序号 ----------
edit('实验四 多项式拟合实现',
     '实验四 多项式拟合实现',
     '实验四  多项式拟合实现')

# 实验四的“实验目的：”缺“一、”，需精确匹配（实验一~三已带“一、”）
for i, p in enumerate(doc.paragraphs):
    if p.text.strip() == '实验目的：':
        replace_in_paragraph(p, '实验目的：', '一、实验目的：')
        note(f'[p{i}] 文本已改: 实验目的： -> 一、实验目的：')
        break

# ---------- 6. 统一实验三小标题样式 ----------
ref_i, ref_p = para_by('4.1 算法描述（算法实现步骤）')
ref_ppr = ref_p._p.find(W_ + 'pPr')
count = 0
for i, p in enumerate(doc.paragraphs):
    if p.style is not None and p.style.name == '列表段落1' and p.text.strip():
        p.style = doc.styles['Normal']
        ppr = p._p.find(W_ + 'pPr')
        if ppr is not None:
            p._p.remove(ppr)
        if ref_ppr is not None:
            p._p.insert(0, copy.deepcopy(ref_ppr))
        count += 1
note(f'[样式] 实验三 {count} 个“列表段落1”小标题统一为 Normal（沿用实验一 p{ref_i} 的段落格式）')

# 实验四的“一、实验目的：”原本是 List Paragraph，与其余三处不一致，统一为 Normal
h1_i, h1_p = para_by('一、实验目的：')
h1_ppr = h1_p._p.find(W_ + 'pPr')
for i, p in enumerate(doc.paragraphs):
    if p.text.strip() == '一、实验目的：' and p.style.name != 'Normal':
        p.style = doc.styles['Normal']
        old = p._p.find(W_ + 'pPr')
        if old is not None:
            p._p.remove(old)
        if h1_ppr is not None:
            p._p.insert(0, copy.deepcopy(h1_ppr))
        note(f'[p{i}] “一、实验目的：”样式统一为 Normal（对齐实验一 p{h1_i}）')

# ---------- 7. 表题 / 表注 字号 10.5 -> 12（小四） ----------
fixed = 0
if not SKIP_CAP:
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith('表 ') or t.startswith('注：'):
            for r in p.runs:
                if r.font.size is not None and abs(r.font.size.pt - 10.5) < 0.01:
                    r.font.size = Pt(12)
                    fixed += 1
    note(f'[字号] 表题/表注中 {fixed} 个 10.5pt 的 run 调整为 12pt')
else:
    note('[字号] 已跳过表题/表注字号调整（SKIP_CAP=1）')

# ---------- 8. 公式：终止判据 ----------
maths = list(doc.element.body.iter(M_ + 'oMath'))
term = None
for m in maths:
    txt = ''.join(t.text or '' for t in m.iter(M_ + 't'))
    if '(+1)' in txt:
        term = m
        break
if term is not None:
    changed = 0
    for sss in term.iter(M_ + 'sSubSup'):
        sup = sss.find(M_ + 'sup')
        sub = sss.find(M_ + 'sub')
        if sup is None:
            continue
        runs = sup.findall(M_ + 'r')
        if not runs:
            continue
        target = None
        joined = ''.join(''.join(x.text or '' for x in r.iter(M_ + 't')) for r in runs)
        if joined == '(+1)':
            target = '(k+1)'
        elif joined == '(k)':
            target = '(k)'
        if target is None:
            continue
        first_t = runs[0].find(M_ + 't')
        first_t.text = target
        for extra in runs[1:]:
            sup.remove(extra)
        sss.tag = M_ + 'sSup'
        if sub is not None:
            sss.remove(sub)
        changed += 1
    note(f'[公式] 终止判据：{changed} 个 sSubSup 改为 sSup（x^(k+1) / x^(k)）')

# ---------- 9. 公式：差商 ----------
diff = None
for m in maths:
    txt = ''.join(t.text or '' for t in m.iter(M_ + 't'))
    if txt.startswith('fxi,…') and '+k' in txt:
        diff = m
        break
note(f'[公式] 差商定位: {"成功" if diff is not None else "失败"}')


def run_text(el):
    return ''.join(t.text or '' for t in el.iter(M_ + 't'))


if diff is not None:
    merged = 0
    for ssub in list(diff.iter(M_ + 'sSub')):
        sub = ssub.find(M_ + 'sub')
        if sub is None or run_text(sub) != 'i':
            continue
        nxt = ssub.getnext()
        seq = []
        while nxt is not None and etree.QName(nxt).localname == 'r':
            seq.append(nxt)
            nxt = nxt.getnext()
        consume = []
        k = 0
        while k < len(seq):
            t = run_text(seq[k])
            if t == '+' and k + 1 < len(seq) and run_text(seq[k + 1]) in ('k', '1'):
                consume.append((k, k + 1))
                k += 2
                continue
            if t == '−' and k + 1 < len(seq) and run_text(seq[k + 1]) == '1':
                consume.append((k, k + 1))
                k += 2
                continue
            break
        if not consume:
            continue
        extra = ''.join(run_text(seq[a]) + run_text(seq[b]) for a, b in consume)
        last_t = list(sub.iter(M_ + 't'))[-1]
        last_t.text = (last_t.text or '') + extra
        drop = set()
        for a, b in consume:
            drop.add(a)
            drop.add(b)
        for idx in drop:
            el = seq[idx]
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        merged += 1
    note(f'[公式] 差商：{merged} 处下标 x_i+k / x_i+1 并入下标框')

doc.save(DST)
note(f'已保存: {DST}')
