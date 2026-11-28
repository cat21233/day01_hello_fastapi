"""一次性探针：检查 v2/v1 评测集的 gold 文件是否真的在语料里。

背景：v2 top1=top3=0.50，4 道 MISS 的前 5 名全是 routers/*，
怀疑部分题目的 gold 文件压根没被切进 Chroma —— 若是，该题永远不可能命中，
属于「题目说谎」，不该算进检索能力的分母。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llm_service.rag_store import get_collection  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
BS = chr(92)


def norm(s: str) -> str:
    return (s or "").replace(BS, "/")


col = get_collection()
got = col.get(include=["metadatas"])
srcs: dict[str, int] = {}
for m in got["metadatas"]:
    k = norm(m.get("source"))
    srcs[k] = srcs.get(k, 0) + 1

print(f"=== 语料 {sum(srcs.values())} 块 / {len(srcs)} 文件 ===")

for name in ("retrieval_eval.jsonl", "retrieval_eval_v2.jsonl", "generalize_set.jsonl"):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        continue
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    reach = 0
    dead = []
    for r in rows:
        exp = {norm(s) for s in r["expected_sources"]}
        hit = exp & set(srcs)
        if hit:
            reach += 1
        else:
            dead.append((r["id"], r["query"], sorted(exp)))
    print()
    print(f"### {name}  n={len(rows)}  gold 可达 {reach}/{len(rows)}")
    for i, q, e in dead:
        print(f"   ✗ {i} {q}")
        print(f"     期望 {e} —— 全部不在语料里（该题永远不可能命中）")
