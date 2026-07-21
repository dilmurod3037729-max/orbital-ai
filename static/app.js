/* ═══════════════════════════════════════════════════════════════════════════
   ORBITAL AI — Dashboard JavaScript
   WebSocket real-time updates, model management, inference
   ═══════════════════════════════════════════════════════════════════════════ */

// ─── State ──────────────────────────────────────────────────────────────────
let ws = null;
let reconnectTimer = null;
let lastStatus = null;
let _allModels = [];  // Global store for model search/filter

// ─── DOM Elements ───────────────────────────────────────────────────────────
const $ = (id) => document.getElementById(id);

// ─── WebSocket Connection ───────────────────────────────────────────────────
function connectWebSocket() {
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${location.host}/ws`;

    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
        addLog('info', 'Connected to cluster dashboard');
        clearTimeout(reconnectTimer);
    };

    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleMessage(data);
        } catch (e) {
            console.error('WS parse error:', e);
        }
    };

    ws.onclose = () => {
        addLog('warn', 'Connection lost. Reconnecting in 3s…');
        updateStatusIndicator('Offline');
        reconnectTimer = setTimeout(connectWebSocket, 3000);
    };

    ws.onerror = () => {
        ws.close();
    };
}

// ─── Message Handler ────────────────────────────────────────────────────────
function handleMessage(data) {
    if (data.type === 'full_update') {
        updateDashboard(data.status, data.nodes, data.recommendations);
    } else if (data.type === 'worker_update') {
        addLog('success', `Worker reported: ${data.data.hostname} (${data.data.gpus?.length || 0} GPU, ${data.data.total_vram_mb}MB VRAM)`);
    }
}

function updateDashboard(status, nodes, recommendations) {
    updateOverview(status);
    updateDeployInfo(status);
    updateNodes(nodes);
    updateRecommendations(recommendations);
    updateModelSelect(recommendations);
}

// ─── Overview Metrics ───────────────────────────────────────────────────────
function updateOverview(status) {
    if (!status) return;

    const clusterStatus = status.status || 'Unknown';
    const prevStatus = lastStatus;
    lastStatus = clusterStatus;

    // Status
    const statusEl = $('clusterStatus');
    statusEl.textContent = clusterStatus;

    const statusCard = $('metricStatus');
    statusCard.className = 'metric-card';
    if (clusterStatus === 'Healthy') statusCard.classList.add('status-healthy');
    else if (clusterStatus === 'Deploying') statusCard.classList.add('status-deploying');
    else if (clusterStatus === 'Waiting') statusCard.classList.add('status-waiting');
    else statusCard.classList.add('status-offline');

    updateStatusIndicator(clusterStatus);

    // Animate counter changes
    animateValue($('totalGPUs'), status.total_gpus || 0);
    animateValue($('connectedNodes'), status.connected_nodes || 0);

    // Log status transitions
    if (prevStatus && prevStatus !== clusterStatus) {
        addLog('info', `Cluster status: ${prevStatus} → ${clusterStatus}`);
    }
}

function updateStatusIndicator(status) {
    const dot = $('statusDot');
    const text = $('statusText');

    dot.className = 'status-dot';
    if (status === 'Healthy') {
        dot.classList.add('online');
        text.textContent = 'Operational';
    } else if (status === 'Deploying') {
        dot.classList.add('deploying');
        text.textContent = 'Deploying…';
    } else if (status === 'Waiting') {
        dot.classList.add('deploying');
        text.textContent = 'Waiting for GPUs';
    } else if (status === 'Standalone') {
        dot.classList.add('online');
        text.textContent = 'Standalone (Local GPU)';
    } else {
        dot.classList.add('offline');
        text.textContent = 'Offline';
    }
}

function animateValue(el, targetValue) {
    const current = parseInt(el.textContent) || 0;
    if (current === targetValue) return;

    const duration = 400;
    const start = performance.now();

    function step(now) {
        const progress = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = Math.round(current + (targetValue - current) * eased);
        if (progress < 1) requestAnimationFrame(step);
    }

    requestAnimationFrame(step);
}

// ─── Deploy Info ────────────────────────────────────────────────────────────
function updateDeployInfo(status) {
    if (!status) return;

    const modelName = status.model_name || 'None';
    $('currentModel').textContent = modelName === 'None' ? 'No model deployed' : modelName;
    $('currentTP').textContent = status.tensor_parallel_size || '—';
}

// ─── Node Health ────────────────────────────────────────────────────────────
function updateNodes(nodesData) {
    if (!nodesData) return;

    const nodes = nodesData.nodes || [];
    const workerReports = nodesData.worker_reports || [];
    const grid = $('nodesGrid');

    // Merge worker reports as additional nodes if not in Ray nodes
    const allNodes = [...nodes];
    const knownIPs = new Set(nodes.map(n => n.ip));

    for (const report of workerReports) {
        if (!knownIPs.has(report.ip)) {
            // Worker reported but not yet visible in Ray
            allNodes.push({
                node_id: '—',
                hostname: report.hostname || 'Unknown',
                ip: report.ip || '—',
                alive: true,
                gpu_count: report.gpus?.length || 0,
                gpu_details: report.gpus,
                gpu_vram_mb: report.total_vram_mb || 0,
                gpu_vram_gb: Math.round((report.total_vram_mb || 0) / 1024 * 10) / 10,
                pending: true,
            });
        }
    }

    // Update total VRAM metric
    let totalVramGB = 0;
    for (const node of allNodes) {
        if (node.gpu_details) {
            for (const gpu of node.gpu_details) {
                totalVramGB += (gpu.vram_total_mb || 0) / 1024;
            }
        } else if (node.gpu_vram_gb) {
            totalVramGB += node.gpu_vram_gb;
        }
    }
    $('totalVRAM').textContent = totalVramGB > 0 ? `${totalVramGB.toFixed(1)} GB` : '0 GB';

    if (allNodes.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📡</div>
                <p>Waiting for nodes to connect…</p>
            </div>`;
        return;
    }

    grid.innerHTML = allNodes.map(node => renderNodeCard(node)).join('');
}

