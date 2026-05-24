"""
RAG Retrieval Service
Development Comment: Core RAG engine using ChromaDB for semantic search.
Implements hybrid retrieval (semantic + keyword). Supports multiple retrieval strategies.
Async-compatible and production-ready with error handling and logging.
"""

import asyncio
import logging
from typing import List, Dict, Tuple, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings

try:
    from langchain.embeddings import HuggingFaceEmbeddings, OpenAIEmbeddings
    from langchain.embeddings.base import Embeddings
except ImportError:
    HuggingFaceEmbeddings = None
    OpenAIEmbeddings = None
    Embeddings = None

from config import settings

logger = logging.getLogger(__name__)


class RAGRetriever:
    """
    RAG Retriever using ChromaDB for vector similarity search.
    Supports semantic search and optional keyword filtering.
    """
    
    def __init__(self):
        """Initialize ChromaDB client and embedding model"""
        # Initialize ChromaDB persistent client
        self.client = chromadb.PersistentClient(path=settings.chroma_persist_directory)
        self.embedding_model = self._initialize_embeddings()
        self.pdf_text_cache = {}
        
        logger.info(f"RAG Retriever initialized with embeddings model")
    
    def _initialize_embeddings(self):
        """Initialize embedding model based on configuration"""
        try:
            # Try to use local HuggingFace embeddings for privacy
            if HuggingFaceEmbeddings:
                logger.info("Using HuggingFace embeddings (local, privacy-preserving)")
                return HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        except Exception as e:
            logger.warning(f"Failed to load HuggingFace embeddings: {e}")
        
        try:
            # Fallback to OpenAI embeddings if API key available
            if OpenAIEmbeddings and settings.gemini_api_key:
                logger.info("Using OpenAI embeddings (cloud-based)")
                return OpenAIEmbeddings(openai_api_key=settings.gemini_api_key)
        except Exception as e:
            logger.warning(f"Failed to load OpenAI embeddings: {e}")
        
        # Last resort: use ChromaDB's default embedding
        logger.warning("Using ChromaDB default embeddings (basic)")
        return None
    
    async def retrieve(
        self,
        query: str,
        collection_name: str = "default",
        top_k: int = 5,
        score_threshold: float = 0.5
    ) -> List[Dict]:
        """
        Retrieve most relevant document chunks for a query.
        
        Args:
            query: User query/question
            collection_name: ChromaDB collection to search in
            top_k: Number of top results to return
            score_threshold: Minimum similarity score (0-1)
            
        Returns:
            List of retrieved documents with metadata and scores
        """
        loop = asyncio.get_event_loop()
        
        def _retrieve():
            try:
                # Get or create collection
                collection = self.client.get_or_create_collection(name=collection_name)
                
                # Query the collection
                results = collection.query(
                    query_texts=[query],
                    n_results=top_k,
                    include=["documents", "metadatas", "distances"]
                )
                
                # Format results
                retrieved = []
                if results["documents"] and results["documents"][0]:
                    for i, (doc, metadata, distance) in enumerate(zip(
                        results["documents"][0],
                        results["metadatas"][0],
                        results["distances"][0]
                    )):
                        # Convert distance to similarity score (0-1, where 1 is most similar)
                        similarity_score = 1 - (distance / 2)  # Normalize from ChromaDB distance
                        
                        if similarity_score >= score_threshold:
                            retrieved.append({
                                "rank": i + 1,
                                "content": doc,
                                "metadata": metadata,
                                "score": similarity_score,
                                "distance": distance
                            })
                
                # --- KEYWORD FALLBACK & HYBRID MATCHING ---
                # If we have fewer semantic results than top_k, let's search all documents
                # in this collection for exact keyword containment. This guarantees that
                # exact term matches (especially in Thai) will always be retrieved.
                if len(retrieved) < top_k:
                    try:
                        all_docs = collection.get(include=["documents", "metadatas"])
                        if all_docs and all_docs["documents"]:
                            import re
                            # Clean query and split into search terms (min 2 chars)
                            clean_query = re.sub(r'[^\w\s\u0E00-\u0E7F]', ' ', query)
                            query_terms = [t.lower() for t in clean_query.split() if len(t) >= 2]
                            
                            if query_terms:
                                keyword_matches = []
                                already_retrieved_contents = {r["content"] for r in retrieved}
                                
                                for idx, (doc_text, doc_meta) in enumerate(zip(all_docs["documents"], all_docs["metadatas"])):
                                    if doc_text in already_retrieved_contents:
                                        continue
                                    
                                    doc_text_lower = doc_text.lower()
                                    # Count how many query terms are present in the document chunk
                                    match_count = sum(1 for term in query_terms if term in doc_text_lower)
                                    
                                    if match_count > 0:
                                        # Calculate a pseudo similarity score based on term overlap ratio
                                        overlap_score = 0.35 + (match_count / len(query_terms)) * 0.55
                                        keyword_matches.append({
                                            "content": doc_text,
                                            "metadata": doc_meta,
                                            "score": min(0.95, overlap_score),
                                            "match_count": match_count
                                        })
                                
                                # Sort keyword matches by term frequency and overlap score
                                keyword_matches.sort(key=lambda x: (x["match_count"], x["score"]), reverse=True)
                                
                                # Append top keyword matches to fill the remaining top_k slots
                                needed = top_k - len(retrieved)
                                for match in keyword_matches[:needed]:
                                    retrieved.append({
                                        "rank": len(retrieved) + 1,
                                        "content": match["content"],
                                        "metadata": match["metadata"],
                                        "score": match["score"],
                                        "distance": 2.0 * (1.0 - match["score"])
                                    })
                    except Exception as fallback_err:
                        logger.warning(f"Keyword fallback retrieval failed: {fallback_err}")
                
                # Sort the final combined list by score again
                retrieved.sort(key=lambda x: x["score"], reverse=True)
                
                # Fallback to reading PDF files directly if not found in database (empty or low similarity)
                if not retrieved or retrieved[0]["score"] < score_threshold:
                    logger.info(f"Database search for '{query}' returned no results above threshold {score_threshold}. Falling back to direct PDF file reading...")
                    
                    def _retrieve_directly_from_pdfs_sync(query_str: str, n_results: int = 5) -> List[Dict]:
                        import os
                        import re
                        import glob
                        
                        try:
                            import pypdf as PyPDF2
                        except ImportError:
                            try:
                                import PyPDF2
                            except ImportError:
                                PyPDF2 = None

                        if not PyPDF2:
                            logger.error("pypdf / PyPDF2 is required to read PDF files directly.")
                            return []

                        clean_query = re.sub(r'[^\w\s\u0E00-\u0E7F]', ' ', query_str)
                        query_terms = [t.lower() for t in clean_query.split() if len(t) >= 2]
                        if not query_terms:
                            query_terms = [query_str.lower()]

                        local_results = []
                        upload_dir = settings.upload_directory

                        pdf_paths = glob.glob(os.path.join(upload_dir, "*.pdf"))
                        txt_paths = glob.glob(os.path.join(upload_dir, "*.txt"))
                        logger.info(f"Direct PDF Fallback: Scanning {len(pdf_paths)} PDF files and {len(txt_paths)} extracted-text files in {upload_dir}")

                        # --- Search extracted OCR text files (.txt) ---
                        for path in txt_paths:
                            filename = os.path.basename(path)
                            display_name = filename
                            if "_" in filename:
                                parts = filename.split("_", 2)
                                if len(parts) >= 3:
                                    display_name = parts[2]
                                elif len(parts) == 2:
                                    display_name = parts[1]

                            try:
                                with open(path, 'r', encoding='utf-8', errors='replace') as f:
                                    text = f.read()
                                if not text:
                                    continue

                                text_lower = text.lower()
                                matches = sum(1 for term in query_terms if term in text_lower)
                                if matches > 0:
                                    overlap = matches / len(query_terms)
                                    score = 0.35 + (overlap * 0.55)

                                    cleaned_text = re.sub(r'\s+', ' ', text).strip()

                                    local_results.append({
                                        "content": cleaned_text,
                                        "metadata": {
                                            "document_id": f"direct_fallback_{filename}",
                                            "filename": display_name,
                                            "source_type": "ocr",
                                            "is_fallback": True
                                        },
                                        "score": score,
                                        "distance": 2.0 * (1.0 - score)
                                    })
                            except Exception as e:
                                logger.error(f"Error reading extracted text file {filename}: {e}")

                        # --- Search PDF files ---
                        for path in pdf_paths:
                            filename = os.path.basename(path)
                            display_name = filename
                            if "_" in filename:
                                parts = filename.split("_", 2)
                                if len(parts) >= 3:
                                    display_name = parts[2]
                                elif len(parts) == 2:
                                    display_name = parts[1]

                            try:
                                # Get modification time to detect file updates
                                mtime = os.path.getmtime(path)
                                cached = self.pdf_text_cache.get(path)
                                
                                if cached and cached.get("mtime") == mtime:
                                    pages_text = cached.get("pages", [])
                                    logger.info(f"Using cached text for PDF file {filename}")
                                else:
                                    logger.info(f"Cache miss or file updated. Parsing PDF file {filename}...")
                                    pages_text = []
                                    with open(path, 'rb') as f:
                                        reader = PyPDF2.PdfReader(f)
                                        for page in reader.pages:
                                            text = page.extract_text() or ""
                                            pages_text.append(text)
                                    self.pdf_text_cache[path] = {
                                        "mtime": mtime,
                                        "pages": pages_text
                                    }
                                
                                num_pages = len(pages_text)
                                for page_num, text in enumerate(pages_text):
                                    if not text:
                                        continue
                                    
                                    text_lower = text.lower()
                                    matches = sum(1 for term in query_terms if term in text_lower)
                                    if matches > 0:
                                        overlap = matches / len(query_terms)
                                        score = 0.35 + (overlap * 0.55)
                                        
                                        cleaned_text = re.sub(r'\s+', ' ', text).strip()
                                        
                                        local_results.append({
                                            "content": cleaned_text,
                                            "metadata": {
                                                "document_id": f"direct_fallback_{filename}",
                                                "filename": display_name,
                                                "source_type": "pdf",
                                                "page_number": page_num + 1,
                                                "total_pages": num_pages,
                                                "is_fallback": True
                                            },
                                            "score": score,
                                            "distance": 2.0 * (1.0 - score)
                                        })
                            except Exception as e:
                                logger.error(f"Error reading PDF {filename} directly: {e}")
                        
                        local_results.sort(key=lambda x: x["score"], reverse=True)
                        return local_results[:n_results]

                    fallback_results = _retrieve_directly_from_pdfs_sync(query, top_k)
                    if fallback_results:
                        logger.info(f"Direct PDF Fallback found {len(fallback_results)} matches. Replacing empty/low-quality DB results.")
                        retrieved = fallback_results

                for i, item in enumerate(retrieved):
                    item["rank"] = i + 1
                
                logger.info(f"Retrieved {len(retrieved)} chunks for query: {query[:50]}...")
                return retrieved
            
            except Exception as e:
                logger.error(f"Retrieval error: {str(e)}")
                raise
        
        return await loop.run_in_executor(None, _retrieve)
    
    async def add_documents(
        self,
        documents: List[str],
        metadatas: List[Dict],
        ids: List[str],
        collection_name: str = "default"
    ) -> bool:
        """
        Add document chunks to ChromaDB collection.
        
        Args:
            documents: List of text chunks
            metadatas: Metadata for each chunk
            ids: Unique IDs for each chunk
            collection_name: Target collection name
            
        Returns:
            True if successful
        """
        loop = asyncio.get_event_loop()
        
        def _add():
            try:
                collection = self.client.get_or_create_collection(name=collection_name)
                
                # Add documents with metadata
                collection.add(
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids
                )
                
                logger.info(f"Added {len(documents)} chunks to collection '{collection_name}'")
                return True
            
            except Exception as e:
                logger.error(f"Error adding documents: {str(e)}")
                raise
        
        return await loop.run_in_executor(None, _add)
        
    async def delete_document(self, document_id: str, collection_name: str = "default") -> bool:
        """Delete document chunks from ChromaDB by document_id"""
        loop = asyncio.get_event_loop()
        
        def _delete():
            try:
                collection = self.client.get_collection(name=collection_name)
                # Chroma DB delete supports filtering by metadata document_id
                collection.delete(where={"document_id": document_id})
                logger.info(f"Deleted chunks for document '{document_id}' from ChromaDB collection '{collection_name}'")
                return True
            except Exception as e:
                logger.warning(f"Error or document not found when deleting from ChromaDB: {str(e)}")
                return False
        
        return await loop.run_in_executor(None, _delete)

    async def delete_collection(self, collection_name: str) -> bool:
        """Delete a collection from ChromaDB"""
        loop = asyncio.get_event_loop()
        
        def _delete():
            try:
                self.client.delete_collection(name=collection_name)
                logger.info(f"Deleted collection '{collection_name}'")
                return True
            except Exception as e:
                logger.error(f"Error deleting collection: {str(e)}")
                return False
        
        return await loop.run_in_executor(None, _delete)
    
    async def get_collection_stats(self, collection_name: str) -> Dict:
        """Get statistics about a collection"""
        loop = asyncio.get_event_loop()
        
        def _stats():
            try:
                collection = self.client.get_collection(name=collection_name)
                count = collection.count()
                return {
                    "name": collection_name,
                    "document_count": count,
                    "status": "active"
                }
            except Exception as e:
                logger.error(f"Error getting collection stats: {str(e)}")
                return {"error": str(e)}
        
        return await loop.run_in_executor(None, _stats)


