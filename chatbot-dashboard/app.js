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

    // State
    let apiKey = localStorage.getItem('gemini_api_key') || '';
    let selectedModel = localStorage.getItem('gemini_model') || 'gemini-1.5-flash';
    let chatHistory = [];
    let totalApiCalls = parseInt(localStorage.getItem('gemini_api_calls') || '0');

    // Initialization
    function init() {
        apiKeyInput.value = apiKey;
        modelSelect.value = selectedModel;
        
        if (apiKey || selectedModel.startsWith('ollama-')) {
            updateApiStatus(!!apiKey);
        } else {
            updateApiStatus(false);
            // Auto open settings if no key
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
    }

    // Event Listeners
    sendBtn.addEventListener('click', sendMessage);
    settingsBtn.addEventListener('click', openSettings);
    closeSettings.addEventListener('click', closeSettingsModal);
    saveSettingsBtn.addEventListener('click', saveSettings);
    newChatBtn.addEventListener('click', startNewChat);
    clearChatBtn.addEventListener('click', startNewChat);

    function openSettings() {
        settingsModal.classList.add('active');
        apiKeyInput.value = apiKey;
        modelSelect.value = selectedModel;
    }

    function closeSettingsModal() {
        settingsModal.classList.remove('active');
    }

    function saveSettings() {
        const newKey = apiKeyInput.value.trim();
        const newModel = modelSelect.value;
        
        if (newKey || newModel.startsWith('ollama-')) {
            apiKey = newKey;
            selectedModel = newModel;
            localStorage.setItem('gemini_api_key', apiKey);
            localStorage.setItem('gemini_model', selectedModel);
            updateApiStatus(!!apiKey);
            closeSettingsModal();
        } else {
            alert('Please enter a valid API key for Gemini');
        }
    }

    function updateApiStatus(hasKey) {
        if (selectedModel.startsWith('ollama-')) {
            apiStatus.textContent = 'Local AI Ready';
            apiStatus.className = 'status-badge connected';
        } else if (hasKey) {
            apiStatus.textContent = 'API Ready';
            apiStatus.className = 'status-badge connected';
        } else {
            apiStatus.textContent = 'API Key Required';
            apiStatus.className = 'status-badge';
        }
    }

    function startNewChat() {
        chatContainer.innerHTML = `
            <div class="welcome-screen">
                <div class="welcome-icon">
                    <i class="fa-solid fa-robot"></i>
                </div>
                <h2>Welcome to Nexus AI</h2>
                <p>Enter your Gemini API key in settings to start chatting.</p>
            </div>
        `;
        chatHistory = [];
        messageInput.value = '';
        messageInput.style.height = 'auto';
        sendBtn.disabled = true;
    }

    async function sendMessage() {
        const text = messageInput.value.trim();
        if (!text) return;

        if (!apiKey && !selectedModel.startsWith('ollama-')) {
            openSettings();
            return;
        }

        // Add user message
        appendMessage('user', text);
        messageInput.value = '';
        messageInput.style.height = 'auto';
        sendBtn.disabled = true;

        // Add to history state
        chatHistory.push({ role: 'user', parts: [{ text }] });

        // Show typing indicator
        const typingId = showTypingIndicator();

        try {
            // Call AI API
            const responseText = await callAIAPI(chatHistory);
            
            // Remove typing indicator
            removeElement(typingId);
            
            // Add AI response
            appendMessage('model', responseText);
            
            // Add to history state
            chatHistory.push({ role: 'model', parts: [{ text: responseText }] });
            
            // Update stats
            totalApiCalls++;
            localStorage.setItem('gemini_api_calls', totalApiCalls.toString());
            apiCallsCount.textContent = totalApiCalls;
            
        } catch (error) {
            removeElement(typingId);
            appendMessage('error', error.message || 'An error occurred while connecting to the API.');
            chatHistory.pop(); // Remove user message from history on error
        }
    }

    function appendMessage(role, text) {
        // Remove welcome screen if present
        const welcomeScreen = chatContainer.querySelector('.welcome-screen');
        if (welcomeScreen) {
            welcomeScreen.remove();
        }

        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role === 'user' ? 'user-message' : (role === 'error' ? 'error-message' : 'ai-message')}`;
        
        const avatarIcon = role === 'user' ? '<i class="fa-solid fa-user"></i>' : (role === 'error' ? '<i class="fa-solid fa-triangle-exclamation"></i>' : '<i class="fa-solid fa-sparkles"></i>');
        
        // Parse markdown if it's AI message, else escape HTML
        const contentHTML = role === 'model' ? marked.parse(text) : escapeHTML(text);
        
        msgDiv.innerHTML = `
            <div class="avatar">${avatarIcon}</div>
            <div class="message-content">${contentHTML}</div>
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
            <div class="avatar"><i class="fa-solid fa-sparkles"></i></div>
            <div class="message-content">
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
        const apiUrl = 'http://localhost:8000/ollama/chat';
        
        const messages = history.map(msg => ({
            role: msg.role === 'model' ? 'assistant' : 'user',
            content: msg.parts[0].text
        }));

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

            return data.message.content;
        } catch (error) {
            throw new Error(`Failed to connect to local Ollama. Ensure Ollama is running. (${error.message})`);
        }
    }

    async function callOpenRouterAPI(history) {
        const apiUrl = 'https://openrouter.ai/api/v1/chat/completions';
        
        const messages = history.map(msg => ({
            role: msg.role === 'model' ? 'assistant' : 'user',
            content: msg.parts[0].text
        }));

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
        
        const requestBody = {
            contents: history,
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
            throw new Error(data.error?.message || 'API Request Failed');
        }

        if (data.candidates && data.candidates.length > 0) {
            return data.candidates[0].content.parts[0].text;
        } else {
            throw new Error('No response generated');
        }
    }

    // Run init
    init();
});