function renderNodeCard(node) {
    const isOffline = !node.alive;
    const gpuDetails = node.gpu_details || [];
    const isPending = node.pending;

    let vramHTML = '';
    if (gpuDetails.length > 0) {
        vramHTML = gpuDetails.map(gpu => {
            const total = gpu.vram_total_mb || 0;
            const used = gpu.vram_used_mb || 0;
            const pct = total > 0 ? Math.round(used / total * 100) : 0;
            const barClass = pct > 85 ? 'danger' : pct > 60 ? 'warn' : '';

            return `
                <div class="vram-bar-container">
                    <div class="vram-bar-header">
                        <span class="vram-bar-label">${gpu.name || 'GPU'}</span>
                        <span class="vram-bar-value">${used}MB / ${total}MB</span>
                    </div>
                    <div class="vram-bar-track">
                        <div class="vram-bar-fill ${barClass}" style="width: ${pct}%"></div>
                    </div>
                </div>`;
        }).join('');
    } else if (node.gpu_vram_gb > 0) {
        vramHTML = `
            <div class="vram-bar-container">
                <div class="vram-bar-header">
                    <span class="vram-bar-label">VRAM</span>
                    <span class="vram-bar-value">${node.gpu_vram_gb} GB</span>
                </div>
                <div class="vram-bar-track">
                    <div class="vram-bar-fill" style="width: 15%"></div>
                </div>
            </div>`;
    }

    return `
        <div class="node-card ${isOffline ? 'node-offline' : ''}">
            <div class="node-header">
                <span class="node-name">${node.hostname || 'Unknown'}${node.is_master ? '<span class="node-master-badge">MASTER</span>' : ''}</span>
                <span class="node-status-badge ${isOffline ? 'offline' : 'online'}">
                    ${isPending ? '⏳ Joining' : isOffline ? '⛔ Offline' : '✅ Online'}
                </span>
            </div>
            <div class="node-info-row">
                <span class="node-info-label">IP</span>
                <span class="node-info-value">${node.ip || '—'}</span>
            </div>
            <div class="node-info-row">
                <span class="node-info-label">GPUs</span>
                <span class="node-info-value">${node.gpu_count || 0}</span>
            </div>
            <div class="node-info-row">
                <span class="node-info-label">Node ID</span>
                <span class="node-info-value">${node.node_id || '—'}</span>
            </div>
            ${vramHTML}
        </div>`;
}

