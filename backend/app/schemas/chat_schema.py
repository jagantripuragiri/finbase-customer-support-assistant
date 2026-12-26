from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(..., description="The customer's question.", examples=["What is the UPI daily limit?"])
    conversation_id: str | None = Field(
        default=None, max_length=100,
        description="Session id for follow-up questions. Omit to start a new conversation.",
        examples=["session_001"],
    )

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question must not be empty.")
        return v


class Source(BaseModel):
    ref: int = Field(description="Passage number used for the inline [n] citation.")
    document: str = Field(description="Source PDF filename.", examples=["sample_5.pdf"])
    document_title: str
    doc_code: str
    effective_date: str
    category: str
    category_label: str
    section: str = Field(description="Section heading.", examples=["Section 6: Prepayment, Part-Payment, and Foreclosure Guidelines"])
    subsection: str = ""
    page: int
    page_end: int
    chunk_type: Literal["text", "table", "faq", "overview"]
    faq_ids: str = ""
    clause_refs: str = ""
    snippet: str
    relevance: float = Field(description="0-1 reranker relevance of this passage.")


class ChatResponse(BaseModel):
    answer: str
    status: Literal["answered", "partial", "not_found", "llm_unavailable"]
    grounded: bool = Field(description="True when the answer is supported by retrieved sources (or is a safe abstention).")
    sources: list[Source]
    conversation_id: str
    standalone_question: str = Field(description="Follow-up rewritten as a standalone query (equals the question on the first turn).")
    confidence: float | None = Field(description="Highest relevance among cited passages.")
    routed_categories: list[str]
    warnings: list[str] = []
    latency_ms: int
    cached: bool = False
