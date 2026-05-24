"""
SQLAlchemy Data Models
Development Comment: Core database models for document storage, embeddings, and chat history.
Uses async SQLAlchemy with PostgreSQL. All timestamps auto-managed.
Includes audit trail support via created_at, updated_at fields.
"""

from sqlalchemy import Column, String, Text, DateTime, Integer, Float, Boolean, Enum, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

Base = declarative_base()


class DataSourceTypeEnum(str, enum.Enum):
    """Supported data source types"""
    PDF = "pdf"
    EXCEL = "excel"
    WORD = "word"
    SOP = "sop"
    MAINTENANCE_LOG = "maintenance_log"
    PLC_COMMENT = "plc_comment"
    SCADA_ALARM = "scada_alarm"
    TXT = "txt"
    IMAGE = "image"


class Document(Base):
    """
    Document Storage Model
    - Stores metadata for uploaded files (PDF, Excel, Word, SOP, etc.)
    - Links to embedding vectors in ChromaDB via collection_id
    - Tracks document lifecycle (upload, processing, retrieval)
    """
    __tablename__ = "documents"
    
    id = Column(String, primary_key=True)
    filename = Column(String, nullable=False, index=True)
    source_type = Column(String, nullable=False)  # pdf, excel, word, sop, maintenance_log, plc_comment, scada_alarm
    file_path = Column(String, nullable=False)
    file_size = Column(Integer)  # bytes
    
    # Content Metadata
    page_count = Column(Integer)  # for PDFs
    row_count = Column(Integer)  # for Excel/CSV
    
    # Vector DB Reference
    collection_id = Column(String)  # Reference to ChromaDB collection
    chunk_count = Column(Integer, default=0)  # Number of chunks created
    
    # Status
    processing_status = Column(String, default="pending")  # pending, processing, completed, failed
    processing_error = Column(Text)  # Error message if processing failed
    
    # Metadata
    metadata_json = Column(JSON, default={})  # Flexible metadata storage
    
    # Timestamps (Audit Trail)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Document(id={self.id}, filename={self.filename}, source_type={self.source_type})>"


class DocumentChunk(Base):
    """
    Document Chunk Model
    - Breaks large documents into searchable chunks
    - Each chunk is embedded and stored in ChromaDB
    - Enables semantic search across document content
    """
    __tablename__ = "document_chunks"
    
    id = Column(String, primary_key=True)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False, index=True)
    chunk_index = Column(Integer)  # Chunk sequence number
    
    # Content
    content = Column(Text, nullable=False)
    content_hash = Column(String)  # For deduplication
    
    # Embedding Reference
    embedding_id = Column(String)  # Reference to ChromaDB embedding ID
    
    # Metadata
    source_page = Column(Integer)  # Page number (for PDFs)
    source_row = Column(Integer)  # Row number (for spreadsheets)
    confidence_score = Column(Float)  # OCR or extraction confidence
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    document = relationship("Document", back_populates="chunks")
    
    def __repr__(self):
        return f"<DocumentChunk(id={self.id}, document_id={self.document_id}, chunk_index={self.chunk_index})>"


class ConversationContext(Base):
    """
    Conversation Context Model
    - Stores chat history with associated retrieved documents
    - Links user queries to retrieved document chunks for traceability
    """
    __tablename__ = "conversation_contexts"
    
    id = Column(String, primary_key=True)
    session_id = Column(String, nullable=False, index=True)
    
    # Message Content
    user_query = Column(Text, nullable=False)
    ai_response = Column(Text)
    
    # RAG Information
    retrieved_chunk_ids = Column(JSON, default=[])  # List of DocumentChunk IDs used
    retrieval_scores = Column(JSON, default={})  # Similarity scores for each chunk
    retrieval_method = Column(String, default="semantic")  # semantic, keyword, hybrid
    
    # Status
    status = Column(String, default="completed")  # completed, failed, timeout
    error_message = Column(Text)
    
    # Performance Metrics
    retrieval_time_ms = Column(Integer)  # Time to retrieve relevant chunks
    response_time_ms = Column(Integer)  # Time to generate response
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<ConversationContext(id={self.id}, session_id={self.session_id})>"


class RAGIndex(Base):
    """
    RAG Index Metadata Model
    - Tracks vector index status and health
    - Monitors collection creation and updates
    """
    __tablename__ = "rag_indices"
    
    id = Column(String, primary_key=True)
    collection_name = Column(String, nullable=False, unique=True, index=True)
    source_type = Column(String)  # Related source type
    
    # Index Status
    total_chunks = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    last_rebuild = Column(DateTime)
    
    # Configuration
    embedding_model = Column(String)  # Model used for embeddings
    chunk_size = Column(Integer, default=512)
    chunk_overlap = Column(Integer, default=50)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<RAGIndex(id={self.id}, collection_name={self.collection_name})>"
