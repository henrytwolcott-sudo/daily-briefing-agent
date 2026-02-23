/* ============================================
   Morning Briefing — Frontend Logic
   ============================================ */

const $ = (sel) => document.querySelector(sel);

const els = {
    dateLabel: $('#dateLabel'),
    refreshBtn: $('#refreshBtn'),
    briefingPlaceholder: $('#briefingPlaceholder'),
    briefingContent: $('#briefingContent'),
    chatDivider: $('#chatDivider'),
    chatSection: $('#chatSection'),
    chatMessages: $('#chatMessages'),
    chatInputBar: $('#chatInputBar'),
    chatInput: $('#chatInput'),
    sendBtn: $('#sendBtn'),
};

// ─── Date display ────────────────────────────────

function setDate() {
    const now = new Date();
    const opts = { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' };
    els.dateLabel.textContent = now.toLocaleDateString('en-US', opts);
}

// ─── Briefing ────────────────────────────────────

async function loadBriefing(force = false) {
    els.refreshBtn.classList.add('loading');
    els.briefingPlaceholder.style.display = 'flex';
    els.briefingContent.style.display = 'none';

    try {
        const url = force ? '/api/briefing?force=true' : '/api/briefing';
        const res = await fetch(url, { method: 'POST' });
        const data = await res.json();

        if (data.error) {
            showBriefingError(data.error);
            return;
        }

        renderBriefing(data.briefing);
    } catch (err) {
        showBriefingError('Failed to connect to the backend. Is the server running?');
    } finally {
        els.refreshBtn.classList.remove('loading');
    }
}

function renderBriefing(markdown) {
    els.briefingPlaceholder.style.display = 'none';
    els.briefingContent.style.display = 'block';
    els.briefingContent.innerHTML = marked.parse(markdown);

    // Show chat UI
    els.chatDivider.style.display = 'flex';
    els.chatSection.style.display = 'block';
    els.chatInputBar.style.display = 'block';
    els.chatInput.focus();
}

function showBriefingError(message) {
    els.briefingPlaceholder.style.display = 'none';
    els.briefingContent.style.display = 'block';
    els.briefingContent.innerHTML = `<div class="error-banner">⚠ ${message}</div>`;
}

// ─── Chat ────────────────────────────────────────

let isSending = false;

async function sendMessage() {
    const text = els.chatInput.value.trim();
    if (!text || isSending) return;

    isSending = true;
    els.chatInput.value = '';
    els.sendBtn.disabled = true;

    // Add user bubble
    appendMessage('user', text);

    // Show typing indicator
    const typingEl = appendTyping();

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text }),
        });
        const data = await res.json();
        typingEl.remove();

        if (data.error) {
            appendMessage('assistant', `⚠ ${data.error}`);
        } else {
            appendMessage('assistant', data.reply);
        }
    } catch (err) {
        typingEl.remove();
        appendMessage('assistant', '⚠ Failed to get a response. Check the server.');
    } finally {
        isSending = false;
        updateSendBtn();
    }
}

function appendMessage(role, content) {
    const msg = document.createElement('div');
    msg.className = `chat-msg ${role}`;

    const label = document.createElement('div');
    label.className = 'chat-msg-label';
    label.textContent = role === 'user' ? 'You' : 'Claude';

    const bubble = document.createElement('div');
    bubble.className = 'chat-msg-bubble';

    if (role === 'assistant') {
        bubble.innerHTML = marked.parse(content);
    } else {
        bubble.textContent = content;
    }

    msg.appendChild(label);
    msg.appendChild(bubble);
    els.chatMessages.appendChild(msg);

    // Scroll to bottom
    msg.scrollIntoView({ behavior: 'smooth', block: 'end' });
}

function appendTyping() {
    const wrapper = document.createElement('div');
    wrapper.className = 'chat-msg assistant';

    const label = document.createElement('div');
    label.className = 'chat-msg-label';
    label.textContent = 'Claude';

    const indicator = document.createElement('div');
    indicator.className = 'typing-indicator';
    indicator.innerHTML = '<span></span><span></span><span></span>';

    wrapper.appendChild(label);
    wrapper.appendChild(indicator);
    els.chatMessages.appendChild(wrapper);
    wrapper.scrollIntoView({ behavior: 'smooth', block: 'end' });
    return wrapper;
}

function updateSendBtn() {
    els.sendBtn.disabled = !els.chatInput.value.trim() || isSending;
}

// ─── Event listeners ─────────────────────────────

els.chatInput.addEventListener('input', updateSendBtn);
els.chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});
els.sendBtn.addEventListener('click', sendMessage);
els.refreshBtn.addEventListener('click', () => loadBriefing(true));

// ─── Init ────────────────────────────────────────

setDate();

// Check status — if briefing exists, load cached; otherwise generate
fetch('/api/status')
    .then(r => r.json())
    .then(data => {
        if (data.has_briefing) {
            loadBriefing(false);  // Load cached
        } else {
            loadBriefing(false);  // Generate new
        }
    })
    .catch(() => loadBriefing(false));
