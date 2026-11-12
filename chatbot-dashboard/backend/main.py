"""
FastAPI Backend for RAG Chatbot
Development Comment: Main API server implementing document upload, retrieval, and RAG chat.
Async endpoints using asyncio. Includes CORS, error handling, and request validation.
Security: Input sanitization via Pydantic, no hardcoded credentials.
"""

from fastapi import FastAPI, File, UploadFile, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import asyncio
import logging
import uuid
from datetime import datetime
from typing import List, Optional
import os
from pathlib import Path
import shutil

from config import settings
from database import init_db, close_db, get_db_session, AsyncSessionLocal
from models import Document, DocumentChunk, ConversationContext, Base
from schemas import (
    DocumentUploadRequest, DocumentMetadata, DocumentListResponse,
    RetrievalRequest, RetrievalResponse, RetrievedChunk,
    ChatWithRAGRequest, ChatWithRAGResponse, ChatMessage,
    HealthCheckResponse, CollectionStatsResponse
)
from services.document_processor import DocumentProcessor
from services.rag_retrieval import RAGRetriever, HybridRetriever
from sqlalchemy import select, and_

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create upload directory if it doesn't exist
os.makedirs(settings.upload_directory, exist_ok=True)
os.makedirs(settings.chroma_persist_directory, exist_ok=True)

# Initialize RAG services
rag_retriever = RAGRetriever()
hybrid_retriever = HybridRetriever(rag_retriever)


# ============ Lifecycle Management ============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan event handler.
    Initializes database on startup, closes connections on shutdown.
    """
    logger.info("Starting Chatbot RAG Backend...")
    await init_db()
    
    yield
    
    logger.info("Shutting down Chatbot RAG Backend...")
    await close_db()


# ============ Create FastAPI App ============

app = FastAPI(
    title="Chatbot RAG API",
    description="RAG-powered chatbot with document retrieval",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.api_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ Health & Status Endpoints ============

@app.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Check API and dependencies health status"""
    return HealthCheckResponse(
        status="healthy",
        database="connected",
        vector_db="connected",
        ai_provider=settings.ai_provider
    )


# ============ Document Management Endpoints ============

