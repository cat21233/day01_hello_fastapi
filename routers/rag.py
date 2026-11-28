"""routers/rag.py —— RAG 路由（t-1262）

把 llm_service/rag_store.py 的存储层暴露成 HTTP：
  POST /rag/ingest   按路径把已有向量写进库（幂等）

路由层只干 HTTP 的活（收参数、校验、返回 JSON），Chroma 的活全在
rag_store.py —— 将来换向量库，这个文件一行不用改。
"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from common.sse import sse_response
from config import settings
from llm_service import LLMClient
from llm_service.rag_store import build_context, ingest, search

router = APIRouter(prefix="/rag", tags=["rag"])

# 模块级建一次 —— 和 routers/llm.py 第 16 行同一个做法
llm = LLMClient(settings.llm_provider)

class IngestIn(BaseModel):
    paths: list[str] = Field(
        default_factory=list,
        description="要入库的源文件相对路径；空列表 = 全量入库",
    )


class IngestOut(BaseModel):
    ingested: int   # 本次写入条数
    total: int      # 库内总条数


class QueryIn(BaseModel):
    query: str = Field(..., min_length=1, description="检索问句")
    n: int = Field(3, ge=1, le=50, description="返回条数")
    source: str | None = Field(
        None, description="只在某个源文件里检索，如 routers/auth.py；不传 = 全库"
    )
    rerank: bool | None = Field(
        None,
        description="是否用 cross-encoder 重排；不传 = 走配置（默认关），传 true 单次开启",
    )


class Hit(BaseModel):
    source: str    # 这块来自哪个文件
    score: float   # 口径看 score_kind，两者不可混用
    text: str      # 命中块原文 —— 下一步拼 prompt 就靠它
    score_kind: str = "cosine"
    # "cosine" = 1 - l2平方距离，范围 [-1,1]。它是余弦的线性变换（= 2·cos − 1），
    #            不是 cos 本身 —— 完全无关时得 -1，正交时得 0，完全相同时得 1。
    # "rerank" = cross-encoder 的 Sigmoid 概率，范围 [0,1]，越大越像。
    # 两个都是"越大越像"，但量纲和区间都不同，不标注就分不清；
    # 调用方必须看这个字段再解释 score，不能拿两个分支的数直接比大小。


class QueryOut(BaseModel):
    query: str
    hits: list[Hit]


def _to_hits(raw: dict) -> list[dict]:
    """Chroma 查询结果 → Hit 字典列表。

    四个数组必须同序 zip：rag_store 里 rerank 会把它们按同一个 order 一起重排，
    这里照旧 zip 就不会错位。
    score 的算法（1 - d）不变，但含义随 score_kind 变 —— 所以把 kind 一起带出去，
    否则调用方拿到 0.76 无法判断这是余弦还是重排概率。
    """
    kind = raw.get("score_kind", "cosine")
    return [
        Hit(source=m["source"], score=round(1 - d, 4), text=t, score_kind=kind).model_dump()
        for m, d, t in zip(
            raw["metadatas"][0], raw["distances"][0], raw["documents"][0]
        )
    ]


# 注意：这两个都是 def，不是 async def —— 理由见文件顶部注释
@router.post("/ingest")
def rag_ingest(body: IngestIn) -> IngestOut:
    return ingest(body.paths)

@router.post("/query")
def rag_query(body: QueryIn) -> QueryOut:
    where = None
    if body.source:
        # Chroma 拿这个字符串跟 metadata 逐字符比：库里存的是反斜杠
        # （routers\auth.py），调用方习惯传正斜杠 —— 必须转成库里的格式。
        # 方向跟 ingest 里「两边都归一成正斜杠」相反，因为那边是内存比、
        # 这边是跟已存字符串比。
        where = {"source": {"$eq": body.source.replace("/", "\\")}}

    raw = search(body.query, n=body.n, where=where, rerank=body.rerank)
    return QueryOut(query=body.query, hits=_to_hits(raw))

# ⚠️ 故意用 def —— 里面的 search() 是 CPU 阻塞调用（首次 9.7 秒）。
#    写成 async def 会焊住事件循环，同期所有请求都进不来。
#    那怎么还能流式？用 stream_response 里那层「同步转异步」的包装（见下）。
@router.post("/query/stream")
def rag_query_stream(body: QueryIn):
    where = None
    if body.source:
        where = {"source": {"$eq": body.source.replace("/", "\\")}}

    raw = search(body.query, n=body.n, where=where, rerank=body.rerank)
    hits = _to_hits(raw)

    async def _gen():
        context = build_context(hits)
        system = "你是代码助手。只根据下面的资料回答，资料里没有的就说不知道，不要编造。"
        prompt = f"资料：\n{context}\n\n问题：{body.query}"
        async for delta in llm.stream(prompt, system=system):
            yield delta

    return sse_response(_gen(), end_event="end", end_data="done")