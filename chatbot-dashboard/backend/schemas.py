"""
FastAPI-based Pydantic Schemas
Development Comment: Request/response models with strict type validation.
Prevents injection attacks and ensures API contract compliance.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime


# ============ Document Upload & Management ============

class DocumentUploadRequest(BaseModel):
    """Document upload request"""
    source_type: str = Field(..., description="Type of document (pdf, excel, word, sop, maintenance_log, plc_comment, scada_alarm)")
    metadata: Optional[Dict[str, Any]] = Field(default={}, description="Additional metadata")


class DocumentMetadata(BaseModel):
    """Document metadata response"""
    id: str
    filename: str
    source_type: str
    file_size: int
    processing_status: str
    chunk_count: int
    created_at: datetime


class DocumentListResponse(BaseModel):
    """List of documents response"""
    documents: List[DocumentMetadata]
    total_count: int


# ============ RAG Retrieval ============

class RetrievalRequest(BaseModel):
    """Query-based document retrieval request"""
    query: str = Field(..., min_length=1, max_length=1000, description="User query")
    collection_name: Optional[str] = Field(default="default", description="Collection to search")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of results")
    score_threshold: float = Field(default=0.5, ge=0.0, le=1.0, description="Minimum similarity score")
    keywords: Optional[List[str]] = Field(default=None, description="Optional keyword filters")


class RetrievedChunk(BaseModel):
    """Retrieved document chunk"""
    rank: int
    content: str
    metadata: Dict[str, Any]
    score: float
    source_type: Optional[str] = None


class RetrievalResponse(BaseModel):
    """RAG retrieval response"""
    query: str
    chunks: List[RetrievedChunk]
    retrieval_time_ms: int
    total_chunks_retrieved: int


# ============ Chat with RAG ============

class ChatMessage(BaseModel):
    """Chat message"""
    role: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class ChatWithRAGRequest(BaseModel):
    """Chat request with RAG context"""
    query: str = Field(..., min_length=1, max_length=2000, description="User message")
    session_id: Optional[str] = Field(default=None, description="Session ID for context")
    collection_names: Optional[List[str]] = Field(default=None, description="Collections to search")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of context chunks")
    use_rag: bool = Field(default=True, description="Enable RAG retrieval")


class ChatWithRAGResponse(BaseModel):
    """Chat response with RAG context"""
    session_id: str
    user_query: str
    ai_response: str
    retrieved_chunks: List[RetrievedChunk]
    retrieval_time_ms: int
    response_time_ms: int
    total_tokens_used: int


# ============ Health & Status ============

class HealthCheckResponse(BaseModel):
    """Health check response"""
    status: str
    database: str
    vector_db: str
    ai_provider: str


class CollectionStatsResponse(BaseModel):
    """Collection statistics"""
    name: str
    document_count: int
    status: str