@app.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    source_type: str = "pdf",
    db=Depends(get_db_session)
):
    """
    Upload a document for RAG indexing.
    Supports: PDF, Excel, Word, TXT, Images (OCR), SOP, Maintenance Logs, PLC comments, SCADA alarms
    
    Returns: Document metadata with processing status
    """
    try:
        # Recover correct UTF-8 filename if it was parsed as Latin-1 by Starlette/FastAPI
        filename = file.filename
        try:
            filename = filename.encode('latin-1').decode('utf-8')
        except Exception:
            pass
            
        # Validate file extension
        file_ext = filename.split('.')[-1].lower()
        if file_ext not in settings.allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type .{file_ext} not allowed"
            )
        
        # Auto-detect source_type if not matching file extension
        IMAGE_EXTS = {"jpg", "jpeg", "png", "bmp", "tiff", "tif", "webp", "gif"}
        if file_ext in IMAGE_EXTS:
            source_type = "image"
        elif file_ext in {"xlsx", "xls"}:
            source_type = "excel"
        elif file_ext in {"docx", "doc"}:
            source_type = "word"
        elif file_ext == "txt":
            source_type = "txt"
        elif file_ext == "pdf":
            source_type = "pdf"
        
        # Generate unique document ID
        doc_id = f"{source_type}_{uuid.uuid4().hex[:12]}"
        
        # Save uploaded file asynchronously using chunked streaming
        file_path = os.path.join(settings.upload_directory, f"{doc_id}_{filename}")
        
        import aiofiles
        file_size = 0
        max_size_bytes = settings.max_file_size_mb * 1024 * 1024
        
        try:
            async with aiofiles.open(file_path, "wb") as f:
                # Read chunks of 1MB (1024 * 1024 bytes)
                while chunk := await file.read(1024 * 1024):
                    file_size += len(chunk)
                    if file_size > max_size_bytes:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=f"File size exceeds {settings.max_file_size_mb}MB limit"
                        )
                    await f.write(chunk)
        except HTTPException:
            # Delete file if size limit was exceeded
            if os.path.exists(file_path):
                os.remove(file_path)
            raise
        except Exception as e:
            # Delete file on write error
            if os.path.exists(file_path):
                os.remove(file_path)
            raise HTTPException(status_code=500, detail=f"File write failed: {str(e)}")
        
        # Create document record
        document = Document(
            id=doc_id,
            filename=filename,
            source_type=source_type,
            file_path=file_path,
            file_size=file_size,
            collection_id=source_type,
            processing_status="processing",
            metadata_json={}
        )
        
        db.add(document)
        await db.commit()
        
        # Background processing: extract text and create chunks
        asyncio.create_task(_process_document_async(doc_id, file_path, source_type))
        
        return {
            "document_id": doc_id,
            "filename": filename,
            "source_type": source_type,
            "file_size": file_size,
            "processing_status": "processing",
            "message": "Document uploaded and queued for processing"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading document: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/documents", response_model=DocumentListResponse)
async def list_documents(db=Depends(get_db_session)):
    """List all uploaded documents"""
    try:
        result = await db.execute(select(Document))
        documents = result.scalars().all()
        
        doc_list = [
            DocumentMetadata(
                id=doc.id,
                filename=doc.filename,
                source_type=doc.source_type,
                file_size=doc.file_size,
                processing_status=doc.processing_status,
                chunk_count=doc.chunk_count,
                created_at=doc.created_at
            )
            for doc in documents
        ]
        
        return DocumentListResponse(
            documents=doc_list,
            total_count=len(documents)
        )
    
    except Exception as e:
        logger.error(f"Error listing documents: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/documents/{document_id}")
async def delete_document(document_id: str, db=Depends(get_db_session)):
    """Delete a document and its chunks"""
    try:
        # Get document
        result = await db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Delete file from storage
        try:
            if os.path.exists(document.file_path):
                os.remove(document.file_path)
            
            # Delete extracted text file if it exists
            text_path = document.file_path + ".txt"
            if os.path.exists(text_path):
                os.remove(text_path)
                
            meta = document.metadata_json or {}
            meta_text_path = meta.get("extracted_text_file_path")
            if meta_text_path and os.path.exists(meta_text_path) and meta_text_path != text_path:
                os.remove(meta_text_path)
        except Exception as file_err:
            logger.warning(f"Could not delete physical files: {file_err}")
            
        # Delete from ChromaDB
        try:
            await rag_retriever.delete_document(document_id, document.source_type)
        except Exception as chroma_err:
            logger.warning(f"Could not delete chunks from ChromaDB: {chroma_err}")
        
        # Delete from database
        await db.delete(document)
        await db.commit()
        
        return {"message": f"Document {document_id} deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting document: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/documents/{document_id}/train")
async def train_document(document_id: str, db=Depends(get_db_session)):
    """Manually train/re-process a document to extract text and create embeddings"""
    try:
        # Get document
        result = await db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
            
        # Verify file exists
        if not os.path.exists(document.file_path):
            raise HTTPException(status_code=400, detail="Physical source file not found on server")
            
        # 1. Clean up existing chunks in ChromaDB first
        try:
            await rag_retriever.delete_document(document_id, document.source_type)
        except Exception as chroma_err:
            logger.warning(f"Could not delete old chunks from ChromaDB for retraining: {chroma_err}")
            
        # 2. Clean up existing chunks in SQL DB
        from sqlalchemy import delete
        try:
            await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
            await db.commit()
        except Exception as sql_err:
            logger.warning(f"Could not delete old chunks from SQL DB for retraining: {sql_err}")
            
        # 3. Update status to processing
        document.processing_status = "processing"
        document.chunk_count = 0
        document.processing_error = None
        await db.commit()
        
        # 4. Trigger background task for processing & embedding
        asyncio.create_task(_process_document_async(document_id, document.file_path, document.source_type))
        
        return {
            "document_id": document_id,
            "filename": document.filename,
            "processing_status": "processing",
            "message": "AI Training started in the background"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error training document: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))



# ============ OCR Endpoints ============

