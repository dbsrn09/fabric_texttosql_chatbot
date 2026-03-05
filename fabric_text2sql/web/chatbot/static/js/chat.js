let currentSessionId = null;
function getChatCategory() {
    return document.body.getAttribute('data-chat-category') || 'production';
}
function toggleCollapse(btn) {
    if (!btn || !btn.nextElementSibling) return;
    btn.classList.toggle('active');
    btn.nextElementSibling.classList.toggle('active');
}
window.toggleCollapse = toggleCollapse;

document.addEventListener('DOMContentLoaded', function() {
    const chatMessages = document.getElementById('chat-messages');
    const chatContainer = document.querySelector('.chat-container');
    const userInput = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    const hamburgerBtn = document.getElementById('hamburger-btn');
    const sidebar = document.getElementById('sidebar');
    const newChatBtn = document.getElementById('new-chat-btn');
    const sessionList = document.getElementById('session-list');

    hamburgerBtn.addEventListener('click', () => sidebar.classList.toggle('show'));
    document.getElementById('sidebar-close-btn').addEventListener('click', () => sidebar.classList.remove('show'));
    newChatBtn.addEventListener('click', () => { currentSessionId = null; chatMessages.innerHTML = ''; showWelcome(); document.querySelectorAll('.session-item').forEach(i => i.classList.remove('active')); sidebar.classList.remove('show'); });

    function scrollToBottom() {
        var el = chatContainer || chatMessages;
        if (!el) return;
        requestAnimationFrame(function() { el.scrollTop = el.scrollHeight; });
        setTimeout(function() { el.scrollTop = el.scrollHeight; }, 80);
        setTimeout(function() { el.scrollTop = el.scrollHeight; }, 400);
    }

    function loadSessions() {
        const cat = getChatCategory();
        fetch('/api/chat/sessions/?category=' + encodeURIComponent(cat)).then(r => r.json()).then(d => {
            if (d.status === 'success') renderSessions(d.sessions);
        });
    }
    function renderSessions(sessions) {
        sessionList.innerHTML = '';
        if (!sessions.length) { sessionList.innerHTML = '<p style="color:#999;padding:20px;text-align:center;">채팅 기록이 없습니다</p>'; return; }
        sessions.forEach(s => {
            const el = document.createElement('div');
            el.className = 'session-item' + (s.id === currentSessionId ? ' active' : '');
            el.innerHTML = `<div class="session-content"><div class="session-title">${s.title}</div><div class="session-meta">${s.message_count}개 메시지</div></div><button class="session-delete-btn" data-id="${s.id}">×</button>`;
            el.querySelector('.session-content').onclick = () => loadSession(s.id);
            el.querySelector('.session-delete-btn').onclick = (e) => { e.stopPropagation(); if (confirm('채팅 기록을 삭제하시겠습니까?')) { fetch(`/api/chat/sessions/${s.id}/delete/`, { method: 'DELETE' }).then(() => { if (s.id === currentSessionId) newChatBtn.click(); loadSessions(); }); } };
            sessionList.appendChild(el);
        });
    }
    function loadSession(id) {
        fetch(`/api/chat/sessions/${id}/`).then(r => r.json()).then(d => {
            if (d.status === 'success') {
                currentSessionId = id;
                chatMessages.innerHTML = '';
                d.messages.forEach(m => addMessage(m.content, m.role === 'user'));
                document.querySelectorAll('.session-item').forEach(i => { i.classList.toggle('active', i.querySelector('[data-id]')?.dataset.id == id); });
                scrollToBottom();
                sidebar.classList.remove('show');
            }
        });
    }
    function addMessage(content, isUser) {
        const div = document.createElement('div');
        div.className = 'message ' + (isUser ? 'user' : 'assistant');
        const bubble = document.createElement('div');
        bubble.className = 'message-bubble';
        if (isUser) {
            bubble.textContent = content;
        } else {
            bubble.innerHTML = content;
        }
        div.appendChild(bubble);
        chatMessages.appendChild(div);
        scrollToBottom();
        return div;
    }
    function sendMessage() {
        const msg = userInput.value.trim();
        if (!msg) return;
        addMessage(msg, true);
        userInput.value = '';
        const prog = addMessage('<div class="progress-text">준비 중...</div>', false);
        prog.classList.add('progress-message');
        fetch('/api/chat/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg, session_id: currentSessionId, category: getChatCategory(), stream: true }) })
            .then(r => r.body.getReader()).then(reader => {
                const decoder = new TextDecoder();
                function read() {
                    reader.read().then(({ done, value }) => {
                        if (done) return;
                        decoder.decode(value).split('\n').forEach(line => {
                            if (line.startsWith('data: ')) {
                                try {
                                    const d = JSON.parse(line.slice(6));
                                    if (d.status === 'done') {
                                        prog.remove();
                                        addMessage(d.response);
                                        if (d.session_id) { currentSessionId = d.session_id; loadSessions(); }
                                        scrollToBottom();
                                        setTimeout(scrollToBottom, 200);
                                    } else if (d.status === 'progress' && d.message) {
                                        var pt = prog.querySelector('.progress-text');
                                        if (pt) pt.textContent = d.message;
                                    }
                                } catch (e) {}
                            }
                        });
                        scrollToBottom();
                        read();
                    });
                }
                read();
            }).catch(() => { prog.remove(); addMessage('<p style="color:#f44336">연결 오류</p>'); });
    }
    function showWelcome() {
        const cat = getChatCategory();
        fetch('/api/welcome/?category=' + encodeURIComponent(cat)).then(r => r.json()).then(d => {
            if (d.status === 'success' && d.message) {
                addMessage(d.message);
                setTimeout(() => document.querySelectorAll('.example-list li').forEach(li => li.onclick = () => { userInput.value = li.dataset.query || li.getAttribute('data-query'); userInput.focus(); }), 100);
            } else addMessage('<div class="welcome-card"><h2>AI Assistant</h2><p>질문을 입력하세요.</p></div>');
        }).catch(() => addMessage('<div class="welcome-card"><h2>AI Assistant</h2><p>질문을 입력하세요.</p></div>'));
    }
    sendBtn.addEventListener('click', sendMessage);
    userInput.addEventListener('keypress', e => { if (e.key === 'Enter') sendMessage(); });
    loadSessions();
    showWelcome();
});
