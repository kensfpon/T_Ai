/**
 * T Ai — UI Enhancement Layer
 * Handles: Day/Night theme, Sidebar mobile, Image upload in chat,
 * DB upload zone, RAG indicator, API key eye toggle
 */

(function() {
    'use strict';

    // ===== THEME TOGGLE =====
    function initTheme() {
        const savedTheme = localStorage.getItem('tai_theme') || 'dark';
        document.documentElement.setAttribute('data-theme', savedTheme);

        const btn = document.getElementById('theme-toggle-btn');
        if (!btn) return;

        btn.addEventListener('click', () => {
            const current = document.documentElement.getAttribute('data-theme');
            const next = current === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', next);
            localStorage.setItem('tai_theme', next);
        });
    }

    // ===== SIDEBAR MOBILE =====
    function initSidebar() {
        const sidebar = document.getElementById('sidebar');
        const overlay = document.getElementById('sidebar-overlay');
        const hamburger = document.getElementById('hamburger-btn');
        const closeBtn = document.getElementById('sidebar-close-btn');

        function openSidebar() {
            sidebar && sidebar.classList.add('open');
            overlay && overlay.classList.add('active');
            document.body.style.overflow = 'hidden';
        }
        function closeSidebar() {
            sidebar && sidebar.classList.remove('open');
            overlay && overlay.classList.remove('active');
            document.body.style.overflow = '';
        }

        hamburger && hamburger.addEventListener('click', openSidebar);
        closeBtn && closeBtn.addEventListener('click', closeSidebar);
        overlay && overlay.addEventListener('click', closeSidebar);

        // Close sidebar on nav item click (mobile)
        const historyList = document.getElementById('history-list');
        if (historyList) {
            historyList.addEventListener('click', () => {
                if (window.innerWidth <= 768) closeSidebar();
            });
        }

        // Auto-close on resize to desktop
        window.addEventListener('resize', () => {
            if (window.innerWidth > 768) closeSidebar();
        });
    }

    // ===== IMAGE UPLOAD IN CHAT =====
    let chatImageDataUrl = null;
    let chatImageFile = null;

    function initChatImageUpload() {
        const attachBtn = document.getElementById('attach-image-btn');
        const imageInput = document.getElementById('chat-image-input');
        const previewWrap = document.getElementById('chat-image-preview');
        const previewImg = document.getElementById('chat-preview-img');
        const removeBtn = document.getElementById('remove-chat-img');

        if (!attachBtn || !imageInput) return;

        attachBtn.addEventListener('click', () => imageInput.click());

        imageInput.addEventListener('change', (e) => {
            const file = e.target.files && e.target.files[0];
            if (!file) return;
            chatImageFile = file;
            const reader = new FileReader();
            reader.onload = (ev) => {
                chatImageDataUrl = ev.target.result;
                if (previewImg) previewImg.src = chatImageDataUrl;
                if (previewWrap) previewWrap.style.display = 'flex';
                // Enable send button if there's an image
                const sendBtn = document.getElementById('send-btn');
                if (sendBtn) sendBtn.disabled = false;
            };
            reader.readAsDataURL(file);
            e.target.value = ''; // reset so same file can be reselected
        });

        removeBtn && removeBtn.addEventListener('click', clearChatImage);
    }

    function clearChatImage() {
        chatImageDataUrl = null;
        chatImageFile = null;
        const previewWrap = document.getElementById('chat-image-preview');
        const previewImg = document.getElementById('chat-preview-img');
        if (previewWrap) previewWrap.style.display = 'none';
        if (previewImg) previewImg.src = '';
        // Update send btn state
        const messageInput = document.getElementById('message-input');
        const sendBtn = document.getElementById('send-btn');
        if (sendBtn && messageInput) {
            sendBtn.disabled = messageInput.value.trim() === '';
        }
    }

    // Expose so the main JS can read the image
    window.getChatImage = function() {
        return { dataUrl: chatImageDataUrl, file: chatImageFile };
    };
    window.clearChatImage = clearChatImage;

    // ===== RAG STATUS INDICATOR =====
    function updateRagIndicator(isOnline) {
        const indicator = document.getElementById('rag-indicator');
        if (!indicator) return;
        if (isOnline) {
            indicator.classList.add('online');
            indicator.classList.remove('offline');
        } else {
            indicator.classList.add('offline');
            indicator.classList.remove('online');
        }
    }
    window.updateRagIndicator = updateRagIndicator;

    // ===== DATABASE UPLOAD ZONE =====
    function initDBUploadZone() {
        const uploadInput = document.getElementById('upload-file');
        if (!uploadInput) return;

        uploadInput.addEventListener('change', (e) => {
            const files = Array.from(e.target.files || []);
            if (files.length === 0) return;

            // Call the upload handler from main JS
            files.forEach(file => {
                const fakeEvent = { target: { files: [file], value: '' }, preventDefault: () => {} };
                // The main app attaches its handler after DOMContentLoaded
                // We dispatch a custom event
                uploadInput.dispatchEvent(Object.assign(new Event('change-single'), { file }));
            });
        });
    }

    // ===== API KEY EYE TOGGLE =====
    function initApiKeyToggle() {
        const eyeBtn = document.getElementById('toggle-api-key-visibility');
        const apiKeyInput = document.getElementById('api-key');
        if (!eyeBtn || !apiKeyInput) return;

        eyeBtn.addEventListener('click', () => {
            const isPassword = apiKeyInput.type === 'password';
            apiKeyInput.type = isPassword ? 'text' : 'password';
            const icon = eyeBtn.querySelector('i');
            if (icon) {
                icon.className = isPassword ? 'fa-regular fa-eye-slash' : 'fa-regular fa-eye';
            }
        });
    }

    // ===== WELCOME SCREEN QUICK ACTIONS =====
    // setQuickPrompt is defined in index.html inline script

    // ===== CHAT IMAGE INJECTION =====
    // Patch appendMessage to support images in user messages
    function patchAppendMessage() {
        const _orig = window._appendMessageOrig;
        // We'll hook after main JS loads by checking chatContainer
    }

    // ===== ANIMATE SEND BUTTON =====
    function initSendBtnAnimation() {
        const sendBtn = document.getElementById('send-btn');
        if (!sendBtn) return;
        sendBtn.addEventListener('click', () => {
            sendBtn.classList.add('sending');
            setTimeout(() => sendBtn.classList.remove('sending'), 400);
        });
    }

    // ===== SMOOTH MODAL ESCAPE KEY =====
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-overlay.active').forEach(m => {
                m.classList.remove('active');
            });
            // Close sidebar on mobile
            if (window.innerWidth <= 768) {
                const sidebar = document.getElementById('sidebar');
                const overlay = document.getElementById('sidebar-overlay');
                if (sidebar) sidebar.classList.remove('open');
                if (overlay) overlay.classList.remove('active');
                document.body.style.overflow = '';
            }
        }
    });

    // ===== INIT ON DOM READY =====
    function init() {
        initTheme();
        initSidebar();
        initChatImageUpload();
        initApiKeyToggle();
        initSendBtnAnimation();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    // ===== PATCH WELCOME SCREEN IN MAIN JS =====
    // After main JS runs, override the welcome text
    window.addEventListener('load', () => {
        // Patch loadConversation welcome text
        const chatContainer = document.getElementById('chat-container');
        if (chatContainer) {
            const welcomeEl = chatContainer.querySelector('.welcome-screen');
            // If welcome screen is rendered by main JS, replace with ours
            if (welcomeEl && welcomeEl.querySelector('h2')) {
                const h2 = welcomeEl.querySelector('h2');
                if (h2 && (h2.textContent.includes('Nexus') || h2.textContent.includes('RAG'))) {
                    welcomeEl.outerHTML = getWelcomeHTML();
                }
            }
        }

        // Patch RAG indicator based on backend status
        // This relies on ragBackendAvailable being set by main JS
        const checkRag = setInterval(() => {
            if (typeof window.updateRagIndicator === 'function') {
                // ragBackendAvailable is in closure of main JS; we listen for DOM changes
                const ragStatus = document.getElementById('rag-status-text');
                if (ragStatus) {
                    // Observe rag toggle state for indicator
                    const ragToggle = document.getElementById('rag-toggle');
                    if (ragToggle) {
                        const isDisabled = ragToggle.disabled;
                        updateRagIndicator(!isDisabled);
                    }
                }
                clearInterval(checkRag);
            }
        }, 500);
    });

    function getWelcomeHTML() {
        return `<div class="welcome-screen">
            <div class="welcome-animation">
                <div class="welcome-orb"><i class="fa-solid fa-fire-flame-curved"></i></div>
                <div class="welcome-rings">
                    <div class="ring ring-1"></div>
                    <div class="ring ring-2"></div>
                    <div class="ring ring-3"></div>
                </div>
            </div>
            <h2 class="welcome-title">สวัสดี, ฉันคือ <span>T Ai</span></h2>
            <p class="welcome-subtitle">ถามฉันได้ทุกอย่าง — รองรับภาษาไทย และค้นหาจากเอกสารด้วย RAG</p>
            <div class="quick-prompts">
                <button class="quick-prompt" onclick="setQuickPrompt('อธิบาย RAG คืออะไร?')">
                    <i class="fa-solid fa-book-open"></i> อธิบาย RAG
                </button>
                <button class="quick-prompt" onclick="setQuickPrompt('สรุปเอกสารที่อัปโหลดให้หน่อย')">
                    <i class="fa-solid fa-file-lines"></i> สรุปเอกสาร
                </button>
                <button class="quick-prompt" onclick="setQuickPrompt('ช่วยแปลเอกสารนี้เป็นภาษาไทย')">
                    <i class="fa-solid fa-language"></i> แปลภาษา
                </button>
                <button class="quick-prompt" onclick="setQuickPrompt('วิเคราะห์รูปภาพนี้ให้หน่อย')">
                    <i class="fa-solid fa-image"></i> วิเคราะห์รูป
                </button>
            </div>
        </div>`;
    }

})();
