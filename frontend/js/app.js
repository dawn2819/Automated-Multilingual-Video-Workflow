document.addEventListener('DOMContentLoaded', () => {
    // Elements
    const form = document.getElementById('localize-form');
    const videoUrlInput = document.getElementById('video-url');
    const targetLangSelect = document.getElementById('target-lang');
    const voiceGenderSelect = document.getElementById('voice-gender');
    const ollamaModelSelect = document.getElementById('ollama-model');
    const burnSubtitlesCheckbox = document.getElementById('burn-subtitles');
    const mirrorVideoCheckbox = document.getElementById('mirror-video');
    const douyinCookieInput = document.getElementById('douyin-cookie');
    const btnSubmit = document.getElementById('btn-submit');
    const ollamaStatusIndicator = document.getElementById('ollama-status-indicator');
    const ttsEngineSelect = document.getElementById('tts-engine');
    const chatttsSeedInput = document.getElementById('chattts-seed');
    const chatttsSeedGroup = document.getElementById('chattts-seed-group');

    // Toggle ChatTTS voice seed visibility based on engine selection
    if (ttsEngineSelect && chatttsSeedGroup) {
        ttsEngineSelect.addEventListener('change', () => {
            if (ttsEngineSelect.value === 'chattts') {
                chatttsSeedGroup.style.display = 'block';
            } else {
                chatttsSeedGroup.style.display = 'none';
            }
        });
        // Run once on load to establish correct initial state
        if (ttsEngineSelect.value === 'chattts') {
            chatttsSeedGroup.style.display = 'block';
        } else {
            chatttsSeedGroup.style.display = 'none';
        }
    }

    // Progress Monitor
    const progressMonitor = document.getElementById('progress-monitor');
    const progressFill = document.getElementById('progress-fill');
    const progressPercent = document.getElementById('progress-percent');
    const currentStepText = document.getElementById('current-step-text');
    const timelineItems = {
        download: document.getElementById('step-download'),
        preprocess: document.getElementById('step-preprocess'),
        transcribe: document.getElementById('step-transcribe'),
        translate: document.getElementById('step-translate'),
        voice: document.getElementById('step-voice'),
        render: document.getElementById('step-render')
    };

    // Results Studio
    const emptyResults = document.getElementById('empty-results');
    const resultContent = document.getElementById('result-content');
    const playerOriginal = document.getElementById('player-original');
    const playerLocalized = document.getElementById('player-localized');
    const resultVideoTitle = document.getElementById('result-video-title');
    const resultVideoAuthor = document.getElementById('result-video-author');
    const btnDownloadVideo = document.getElementById('btn-download-video');

    // QC Metrics
    const qcTranslation = document.getElementById('qc-score-translation');
    const qcReadability = document.getElementById('qc-score-readability');
    const qcTiming = document.getElementById('qc-score-timing');
    const qcFeedbackText = document.getElementById('qc-feedback-text');

    // History Table
    const historyTbody = document.getElementById('history-tbody');

    // State Variables
    let pollIntervalId = null;
    let currentProjectId = null;
    let currentProjectResult = null;

    // LocalStorage Helper Functions
    function getLocalProjects() {
        const data = localStorage.getItem('localization_projects');
        return data ? JSON.parse(data) : [];
    }

    function saveLocalProjects(projects) {
        localStorage.setItem('localization_projects', JSON.stringify(projects));
    }

    // 1. Initial Checks: Fetch Ollama Models & Connection Status
    async function checkOllamaStatus() {
        try {
            const response = await fetch('/api/models');
            const data = await response.json();
            
            if (data.status === 'connected') {
                ollamaStatusIndicator.className = 'status-indicator connected';
                ollamaStatusIndicator.innerHTML = '<i class="fa-solid fa-circle"></i> Ollama: Sẵn sàng';
                
                // Populate model dropdown
                ollamaModelSelect.innerHTML = '';
                if (data.models.length > 0) {
                    data.models.forEach(model => {
                        const option = document.createElement('option');
                        option.value = model;
                        option.textContent = model;
                        // Select default model if matches config
                        if (model === data.default_model || model.startsWith(data.default_model)) {
                            option.selected = true;
                        }
                        ollamaModelSelect.appendChild(option);
                    });
                } else {
                    const option = document.createElement('option');
                    option.value = data.default_model;
                    option.textContent = `${data.default_model} (Sẽ tự tải khi chạy)`;
                    option.selected = true;
                    ollamaModelSelect.appendChild(option);
                }
            } else {
                setOllamaDisconnected(data.error || 'Dịch vụ Ollama ngoại tuyến');
            }
        } catch (error) {
            setOllamaDisconnected('Không thể kết nối API Server');
        }
    }

    function setOllamaDisconnected(errorMsg) {
        ollamaStatusIndicator.className = 'status-indicator disconnected';
        ollamaStatusIndicator.innerHTML = `<i class="fa-solid fa-circle"></i> Ollama: Chưa kết nối`;
        
        // Fallback model dropdown
        ollamaModelSelect.innerHTML = `
            <option value="qwen2:7b" selected>qwen2:7b (Fallback Mock)</option>
            <option value="llama3">llama3 (Fallback Mock)</option>
        `;
        console.warn(`Ollama check failed: ${errorMsg}. Fallback mode active.`);
    }

    // 2. Load Projects History List from Browser LocalStorage
    function loadProjectsHistory() {
        const projects = getLocalProjects();
        
        if (projects.length === 0) {
            historyTbody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-muted">Chưa có dự án nào được xử lý</td>
                </tr>
            `;
            return;
        }

        historyTbody.innerHTML = '';
        projects.forEach(project => {
            const tr = document.createElement('tr');
            
            const meta = project.result?.metadata || {};
            const title = meta.title || 'Dự án video ' + project.project_id.replace('proj_', '');
            const author = meta.author || 'Chưa rõ';
            const platform = meta.platform || 'N/A';
            const duration = meta.duration ? `${Math.round(meta.duration)}s` : 'N/A';
            const lang = project.target_language || 'vi';
            
            // Status Badge
            let statusBadge = '';
            if (project.status === 'completed') {
                statusBadge = '<span class="badge badge-success">Hoàn thành</span>';
            } else if (project.status === 'failed') {
                statusBadge = '<span class="badge badge-error">Lỗi</span>';
            } else {
                statusBadge = '<span class="badge badge-warning">Đang xử lý</span>';
            }

            // Format Time
            const date = new Date(project.updated_at * 1000).toLocaleString('vi-VN');

            // Action Cell
            let actionsCell = '';
            if (project.status === 'completed') {
                actionsCell = `
                    <button class="btn-icon btn-view-history" data-id="${project.project_id}" title="Xem kết quả">
                        <i class="fa-solid fa-eye"></i>
                    </button>
                    <a href="/api/projects/${project.project_id}/video" class="btn-icon btn-download-file" data-id="${project.project_id}" download title="Tải MP4">
                        <i class="fa-solid fa-download"></i>
                    </a>
                `;
            }
            
            actionsCell += `
                <button class="btn-icon btn-delete-project btn-danger" data-id="${project.project_id}" title="Xóa dự án">
                    <i class="fa-solid fa-trash-can"></i>
                </button>
            `;

            tr.innerHTML = `
                <td><strong>${escapeHtml(title)}</strong><br><small class="text-muted">Tác giả: ${escapeHtml(author)}</small></td>
                <td>${escapeHtml(platform.toUpperCase())}</td>
                <td>${duration}</td>
                <td>${lang.toUpperCase()}</td>
                <td>${statusBadge}</td>
                <td>${date}</td>
                <td><div class="form-row">${actionsCell}</div></td>
            `;
            
            historyTbody.appendChild(tr);
        });

        // Bind click event to history view buttons
        document.querySelectorAll('.btn-view-history').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-id');
                viewCompletedProject(id);
            });
        });

        // Bind click event to history delete buttons
        document.querySelectorAll('.btn-delete-project').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-id');
                if (confirm('Bạn có chắc chắn muốn xóa dự án này? Thao tác này sẽ xóa vĩnh viễn tệp tin trên server và xóa khỏi lịch sử trình duyệt.')) {
                    deleteProject(id);
                }
            });
        });

        // Bind click event to history download links for SaveFilePicker support
        document.querySelectorAll('.btn-download-file').forEach(link => {
            link.addEventListener('click', async (e) => {
                if (window.showSaveFilePicker) {
                    e.preventDefault();
                    const id = link.getAttribute('data-id');
                    await downloadVideoWithPicker(id);
                }
            });
        });
    }

    // Delete project files on server and clear local history
    async function deleteProject(projectId) {
        try {
            const response = await fetch(`/api/projects/${projectId}`, {
                method: 'DELETE'
            });
        } catch (error) {
            console.error('Failed to request server deletion:', error);
        }

        // Remove from local storage
        let localProjects = getLocalProjects();
        localProjects = localProjects.filter(p => p.project_id !== projectId);
        saveLocalProjects(localProjects);
        
        alert('Đã xóa dự án thành công!');
        
        // If the deleted project was being displayed, clear results view
        if (currentProjectId === projectId) {
            currentProjectId = null;
            currentProjectResult = null;
            playerOriginal.src = '';
            playerLocalized.src = '';
            btnDownloadVideo.removeAttribute('href');
            resultContent.classList.add('hidden');
            emptyResults.classList.remove('hidden');
        }
        
        // Refresh history list
        loadProjectsHistory();
    }

    // 3. View a completed project from local history
    async function viewCompletedProject(projectId) {
        try {
            const response = await fetch(`/api/projects/${projectId}/status`);
            if (!response.ok) {
                alert("Dự án này đã bị xóa hoặc không còn tồn tại trên server!");
                return;
            }
            const project = await response.json();
            
            if (project.status === 'completed') {
                showResults(project);
                // Scroll to results studio
                document.getElementById('results-panel').scrollIntoView({ behavior: 'smooth' });
            }
        } catch (error) {
            console.error('Failed to fetch completed project details:', error);
            alert("Không thể kết nối đến server để xem kết quả.");
        }
    }

    // 4. Form Submit handler: Start localization process
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        let url = videoUrlInput.value.trim();
        
        // Auto-prepend https:// if protocol is missing
        if (url && !url.startsWith('http://') && !url.startsWith('https://')) {
            url = 'https://' + url;
            videoUrlInput.value = url; // Update UI input
        }
        
        const targetLang = targetLangSelect.value;
        const gender = voiceGenderSelect.value;
        const burnSubtitles = burnSubtitlesCheckbox.checked;
        const mirrorVideo = mirrorVideoCheckbox ? mirrorVideoCheckbox.checked : false;
        const ollamaModel = ollamaModelSelect.value;
        const ttsEngine = ttsEngineSelect ? ttsEngineSelect.value : 'chattts';
        const chatttsSeed = chatttsSeedInput ? (parseInt(chatttsSeedInput.value) || 2222) : 2222;
        const douyinCookie = douyinCookieInput ? douyinCookieInput.value.trim() : '';

        console.log('--- Form Submitted ---');
        console.log('URL:', url);
        console.log('Target Lang:', targetLang);
        console.log('Gender:', gender);
        console.log('Burn Subtitles:', burnSubtitles);
        console.log('Mirror Video:', mirrorVideo);
        console.log('Ollama Model:', ollamaModel);
        console.log('TTS Engine:', ttsEngine);
        console.log('ChatTTS Seed:', chatttsSeed);
        if (douyinCookie) console.log('Douyin Cookie: [CONFIGURED]');

        if (!url) {
            console.warn('URL is empty, submission ignored.');
            return;
        }

        // Cache the douyin cookie in browser localStorage
        if (douyinCookieInput) {
            localStorage.setItem('douyin_cookie', douyinCookie);
        }

        // Reset progress UI and locks
        btnSubmit.disabled = true;
        progressMonitor.classList.remove('hidden');
        resetTimeline();

        
        // Hide result view and show empty state while starting
        resultContent.classList.add('hidden');
        emptyResults.classList.remove('hidden');

        try {
            const response = await fetch('/api/localize', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    url: url,
                    target_lang: targetLang,
                    gender: gender,
                    burn_subtitles: burnSubtitles,
                    mirror_video: mirrorVideo,
                    ollama_model: ollamaModel,
                    tts_engine: ttsEngine,
                    chattts_seed: chatttsSeed,
                    douyin_cookie: douyinCookie
                })
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Không thể tạo tiến trình');
            }

            const data = await response.json();
            currentProjectId = data.project_id;
            
            // Save initial project entry to browser LocalStorage
            const newProject = {
                project_id: currentProjectId,
                url: url,
                target_language: targetLang,
                status: 'processing',
                progress: 0,
                step: 'Khởi tạo...',
                updated_at: Math.floor(Date.now() / 1000),
                result: null
            };
            const localProjects = getLocalProjects();
            localProjects.unshift(newProject);
            saveLocalProjects(localProjects);
            loadProjectsHistory();
            
            // Start Polling Status
            startPolling(currentProjectId);

        } catch (error) {
            alert(`Lỗi: ${error.message}`);
            btnSubmit.disabled = false;
            progressMonitor.classList.add('hidden');
        }
    });

    // 5. Polling Status Manager
    function startPolling(projectId) {
        if (pollIntervalId) clearInterval(pollIntervalId);
        
        pollIntervalId = setInterval(async () => {
            try {
                const response = await fetch(`/api/projects/${projectId}/status`);
                if (!response.ok) throw new Error('Failed to get status');
                
                const data = await response.json();
                
                // Update local storage history status
                const localProjects = getLocalProjects();
                const idx = localProjects.findIndex(p => p.project_id === projectId);
                if (idx !== -1) {
                    localProjects[idx].status = data.status;
                    localProjects[idx].progress = data.progress;
                    localProjects[idx].step = data.step;
                    localProjects[idx].updated_at = data.updated_at || Math.floor(Date.now() / 1000);
                    if (data.status === 'completed' || data.status === 'failed') {
                        localProjects[idx].result = data.result;
                        if (data.status === 'failed') {
                            localProjects[idx].error = data.error;
                        }
                    }
                    saveLocalProjects(localProjects);
                    loadProjectsHistory();
                }

                updateProgressUI(data);

                if (data.status === 'completed') {
                    clearInterval(pollIntervalId);
                    btnSubmit.disabled = false;
                    showResults(data);
                } else if (data.status === 'failed') {
                    clearInterval(pollIntervalId);
                    btnSubmit.disabled = false;
                    currentStepText.textContent = `Lỗi: ${data.error}`;
                    currentStepText.style.color = '#ef4444';
                }

            } catch (error) {
                console.error('Polling error:', error);
            }
        }, 1500);
    }

    // 6. Update Progress Screen in real-time
    function updateProgressUI(data) {
        const percent = data.progress;
        const stepMsg = data.step;

        progressFill.style.width = `${percent}%`;
        progressPercent.textContent = `${percent}%`;
        currentStepText.textContent = stepMsg;

        // Reset all steps to baseline
        Object.keys(timelineItems).forEach(key => {
            timelineItems[key].className = 'step-item';
        });

        // Activate steps based on percentage/step message keywords
        if (percent >= 10 && percent < 25) {
            setStepActive('download');
        } else if (percent >= 25 && percent < 40) {
            setStepCompleted('download');
            setStepActive('preprocess');
        } else if (percent >= 40 && percent < 55) {
            setStepCompleted('download');
            setStepCompleted('preprocess');
            setStepActive('transcribe');
        } else if (percent >= 55 && percent < 70) {
            setStepCompleted('download');
            setStepCompleted('preprocess');
            setStepCompleted('transcribe');
            setStepActive('translate');
        } else if (percent >= 70 && percent < 85) {
            setStepCompleted('download');
            setStepCompleted('preprocess');
            setStepCompleted('transcribe');
            setStepCompleted('translate');
            setStepActive('voice');
        } else if (percent >= 85 && percent < 100) {
            setStepCompleted('download');
            setStepCompleted('preprocess');
            setStepCompleted('transcribe');
            setStepCompleted('translate');
            setStepCompleted('voice');
            setStepActive('render');
        } else if (percent === 100) {
            setStepCompleted('download');
            setStepCompleted('preprocess');
            setStepCompleted('transcribe');
            setStepCompleted('translate');
            setStepCompleted('voice');
            setStepCompleted('render');
        }
    }

    function setStepActive(stepKey) {
        if (timelineItems[stepKey]) {
            timelineItems[stepKey].className = 'step-item active';
        }
    }

    function setStepCompleted(stepKey) {
        if (timelineItems[stepKey]) {
            timelineItems[stepKey].className = 'step-item completed';
        }
    }

    function resetTimeline() {
        progressFill.style.width = '0%';
        progressPercent.textContent = '0%';
        currentStepText.style.color = '#e0a7ff';
        currentStepText.textContent = 'Đang xếp hàng...';
        Object.keys(timelineItems).forEach(key => {
            timelineItems[key].className = 'step-item';
        });
    }

    // 7. Render Finished Studio Screen
    function showResults(data) {
        const result = data.result || {};
        const meta = result.metadata || {};
        const qc = result.qc_report || { translation: 100, readability: 100, timing_fit: 100, feedback: 'N/A' };
        const pId = data.project_id;
        
        currentProjectResult = result; // Save result metadata

        // Populate Metadata
        resultVideoTitle.textContent = meta.title || 'Video localization project';
        resultVideoAuthor.textContent = `Tác giả: ${meta.author || 'Chưa rõ'} | Thời lượng: ${meta.duration ? Math.round(meta.duration) + ' giây' : 'Không rõ'}`;

        // Populate Players (serve URLs)
        playerOriginal.src = `/api/projects/${pId}/original-video`;
        playerLocalized.src = `/api/projects/${pId}/video`;

        // Action Link
        btnDownloadVideo.href = `/api/projects/${pId}/video`;

        // QC Card details
        qcTranslation.textContent = qc.translation;
        qcReadability.textContent = qc.readability;
        qcTiming.textContent = qc.timing_fit;
        qcFeedbackText.textContent = qc.feedback || 'Quá trình kiểm soát chất lượng hoàn tất không có lỗi.';

        // Swap Panels
        emptyResults.classList.add('hidden');
        resultContent.classList.remove('hidden');
    }

    // Helper to download video using showSaveFilePicker with folder picker & permission
    async function downloadVideoWithPicker(projectId) {
        try {
            // Find project metadata for name
            const localProjects = getLocalProjects();
            const project = localProjects.find(p => p.project_id === projectId);
            const meta = project?.result?.metadata || {};
            const title = meta.title ? meta.title.replace(/[^a-zA-Z0-9\s-_]/g, '') : 'final_video';
            const defaultName = `${title}_localized.mp4`;

            // Prompt user with directory file picker
            const handle = await window.showSaveFilePicker({
                suggestedName: defaultName,
                types: [{
                    description: 'Video Files',
                    accept: {'video/mp4': ['.mp4']},
                }],
            });
            
            // Show downloading UI on main button if current project
            if (projectId === currentProjectId) {
                btnDownloadVideo.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang tải file...';
            }
            
            const response = await fetch(`/api/projects/${projectId}/video`);
            if (!response.ok) throw new Error("Không thể tải file video từ server");
            const blob = await response.blob();

            const writable = await handle.createWritable();
            await writable.write(blob);
            await writable.close();
            alert("Đã lưu video thành công vào máy của bạn!");
        } catch (err) {
            if (err.name !== 'AbortError') {
                alert("Lỗi khi lưu tệp: " + err.message);
            }
        } finally {
            if (projectId === currentProjectId) {
                btnDownloadVideo.innerHTML = '<i class="fa-solid fa-download"></i> Tải Video MP4';
            }
        }
    }

    // Bind click event to main download button for showSaveFilePicker support
    if (btnDownloadVideo) {
        btnDownloadVideo.addEventListener('click', async (e) => {
            if (window.showSaveFilePicker && currentProjectId) {
                e.preventDefault();
                await downloadVideoWithPicker(currentProjectId);
            }
        });
    }

    // Helper: Escape HTML strings to prevent XSS
    function escapeHtml(str) {
        if (!str) return '';
        return str
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    // Load initial startup data
    checkOllamaStatus();
    loadProjectsHistory();
    
    // Load cached douyin cookie
    if (douyinCookieInput) {
        douyinCookieInput.value = localStorage.getItem('douyin_cookie') || '';
    }

    // Configure Bookmarklet link with dynamic origin
    const bookmarkletBtn = document.getElementById('bookmarklet-btn');
    if (bookmarkletBtn) {
        const origin = window.location.origin;
        const bookmarkletJs = `javascript:(function(){
            var url = window.location.href;
            if(!url.includes("douyin.com") && !confirm("Trang web hiện tại không phải Douyin. Bạn vẫn muốn gửi yêu cầu?")){ return; }
            
            var toast = document.createElement("div");
            toast.style.position = "fixed";
            toast.style.top = "20px";
            toast.style.right = "20px";
            toast.style.zIndex = "9999999";
            toast.style.background = "linear-gradient(135deg, #FF0050, #00F2FE)";
            toast.style.color = "#ffffff";
            toast.style.padding = "16px 24px";
            toast.style.borderRadius = "12px";
            toast.style.boxShadow = "0 10px 25px rgba(0,0,0,0.3)";
            toast.style.fontFamily = "system-ui, -apple-system, sans-serif";
            toast.style.fontSize = "16px";
            toast.style.fontWeight = "bold";
            toast.innerText = "⏳ Đang gửi yêu cầu bản địa hóa...";
            document.body.appendChild(toast);
            
            fetch("${origin}/api/localize", {
                method: "POST",
                headers: { 
                    "Content-Type": "application/json",
                    "ngrok-skip-browser-warning": "69420"
                },
                body: JSON.stringify({
                    url: url,
                    target_lang: "vi",
                    gender: "female",
                    burn_subtitles: true,
                    mirror_video: false,
                    ollama_model: "",
                    tts_engine: "chattts",
                    chattts_seed: 2222,
                    douyin_cookie: document.cookie
                })
            })
            .then(function(r) {
                if(!r.ok) throw new Error();
                return r.json();
            })
            .then(function(d) {
                toast.innerText = "✅ Đã nhận yêu cầu! Đang dịch video. Hãy kiểm tra lại tab Factory!";
                toast.style.background = "#28a745";
                setTimeout(function(){ toast.remove(); }, 5000);
            })
            .catch(function(e) {
                toast.innerText = "❌ Lỗi: Không thể kết nối đến Server Factory!";
                toast.style.background = "#dc3545";
                setTimeout(function(){ toast.remove(); }, 6000);
            });
        })();`.replace(/\s+/g, ' ');
        bookmarkletBtn.href = bookmarkletJs;
    }
});
