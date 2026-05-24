/**
 * RAG Service Module
 * Development Comment: Client-side RAG integration for document retrieval and chat
 * Handles communication with Python FastAPI backend for RAG functionality
 */

class RAGService {
  constructor(apiBaseUrl = 'http://localhost:8000') {
    this.apiBaseUrl = apiBaseUrl;
    this.sessionId = this.generateSessionId();
  }

  /**
   * Generate unique session ID
   */
  generateSessionId() {
    return `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  async uploadDocument(file, sourceType = 'pdf', onProgress = null) {
    return new Promise((resolve, reject) => {
      try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('source_type', sourceType);

        const xhr = new XMLHttpRequest();
        xhr.open('POST', `${this.apiBaseUrl}/documents/upload`, true);

        // Progress listener
        if (onProgress && xhr.upload) {
          xhr.upload.addEventListener('progress', (event) => {
            if (event.lengthComputable) {
              const percentComplete = Math.round((event.loaded / event.total) * 100);
              onProgress(percentComplete);
            }
          });
        }

        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            try {
              const responseData = JSON.parse(xhr.responseText);
              resolve(responseData);
            } catch (e) {
              reject(new Error('Invalid JSON response from server'));
            }
          } else {
            reject(new Error(`Upload failed: Status ${xhr.status}`));
          }
        };

        xhr.onerror = () => {
          reject(new Error('Network error during file upload'));
        };

        xhr.send(formData);
      } catch (error) {
        console.error('Document upload error:', error);
        reject(error);
      }
    });
  }

  /**
   * List all uploaded documents
   * @returns {Promise<Array>} - List of documents
   */
  async listDocuments() {
    try {
      const response = await fetch(`${this.apiBaseUrl}/documents`);

      if (!response.ok) {
        throw new Error(`Failed to list documents: ${response.statusText}`);
      }

      const data = await response.json();
      return data.documents || [];
    } catch (error) {
      console.error('Error listing documents:', error);
      throw error;
    }
  }

  /**
   * Delete a document
   * @param {string} documentId - Document ID to delete
   * @returns {Promise<Object>} - Delete response
   */
  async deleteDocument(documentId) {
    try {
      const response = await fetch(`${this.apiBaseUrl}/documents/${documentId}`, {
        method: 'DELETE'
      });

      if (!response.ok) {
        throw new Error(`Delete failed: ${response.statusText}`);
      }

      return await response.json();
    } catch (error) {
      console.error('Document deletion error:', error);
      throw error;
    }
  }

  /**
   * Train/re-process a document manually
   * @param {string} documentId - Document ID to train
   * @returns {Promise<Object>} - Train response
   */
  async trainDocument(documentId) {
    try {
      const response = await fetch(`${this.apiBaseUrl}/documents/${documentId}/train`, {
        method: 'POST'
      });

      if (!response.ok) {
        const errorText = await response.text();
        let errorMessage = `Training failed: ${response.statusText}`;
        try {
          const errorJson = JSON.parse(errorText);
          errorMessage = errorJson.detail || errorMessage;
        } catch (e) {}
        throw new Error(errorMessage);
      }

      return await response.json();
    } catch (error) {
      console.error('Document training error:', error);
      throw error;
    }
  }

  /**
   * Retrieve relevant documents for a query (semantic search)
   * @param {string} query - Search query
   * @param {Object} options - Retrieval options
   * @returns {Promise<Array>} - Retrieved chunks with scores
   */
  async retrieveDocuments(query, options = {}) {
    try {
      const {
        collectionName = 'default',
        topK = 5,
        scoreThreshold = 0.5
      } = options;

      const response = await fetch(`${this.apiBaseUrl}/retrieve`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          query,
          collection_name: collectionName,
          top_k: topK,
          score_threshold: scoreThreshold
        })
      });

      if (!response.ok) {
        throw new Error(`Retrieval failed: ${response.statusText}`);
      }

      const data = await response.json();
      return data.chunks || [];
    } catch (error) {
      console.error('Document retrieval error:', error);
      throw error;
    }
  }

  /**
   * Retrieve documents using hybrid search (semantic + keyword)
   * @param {string} query - Search query
   * @param {Array<string>} keywords - Keywords for filtering
   * @param {Object} options - Retrieval options
   * @returns {Promise<Array>} - Retrieved chunks
   */
  async retrieveHybrid(query, keywords = null, options = {}) {
    try {
      const {
        collectionName = 'default',
        topK = 5
      } = options;

      const response = await fetch(`${this.apiBaseUrl}/retrieve-hybrid`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          query,
          keywords,
          collection_name: collectionName,
          top_k: topK
        })
      });

      if (!response.ok) {
        throw new Error(`Hybrid retrieval failed: ${response.statusText}`);
      }

      const data = await response.json();
      return data.chunks || [];
    } catch (error) {
      console.error('Hybrid retrieval error:', error);
      throw error;
    }
  }

  /**
   * Chat with RAG context
   * AI searches for relevant documents first, then generates response
   * @param {string} query - User message
   * @param {Object} options - Chat options
   * @returns {Promise<Object>} - AI response with retrieved context
   */
  async chatWithRAG(query, options = {}) {
    try {
      const {
        useRAG = true,
        collections = null,
        topK = 5
      } = options;

      const response = await fetch(`${this.apiBaseUrl}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          query,
          session_id: this.sessionId,
          collection_names: collections,
          top_k: topK,
          use_rag: useRAG
        })
      });

      if (!response.ok) {
        throw new Error(`Chat failed: ${response.statusText}`);
      }

      return await response.json();
    } catch (error) {
      console.error('Chat error:', error);
      throw error;
    }
  }

  /**
   * Get health status of RAG backend
   * @returns {Promise<Object>} - Health status
   */
  async getHealth() {
    try {
      const response = await fetch(`${this.apiBaseUrl}/health`);

      if (!response.ok) {
        throw new Error('Health check failed');
      }

      return await response.json();
    } catch (error) {
      console.error('Health check error:', error);
      throw error;
    }
  }

  /**
   * Format retrieved chunks for display
   * @param {Array} chunks - Retrieved chunks
   * @returns {string} - Formatted context string
   */
  formatContext(chunks) {
    if (!chunks || chunks.length === 0) {
      return 'No relevant documents found.';
    }

    return chunks
      .map((chunk, index) => {
        const score = (chunk.score * 100).toFixed(1);
        const sourceType = chunk.source_type || 'Unknown';
        return `[${index + 1}] ${sourceType} (Score: ${score}%)\n${chunk.content.substring(0, 200)}...`;
      })
      .join('\n\n');
    }

  /**
   * Upload an image or scanned PDF for OCR processing.
   * @param {File} file - The image or PDF file
   * @param {boolean} forceOcr - Force OCR even on text-based PDFs
   * @returns {Promise<Object>} - { document_id, filename, processing_status, ... }
   */
  async uploadOCR(file, forceOcr = false) {
    try {
      const formData = new FormData();
      formData.append('file', file);

      const url = `${this.apiBaseUrl}/ocr/upload?force_ocr=${forceOcr}`;
      const response = await fetch(url, {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        const errorText = await response.text();
        let msg = `OCR upload failed: ${response.statusText}`;
        try { msg = JSON.parse(errorText).detail || msg; } catch (e) {}
        throw new Error(msg);
      }

      return await response.json();
    } catch (error) {
      console.error('OCR upload error:', error);
      throw error;
    }
  }

  /**
   * Poll OCR processing status for a document.
   * @param {string} documentId - Document ID returned by uploadOCR
   * @returns {Promise<Object>} - { processing_status, chunk_count, text_preview, metadata, ... }
   */
  async getOCRStatus(documentId) {
    try {
      const response = await fetch(`${this.apiBaseUrl}/ocr/status/${documentId}`);
      if (!response.ok) {
        throw new Error(`Status check failed: ${response.statusText}`);
      }
      return await response.json();
    } catch (error) {
      console.error('OCR status error:', error);
      throw error;
    }
  }
}

// Export for use in app.js
if (typeof module !== 'undefined' && module.exports) {
  module.exports = RAGService;
}
