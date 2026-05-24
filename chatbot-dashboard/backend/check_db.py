import asyncio
import os
import sys

# Add backend to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

import database
from models import Document, DocumentChunk
from sqlalchemy import select
import chromadb
from config import settings

async def main():
    print("Initializing DB...")
    await database.init_db()
    
    print("\n--- SQL Database Documents ---")
    async with database.AsyncSessionLocal() as session:
        result = await session.execute(select(Document))
        docs = result.scalars().all()
        print(f"Total documents in SQL DB: {len(docs)}")
        for doc in docs:
            print(f"- ID: {doc.id}, Filename: {doc.filename}, Status: {doc.processing_status}, Chunks: {doc.chunk_count}")
            
        result_chunks = await session.execute(select(DocumentChunk))
        chunks = result_chunks.scalars().all()
        print(f"Total document chunks in SQL DB: {len(chunks)}")
        
    print("\n--- ChromaDB Collections ---")
    try:
        client = chromadb.PersistentClient(path=settings.chroma_persist_directory)
        collections = client.list_collections()
        print(f"Total ChromaDB collections: {len(collections)}")
        for col in collections:
            print(f"- Name: {col.name}, Count: {col.count()}")
    except Exception as e:
        print(f"ChromaDB error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