// ─── Recommendations ────────────────────────────────────────────────────────
function updateRecommendations(recsData) {
    if (!recsData) return;

    const models = recsData.models || [];
    const totalVram = recsData.total_vram_gb || 0;
    const source = recsData.vram_source || 'cluster';

    $('recsVramValue').textContent = `${totalVram} GB (${source})`;

    // Store globally for search/filter
    _allModels = models;

    // Render with current filter
    renderFilteredModels();
}

function filterModels() {
    renderFilteredModels();
}

function renderFilteredModels() {
    const search = ($('recsSearch')?.value || '').toLowerCase().trim();
    const category = $('recsCategoryFilter')?.value || 'all';
    const grid = $('recsGrid');

    if (_allModels.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🤖</div>
                <p>Connect GPUs to see recommendations</p>
            </div>`;
        return;
    }

    let filtered = _allModels;

    // Category filter
    if (category === 'fits') {
        filtered = filtered.filter(m => m.fit === 'perfect' || m.fit === 'tight');
    } else if (category !== 'all') {
        filtered = filtered.filter(m => m.category === category);
    }

    // Search filter
    if (search) {
        filtered = filtered.filter(m =>
            m.model_id.toLowerCase().includes(search) ||
            m.description.toLowerCase().includes(search) ||
            m.params.toLowerCase().includes(search)
        );
    }

    if (filtered.length === 0) {
        grid.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">🔍</div>
                <p>No models matching "${search || category}"</p>
            </div>`;
        return;
    }

    const countHTML = `<div class="rec-model-count">${filtered.length} of ${_allModels.length} models</div>`;

    grid.innerHTML = countHTML + filtered.map(model => `
        <div class="rec-card fit-${model.fit}">
            <div class="rec-header">
                <span class="rec-name">${model.model_id.split('/').pop()}</span>
                <span class="rec-fit-badge ${model.fit}">${model.fit_icon} ${model.fit === 'perfect' ? 'Fits' : model.fit === 'tight' ? 'Tight' : 'Too Large'}</span>
            </div>
            <div class="rec-desc">${model.description}</div>
            <div class="rec-meta">
                <span>Params: <strong>${model.params}</strong></span>
                <span>VRAM: <strong>${model.vram_required_gb} GB</strong></span>
                <span class="rec-category-tag">${model.category}</span>
            </div>
            ${model.fit !== 'too_large' ? `<button class="rec-deploy-btn" onclick="quickDeploy('${model.model_id}')">Deploy →</button>` : ''}
        </div>
    `).join('');
}

// ─── Model Select Dropdown ──────────────────────────────────────────────────
let catalogLoaded = false;

function updateModelSelect(recsData) {
    if (!recsData || !recsData.models || recsData.models.length === 0) return;

    const select = $('modelSelect');
    const models = recsData.models;

    select.innerHTML = '<option value="">— Choose a model —</option>';

    // Group by category
    const categories = {};
    for (const model of models) {
        const cat = model.category || 'other';
        if (!categories[cat]) categories[cat] = [];
        categories[cat].push(model);
    }

    const catOrder = ['nano', 'small', 'medium', 'large', 'xlarge', 'massive'];
    const catLabels = {
        nano: '🔬 Nano', small: '📦 Small', medium: '⚡ Medium',
        large: '🔥 Large', xlarge: '💎 XLarge', massive: '🚀 Massive'
    };

    for (const cat of catOrder) {
        if (!categories[cat]) continue;
        const group = document.createElement('optgroup');
        group.label = catLabels[cat] || cat;
        for (const model of categories[cat]) {
            const opt = document.createElement('option');
            opt.value = model.model_id;
            opt.textContent = `${model.model_id.split('/').pop()} (${model.params}, ${model.vram_required_gb}GB) ${model.fit_icon}`;
            group.appendChild(opt);
        }
        select.appendChild(group);
    }

    catalogLoaded = true;
}

