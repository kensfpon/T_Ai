/**
 * Enhanced Chatbot with RAG (Retrieval-Augmented Generation)
 * Development Comment: Integrates semantic document search with AI chat
 * Features:
 * - Document upload and management (PDF, Excel, Word, Images, etc.)
 * - RAG-powered chat with document context retrieval
 * - Transparency: shows retrieved sources for each answer
 */

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const chatContainer = document.getElementById('chat-container');
    const messageInput = document.getElementById('message-input');
    const sendBtn = document.getElementById('send-btn');
    const settingsBtn = document.getElementById('settings-btn');
    const settingsModal = document.getElementById('settings-modal');
    const closeSettings = document.getElementById('close-settings');
    const saveSettingsBtn = document.getElementById('save-settings');
    const apiKeyInput = document.getElementById('api-key');
    const modelSelect = document.getElementById('model-select');
    const apiStatus = document.getElementById('api-status');
    const newChatBtn = document.getElementById('new-chat-btn');
    const clearChatBtn = document.getElementById('clear-chat-btn');
    const apiCallsCount = document.getElementById('api-calls-count');

    // RAG Elements (added)
    const ragToggle = document.getElementById('rag-toggle') || createRAGToggle();
    const documentListBtn = document.getElementById('doc-list-btn') || createDocListBtn();
    const documentPanel = document.getElementById('document-panel') || createDocumentPanel();
    const uploadFileInput = document.getElementById('upload-file') || createUploadInput();

    // State
    let apiKey = localStorage.getItem('gemini_api_key') || '';
    let selectedModel = localStorage.getItem('gemini_model') || 'gemini-1.5-flash';
    let conversations = [];
    let currentConversationId = '';
    let chatHistory = [];
    let totalApiCalls = parseInt(localStorage.getItem('gemini_api_calls') || '0');
    let useRAG = localStorage.getItem('use_rag') !== 'false';  // Default: true
    let ragBackendAvailable = false;
    
    // Instructions & Rules State
    let activePersona = localStorage.getItem('ai_active_persona') || 'general';
    let customInstruction = localStorage.getItem('ai_custom_instruction') || '';
    
    const defaultInstructions = {
        general: "You are T Ai, a highly capable conversational assistant. Provide clear, detailed, and helpful answers in Thai or English as the user prefers.",
        thai: "คุณคือ T Ai ผู้ช่วยอัจฉริยะที่เชี่ยวชาญภาษาไทย ตอบคำถามอย่างละเอียด ถูกต้อง และสุภาพ พร้อมอธิบายเหตุผลด้วยความเข้าใจง่าย",
        technical: "You are T Ai, a senior technical engineer and document specialist. Focus on technical accuracy, engineering best practices, and code/SOP instructions. Avoid speculation and ground all details in facts.",
        concise: "You are T Ai, a precise analyzer. Provide clear, direct, and short answers with key bullet points. Do not write introductory or concluding phrases."
    };

    let aiInstruction = customInstruction || defaultInstructions[activePersona] || defaultInstructions.general;
    
    let ruleThaiOnly = localStorage.getItem('rule_thai_only') !== 'false';
    let ruleFactsOnly = localStorage.getItem('rule_facts_only') !== 'false';
    let rulePolite = localStorage.getItem('rule_polite') !== 'false';
    let ruleStepByStep = localStorage.getItem('rule_step_by_step') === 'true';
    
    // RAG Service Instance
    const ragService = new RAGService('http://localhost:8000');
    const uploadedDocuments = new Map(); // Track uploaded documents

    // Initialization
    function init() {
        // Load conversations from local storage
        conversations = JSON.parse(localStorage.getItem('conversations') || '[]');
        currentConversationId = localStorage.getItem('current_conversation_id') || '';

        if (conversations.length === 0) {
            const defaultId = 'conv_' + Date.now();
            conversations.push({
                id: defaultId,
                title: 'New Conversation',
                messages: [],
                timestamp: Date.now()
            });
            currentConversationId = defaultId;
            localStorage.setItem('conversations', JSON.stringify(conversations));
            localStorage.setItem('current_conversation_id', currentConversationId);
        }
        apiKeyInput.value = apiKey;
        modelSelect.value = selectedModel;
        
        // Populate Instruction and Rules DOM inputs
        const customInstructionField = document.getElementById('system-instruction');
        const thaiSwitch = document.getElementById('rule-thai-only');
        const factsSwitch = document.getElementById('rule-facts-only');
        const politeSwitch = document.getElementById('rule-polite');
        const stepSwitch = document.getElementById('rule-step-by-step');

        if (customInstructionField) customInstructionField.value = aiInstruction;
        if (thaiSwitch) thaiSwitch.checked = ruleThaiOnly;
        if (factsSwitch) factsSwitch.checked = ruleFactsOnly;
        if (politeSwitch) politeSwitch.checked = rulePolite;
        if (stepSwitch) stepSwitch.checked = ruleStepByStep;

        // Highlight active card
        document.querySelectorAll('.persona-card').forEach(card => {
            if (card.dataset.persona === activePersona) {
                card.classList.add('active');
            } else {
                card.classList.remove('active');
            }
        });

        // Initialize Settings Modal Q&A tabs listeners
        setupSettingsTabs();
        
        // Initialize Live Prompt Preview
        updatePromptPreview();
        
        if (apiKey || selectedModel.startsWith('ollama-')) {
            updateApiStatus(!!apiKey);
        } else {
            updateApiStatus(false);
            setTimeout(() => openSettings(), 500);
        }
        apiCallsCount.textContent = totalApiCalls;
        
        // Auto-resize textarea
        messageInput.addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = (this.scrollHeight) + 'px';
            sendBtn.disabled = this.value.trim() === '';
        });

        // Enter to send
        messageInput.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if (!sendBtn.disabled) {
                    sendMessage();
                }
            }
        });

        // Initialize RAG
        setupRAG();
        
        // Check RAG backend health
        renderHistoryList();
        loadConversation(currentConversationId);
        checkRAGHealth();
    }

    function saveConversations() {
        localStorage.setItem('conversations', JSON.stringify(conversations));
    }

    function saveCurrentConversation() {
        const conv = conversations.find(c => c.id === currentConversationId);
        if (conv) {
            conv.messages = chatHistory;
            // Update title if it is default and we have messages
            if (conv.title === 'New Conversation' && chatHistory.length > 0) {
                const firstUserMsg = chatHistory.find(m => m.role === 'user');
                if (firstUserMsg) {
                    const text = firstUserMsg.parts[0].text;
                    conv.title = text.length > 25 ? text.substring(0, 25) + '...' : text;
                    renderHistoryList();
                }
            }
            saveConversations();
        }
    }

    function loadConversation(id) {
        const conv = conversations.find(c => c.id === id);
        if (!conv) return;

        currentConversationId = id;
        localStorage.setItem('current_conversation_id', id);
        chatHistory = conv.messages || [];

        // Clear chat container
        chatContainer.innerHTML = '';

        if (chatHistory.length === 0) {
            chatContainer.innerHTML = `
                <div class="welcome-screen">
                    <div class="welcome-animation">
                        <div class="welcome-orb"><i class="fa-solid fa-fire-flame-curved"></i></div>
                        <div class="welcome-rings"><div class="ring ring-1"></div><div class="ring ring-2"></div><div class="ring ring-3"></div></div>
                    </div>
                    <h2 class="welcome-title">สวัสดี, ฉันคือ <span>T Ai</span></h2>
                    <p class="welcome-subtitle">ถามฉันได้ทุกอย่าง — รองรับภาษาไทย และค้นหาจากเอกสารด้วย RAG</p>
                    <div class="quick-prompts">
                        <button class="quick-prompt" onclick="setQuickPrompt('อธิบาย RAG คืออะไร?')"><i class="fa-solid fa-book-open"></i> อธิบาย RAG</button>
                        <button class="quick-prompt" onclick="setQuickPrompt('สรุปเอกสารที่อัปโหลดให้หน่อย')"><i class="fa-solid fa-file-lines"></i> สรุปเอกสาร</button>
                        <button class="quick-prompt" onclick="setQuickPrompt('วิเคราะห์รูปภาพนี้ให้หน่อย')"><i class="fa-solid fa-image"></i> วิเคราะห์รูป</button>
                    </div>
                </div>
            `;
        } else {
            // Render all messages
            chatHistory.forEach(msg => {
                appendMessage(msg.role, msg.parts[0].text);
            });
        }

        updateActiveHistoryItem();
    }

    function renderHistoryList() {
        const historyList = document.getElementById('history-list');
        if (!historyList) return;

        historyList.innerHTML = '';

        conversations.forEach(conv => {
            const li = document.createElement('li');
            li.className = 'history-item';
            if (conv.id === currentConversationId) {
                li.classList.add('active');
            }
            li.dataset.id = conv.id;

            // Chat title wrapper (includes icon and title text)
            const wrapper = document.createElement('div');
            wrapper.className = 'chat-title-wrapper';

            const icon = document.createElement('i');
            icon.className = 'fa-regular fa-message';
            wrapper.appendChild(icon);

            const titleSpan = document.createElement('span');
            titleSpan.className = 'chat-title';
            titleSpan.textContent = conv.title;
            wrapper.appendChild(titleSpan);

            li.appendChild(wrapper);

            // Delete button
            const deleteBtn = document.createElement('i');
            deleteBtn.className = 'fa-solid fa-trash-can delete-chat-btn';
            
            deleteBtn.addEventListener('click', (e) => {
                e.stopPropagation(); // Prevent switching
                deleteConversation(conv.id);
            });
            li.appendChild(deleteBtn);

            // Click to load
            li.addEventListener('click', () => {
                loadConversation(conv.id);
            });

            historyList.appendChild(li);
        });
    }

    function updateActiveHistoryItem() {
        const items = document.querySelectorAll('#history-list .history-item');
        items.forEach(item => {
            if (item.dataset.id === currentConversationId) {
                item.classList.add('active');
            } else {
                item.classList.remove('active');
            }
        });
    }

    function deleteConversation(id) {
        if (confirm('คุณต้องการลบการสนทนานี้ใช่หรือไม่?')) {
            const index = conversations.findIndex(c => c.id === id);
            if (index !== -1) {
                conversations.splice(index, 1);

                if (currentConversationId === id) {
                    if (conversations.length > 0) {
                        currentConversationId = conversations[0].id;
                    } else {
                        const newId = 'conv_' + Date.now();
                        conversations.push({
                            id: newId,
                            title: 'New Conversation',
                            messages: [],
                            timestamp: Date.now()
                        });
                        currentConversationId = newId;
                    }
                    localStorage.setItem('current_conversation_id', currentConversationId);
                    loadConversation(currentConversationId);
                }

                saveConversations();
                renderHistoryList();
            }
        }
    }

    // ============ RAG Setup ============

    function setupRAG() {
        // RAG Toggle
        if (ragToggle) {
            ragToggle.addEventListener('change', (e) => {
                useRAG = e.target.checked;
                localStorage.setItem('use_rag', useRAG);
                updateRAGStatus();
            });
            ragToggle.checked = useRAG;
        }

        // Document List Button
        if (documentListBtn) {
            documentListBtn.addEventListener('click', toggleDocumentPanel);
        }

        // Upload File Input
        if (uploadFileInput) {
            uploadFileInput.addEventListener('change', handleFileUpload);
        }

        // Load existing documents
        loadDocumentList();
    }

    async function checkRAGHealth() {
        try {
            const health = await ragService.getHealth();
            console.log('RAG Backend Health:', health);
            ragBackendAvailable = true;
            if (ragToggle) ragToggle.disabled = false;
            if (documentListBtn) documentListBtn.disabled = false;
            if (typeof window.updateRagIndicator === 'function') window.updateRagIndicator(true);
        } catch (error) {
            console.warn('RAG backend may not be available:', error);
            ragBackendAvailable = false;
            useRAG = false;
            localStorage.setItem('use_rag', 'false');
            if (ragToggle) {
                ragToggle.checked = false;
                ragToggle.disabled = true;
            }
            if (documentListBtn) documentListBtn.disabled = true;
            updateRAGStatus();
            if (typeof window.updateRagIndicator === 'function') window.updateRagIndicator(false);
        }
    }

    function updateRAGStatus() {
        const status = document.getElementById('rag-status') || createRAGStatus();
        if (!ragBackendAvailable) {
            status.textContent = 'RAG Offline';
            status.style.color = '#6b7280';
        } else if (useRAG) {
            status.textContent = '🔍 RAG Enabled';
            status.style.color = '#10b981';
        } else {
            status.textContent = '🔍 RAG Disabled';
            status.style.color = '#ef4444';
        }
    }

    function toggleDocumentPanel() {
        documentPanel.classList.toggle('active');
        if (documentPanel.classList.contains('active')) {
            loadDocumentList();
        }
    }

    async function handleFileUpload(event) {
        const file = event.target.files[0];
        if (!file) return;

        // Determine source type from file extension
        const ext = file.name.split('.').pop().toLowerCase();
        let sourceType = 'txt';
        
        const typeMap = {
            'pdf': 'pdf',
            'xlsx': 'excel', 'xls': 'excel',
            'docx': 'word', 'doc': 'word',
            'jpg': 'image', 'jpeg': 'image', 'png': 'image',
            'txt': 'txt'
        };
        
        sourceType = typeMap[ext] || 'txt';

        const uploadStatus = document.createElement('div');
        uploadStatus.style.cssText = `
            padding: 20px;
            margin: 20px 0;
            background: #f0f9ff;
            border-left: 8px solid #3b82f6;
            border-radius: 8px;
            color: #000000;
            font-weight: 500;
            font-size: 24px;
        `;
        uploadStatus.textContent = `📤 Uploading: ${file.name} (0%)...`;
        documentPanel.querySelector('.panel-content').insertBefore(uploadStatus, documentPanel.querySelector('.panel-content').firstChild);

        try {
            const response = await ragService.uploadDocument(file, sourceType, (percent) => {
                uploadStatus.textContent = `📤 Uploading: ${file.name} (${percent}%)`;
            });
            uploadStatus.textContent = `✅ Uploaded: ${file.name} (ID: ${response.document_id})`;
            uploadStatus.style.borderLeftColor = '#10b981';
            uploadStatus.style.color = '#000000';
            
            uploadedDocuments.set(response.document_id, response);
            loadDocumentList();
        } catch (error) {
            uploadStatus.textContent = `❌ Upload failed: ${error.message}`;
            uploadStatus.style.borderLeftColor = '#ef4444';
            uploadStatus.style.color = '#000000';
        }

        event.target.value = '';
    }

    async function loadDocumentList() {
        if (!ragBackendAvailable) {
            const existingList = documentPanel.querySelector('.documents-list');
            if (existingList) {
                existingList.innerHTML = '<p style="color: #666; font-size: 24px;">RAG backend is offline. Start backend to manage documents.</p>';
            }
            return;
        }
        try {
            const documents = await ragService.listDocuments();
            
            let listHTML = '<h4 style="margin-top: 15px; margin-bottom: 10px; color: #000000; font-weight: 600; font-family: \'Outfit\', sans-serif;">📚 Uploaded Documents</h4>';
            
            if (documents.length === 0) {
                listHTML += '<p style="color: #666; font-size: 24px;">No documents uploaded yet</p>';
            } else {
                for (const doc of documents) {
                    const statusClass = doc.processing_status === 'completed' ? (doc.source_type === 'pdf' && (doc.chunk_count === 0 || doc.chunk_count === 1) ? '⚠️' : '✅') : '⏳';
                    
                    let statusText = doc.processing_status === 'completed' ? 
                        `${doc.chunk_count} chunks` : 'Processing...';
                        
                    let warningLabel = '';
                    if (doc.processing_status === 'completed' && doc.source_type === 'pdf' && (doc.chunk_count === 0 || doc.chunk_count === 1)) {
                        warningLabel = `<div style="color: #ea580c; font-size: 20px; font-weight: 500; margin-top: 4px; display: flex; align-items: center; gap: 8px;"><i class="fa-solid fa-triangle-exclamation"></i> ไฟล์สแกน (ไม่มีข้อความให้อ่าน)</div>`;
                    }
                    
                    listHTML += `
                        <div style="padding: 16px; margin: 16px 0; background: #f9fafb; border-radius: 12px; border: 2px solid #e5e7eb; border-left: 8px solid ${warningLabel ? '#ea580c' : '#3b82f6'}; font-size: 24px; color: #000000; box-shadow: 0 2px 6px rgba(0,0,0,0.02);">
                            <div style="display: flex; justify-content: space-between; align-items: center; gap: 16px;">
                                <div style="min-width: 0; flex: 1;">
                                    <div style="font-weight: 600; color: #000000; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${doc.filename}">${doc.filename}</div>
                                    <div style="color: #4b5563; font-size: 22px; margin-top: 4px;">${doc.source_type.toUpperCase()} • ${statusText} ${statusClass}</div>
                                    ${warningLabel}
                                </div>
                                <button onclick="deleteDoc('${doc.id}')" style="background: #fee; border: 2px solid #f88; color: #c33; padding: 6px 16px; border-radius: 8px; cursor: pointer; font-size: 22px; font-weight: 500; flex-shrink: 0; transition: background 0.2s;">Remove</button>
                            </div>
                        </div>
                    `;
                }
            }
            
            const existingList = documentPanel.querySelector('.documents-list');
            if (existingList) {
                existingList.innerHTML = listHTML;
            }
        } catch (error) {
            console.error('Failed to load documents:', error);
        }
    }

    window.deleteDoc = async function(docId) {
        if (confirm('Delete this document?')) {
            try {
                await ragService.deleteDocument(docId);
                uploadedDocuments.delete(docId);
                loadDocumentList();
                appendMessage('system', `Document deleted.`);
            } catch (error) {
                appendMessage('error', `Failed to delete document: ${error.message}`);
            }
        }
    };

    // ============ Main Event Listeners ============

    sendBtn.addEventListener('click', sendMessage);
    settingsBtn.addEventListener('click', openSettings);
    closeSettings.addEventListener('click', closeSettingsModal);
    saveSettingsBtn.addEventListener('click', saveSettings);
    newChatBtn.addEventListener('click', startNewChat);
    clearChatBtn.addEventListener('click', startNewChat);

    // Database Viewer Modal Event Listeners
    const dbViewerBtn = document.getElementById('db-viewer-btn');
    const dbViewerModal = document.getElementById('db-viewer-modal');
    const closeDbViewer = document.getElementById('close-db-viewer');
    const dbFilesTableBody = document.getElementById('db-files-table-body');

    if (dbViewerBtn) dbViewerBtn.addEventListener('click', openDbViewer);
    if (closeDbViewer) closeDbViewer.addEventListener('click', closeDbViewerModal);

    // Close on overlay click
    if (dbViewerModal) {
        dbViewerModal.addEventListener('click', (e) => {
            if (e.target === dbViewerModal) closeDbViewerModal();
        });
    }

    // ============ OCR Modal ============
    const ocrBtn = document.getElementById('ocr-btn');
    const ocrModal = document.getElementById('ocr-modal');
    const closeOcrModalBtn = document.getElementById('close-ocr-modal');

    if (ocrBtn) ocrBtn.addEventListener('click', openOCRModal);
    if (closeOcrModalBtn) closeOcrModalBtn.addEventListener('click', closeOCRModal);
    if (ocrModal) {
        ocrModal.addEventListener('click', (e) => {
            if (e.target === ocrModal) closeOCRModal();
        });
    }

    // State for OCR session
    let _ocrFile = null;
    let _ocrPollInterval = null;

    function openOCRModal() {
        if (ocrModal) {
            ocrModal.classList.add('active');
            resetOCRModal();
        }
    }

    function closeOCRModal() {
        if (ocrModal) ocrModal.classList.remove('active');
        if (_ocrPollInterval) { clearInterval(_ocrPollInterval); _ocrPollInterval = null; }
    }

    function resetOCRModal() {
        _ocrFile = null;
        const previewRow = document.getElementById('ocr-preview-row');
        const statusBar = document.getElementById('ocr-status-bar');
        const resultBox = document.getElementById('ocr-result-box');
        const fileInput = document.getElementById('ocr-file-input');
        if (previewRow) previewRow.style.display = 'none';
        if (statusBar)  statusBar.style.display = 'none';
        if (resultBox)  resultBox.style.display = 'none';
        if (fileInput)  fileInput.value = '';
        const runBtn = document.getElementById('ocr-run-btn');
        if (runBtn) { runBtn.disabled = false; runBtn.style.opacity = '1'; }
    }

    // Global handlers needed by inline HTML
    window.handleOCRDrop = function(event) {
        event.preventDefault();
        const dropZone = document.getElementById('ocr-drop-zone');
        if (dropZone) {
            dropZone.style.borderColor = 'rgba(167,139,250,0.4)';
            dropZone.style.background = 'rgba(167,139,250,0.04)';
        }
        const file = event.dataTransfer?.files?.[0];
        if (file) prepareOCRFile(file);
    };

    window.handleOCRFileSelect = function(event) {
        const file = event.target.files?.[0];
        if (file) prepareOCRFile(file);
    };

    function prepareOCRFile(file) {
        _ocrFile = file;
        const ext = file.name.split('.').pop().toLowerCase();
        const isImage = ['jpg','jpeg','png','bmp','tiff','tif','webp','gif'].includes(ext);
        const isPdf = ext === 'pdf';

        if (!isImage && !isPdf) {
            alert(`ไม่รองรับไฟล์ประเภท .${ext}\nรองรับ: jpg, jpeg, png, bmp, tiff, webp, gif, pdf`);
            return;
        }

        const sizeKB = (file.size / 1024).toFixed(1);
        const sizeTxt = file.size > 1024*1024
            ? `${(file.size/1024/1024).toFixed(1)} MB`
            : `${sizeKB} KB`;

        // Show file info
        const fileInfo = document.getElementById('ocr-file-info');
        if (fileInfo) fileInfo.innerHTML = `
            <i class="fa-solid fa-${isImage ? 'image' : 'file-pdf'}" style="color:${isImage ? '#a78bfa' : '#ef4444'}; margin-right:0.4rem;"></i>
            <strong>${file.name}</strong>
            <span style="color:var(--text-muted); font-weight:400; margin-left:0.5rem;">${sizeTxt} · ${ext.toUpperCase()}</span>
        `;

        // Show/hide image preview vs PDF icon
        const imgPreview = document.getElementById('ocr-image-preview');
        const pdfIcon = document.getElementById('ocr-pdf-icon');
        if (isImage) {
            const reader = new FileReader();
            reader.onload = (e) => {
                if (imgPreview) { imgPreview.src = e.target.result; imgPreview.style.display = 'block'; }
                if (pdfIcon) pdfIcon.style.display = 'none';
            };
            reader.readAsDataURL(file);
        } else {
            if (imgPreview) imgPreview.style.display = 'none';
            if (pdfIcon) { pdfIcon.style.display = 'flex'; pdfIcon.style.display = 'flex'; }
        }

        // Show Force OCR row only for PDF
        const forceRow = document.getElementById('ocr-force-row');
        if (forceRow) forceRow.style.display = isPdf ? 'flex' : 'none';

        // Reset results
        const statusBar = document.getElementById('ocr-status-bar');
        const resultBox = document.getElementById('ocr-result-box');
        if (statusBar) statusBar.style.display = 'none';
        if (resultBox) resultBox.style.display = 'none';

        // Show preview row
        const previewRow = document.getElementById('ocr-preview-row');
        if (previewRow) previewRow.style.display = 'flex';
    }

    window.runOCRUpload = async function() {
        if (!_ocrFile) { alert('กรุณาเลือกไฟล์ก่อน'); return; }
        if (!ragBackendAvailable) { alert('RAG backend offline — กรุณาเปิดเซิร์ฟเวอร์ก่อน'); return; }

        const runBtn = document.getElementById('ocr-run-btn');
        const statusBar = document.getElementById('ocr-status-bar');
        const statusText = document.getElementById('ocr-status-text');
        const statusIcon = document.getElementById('ocr-status-icon');
        const progressBar = document.getElementById('ocr-progress-bar');
        const resultBox = document.getElementById('ocr-result-box');

        const forceOcr = document.getElementById('ocr-force-toggle')?.checked || false;

        // Disable button, show status bar
        if (runBtn) { runBtn.disabled = true; runBtn.style.opacity = '0.6'; }
        if (statusBar) statusBar.style.display = 'block';
        if (resultBox) resultBox.style.display = 'none';
        if (statusText) statusText.textContent = 'กำลังอัปโหลดไฟล์...';
        if (statusIcon) statusIcon.className = 'fa-solid fa-spinner fa-spin';
        if (progressBar) progressBar.style.width = '10%';

        try {
            const uploadResult = await ragService.uploadOCR(_ocrFile, forceOcr);
            const docId = uploadResult.document_id;

            if (statusText) statusText.textContent = 'กำลังอ่านข้อความด้วย OpenThai 2.0 OCR (Thai+EN)...';
            if (progressBar) progressBar.style.width = '30%';

            // Animate progress bar while polling
            let progress = 30;
            const progressInterval = setInterval(() => {
                progress = Math.min(progress + 3, 85);
                if (progressBar) progressBar.style.width = `${progress}%`;
            }, 1500);

            // Poll until done
            if (_ocrPollInterval) clearInterval(_ocrPollInterval);
            _ocrPollInterval = setInterval(async () => {
                try {
                    const statusData = await ragService.getOCRStatus(docId);

                    if (statusData.processing_status === 'completed') {
                        clearInterval(_ocrPollInterval); _ocrPollInterval = null;
                        clearInterval(progressInterval);
                        if (progressBar) progressBar.style.width = '100%';

                        // Success UI
                        if (statusIcon) { statusIcon.className = 'fa-solid fa-circle-check'; statusIcon.style.color = '#10b981'; }
                        if (statusText) statusText.textContent = `OCR เสร็จสมบูรณ์! อ่านได้ ${statusData.chunk_count} ชิ้นข้อมูล`;

                        // Show result
                        const meta = statusData.metadata || {};
                        const previewText = statusData.text_preview || '(ไม่พบข้อความ)';

                        const resultText = document.getElementById('ocr-result-text');
                        if (resultText) resultText.value = previewText.replace(/\.\.\.$/,'');

                        const chunkCount = document.getElementById('ocr-chunk-count');
                        if (chunkCount) chunkCount.textContent = `${statusData.chunk_count} chunks`;

                        const metaInfo = document.getElementById('ocr-meta-info');
                        if (metaInfo) {
                            const method = meta.extraction_method || meta.ocr_engine || 'ocr';
                            const pages = meta.pages_processed || meta.page_count || '';
                            metaInfo.textContent = `Engine: ${method}${pages ? ' · ' + pages + ' หน้า' : ''} · ไฟล์: ${_ocrFile.name}`;
                        }

                        if (resultBox) resultBox.style.display = 'flex';

                        // Refresh database viewer too
                        loadDocumentList();
                        if (typeof refreshDatabaseViewer === 'function') refreshDatabaseViewer();
                        appendMessage('system', `✅ OCR เสร็จสมบูรณ์: "${_ocrFile.name}" — อ่านได้ ${statusData.chunk_count} ชิ้นข้อมูล บันทึกเข้าฐานข้อมูลแล้ว`);

                    } else if (statusData.processing_status === 'failed') {
                        clearInterval(_ocrPollInterval); _ocrPollInterval = null;
                        clearInterval(progressInterval);
                        if (progressBar) progressBar.style.width = '100%';
                        if (progressBar) progressBar.style.background = '#ef4444';
                        if (statusIcon) { statusIcon.className = 'fa-solid fa-triangle-exclamation'; statusIcon.style.color = '#ef4444'; }
                        if (statusText) statusText.textContent = `OCR ล้มเหลว: ${statusData.processing_error || 'Unknown error'}`;
                        if (runBtn) { runBtn.disabled = false; runBtn.style.opacity = '1'; }
                    }
                } catch (pollErr) {
                    console.warn('OCR poll error:', pollErr);
                }
            }, 3000);

        } catch (err) {
            const statusBar2 = document.getElementById('ocr-status-bar');
            if (statusBar2) statusBar2.style.display = 'block';
            if (statusIcon) { statusIcon.className = 'fa-solid fa-triangle-exclamation'; statusIcon.style.color = '#ef4444'; }
            if (statusText) statusText.textContent = `เกิดข้อผิดพลาด: ${err.message}`;
            if (progressBar) { progressBar.style.width = '100%'; progressBar.style.background = '#ef4444'; }
            if (runBtn) { runBtn.disabled = false; runBtn.style.opacity = '1'; }
        }
    };

    window.copyOCRText = function() {
        const ta = document.getElementById('ocr-result-text');
        if (ta && ta.value) {
            navigator.clipboard.writeText(ta.value).catch(() => {
                ta.select(); document.execCommand('copy');
            });
            appendMessage('system', 'คัดลอกข้อความ OCR ไปยังคลิปบอร์ดแล้ว');
        }
    };

    window.sendOCRToChat = function() {
        const ta = document.getElementById('ocr-result-text');
        if (!ta || !ta.value) return;
        closeOCRModal();
        const msgInput = document.getElementById('message-input');
        if (msgInput) {
            msgInput.value = `สรุปข้อความต่อไปนี้:\n\n${ta.value.substring(0, 800)}`;
            msgInput.style.height = 'auto';
            msgInput.style.height = msgInput.scrollHeight + 'px';
            const sendBtn2 = document.getElementById('send-btn');
            if (sendBtn2) sendBtn2.disabled = false;
            msgInput.focus();
        }
    };

    function openDbViewer() {
        if (dbViewerModal) {
            dbViewerModal.classList.add('active');
            if (!ragBackendAvailable) {
                if (dbFilesTableBody) {
                    dbFilesTableBody.innerHTML = `
                        <tr>
                            <td colspan="6" style="padding: 2.5rem; text-align: center; color: var(--text-muted);">
                                RAG backend is offline. Start backend to view database sources.
                            </td>
                        </tr>
                    `;
                }
                return;
            }
            refreshDatabaseViewer();
        }
    }

    function closeDbViewerModal() {
        if (dbViewerModal) {
            dbViewerModal.classList.remove('active');
        }
    }

    async function refreshDatabaseViewer() {
        if (!dbFilesTableBody) return;
        
        // Show loading state
        dbFilesTableBody.innerHTML = `
            <tr>
                <td colspan="6" style="padding: 2.5rem; text-align: center; color: var(--text-muted);">
                    <i class="fa-solid fa-spinner fa-spin" style="margin-right: 0.5rem; font-size: 1.2rem; color: var(--accent);"></i> กำลังโหลดรายการไฟล์ข้อมูล...
                </td>
            </tr>
        `;

        try {
            const documents = await ragService.listDocuments();
            
            // Calculate Stats
            const totalFiles = documents.length;
            let totalChunks = 0;
            let totalSizeBytes = 0;
            
            documents.forEach(doc => {
                totalChunks += doc.chunk_count || 0;
                totalSizeBytes += doc.file_size || 0;
            });
            
            // Format size
            let formattedTotalSize = '0 KB';
            if (totalSizeBytes > 1024 * 1024) {
                formattedTotalSize = `${(totalSizeBytes / (1024 * 1024)).toFixed(1)} MB`;
            } else {
                formattedTotalSize = `${(totalSizeBytes / 1024).toFixed(1)} KB`;
            }
            
            // Update quick stats DOM
            document.getElementById('db-stat-files').textContent = totalFiles;
            document.getElementById('db-stat-chunks').textContent = totalChunks;
            document.getElementById('db-stat-size').textContent = formattedTotalSize;
            
            // Build Table Rows
            if (totalFiles === 0) {
                dbFilesTableBody.innerHTML = `
                    <tr>
                        <td colspan="6" style="padding: 3.5rem; text-align: center; color: var(--text-muted);">
                            <div style="font-size: 2.5rem; margin-bottom: 0.75rem; color: var(--border);"><i class="fa-regular fa-folder-open"></i></div>
                            <div style="font-weight: 500; font-size: 0.9rem; color: var(--text-main); margin-bottom: 0.25rem;">ไม่พบไฟล์เอกสารในฐานข้อมูล</div>
                            <div style="font-size: 0.75rem;">คุณสามารถอัปโหลดไฟล์ใหม่ได้จากแถบ Documents ในแชต</div>
                        </td>
                    </tr>
                `;
                return;
            }
            
            let rowsHTML = '';
            documents.forEach(doc => {
                // Type icon mapping
                let iconClass = 'fa-file-lines';
                let iconColor = '#6b7280';
                
                const type = doc.source_type || 'txt';
                if (type === 'pdf') {
                    iconClass = 'fa-file-pdf';
                    iconColor = '#ef4444';
                } else if (type === 'excel' || type === 'xlsx' || type === 'xls') {
                    iconClass = 'fa-file-excel';
                    iconColor = '#10b981';
                } else if (type === 'word' || type === 'docx' || type === 'doc') {
                    iconClass = 'fa-file-word';
                    iconColor = '#3b82f6';
                } else if (type === 'image' || type === 'jpg' || type === 'png') {
                    iconClass = 'fa-file-image';
                    iconColor = '#a855f7';
                }
                
                // Format doc size
                let docSizeFormatted = '0 B';
                const bytes = doc.file_size || 0;
                if (bytes > 1024 * 1024) {
                    docSizeFormatted = `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
                } else {
                    docSizeFormatted = `${(bytes / 1024).toFixed(1)} KB`;
                }
                
                // Status badge
                let statusBadgeHTML = '';
                if (doc.processing_status === 'completed') {
                    if (doc.source_type === 'pdf' && (doc.chunk_count === 0 || doc.chunk_count === 1)) {
                        statusBadgeHTML = `<span class="status-badge" style="font-size: 0.7rem; padding: 0.15rem 0.45rem; background-color: rgba(234, 88, 12, 0.1); color: #ea580c; border-color: rgba(234, 88, 12, 0.2);"><i class="fa-solid fa-triangle-exclamation" style="margin-right: 0.25rem;"></i>Scanned (No Text)</span>`;
                    } else {
                        statusBadgeHTML = `<span class="status-badge connected" style="font-size: 0.7rem; padding: 0.15rem 0.45rem;">Completed</span>`;
                    }
                } else if (doc.processing_status === 'failed') {
                    statusBadgeHTML = `<span class="status-badge" style="font-size: 0.7rem; padding: 0.15rem 0.45rem; background-color: rgba(239, 68, 68, 0.1); color: var(--danger); border-color: rgba(239, 68, 68, 0.2);">Failed</span>`;
                } else {
                    statusBadgeHTML = `<span class="status-badge" style="font-size: 0.7rem; padding: 0.15rem 0.45rem; background-color: rgba(59, 130, 246, 0.1); color: #3b82f6; border-color: rgba(59, 130, 246, 0.2);"><i class="fa-solid fa-spinner fa-spin" style="margin-right: 0.25rem;"></i>Processing</span>`;
                }
                
                // Action Buttons: Train AI and Delete Button
                const isProcessing = doc.processing_status === 'processing';
                const actionButtonHTML = `
                    <div style="display: flex; gap: 0.35rem; justify-content: center; align-items: center;">
                        <button onclick="trainDocFromDBViewer('${doc.id}', this)" ${isProcessing ? 'disabled' : ''} title="Train AI (ฝึกฝนความรู้ให้ AI)" style="background: rgba(139, 92, 246, 0.1); border: 1px solid rgba(139, 92, 246, 0.2); color: #8b5cf6; padding: 0.3rem 0.6rem; border-radius: 4px; cursor: pointer; transition: all 0.2s; display: inline-flex; align-items: center; justify-content: center;" onmouseover="if(!this.disabled){this.style.background='#8b5cf6'; this.style.color='white'}" onmouseout="if(!this.disabled){this.style.background='rgba(139, 92, 246, 0.1)'; this.style.color='#8b5cf6'}">
                            <i class="fa-solid fa-brain" style="font-size: 0.8rem;"></i>
                        </button>
                        <button onclick="deleteDocFromDBViewer('${doc.id}')" title="ลบข้อมูล" style="background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.2); color: var(--danger); padding: 0.3rem 0.6rem; border-radius: 4px; cursor: pointer; transition: all 0.2s; display: inline-flex; align-items: center; justify-content: center;" onmouseover="this.style.background='var(--danger)'; this.style.color='white'" onmouseout="this.style.background='rgba(239, 68, 68, 0.1)'; this.style.color='var(--danger)'">
                            <i class="fa-solid fa-trash-can" style="font-size: 0.8rem;"></i>
                        </button>
                    </div>
                `;
                
                rowsHTML += `
                    <tr style="border-bottom: 1px solid var(--border); transition: background 0.2s;" onmouseover="this.style.background='rgba(255,255,255,0.01)'" onmouseout="this.style.background='transparent'">
                        <td style="padding: 0.75rem 1rem; font-weight: 500; max-width: 250px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                            <i class="fa-solid ${iconClass}" style="color: ${iconColor}; margin-right: 0.5rem; font-size: 0.95rem;"></i>
                            <span title="${doc.filename}">${doc.filename}</span>
                        </td>
                        <td style="padding: 0.75rem 1rem; color: var(--text-muted); font-size: 0.75rem;">${doc.source_type.toUpperCase()}</td>
                        <td style="padding: 0.75rem 1rem; font-weight: 600; text-align: left; color: #10b981;">${doc.chunk_count || 0} ชิ้น</td>
                        <td style="padding: 0.75rem 1rem; color: var(--text-muted); font-size: 0.8rem;">${docSizeFormatted}</td>
                        <td style="padding: 0.75rem 1rem;">${statusBadgeHTML}</td>
                        <td style="padding: 0.75rem 1rem; text-align: center;">${actionButtonHTML}</td>
                    </tr>
                `;
            });
            
            dbFilesTableBody.innerHTML = rowsHTML;
        } catch (error) {
            console.error('Failed to load database sources:', error);
            dbFilesTableBody.innerHTML = `
                <tr>
                    <td colspan="6" style="padding: 2.5rem; text-align: center; color: var(--danger);">
                        <i class="fa-solid fa-triangle-exclamation" style="font-size: 1.5rem; margin-bottom: 0.5rem;"></i>
                        <div>เกิดข้อผิดพลาดในการเชื่อมต่อดึงข้อมูลจากระบบฐานข้อมูล</div>
                        <div style="font-size: 0.75rem; color: var(--text-muted); margin-top: 0.25rem;">${error.message}</div>
                    </td>
                </tr>
            `;
        }
    }

    window.trainDocFromDBViewer = async function(docId, btnElement) {
        if (confirm('คุณต้องการฝึกฝน AI (Train/Re-index) ด้วยเอกสารนี้ใช่หรือไม่?\n(ระบบจะคำนวณเวกเตอร์และสร้าง Chunks ใหม่)')) {
            try {
                if (btnElement) {
                    btnElement.disabled = true;
                    btnElement.style.opacity = '0.6';
                    btnElement.innerHTML = '<i class="fa-solid fa-spinner fa-spin" style="font-size: 0.8rem;"></i>';
                }
                
                appendMessage('system', `เริ่มกระบวนการฝึกฝน AI ด้วยไฟล์ข้อมูลใหม่...`);
                
                await ragService.trainDocument(docId);
                
                // Refresh to show "processing" badge
                refreshDatabaseViewer();
                loadDocumentList();
                
                // Set up polling to check if it's completed
                let pollInterval = setInterval(async () => {
                    try {
                        const docs = await ragService.listDocuments();
                        const doc = docs.find(d => d.id === docId);
                        if (doc) {
                            if (doc.processing_status === 'completed') {
                                clearInterval(pollInterval);
                                appendMessage('system', `AI ฝึกฝนข้อมูลจากไฟล์ "${doc.filename}" เสร็จสมบูรณ์แล้ว! (จำนวน ${doc.chunk_count} ชิ้นข้อมูล)`);
                                refreshDatabaseViewer();
                                loadDocumentList();
                            } else if (doc.processing_status === 'failed') {
                                clearInterval(pollInterval);
                                appendMessage('error', `การฝึกฝน AI ด้วยไฟล์ "${doc.filename}" ล้มเหลว: ${doc.processing_error || 'Unknown error'}`);
                                refreshDatabaseViewer();
                                loadDocumentList();
                            }
                        } else {
                            clearInterval(pollInterval);
                        }
                    } catch (e) {
                        console.error('Error polling document status:', e);
                    }
                }, 3000);
                
            } catch (error) {
                alert(`เกิดข้อผิดพลาดในการเทรน AI: ${error.message}`);
                if (btnElement) {
                    btnElement.disabled = false;
                    btnElement.style.opacity = '1';
                    btnElement.innerHTML = '<i class="fa-solid fa-brain" style="font-size: 0.8rem;"></i>';
                }
            }
        }
    };

    window.deleteDocFromDBViewer = async function(docId) {
        if (confirm('คุณต้องการลบเอกสารอ้างอิงและเซกเมนต์ข้อมูลทั้งหมดของไฟล์นี้ใช่หรือไม่?\n(การดำเนินการนี้ไม่สามารถย้อนกลับได้)')) {
            try {
                await ragService.deleteDocument(docId);
                uploadedDocuments.delete(docId);
                
                // Refresh list in both panels
                loadDocumentList();
                refreshDatabaseViewer();
                
                appendMessage('system', `ลบเอกสารออกจากฐานข้อมูลเรียบร้อยแล้ว`);
            } catch (error) {
                alert(`ลบเอกสารล้มเหลว: ${error.message}`);
            }
        }
    };

    function setupSettingsTabs() {
        const tabButtons = document.querySelectorAll('.tab-btn');
        const tabPanes = document.querySelectorAll('.tab-pane');
        
        tabButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                // Remove active class from all buttons and panes
                tabButtons.forEach(b => b.classList.remove('active'));
                tabPanes.forEach(p => p.classList.remove('active'));
                
                // Add active class to clicked button and its tab pane
                btn.classList.add('active');
                const targetTab = btn.dataset.tab;
                const targetPane = document.getElementById(targetTab);
                if (targetPane) targetPane.classList.add('active');
            });
        });

        // Pre-set Persona Cards selection handler
        const personaCards = document.querySelectorAll('.persona-card');
        const instructionTextarea = document.getElementById('system-instruction');
        
        personaCards.forEach(card => {
            card.addEventListener('click', () => {
                personaCards.forEach(c => c.classList.remove('active'));
                card.classList.add('active');
                
                const selected = card.dataset.persona;
                activePersona = selected;
                if (instructionTextarea) {
                    instructionTextarea.value = defaultInstructions[selected];
                }
                updatePromptPreview();
            });
        });

        // Textarea and switch change handlers to update prompt preview in real-time
        if (instructionTextarea) {
            instructionTextarea.addEventListener('input', updatePromptPreview);
        }
        
        const switches = ['rule-thai-only', 'rule-facts-only', 'rule-polite', 'rule-step-by-step'];
        switches.forEach(id => {
            const el = document.getElementById(id);
            if (el) {
                el.addEventListener('change', updatePromptPreview);
            }
        });
    }

    function compileSystemPrompt() {
        const customField = document.getElementById('system-instruction');
        const instruction = customField ? customField.value.trim() : aiInstruction;
        
        const thaiSwitch = document.getElementById('rule-thai-only');
        const factsSwitch = document.getElementById('rule-facts-only');
        const politeSwitch = document.getElementById('rule-polite');
        const stepSwitch = document.getElementById('rule-step-by-step');

        const isThaiOnly = thaiSwitch ? thaiSwitch.checked : ruleThaiOnly;
        const isFactsOnly = factsSwitch ? factsSwitch.checked : ruleFactsOnly;
        const isPolite = politeSwitch ? politeSwitch.checked : rulePolite;
        const isStepByStep = stepSwitch ? stepSwitch.checked : ruleStepByStep;

        const rules = [];
        if (isThaiOnly) {
            rules.push("- ตอบคำถามเป็นภาษาไทยเท่านั้น (Always reply in Thai).");
        }
        if (isFactsOnly) {
            rules.push("- ตอบตามข้อมูลและเอกสารอ้างอิงที่ได้รับเท่านั้น ห้ามเดาหรือคิดข้อมูลเองเด็ดขาด หากไม่พบคำตอบในเอกสารให้แจ้งตรงๆ ว่า 'ไม่พบข้อมูลในเอกสารอ้างอิงครับ/ค่ะ' (Only answer based on the provided documents. Strictly do not speculate or hallucinate. If the answer is not found, state clearly that you don't know).");
        }
        if (isPolite) {
            rules.push("- ใช้หางเสียงและโทนเสียงที่สุภาพ ลงท้ายด้วยครับ/ค่ะ เสมอ (Use a polite tone and always end sentences with polite particles 'ครับ' or 'ค่ะ').");
        }
        if (isStepByStep) {
            rules.push("- แสดงวิธีทำหรืออธิบายลำดับเหตุการณ์เป็นขั้นตอนลำดับ 1, 2, 3... (Explain step-by-step using ordered bullet points).");
        }
        
        let compiled = `[SYSTEM INSTRUCTION]\n${instruction || "You are Nexus AI, a helpful conversational assistant."}\n\n`;
        if (rules.length > 0) {
            compiled += `[STRICT Q&A RULES & CONSTRAINTS]\n${rules.join('\n')}`;
        }
        return compiled;
    }

    function updatePromptPreview() {
        const previewBox = document.getElementById('prompt-preview');
        if (previewBox) {
            previewBox.textContent = compileSystemPrompt();
        }
    }

    function openSettings() {
        settingsModal.classList.add('active');
        apiKeyInput.value = apiKey;
        modelSelect.value = selectedModel;
        
        // Reset settings tabs to "Connection"
        document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
        document.querySelectorAll('.tab-pane').forEach(pane => pane.classList.remove('active'));
        
        const firstTabBtn = document.querySelector('.tab-btn[data-tab="tab-connection"]');
        const firstTabPane = document.getElementById('tab-connection');
        if (firstTabBtn) firstTabBtn.classList.add('active');
        if (firstTabPane) firstTabPane.classList.add('active');

        // Sync inputs from active state variables
        const customInstructionField = document.getElementById('system-instruction');
        const thaiSwitch = document.getElementById('rule-thai-only');
        const factsSwitch = document.getElementById('rule-facts-only');
        const politeSwitch = document.getElementById('rule-polite');
        const stepSwitch = document.getElementById('rule-step-by-step');

        if (customInstructionField) customInstructionField.value = aiInstruction;
        if (thaiSwitch) thaiSwitch.checked = ruleThaiOnly;
        if (factsSwitch) factsSwitch.checked = ruleFactsOnly;
        if (politeSwitch) politeSwitch.checked = rulePolite;
        if (stepSwitch) stepSwitch.checked = ruleStepByStep;

        document.querySelectorAll('.persona-card').forEach(card => {
            if (card.dataset.persona === activePersona) {
                card.classList.add('active');
            } else {
                card.classList.remove('active');
            }
        });
        
        updatePromptPreview();
    }

    function closeSettingsModal() {
        settingsModal.classList.remove('active');
    }

    function saveSettings() {
        const newKey = apiKeyInput.value.trim();
        const newModel = modelSelect.value;
        
        apiKey = newKey;
        selectedModel = newModel;
        localStorage.setItem('gemini_api_key', apiKey);
        localStorage.setItem('gemini_model', selectedModel);
        
        // Save Q&A Settings
        const customInstructionField = document.getElementById('system-instruction');
        const thaiSwitch = document.getElementById('rule-thai-only');
        const factsSwitch = document.getElementById('rule-facts-only');
        const politeSwitch = document.getElementById('rule-polite');
        const stepSwitch = document.getElementById('rule-step-by-step');

        if (customInstructionField) aiInstruction = customInstructionField.value.trim();
        if (thaiSwitch) ruleThaiOnly = thaiSwitch.checked;
        if (factsSwitch) ruleFactsOnly = factsSwitch.checked;
        if (politeSwitch) rulePolite = politeSwitch.checked;
        if (stepSwitch) ruleStepByStep = stepSwitch.checked;

        const activeCard = document.querySelector('.persona-card.active');
        if (activeCard) {
            activePersona = activeCard.dataset.persona;
            localStorage.setItem('ai_active_persona', activePersona);
        }
        
        localStorage.setItem('ai_custom_instruction', aiInstruction);
        localStorage.setItem('rule_thai_only', ruleThaiOnly);
        localStorage.setItem('rule_facts_only', ruleFactsOnly);
        localStorage.setItem('rule_polite', rulePolite);
        localStorage.setItem('rule_step_by_step', ruleStepByStep);

        updateApiStatus(!!apiKey);
        closeSettingsModal();
        
        // Append visual feedback
        appendMessage('system', 'Q&A System instructions and rules applied successfully.');
    }

    function updateApiStatus(hasKey) {
        if (selectedModel.startsWith('ollama-')) {
            apiStatus.textContent = 'Local AI พร้อม';
            apiStatus.className = 'status-badge connected';
        } else if (hasKey) {
            apiStatus.textContent = 'API พร้อมใช้งาน';
            apiStatus.className = 'status-badge connected';
        } else {
            apiStatus.textContent = 'ต้องการ API Key';
            apiStatus.className = 'status-badge';
        }
    }

    function startNewChat() {
        const newId = 'conv_' + Date.now();
        const newConv = {
            id: newId,
            title: 'New Conversation',
            messages: [],
            timestamp: Date.now()
        };
        conversations.unshift(newConv);
        saveConversations();

        currentConversationId = newId;
        localStorage.setItem('current_conversation_id', newId);

        renderHistoryList();
        loadConversation(newId);

        messageInput.value = '';
        messageInput.style.height = 'auto';
        sendBtn.disabled = true;
    }

    if (false) {
        chatContainer.innerHTML = `
            <div class="welcome-screen">
                <div class="welcome-icon">
                    <i class="fa-solid fa-robot"></i>
                </div>
                <h2>Welcome to Nexus AI + RAG</h2>
                <p>Upload documents above, then chat for AI answers with document context.</p>
            </div>
        `;
        chatHistory = [];
        messageInput.value = '';
        messageInput.style.height = 'auto';
        sendBtn.disabled = true;
    }

    async function sendMessage() {
        const text = messageInput.value.trim();
        // Allow sending if there's an image even without text
        const chatImg = typeof window.getChatImage === 'function' ? window.getChatImage() : null;
        const hasImage = chatImg && chatImg.dataUrl;
        if (!text && !hasImage) return;

        if (!apiKey && !selectedModel.startsWith('ollama-')) {
            openSettings();
            return;
        }

        // Capture the conversation ID when this message starts sending
        const sendingConversationId = currentConversationId;
        const targetConv = conversations.find(c => c.id === sendingConversationId);
        if (!targetConv) return;

        // Add user message to UI (with optional image)
        if (currentConversationId === sendingConversationId) {
            appendMessage('user', text, hasImage ? chatImg.dataUrl : null);
        }
        
        // Clear image after sending
        if (hasImage && typeof window.clearChatImage === 'function') window.clearChatImage();
        
        messageInput.value = '';
        messageInput.style.height = 'auto';
        sendBtn.disabled = true;

        // Add user message to target conversation history
        if (!targetConv.messages) targetConv.messages = [];
        targetConv.messages.push({ role: 'user', parts: [{ text }] });
        
        // Update title if it is default
        if (targetConv.title === 'New Conversation' && targetConv.messages.length > 0) {
            targetConv.title = text.length > 25 ? text.substring(0, 25) + '...' : text;
            renderHistoryList();
        }
        saveConversations();

        // Show typing indicator in UI (only if still active)
        let typingId = null;
        if (currentConversationId === sendingConversationId) {
            typingId = showTypingIndicator();
        }

        try {
            let responseText;
            
            if (useRAG && ragBackendAvailable) {
                // RAG-augmented response
                responseText = await sendMessageWithRAG(text, targetConv.messages);
            } else {
                // Regular AI response
                responseText = await callAIAPI(targetConv.messages);
            }
            
            // If still active, update UI
            if (currentConversationId === sendingConversationId) {
                if (typingId) removeElement(typingId);
                appendMessage('model', responseText);
            }
            
            // Add to target conversation history
            targetConv.messages.push({ role: 'model', parts: [{ text: responseText }] });
            saveConversations();
            
            // Update stats
            totalApiCalls++;
            localStorage.setItem('gemini_api_calls', totalApiCalls.toString());
            apiCallsCount.textContent = totalApiCalls;
            
        } catch (error) {
            if (currentConversationId === sendingConversationId) {
                if (typingId) removeElement(typingId);
                appendMessage('error', error.message || 'An error occurred while connecting to the API.');
            }
            targetConv.messages.pop();
            saveConversations();
        }
    }

    async function sendMessageWithRAG(userQuery, history) {
        try {
            // Retrieve relevant chunks from all enabled collections in the backend
            const collections = ["pdf", "excel", "word", "sop", "maintenance_log", "plc_comment", "scada_alarm", "default", "txt", "ocr", "image"];
            
            let searchQuery = userQuery;
            const isThai = /[\u0E00-\u0E7F]/.test(userQuery);
            if (isThai) {
                try {
                    // Quick LLM call to get English keywords for vector search
                    const expansionPrompt = `Extract 2-3 key English search terms from this Thai query for a document database: "${userQuery}". Output only the terms separated by space, no other text or punctuation.`;
                    const englishKeywords = await callAIAPI([{ role: 'user', parts: [{ text: expansionPrompt }] }]);
                    const cleanedKeywords = englishKeywords.trim().replace(/[^a-zA-Z0-9\s]/g, '');
                    searchQuery = `${userQuery} ${cleanedKeywords}`;
                    console.log('Bilingual query expanded to:', searchQuery);
                } catch (err) {
                    console.warn('Failed to expand bilingual query:', err);
                }
            }
            
            const ragResponse = await ragService.chatWithRAG(searchQuery, {
                useRAG: true,
                topK: 5,
                collections: collections
            });

            const chunks = ragResponse.retrieved_chunks || [];

            if (chunks.length === 0) {
                // If no matching chunks found, query the real LLM with a prompt explaining this context gap
                const fallbackPrompt = `The user asked: "${userQuery}".
                Note: No relevant documents were found in the database. Please inform the user politely that no document context was found in the database, and answer the question generally if possible based on your general knowledge.`;
                
                const tempHistory = [...history];
                tempHistory.push({ role: 'user', parts: [{ text: fallbackPrompt }] });
                
                return await callAIAPI(tempHistory);
            }

            // Build context string from the retrieved document chunks
            let contextStr = "Here are the relevant document extracts to help answer the user's question:\n\n";
            chunks.forEach((chunk, index) => {
                const docType = chunk.source_type || chunk.metadata?.source_type || 'Document';
                const filename = chunk.metadata?.filename || 'Unknown File';
                contextStr += `[Source ${index + 1} - ${docType} (${filename})]:\n${chunk.content}\n\n`;
            });

            // Construct full RAG context prompt
            const ragPrompt = `CONTEXT INFORMATION FROM UPLOADED DOCUMENTS:
======================
${contextStr}
======================

USER QUESTION: ${userQuery}

INSTRUCTIONS:
Answer the user's question using the provided context information. Follow the active Q&A rules and system instructions strictly. Cite the source numbers (e.g. [Source 1], [Source 2]) when referencing details. If the context does not contain the answer, and the active rule requires strict factuality, state clearly that you do not know.`;

            // Append RAG prompt as user input in the temp history sent to AI
            const tempHistory = [...history];
            tempHistory.push({ role: 'user', parts: [{ text: ragPrompt }] });

            // Call real LLM (Gemini or Ollama) with compiled prompt
            const aiTextResponse = await callAIAPI(tempHistory);

            // Format final response to show sources dynamically in the chat
            let response = aiTextResponse;
            if (chunks.length > 0) {
                response += `\n\n---\n**📚 Sources:**\n`;
                chunks.forEach((chunk, i) => {
                    const score = (chunk.score * 100).toFixed(0);
                    const docType = chunk.source_type || chunk.metadata?.source_type || 'Document';
                    const filename = chunk.metadata?.filename || 'Unknown File';
                    response += `\n${i+1}. **${docType}**: \`${filename}\` (Relevance: ${score}%)\n`;
                    response += `   *${chunk.content.substring(0, 120).trim()}...*\n`;
                });
                response += `\n⏱️ Retrieval: ${ragResponse.retrieval_time_ms}ms`;
            }
            
            return response;
        } catch (error) {
            console.error('RAG error:', error);
            throw new Error(`RAG retrieval & generation failed: ${error.message}`);
        }
    }

    function appendMessage(role, text, imageDataUrl = null) {
        // Remove welcome screen if present
        const welcomeScreen = chatContainer.querySelector('.welcome-screen');
        if (welcomeScreen) {
            welcomeScreen.remove();
        }

        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role === 'user' ? 'user-message' : (role === 'error' ? 'error-message' : role === 'system' ? 'system-message' : 'ai-message')}`;
        
        let avatarIcon = '<i class="fa-solid fa-fire-flame-curved"></i>';
        if (role === 'user') avatarIcon = '<i class="fa-solid fa-user"></i>';
        else if (role === 'error') avatarIcon = '<i class="fa-solid fa-triangle-exclamation"></i>';
        else if (role === 'system') avatarIcon = '<i class="fa-solid fa-circle-info"></i>';
        
        // Parse markdown if it's AI message
        const contentHTML = role === 'model' ? marked.parse(text) : (text ? escapeHTML(text) : '');
        
        // Build image tag if provided
        const imageHTML = imageDataUrl
            ? `<img src="${imageDataUrl}" alt="attached image" class="message-image">`
            : '';
        
        msgDiv.innerHTML = `
            <div class="avatar">${avatarIcon}</div>
            <div class="message-content">${imageHTML}${contentHTML}</div>
        `;
        
        chatContainer.appendChild(msgDiv);
        scrollToBottom();
    }

    function showTypingIndicator() {
        const welcomeScreen = chatContainer.querySelector('.welcome-screen');
        if (welcomeScreen) welcomeScreen.remove();

        const id = 'typing-' + Date.now();
        const msgDiv = document.createElement('div');
        msgDiv.id = id;
        msgDiv.className = 'message ai-message';
        msgDiv.innerHTML = `
            <div class="avatar" style="background: linear-gradient(135deg, #6366f1, #818cf8);"><i class="fa-solid fa-fire-flame-curved"></i></div>
            <div class="message-content" style="padding: 0.5rem 0;">
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        `;
        chatContainer.appendChild(msgDiv);
        scrollToBottom();
        return id;
    }

    function removeElement(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }

    function scrollToBottom() {
        chatContainer.scrollTo({
            top: chatContainer.scrollHeight,
            behavior: 'smooth'
        });
    }

    function escapeHTML(str) {
        return str.replace(/[&<>'"]/g, 
            tag => ({
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                "'": '&#39;',
                '"': '&quot;'
            }[tag] || tag)
        );
    }

    async function callAIAPI(history) {
        if (selectedModel.startsWith('ollama-')) {
            return await callOllamaAPI(history);
        } else if (selectedModel.includes('/')) {
            return await callOpenRouterAPI(history);
        } else {
            return await callGeminiAPI(history);
        }
    }

    async function callOllamaAPI(history) {
        const modelName = selectedModel.replace('ollama-', '');
        const apiUrl = ragBackendAvailable ? `${ragService.apiBaseUrl}/ollama/chat` : 'http://localhost:11434/api/chat';
        
        // Compile system instructions and rules, inject as system message in Ollama
        const compiledPrompt = compileSystemPrompt();
        
        const messages = [
            { role: 'system', content: compiledPrompt },
            ...history.map(msg => ({
                role: msg.role === 'model' ? 'assistant' : 'user',
                content: msg.parts[0].text
            }))
        ];

        const requestBody = {
            model: modelName,
            messages: messages,
            stream: false
        };

        try {
            const response = await fetch(apiUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(requestBody)
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || data.error || 'Ollama API Request Failed');
            }

            if (ragBackendAvailable) {
                return data.message.content;
            }
            return data.message?.content || 'No response generated';
        } catch (error) {
            throw new Error(`Failed to connect to local Ollama. Ensure Ollama is running. (${error.message})`);
        }
    }

    async function callOpenRouterAPI(history) {
        const apiUrl = 'https://openrouter.ai/api/v1/chat/completions';
        
        // Compile system instructions and rules
        const compiledPrompt = compileSystemPrompt();
        
        const messages = [
            { role: 'system', content: compiledPrompt },
            ...history.map(msg => ({
                role: msg.role === 'model' ? 'assistant' : 'user',
                content: msg.parts[0].text
            }))
        ];

        const requestBody = {
            model: selectedModel,
            messages: messages,
            temperature: 0.7,
            top_p: 0.95,
            max_tokens: 4096
        };

        try {
            const response = await fetch(apiUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${apiKey}`,
                    'HTTP-Referer': window.location.origin && window.location.origin !== 'null' ? window.location.origin : 'http://localhost:8000',
                    'X-Title': 'T Ai Assistant'
                },
                body: JSON.stringify(requestBody)
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error?.message || data.detail || 'OpenRouter API Request Failed');
            }

            if (data.choices?.[0]?.message?.content) {
                return data.choices[0].message.content;
            }

            throw new Error('Unexpected response format from OpenRouter API');
        } catch (error) {
            throw new Error(`OpenRouter API Error: ${error.message}`);
        }
    }

    async function callGeminiAPI(history) {
        const apiUrl = `https://generativelanguage.googleapis.com/v1beta/models/${selectedModel}:generateContent?key=${apiKey}`;
        
        // Compile and pass custom instructions and rules to systemInstruction in Gemini API
        const compiledPrompt = compileSystemPrompt();

        const requestBody = {
            contents: history,
            systemInstruction: {
                parts: [
                    { text: compiledPrompt }
                ]
            },
            generationConfig: {
                temperature: 0.7,
                topK: 40,
                topP: 0.95,
                maxOutputTokens: 8192,
            }
        };

        const response = await fetch(apiUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(requestBody)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error?.message || 'Gemini API Request Failed');
        }

        if (data.candidates?.[0]?.content?.parts?.[0]?.text) {
            return data.candidates[0].content.parts[0].text;
        }

        throw new Error('Unexpected response format from Gemini API');
    }

    // ============ DOM Creation Helpers ============

    function createRAGToggle() {
        const div = document.createElement('div');
        div.style.cssText = `
            display: flex;
            align-items: center;
            gap: 16px;
            padding: 16px 24px;
            background: #f3f4f6;
            border-radius: 12px;
            margin-bottom: 20px;
        `;
        div.innerHTML = `
            <input type="checkbox" id="rag-toggle" style="cursor: pointer; transform: scale(1.5); margin-right: 8px;">
            <label for=" rag-toggle" style="cursor: pointer; margin: 0; font-size: 24px;">
                🔍 Enable RAG (Document Search)
            </label>
            <span id="rag-status" style="margin-left: auto; font-size: 22px; color: #10b981;">🔍 RAG Enabled</span>
        `;
        document.querySelector('.sidebar-content')?.insertBefore(div, document.querySelector('.chat-history'));
        return document.getElementById('rag-toggle');
    }

    function createDocListBtn() {
        const btn = document.createElement('button');
        btn.id = 'doc-list-btn';
        btn.className = 'icon-btn';
        btn.style.cssText = `
            width: 100%;
            text-align: left;
            margin-bottom: 20px;
        `;
        btn.innerHTML = '<i class="fa-solid fa-book"></i> Documents';
        document.querySelector('.sidebar-content')?.insertBefore(btn, document.querySelector('.chat-history'));
        return btn;
    }

    function createDocumentPanel() {
        const panel = document.createElement('div');
        panel.id = 'document-panel';
        panel.style.cssText = `
            display: none;
            position: fixed;
            right: 40px;
            top: 200px;
            width: 600px;
            max-height: 1200px;
            background: white;
            color: #000000;
            border: 2px solid #e5e7eb;
            border-radius: 16px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.1);
            z-index: 1000;
            overflow-y: auto;
            animation: slideIn 0.3s ease-out;
        `;
        panel.innerHTML = `
            <div class="panel-content" style="padding: 30px; color: #000000;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; border-bottom: 2px solid #e5e7eb; padding-bottom: 16px;">
                    <h3 style="margin: 0; font-size: 28px; font-weight: 700; color: #000000; font-family: 'Outfit', sans-serif;">📚 Documents</h3>
                    <button onclick="document.getElementById('document-panel').classList.remove('active')" style="background: none; border: none; cursor: pointer; font-size: 40px; color: #666; transition: color 0.2s;">&times;</button>
                </div>
                <label style="display: inline-block; margin-bottom: 30px;">
                    <input type="file" id="upload-file" style="display: none;">
                    <span style="display: inline-block; padding: 16px 28px; background: #3b82f6; color: white; border-radius: 12px; cursor: pointer; font-size: 24px; font-weight: 600; transition: background 0.2s;">+ Upload</span>
                </label>
                <div class="documents-list"></div>
            </div>
        `;
        panel.classList.add('document-panel-active');
        document.body.appendChild(panel);
        
        // Add CSS animation
        const style = document.createElement('style');
        style.textContent = `
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
            #document-panel.active {
                display: block !important;
            }
        `;
        document.head.appendChild(style);
        
        return panel;
    }

    function createUploadInput() {
        const input = document.createElement('input');
        input.id = 'upload-file';
        input.type = 'file';
        input.accept = '.pdf,.xlsx,.xls,.docx,.doc,.jpg,.jpeg,.png,.txt';
        return input;
    }

    function createRAGStatus() {
        const span = document.createElement('span');
        span.id = 'rag-status';
        return span;
    }

    // Initialize
    init();
});

