"""RAG 存储层：Chroma 建库 / 写入 / 检索。

从 _probe_chroma.py 提炼而来。探针只跑一次、跑完就退，服务要长期驻留
—— 两个关键差别：
  1. 路径从 config 读，不写死（容器里挂载点不同）
  2. client 和 model 都模块级缓存，不每次新建（构造要 13 秒 / 持有连接）
"""
import json
import pathlib

from config import settings

ROOT = pathlib.Path(__file__).resolve().parent.parent

_MODEL = None
_CLIENT = None
_DATA = None
_RERANKER = None


def get_reranker():
    """惰性加载 + 缓存：CrossEncoder 构造要 15.1 秒（CPU），全局只做一次。
    和 get_model() 同一个道理 —— 每次请求新建等于把接口拖死。"""
    global _RERANKER
    if _RERANKER is None:
        from sentence_transformers import CrossEncoder

        _RERANKER = CrossEncoder(str(ROOT / "models" / "bge-reranker-base"))
    return _RERANKER


def get_model():
    """惰性加载 + 缓存：模型构造要 13 秒，全局只做一次"""
    global _MODEL
    if _MODEL is None:
        from sentence_transformers import SentenceTransformer

        _MODEL = SentenceTransformer(str(ROOT / "models" / "bge-small-zh-v1.5"))
    return _MODEL


def get_client():
    """惰性加载 + 缓存：PersistentClient 持有 SQLite 连接，不能每次新建"""
    global _CLIENT
    if _CLIENT is None:
        import chromadb

        db_dir = ROOT / settings.chroma_dir
        db_dir.mkdir(parents=True, exist_ok=True)
        _CLIENT = chromadb.PersistentClient(path=str(db_dir))
    return _CLIENT


def get_collection(name: str | None = None):
    """拿到集合（不存在则创建，空集合）。集合名默认走配置。"""
    col_name = name or settings.rag_collection
    return get_client().get_or_create_collection(col_name)


def load_docs() -> list:
    """读 day-020 产出的向量文件。惰性加载 + 缓存，1.24MB 只读一次。"""
    global _DATA
    if _DATA is None:
        vec_file = ROOT / settings.rag_vec_file
        _DATA = json.loads(vec_file.read_text(encoding="utf-8"))
    return _DATA


def ingest(paths: list[str] | None = None, collection: str | None = None) -> dict:
    """把向量写进库。

    paths 为空 = 全量写入；非空 = 只写 metadata["source"] 在里面的那些。
    幂等：库非空时直接返回，不重复 add。

    返回 {"ingested": 本次写入条数, "total": 库内总条数}
    """
    col = get_collection(collection)
    if col.count() > 0:
        return {"ingested": 0, "total": col.count()}

    data = load_docs()
    if paths:
        # 库里存的是 Windows 反斜杠（routers\auth.py），调用方习惯传正斜杠
        # （routers/auth.py）—— 两边都归一成 / 再比，两种写法都能匹配。
        def _norm(p: str) -> str:
            return p.replace("\\", "/")

        wanted = {_norm(p) for p in paths}
        picked = [d for d in data if _norm(d["source"]) in wanted]
    else:
        picked = data


    if not picked:
        return {"ingested": 0, "total": col.count()}

    col.add(
        ids=[str(i) for i in range(len(picked))],
        embeddings=[d["embedding"] for d in picked],
        documents=[d["text"] for d in picked],
        metadatas=[{"source": d["source"], "idx": i} for i, d in enumerate(picked)],
    )
    return {"ingested": len(picked), "total": col.count()}


def search(
    query: str,
    n: int = 3,
    collection: str | None = None,
    where: dict | None = None,
    rerank: bool | None = None,
    pool: int | None = None,
):
    """语义检索，可选 cross-encoder 重排。

    返回 Chroma 原生结构 + 一个 `score_kind` 键，调用方必须看它再解释 score：
      score_kind == "cosine"  → distances 是 l2 距离，score = 1 - d 是余弦相似度
      score_kind == "rerank"  → distances 被换成了 (1 - rerank概率)，score = 1 - d
                                得到的是 Sigmoid 概率，不是余弦
    两个 0.76 长得一样但含义不同 —— 不标注就是"口径差一点、数字说谎"。

    rerank=None 时读配置（默认关，见 config.py 里的理由）；
    显式传 True/False 可覆盖单次调用。

    pool 与 n 不是一回事：pool = 粗召回池大小，n = 最终返回条数。
    """
    use_rerank = settings.rag_rerank_enabled if rerank is None else rerank

    if use_rerank:
        p = settings.rag_rerank_pool if pool is None else pool
        return _search_reranked(query, n, collection, where, p)

    # 必须用 query_embeddings —— query_texts 会拉 384 维默认模型，与 512 维库错配
    qe = get_model().encode([query], normalize_embeddings=True).tolist()
    raw = get_collection(collection).query(
        query_embeddings=qe, n_results=n, where=where
    )
    raw["score_kind"] = "cosine"
    return raw


def _search_reranked(
    query: str, n: int, collection: str | None, where: dict | None, pool: int
):
    """dense 粗召回 pool 条 → cross-encoder 精排 → 取前 n 条。

    为什么分两阶段：dense 是「一次编码，多次比较」（向量预存好，算余弦很便宜），
    cross-encoder 是「每次比较都要重新过一遍模型」（贵，CPU 上每对 ~40ms）。
    所以只能先用便宜的捞一批进来，再对这批精排。

    pool 是 rerank 的天花板：答案不在池内，精排再强也碰不到。
    （实测依据：v2 的 h08 在 dense 排第 6，pool=5 时 MISS，pool=10 时跳到第 1。）
    """
    qe = get_model().encode([query], normalize_embeddings=True).tolist()
    raw = get_collection(collection).query(
        query_embeddings=qe,
        n_results=max(pool, n),  # 池子至少装得下 n 条，否则精排无从下手
        where=where,
    )

    docs = raw["documents"][0]
    if not docs:
        raw["score_kind"] = "rerank"
        return raw

    scores = get_reranker().predict([(query, d) for d in docs])
    # 不用 numpy：sorted 对 list 下标排序就够了，少一个依赖
    order = sorted(range(len(scores)), key=lambda i: -float(scores[i]))[:n]

    # ids / documents / metadatas / distances 四个数组必须按同一个 order 一起重排。
    # 只重排其中一个会静默错位 —— 调用方 zip 四个数组时不会报错，
    # 只会出现「分数很高但内容对不上」，最难查。
    for key in ("ids", "documents", "metadatas"):
        vals = raw[key][0]
        raw[key] = [[vals[i] for i in order]]
    # distances：把 rerank 概率转成补数（1 - p），让调用方原来的 score = 1 - d 不变，
    # 但量纲已经换了 —— 必须靠 score_kind 让调用方知道这个数是什么。
    raw["distances"] = [[round(1.0 - float(scores[i]), 6) for i in order]]
    raw["score_kind"] = "rerank"
    return raw


def build_context(hits: list[dict], max_chars: int = 2000) -> str:
    """把命中块拼成给 LLM 的参考资料。

    用 \n\n 分段（和分块器第一刀同一个字符 —— 切的时候按段落切，
    拼回去也按段落拼）。max_chars 兜底：代码块很长时别把 prompt 撑爆。
    """
    parts = []
    used = 0
    for h in hits:
        text = h["text"]
        if used + len(text) > max_chars:
            break
        parts.append(text)
        used += len(text)
    return "\n\n".join(parts)