// ─── Deploy Model ───────────────────────────────────────────────────────────
async function deployModel() {
    const select = $('modelSelect');
    const custom = $('customModel');
    const modelName = custom.value.trim() || select.value;

    if (!modelName) {
        showDeployFeedback('Please select or enter a model name.', 'error');
        return;
    }

    const btn = $('deployBtn');
    const btnText = btn.querySelector('.btn-text');
    const spinner = btn.querySelector('.btn-spinner');

    btn.disabled = true;
    btnText.textContent = 'Deploying…';
    spinner.style.display = 'inline-block';

    try {
        const resp = await fetch('/api/set_model', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ model_name: modelName }),
        });

        const data = await resp.json();

        if (data.error) {
            showDeployFeedback(data.error, 'error');
            addLog('error', `Deploy failed: ${data.error}`);
        } else {
            showDeployFeedback(data.message || 'Deployment initiated!', 'success');
            addLog('success', `Deploy initiated: ${modelName}`);
        }
    } catch (e) {
        showDeployFeedback(`Connection error: ${e.message}`, 'error');
        addLog('error', `Deploy error: ${e.message}`);
    } finally {
        btn.disabled = false;
        btnText.textContent = 'Deploy Model';
        spinner.style.display = 'none';
    }
}

function quickDeploy(modelId) {
    $('customModel').value = '';
    $('modelSelect').value = modelId;
    deployModel();
}

function showDeployFeedback(msg, type) {
    const el = $('deployFeedback');
    el.textContent = msg;
    el.className = `deploy-feedback ${type}`;
    setTimeout(() => { el.textContent = ''; el.className = 'deploy-feedback'; }, 6000);
}

// ─── Inference ──────────────────────────────────────────────────────────────
async function generateText() {
    const prompt = $('promptInput').value.trim();
    if (!prompt) return;

    const maxTokens = parseInt($('maxTokens').value) || 100;
    const temperature = parseFloat($('temperature').value) || 0.7;

    const btn = $('generateBtn');
    const btnText = btn.querySelector('.btn-text');
    const spinner = btn.querySelector('.btn-spinner');
    const resultDiv = $('inferenceResult');
    const resultText = $('resultText');

    btn.disabled = true;
    btnText.textContent = 'Generating…';
    spinner.style.display = 'inline-block';
    resultDiv.style.display = 'none';

    try {
        const resp = await fetch('/api/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                prompt: prompt,
                sampling_params: {
                    max_tokens: maxTokens,
                    temperature: temperature,
                },
            }),
        });

        const data = await resp.json();
        resultDiv.style.display = 'block';

        if (data.error) {
            resultText.textContent = data.error;
            resultText.className = 'result-text result-error';
            addLog('error', `Inference error: ${data.error}`);
        } else {
            resultText.textContent = data.text || 'No output';
            resultText.className = 'result-text';
            addLog('success', 'Inference completed successfully');
        }
    } catch (e) {
        resultDiv.style.display = 'block';
        resultText.textContent = `Connection error: ${e.message}`;
        resultText.className = 'result-text result-error';
        addLog('error', `Inference connection error: ${e.message}`);
    } finally {
        btn.disabled = false;
        btnText.textContent = 'Generate';
        spinner.style.display = 'none';
    }
}

