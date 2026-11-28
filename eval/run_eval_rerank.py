"""rerank 评测：dense 粗召回 pool 条 → cross-encoder 重排，看 @1/@3 变不变。

为什么要 rerank：
    dense 是「query 编一个向量、doc 编一个向量、算余弦」—— 两个向量从没见过面，
    所以分不清「令牌」和「event-id」这类细粒度差异。
    cross-encoder 把 (query, doc) 拼成同一段输入一起编码，能看见词与词的对应关系。

踩过的坑（10-16 实测，详见 eval/M1-rerank实测-20261016.md）：
    1. CrossEncoder 构造 15.1s（CPU）→ 必须模块级缓存，不能每题 new 一个
    2. predict() 返回 Sigmoid 概率 [0,1]，不是 logits
    3. 分数只能在同一 query 内比较，不能跨 query，更不能和 cos 混算（量纲不同）
    4. pool 越大越差（@5: pool5→0.90 / pool10→0.85 / pool50→0.75）→ 默认 10
    5. 纯代码块上没有可判读的自然语言时，rerank 概率会塌到 0.000~0.232 的噪声带
       （补一行中文注释可从 0.0002 跳到 0.9929）—— 语料里得有自然语言才值得 rerank

口径说明：pool 与 n_results 不是一回事。
    pool   = 粗召回池大小（重排多少个候选）
    n      = 最终返回条数
    报指标必须同时报 pool，否则数字不可比。

跑法：
    python eval/run_eval_rerank.py                    # v2 难题集，pool=10
    python eval/run_eval_rerank.py --set generalize   # 泛化集
    python eval/run_eval_rerank.py --pool 5           # 换池子
    python eval/run_eval_rerank.py -k h08             # 只看某题（打印分数明细）
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_service.rag_store import get_collection, get_model  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COLLECTION = os.environ.get("RAG_COLLECTION", "day020")

_CE = None


def get_reranker():
    """CrossEncoder 构造要 15 秒（CPU），全局只建一次 —— 和 rag_store 里模型的缓存同理。"""
    global _CE
    if _CE is None:
        from sentence_transformers import CrossEncoder

        _CE = CrossEncoder(os.path.join(ROOT, "models", "bge-reranker-base"))
    return _CE


def norm(s: str) -> str:
    return (s or "").replace("\\", "/")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", default=None, help="只跑指定 id")
    ap.add_argument("--set", default="v2", choices=["v2", "generalize"], help="用哪把尺子")
    ap.add_argument("--pool", type=int, default=10, help="粗召回池大小（不是最终返回条数）")
    args = ap.parse_args()

    eval_file = "retrieval_eval_v2.jsonl" if args.set == "v2" else "generalize_set.jsonl"
    rows = [
        json.loads(line)
        for line in open(os.path.join(HERE, eval_file), encoding="utf-8")
        if line.strip()
    ]
    if args.k:
        rows = [r for r in rows if r["id"] == args.k]

    col = get_collection(COLLECTION)
    model = get_model()
    ce = get_reranker()  # 提前构造，别放进循环

    # tally: dense/rerank 各存 [top1, top3]；pool_hit 是答案落在池内的题数（rerank 的天花板）
    tally = {"dense": [0, 0], "rerank": [0, 0], "pool_hit": 0}

    for r in rows:
        expect = {norm(s) for s in r["expected_sources"]}

        # ① 粗召回：这一轮只负责"把候选捞进池子"，池外的东西 rerank 碰不到
        vec = model.encode(r["query"], normalize_embeddings=True).tolist()
        res = col.query(query_embeddings=[vec], n_results=args.pool)
        docs = res["documents"][0]
        srcs = [norm(m.get("source")) for m in res["metadatas"][0]]

        dense_rank = next((i for i, s in enumerate(srcs, start=1) if s in expect), None)
        in_pool = dense_rank is not None
        tally["pool_hit"] += in_pool

        # ② 重排：池内每一条都和 query 拼成一对，一起过 cross-encoder 打分
        scores = ce.predict([(r["query"], d) for d in docs])
        order = np.argsort(-scores)  # 概率降序：argsort 默认升序，所以取负
        rr_srcs = [srcs[i] for i in order]
        rerank_rank = next((i for i, s in enumerate(rr_srcs, start=1) if s in expect), None)

        tally["dense"][0] += dense_rank == 1
        tally["dense"][1] += dense_rank is not None and dense_rank <= 3
        tally["rerank"][0] += rerank_rank == 1
        tally["rerank"][1] += rerank_rank is not None and rerank_rank <= 3

        def mark(rk):
            return "OK  " if rk == 1 else (f"top{rk}" if rk else "MISS")

        arrow = ""
        if dense_rank and rerank_rank and dense_rank != rerank_rank:
            arrow = f"  {'↑' if rerank_rank < dense_rank else '↓'} {dense_rank}->{rerank_rank}"

        print(f"{mark(dense_rank)} | {mark(rerank_rank)}{arrow}  [{r.get('difficulty', '-')}] {r['id']} {r['query']}")

        if args.k:
            print(f"       期望={sorted(expect)}   答案在池内={in_pool}")
            for i in order:
                hit = "  <== 期望" if srcs[i] in expect else ""
                print(f"       {srcs[i]:26} rerank={float(scores[i]):.4f}{hit}")

    n = len(rows)
    d1, d3 = tally["dense"]
    r1, r3 = tally["rerank"]
    ph = tally["pool_hit"]
    print()
    print(f"{args.set}（{COLLECTION}，n={n}，pool={args.pool}）")
    print(f"  dense      top1 {d1}/{n} = {d1 / n:.2f}    top3 {d3}/{n} = {d3 / n:.2f}")
    print(f"  rerank     top1 {r1}/{n} = {r1 / n:.2f}    top3 {r3}/{n} = {r3 / n:.2f}")
    print(f"  pool 召回上限  {ph}/{n} = {ph / n:.2f}   （答案不在池内，rerank 无从下手）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
