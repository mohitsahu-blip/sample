const API_URL = 'http://127.0.0.0:8000'; // We will use 127.0.0.1 for local dev, adjust as needed but let's use 127.0.0.1:8000
const ACTUAL_API_URL = 'http://127.0.0.1:8000';

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const fileInput = document.getElementById('guideline-file');
    const fileName = document.getElementById('file-name');
    const generateBtn = document.getElementById('generate-btn');
    const contentTypeSelect = document.getElementById('content-type');
    const promptInput = document.getElementById('prompt');
    const loadingDiv = document.getElementById('loading');
    
    const emptyState = document.getElementById('empty-state');
    const generatedContent = document.getElementById('generated-content');
    const contentEn = document.getElementById('content-en');
    const contentAr = document.getElementById('content-ar');
    
    const validationPanel = document.getElementById('validation-panel');
    const feedbackInput = document.getElementById('feedback-input');
    const needsChangesBtn = document.getElementById('needs-changes-btn');
    const approveBtn = document.getElementById('approve-btn');
    
    const downloadBtn = document.getElementById('download-btn');
    const publishBtn = document.getElementById('publish-btn');
    
    const tabBtns = document.querySelectorAll('.tab-btn');

    // State
    let currentGuidelineFile = null;
    let currentData = null; // Holds the generated JSON {english, arabic} or {slides}
    let currentMode = null; // 'investor_deck' or others

    // File Upload Handler
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            currentGuidelineFile = e.target.files[0];
            fileName.textContent = currentGuidelineFile.name;
        }
    });

    // Tab Switcher
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            tabBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            if (btn.dataset.lang === 'en') {
                contentEn.classList.remove('hidden');
                contentAr.classList.add('hidden');
            } else {
                contentAr.classList.remove('hidden');
                contentEn.classList.add('hidden');
            }
        });
    });

    // Generate Button Logic
    generateBtn.addEventListener('click', async () => {
        const promptText = promptInput.value.trim();
        const contentType = contentTypeSelect.value;

        if (!promptText) {
            alert('Please enter a prompt.');
            return;
        }
        if (!currentGuidelineFile) {
            alert('Please upload a Brand Guideline PDF first.');
            return;
        }

        // UI Updates
        generateBtn.disabled = true;
        loadingDiv.classList.remove('hidden');
        emptyState.classList.add('hidden');
        generatedContent.classList.add('hidden');
        validationPanel.classList.add('hidden');
        downloadBtn.classList.add('hidden');
        publishBtn.classList.add('hidden');

        try {
            const formData = new FormData();
            formData.append('prompt', promptText);
            formData.append('content_type', contentType);
            formData.append('guideline_file', currentGuidelineFile);

            const response = await fetch(`${ACTUAL_API_URL}/generate`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) throw new Error('Generation failed');
            
            const data = await response.json();
            currentData = data;
            currentMode = contentType;
            
            renderContent(data, contentType);

            // Show Content and Validation Panel
            generatedContent.classList.remove('hidden');
            validationPanel.classList.remove('hidden');

        } catch (error) {
            alert('Error generating content: ' + error.message);
            emptyState.classList.remove('hidden');
        } finally {
            generateBtn.disabled = false;
            loadingDiv.classList.add('hidden');
        }
    });

    // Needs Changes Button Logic (Refine)
    needsChangesBtn.addEventListener('click', async () => {
        const feedbackText = feedbackInput.value.trim();
        if (!feedbackText) {
            alert('Please provide feedback on what needs to be changed.');
            return;
        }

        needsChangesBtn.disabled = true;
        needsChangesBtn.textContent = 'Refining...';
        approveBtn.disabled = true;

        try {
            const formData = new FormData();
            formData.append('original_prompt', promptInput.value);
            formData.append('content_type', currentMode);
            formData.append('feedback', feedbackText);
            formData.append('guideline_file', currentGuidelineFile);
            
            // Pass current state based on content type
            if (currentMode === 'investor_deck') {
                formData.append('current_english', JSON.stringify(currentData.slides));
                formData.append('current_arabic', 'Same as English structure');
            } else {
                formData.append('current_english', currentData.english);
                formData.append('current_arabic', currentData.arabic);
            }

            const response = await fetch(`${ACTUAL_API_URL}/refine`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) throw new Error('Refinement failed');
            
            const data = await response.json();
            currentData = data;
            
            renderContent(data, currentMode);
            feedbackInput.value = ''; // clear feedback
            
        } catch (error) {
            alert('Error refining content: ' + error.message);
        } finally {
            needsChangesBtn.disabled = false;
            needsChangesBtn.textContent = 'Needs Changes (Refine)';
            approveBtn.disabled = false;
        }
    });

    // Approve Button Logic
    approveBtn.addEventListener('click', () => {
        // Hide Validation Panel
        validationPanel.classList.add('hidden');
        
        // Show Download and Publish Buttons
        downloadBtn.classList.remove('hidden');
        publishBtn.classList.remove('hidden');
        
        alert('Content Approved! You can now download or publish it.');
    });

    // Download Button Logic
    downloadBtn.addEventListener('click', async () => {
        if (currentMode === 'investor_deck') {
            downloadBtn.textContent = 'Preparing...';
            const activeLang = document.querySelector('.tab-btn.active').dataset.lang;
            const promptText = promptInput.value.trim() || 'business abstract';
            const encodedPrompt = encodeURIComponent(promptText + " presentation background clean dark abstract");
            const bgUrl = `https://image.pollinations.ai/prompt/${encodedPrompt}?width=1280&height=720&nologo=true`;
            try {
                const response = await fetch(`${ACTUAL_API_URL}/download_pptx`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ slides: currentData.slides, lang: activeLang, bg_url: bgUrl })
                });
                
                if (!response.ok) throw new Error('PPT download failed');
                
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'investor_deck.pptx';
                document.body.appendChild(a);
                a.click();
                a.remove();
            } catch (err) {
                alert(err.message);
            } finally {
                downloadBtn.textContent = 'Download';
            }
        } else {
            // For HTML/Blog content, download as an HTML file
            const htmlContent = `
            <!DOCTYPE html>
            <html>
            <head><meta charset="utf-8"></head>
            <body>
                <h1>English Version</h1>
                ${currentData.english}
                <hr/>
                <div dir="rtl">
                    <h1>النسخة العربية</h1>
                    ${currentData.arabic}
                </div>
            </body>
            </html>
            `;
            const blob = new Blob([htmlContent], { type: 'text/html' });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${currentMode}.html`;
            document.body.appendChild(a);
            a.click();
            a.remove();
        }
    });

    // Publish Button Logic
    publishBtn.addEventListener('click', () => {
        alert('Publish feature is coming soon!');
    });

    // Helper: Render Content
    function renderContent(data, contentType) {
        if (contentType === 'investor_deck') {
            // Use bg_keyword from the backend JSON response to generate theme-appropriate background
            const bgKeyword = data.bg_keyword || promptInput.value.trim() || 'business abstract';
            const encodedPrompt = encodeURIComponent(bgKeyword + " presentation background");
            const bgUrl = `https://image.pollinations.ai/prompt/${encodedPrompt}?width=1280&height=720&nologo=true`;

            let enHtml = '<div class="slides-container">';
            let arHtml = '<div class="slides-container" dir="rtl">';
            data.slides.forEach((slide, idx) => {
                enHtml += `
                <div class="ppt-slide" style="background-image: url('${bgUrl}');">
                    <div class="ppt-slide-header">Slide ${idx + 1}</div>
                    <div class="ppt-slide-title">${slide.title_en}</div>
                    <div class="ppt-slide-content">${slide.content_en}</div>
                </div>`;
                arHtml += `
                <div class="ppt-slide" style="background-image: url('${bgUrl}');">
                    <div class="ppt-slide-header">شريحة ${idx + 1}</div>
                    <div class="ppt-slide-title">${slide.title_ar}</div>
                    <div class="ppt-slide-content">${slide.content_ar}</div>
                </div>`;
            });
            enHtml += '</div>';
            arHtml += '</div>';
            contentEn.innerHTML = enHtml;
            contentAr.innerHTML = arHtml;
        } else {
            contentEn.innerHTML = data.english || '<p>No content generated.</p>';
            contentAr.innerHTML = data.arabic || '<p>No content generated.</p>';
        }
    }
});