class HybridRetriever:
    """
    Hybrid Retrieval combining semantic search (ChromaDB) with keyword filtering.
    Useful for combining semantic relevance with exact term matching.
    """
    
    def __init__(self, rag_retriever: RAGRetriever):
        self.rag_retriever = rag_retriever
        self.logger = logging.getLogger(__name__)
    
    async def retrieve_hybrid(
        self,
        query: str,
        collection_name: str = "default",
        keywords: Optional[List[str]] = None,
        top_k: int = 5
    ) -> List[Dict]:
        """
        Hybrid retrieval: semantic search + keyword filtering
        
        Args:
            query: User query
            collection_name: Collection to search
            keywords: Optional keywords to filter results
            top_k: Number of results
            
        Returns:
            Ranked list of results
        """
        # Get semantic results
        semantic_results = await self.rag_retriever.retrieve(
            query=query,
            collection_name=collection_name,
            top_k=top_k * 2,  # Get more to apply keyword filtering
            score_threshold=0.3
        )
        
        # Apply keyword filtering if provided
        if keywords:
            filtered_results = []
            for result in semantic_results:
                content = result["content"].lower()
                if any(keyword.lower() in content for keyword in keywords):
                    filtered_results.append(result)
            
            # Re-rank by semantic score
            filtered_results.sort(key=lambda x: x["score"], reverse=True)
            return filtered_results[:top_k]
        
        return semantic_results[:top_k]