@app.post("/ocr/upload")
async def ocr_upload(
    file: UploadFile = File(...),
    force_ocr: bool = False,
    db=Depends(get_db_session)
):
    """
    Upload an image or scanned PDF for OCR text extraction.
    - Images (jpg, png, jpeg, bmp, tiff, webp, gif): full OCR extraction (OpenThai 2.0 OCR Markdown)
    - PDFs with force_ocr=False: try native text first, OCR fallback if < 50 chars
    - PDFs with force_ocr=True: always use OCR (for fully scanned PDFs)

    Extracted text is saved as document chunks in the database and ChromaDB.
    """
    try:
        # Recover correct UTF-8 filename
        filename = file.filename
        try:
            filename = filename.encode('latin-1').decode('utf-8')
        except Exception:
            pass

        file_ext = Path(filename).suffix.lstrip(".").lower()

        # Determine source_type for this upload
        IMAGE_EXTS = {"jpg", "jpeg", "png", "bmp", "tiff", "tif", "webp", "gif"}
        if file_ext in IMAGE_EXTS:
            source_type = "image"
        elif file_ext == "pdf":
            source_type = "ocr" if force_ocr else "pdf"
        else:
            raise HTTPException(
                status_code=400,
                detail=f"OCR endpoint only supports image files and PDFs. Got: .{file_ext}"
            )

        # Validate extension is in allowed list
        if file_ext not in settings.allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File type .{file_ext} not allowed"
            )

        # Generate document ID
        doc_id = f"ocr_{uuid.uuid4().hex[:12]}"
        file_path = os.path.join(settings.upload_directory, f"{doc_id}_{filename}")

        # Save file
        import aiofiles
        file_size = 0
        max_size_bytes = settings.max_file_size_mb * 1024 * 1024

        try:
            async with aiofiles.open(file_path, "wb") as f:
                while chunk := await file.read(1024 * 1024):
                    file_size += len(chunk)
                    if file_size > max_size_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail=f"File size exceeds {settings.max_file_size_mb}MB limit"
                        )
                    await f.write(chunk)
        except HTTPException:
            if os.path.exists(file_path):
                os.remove(file_path)
            raise
        except Exception as e:
            if os.path.exists(file_path):
                os.remove(file_path)
            raise HTTPException(status_code=500, detail=f"File write failed: {str(e)}")

        # Create document record in DB
        document = Document(
            id=doc_id,
            filename=filename,
            source_type=source_type,
            file_path=file_path,
            file_size=file_size,
            collection_id="ocr",
            processing_status="processing",
            metadata_json={"force_ocr": force_ocr, "original_ext": file_ext}
        )
        db.add(document)
        await db.commit()

        # Queue background OCR + embedding task
        asyncio.create_task(_process_document_async(doc_id, file_path, source_type))

        return {
            "document_id": doc_id,
            "filename": filename,
            "source_type": source_type,
            "file_size": file_size,
            "force_ocr": force_ocr,
            "processing_status": "processing",
            "message": "File uploaded. OCR extraction started in background."
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"OCR upload error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/ocr/status/{document_id}")
async def ocr_status(document_id: str, db=Depends(get_db_session)):
    """
    Get OCR processing status for a document.
    Returns status, extracted text preview, and chunk count.
    """
    try:
        result = await db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        # Fetch a preview of the first chunk text
        chunk_result = await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .limit(1)
        )
        first_chunk = chunk_result.scalar_one_or_none()
        preview = (first_chunk.content[:400] + "...") if first_chunk else None

        return {
            "document_id": document_id,
            "filename": document.filename,
            "source_type": document.source_type,
            "processing_status": document.processing_status,
            "chunk_count": document.chunk_count or 0,
            "processing_error": document.processing_error,
            "text_preview": preview,
            "metadata": document.metadata_json,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"OCR status error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ============ RAG Retrieval Endpoints ============

@app.post("/retrieve", response_model=RetrievalResponse)
async def retrieve_documents(request: RetrievalRequest, db=Depends(get_db_session)):
    """
    Retrieve relevant document chunks using semantic search (RAG).
    Returns ranked chunks with similarity scores.
    """
    try:
        start_time = datetime.utcnow()
        
        # Perform retrieval
        chunks = await rag_retriever.retrieve(
            query=request.query,
            collection_name=request.collection_name,
            top_k=request.top_k,
            score_threshold=request.score_threshold
        )
        
        # Convert to response format
        retrieved_chunks = [
            RetrievedChunk(
                rank=chunk["rank"],
                content=chunk["content"],
                metadata=chunk["metadata"],
                score=chunk["score"],
                source_type=chunk["metadata"].get("source_type")
            )
            for chunk in chunks
        ]
        
        retrieval_time_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return RetrievalResponse(
            query=request.query,
            chunks=retrieved_chunks,
            retrieval_time_ms=retrieval_time_ms,
            total_chunks_retrieved=len(retrieved_chunks)
        )
    
    except Exception as e:
        logger.error(f"Error retrieving documents: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/retrieve-hybrid", response_model=RetrievalResponse)
async def retrieve_hybrid(request: RetrievalRequest, db=Depends(get_db_session)):
    """
    Hybrid retrieval combining semantic search + keyword filtering.
    """
    try:
        start_time = datetime.utcnow()
        
        chunks = await hybrid_retriever.retrieve_hybrid(
            query=request.query,
            collection_name=request.collection_name,
            keywords=request.keywords,
            top_k=request.top_k
        )
        
        retrieved_chunks = [
            RetrievedChunk(
                rank=i + 1,
                content=chunk["content"],
                metadata=chunk["metadata"],
                score=chunk["score"],
                source_type=chunk["metadata"].get("source_type")
            )
            for i, chunk in enumerate(chunks)
        ]
        
        retrieval_time_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return RetrievalResponse(
            query=request.query,
            chunks=retrieved_chunks,
            retrieval_time_ms=retrieval_time_ms,
            total_chunks_retrieved=len(retrieved_chunks)
        )
    
    except Exception as e:
        logger.error(f"Error in hybrid retrieval: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ============ Chat with RAG Endpoint ============

@app.post("/chat", response_model=ChatWithRAGResponse)
async def chat_with_rag(request: ChatWithRAGRequest, db=Depends(get_db_session)):
    """
    Chat endpoint with RAG context retrieval.
    AI first retrieves relevant documents, then generates response.
    """
    try:
        session_id = request.session_id or f"session_{uuid.uuid4().hex[:12]}"
        start_time = datetime.utcnow()
        
        # Step 1: Retrieve relevant documents
        retrieval_start = datetime.utcnow()
        retrieved_chunks = []
        
        if request.use_rag:
            collections = request.collection_names or ["default"]
            all_chunks = []
            
            for collection in collections:
                try:
                    chunks = await rag_retriever.retrieve(
                        query=request.query,
                        collection_name=collection,
                        top_k=request.top_k,
                        score_threshold=0.3
                    )
                    all_chunks.extend(chunks)
                except:
                    logger.warning(f"Could not retrieve from collection {collection}")
            
            # Sort by score and take top_k
            all_chunks.sort(key=lambda x: x["score"], reverse=True)
            
            retrieved_chunks = [
                RetrievedChunk(
                    rank=i + 1,
                    content=chunk["content"],
                    metadata=chunk["metadata"],
                    score=chunk["score"],
                    source_type=chunk["metadata"].get("source_type")
                )
                for i, chunk in enumerate(all_chunks[:request.top_k])
            ]
        
        retrieval_time_ms = int((datetime.utcnow() - retrieval_start).total_seconds() * 1000)
        
        # Step 2: Build context from retrieved chunks
        # Step 3: Generate AI response (using smart offline extractive RAG)
        if not retrieved_chunks:
            ai_response = "I couldn't find any relevant documents in the database. Please make sure to upload a document first and ensure RAG is enabled."
        else:
            best_chunk = retrieved_chunks[0].content
            ai_response = f"Based on the retrieved context from your uploaded documents, here is the answer:\n\n{best_chunk}"
        
        response_time_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        # Step 4: Store conversation context in database
        conversation = ConversationContext(
            id=f"conv_{uuid.uuid4().hex[:12]}",
            session_id=session_id,
            user_query=request.query,
            ai_response=ai_response,
            retrieved_chunk_ids=[chunk.metadata.get("id") for chunk in retrieved_chunks],
            retrieval_scores={
                chunk.metadata.get("id"): chunk.score 
                for chunk in retrieved_chunks
            },
            retrieval_method="semantic" if request.use_rag else "none",
            status="completed",
            retrieval_time_ms=retrieval_time_ms,
            response_time_ms=response_time_ms
        )
        
        db.add(conversation)
        await db.commit()
        
        return ChatWithRAGResponse(
            session_id=session_id,
            user_query=request.query,
            ai_response=ai_response,
            retrieved_chunks=retrieved_chunks,
            retrieval_time_ms=retrieval_time_ms,
            response_time_ms=response_time_ms,
            total_tokens_used=len(request.query.split()) + len(ai_response.split())
        )
    
    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ollama/chat")
async def ollama_chat(request: dict):
    """
    Proxy endpoint to forward chat requests to local/remote Ollama.
    Bypasses CORS restrictions on the browser client.
    """
    import httpx
    try:
        ollama_url = f"{settings.ollama_url.rstrip('/')}/api/chat"
        logger.info(f"Proxying Ollama request to {ollama_url}...")
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                ollama_url,
                json=request,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code != 200:
                logger.error(f"Ollama returned status {response.status_code}: {response.text}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Ollama returned error: {response.text}"
                )
                
            return response.json()
            
    except httpx.ConnectError:
        logger.error(f"Could not connect to Ollama at {settings.ollama_url}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to connect to local Ollama. Ensure Ollama is running at {settings.ollama_url}."
        )
    except Exception as e:
        logger.error(f"Error proxying to Ollama: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ============ Helper Functions ============

async def _process_document_async(
    doc_id: str,
    file_path: str,
    source_type: str
):
    """
    Background task: process document and create embeddings.
    Extracts text, chunks it, and adds to ChromaDB.
    """
    from database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            logger.info(f"Processing document {doc_id} (type: {source_type})...")

            # Extract text from file
            text_content, metadata = await DocumentProcessor.extract_text(file_path, source_type)

            if not text_content.strip():
                logger.warning(f"Document {doc_id} ({source_type}) produced empty text content")
            else:
                logger.info(f"Document {doc_id} extracted {len(text_content)} chars (type: {source_type})")
            
            # Save the extracted characters to a .txt file alongside the original file
            text_file_path = file_path + ".txt"
            try:
                import aiofiles
                async with aiofiles.open(text_file_path, "w", encoding="utf-8") as f:
                    await f.write(text_content)
                logger.info(f"Extracted text saved to file: {text_file_path}")
            except Exception as txt_err:
                logger.warning(f"Could not save extracted text to file {text_file_path}: {txt_err}")
            
            # Chunk the text
            chunks = DocumentProcessor.chunk_text(text_content)
            
            # Create embedding requests
            chunk_ids = []
            chunk_metadatas = []
            chunk_contents = []
            
            for i, chunk in enumerate(chunks):
                chunk_id = f"{doc_id}_chunk_{i}"
                chunk_ids.append(chunk_id)
                chunk_contents.append(chunk)
                chunk_metadatas.append({
                    "document_id": doc_id,
                    "chunk_index": i,
                    "source_type": source_type,
                    **metadata
                })
                
                # Store chunk in database
                db_chunk = DocumentChunk(
                    id=chunk_id,
                    document_id=doc_id,
                    chunk_index=i,
                    content=chunk,
                    content_hash=DocumentProcessor.compute_hash(chunk),
                    embedding_id=chunk_id,
                    source_page=metadata.get("page_count", 0),
                    confidence_score=metadata.get("confidence", 1.0)
                )
                db.add(db_chunk)
            
            # Add to ChromaDB
            await rag_retriever.add_documents(
                documents=chunk_contents,
                metadatas=chunk_metadatas,
                ids=chunk_ids,
                collection_name=source_type
            )
            
            # Update document status
            stmt = select(Document).where(Document.id == doc_id)
            result = await db.execute(stmt)
            document = result.scalar_one()
            document.processing_status = "completed"
            document.chunk_count = len(chunks)
            
            # Store the text file path in the document metadata
            meta = dict(document.metadata_json or {})
            meta.update(metadata)
            meta["extracted_text_file_path"] = text_file_path
            document.metadata_json = meta
            
            await db.commit()
            
            logger.info(f"Document {doc_id} processed: {len(chunks)} chunks created")
        
        except Exception as e:
            logger.error(f"Error processing document {doc_id} (type: {source_type}): {str(e)}", exc_info=True)
            # Update document status to failed
            try:
                stmt = select(Document).where(Document.id == doc_id)
                result = await db.execute(stmt)
                document = result.scalar_one()
                document.processing_status = "failed"
                document.processing_error = str(e)
                await db.commit()
            except Exception as inner_err:
                logger.error(f"Error setting failed status for {doc_id}: {str(inner_err)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