// ─── Activity Log ───────────────────────────────────────────────────────────
function addLog(type, message) {
    const container = $('logContainer');
    const now = new Date();
    const time = now.toLocaleTimeString('en-GB', { hour12: false });

    const entry = document.createElement('div');
    entry.className = `log-entry log-${type}`;
    entry.innerHTML = `<span class="log-time">${time}</span><span class="log-msg">${escapeHtml(message)}</span>`;

    container.appendChild(entry);

    // Keep max 80 entries
    while (container.children.length > 80) {
        container.removeChild(container.firstChild);
    }

    container.scrollTop = container.scrollHeight;
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ─── Chat System ────────────────────────────────────────────────────────────

let chatHistory = [];
let isChatSending = false;

function toggleChatSettings() {
    const settings = $('chatSettings');
    if (settings) {
        settings.style.display = settings.style.display === 'none' ? 'flex' : 'none';
    }
}

function clearChat() {
    chatHistory = [];
    const container = $('chatMessages');
    if (container) {
        container.innerHTML = `
            <div class="chat-welcome">
                <div class="chat-welcome-icon">🤖</div>
                <h3>Orbital AI ga xush kelibsiz!</h3>
                <p>Model deploy qiling va suhbatni boshlang.</p>
            </div>`;
    }
    addLog('info', 'Chat tozalandi');
}

function addChatMessage(role, text, isError = false) {
    const container = $('chatMessages');
    if (!container) return;

    // Remove welcome screen if present
    const welcome = container.querySelector('.chat-welcome');
    if (welcome) welcome.remove();

    const msgDiv = document.createElement('div');
    msgDiv.className = `chat-msg ${role}`;

    const avatar = role === 'user' ? '👤' : '🤖';
    const bubbleClass = isError ? 'chat-bubble error' : 'chat-bubble';

    msgDiv.innerHTML = `
        <div class="chat-avatar">${avatar}</div>
        <div class="${bubbleClass}">${escapeHtml(text)}</div>
    `;

    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;

    return msgDiv;
}

function showTypingIndicator() {
    const container = $('chatMessages');
    if (!container) return null;

    const typingDiv = document.createElement('div');
    typingDiv.className = 'chat-msg ai';
    typingDiv.id = 'chatTypingIndicator';
    typingDiv.innerHTML = `
        <div class="chat-avatar">🤖</div>
        <div class="chat-typing">
            <div class="chat-typing-dot"></div>
            <div class="chat-typing-dot"></div>
            <div class="chat-typing-dot"></div>
        </div>
    `;

    container.appendChild(typingDiv);
    container.scrollTop = container.scrollHeight;

    return typingDiv;
}

function removeTypingIndicator() {
    const indicator = document.getElementById('chatTypingIndicator');
    if (indicator) indicator.remove();
}

function handleChatKeydown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendChatMessage();
    }
}

function autoResizeChatInput() {
    const input = $('chatInput');
    if (!input) return;
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 120) + 'px';
}

async function sendChatMessage() {
    const input = $('chatInput');
    const sendBtn = $('chatSendBtn');
    if (!input || isChatSending) return;

    const text = input.value.trim();
    if (!text) return;

    // Add user message
    addChatMessage('user', text);
    chatHistory.push({ role: 'user', content: text });

    // Clear input
    input.value = '';
    input.style.height = 'auto';

    // Disable send
    isChatSending = true;
    if (sendBtn) sendBtn.disabled = true;

    // Show typing
    showTypingIndicator();

    addLog('info', `Chat: xabar yuborildi (${text.length} belgi)`);

    try {
        const maxTokens = parseInt($('maxTokens')?.value) || 512;
        const temp = parseFloat($('temperature')?.value) || 0.7;

        // Send raw user text — backend handles all prompt formatting (ChatML, Llama, etc.)
        const resp = await fetch('/api/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                prompt: text,
                sampling_params: {
                    max_tokens: maxTokens,
                    temperature: temp
                }
            })
        });

        removeTypingIndicator();

        const data = await resp.json();

        if (data.error) {
            addChatMessage('ai', data.error, true);
            addLog('error', `Chat xatosi: ${data.error}`);
        } else {
            const aiText = (data.text || 'Javob yo\'q').trim();
            addChatMessage('ai', aiText);
            chatHistory.push({ role: 'assistant', content: aiText });
            addLog('success', `Chat: javob olindi (${aiText.length} belgi)`);
        }
    } catch (e) {
        removeTypingIndicator();
        addChatMessage('ai', `Ulanish xatosi: ${e.message}\n\nModel deploy qilganingizga ishonch hosil qiling.`, true);
        addLog('error', `Chat ulanish xatosi: ${e.message}`);
    } finally {
        isChatSending = false;
        if (sendBtn) sendBtn.disabled = false;
        input.focus();
    }
}

// ─── Temperature Slider ─────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    const slider = $('temperature');
    const display = $('tempValue');

    if (slider && display) {
        slider.addEventListener('input', () => {
            display.textContent = parseFloat(slider.value).toFixed(2);
        });
    }

    // Start WebSocket connection
    connectWebSocket();
});

