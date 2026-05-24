"""
RAG Integration Tests
Development Comment: Pytest async tests for RAG functionality.
Tests document upload, retrieval, chunking, and chat endpoints.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from services.document_processor import DocumentProcessor
from services.rag_retrieval import RAGRetriever


@pytest.mark.asyncio
async def test_document_chunking():
    """Test text chunking with overlap"""
    text = ". ".join([f"Sentence {i}" for i in range(100)])
    
    chunks = DocumentProcessor.chunk_text(text, chunk_size=64, overlap=10)
    
    assert len(chunks) > 1
    assert all(len(chunk) > 0 for chunk in chunks)


@pytest.mark.asyncio
async def test_hash_computation():
    """Test content hash for deduplication"""
    content = "Test content for hashing"
    
    hash1 = DocumentProcessor.compute_hash(content)
    hash2 = DocumentProcessor.compute_hash(content)
    
    assert hash1 == hash2
    assert len(hash1) == 64  # SHA256 hex length


def test_document_processor_initialization():
    """Test document processor can be instantiated"""
    processor = DocumentProcessor()
    assert processor is not None


@pytest.mark.asyncio
async def test_rag_retriever_initialization():
    """Test RAG retriever can be instantiated"""
    retriever = RAGRetriever()
    assert retriever is not None
    assert retriever.client is not None


@pytest.mark.asyncio
async def test_rag_indexing_and_retrieval():
    """Test full RAG indexing and retrieval flow"""
    retriever = RAGRetriever()
    
    # Test dataset
    test_doc_id = "test_doc_12345"
    test_chunks = ["This is a test maintenance manual for the cooling tower pump system.", "Ensure the temperature is below 80 degrees Celsius."]
    test_metadatas = [
        {"document_id": test_doc_id, "chunk_index": 0, "source_type": "test_type"},
        {"document_id": test_doc_id, "chunk_index": 1, "source_type": "test_type"}
    ]
    test_ids = [f"{test_doc_id}_chunk_0", f"{test_doc_id}_chunk_1"]
    
    # Add documents
    add_success = await retriever.add_documents(
        documents=test_chunks,
        metadatas=test_metadatas,
        ids=test_ids,
        collection_name="test_type"
    )
    assert add_success is True
    
    # Retrieve documents
    retrieved_chunks = await retriever.retrieve(
        query="cooling tower pump",
        collection_name="test_type",
        top_k=2,
        score_threshold=0.2
    )
    
    assert len(retrieved_chunks) > 0
    assert any("cooling tower pump" in chunk["content"] for chunk in retrieved_chunks)
    
    # Cleanup
    delete_success = await retriever.delete_document(test_doc_id, "test_type")
    assert delete_success is True
    
    await retriever.delete_collection("test_type")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
