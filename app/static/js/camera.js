(function () {
    let stream;
    let recognition;
    let mediaRecorder;
    let currentVideoChunks = [];
    let assessmentSeconds = 0;
    let questionSeconds = 0;
    let assessmentTimerHandle;
    let questionTimerHandle;
    let currentStepIndex = 0;
    let currentQuestionTranscript = "";
    let currentQuestionInterim = "";
    let isSubmitting = false;
    let speechBackend = "browser";

    function formatTime(seconds) {
        const min = String(Math.floor(Math.max(seconds, 0) / 60)).padStart(2, "0");
        const sec = String(Math.max(seconds, 0) % 60).padStart(2, "0");
        return `${min}:${sec}`;
    }

    function getSteps() {
        return Array.from(document.querySelectorAll(".question-step"));
    }

    function getCurrentStep() {
        return getSteps()[currentStepIndex];
    }

    function setQuestionTranscriptForCurrentStep() {
        const step = getCurrentStep();
        if (!step) return;
        const hidden = step.querySelector(".transcript-hidden");
        const preview = step.querySelector(".transcript-preview");
        if (hidden) hidden.value = currentQuestionTranscript.trim();
        if (preview) preview.value = currentQuestionTranscript.trim();
    }

    function setVideoStatus(step, text) {
        if (!step) return;
        const statusEl = step.querySelector(".video-status");
        if (statusEl) statusEl.textContent = text;
    }

    function speakText(text) {
        if (!window.speechSynthesis || !text) return;
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.rate = 1;
        window.speechSynthesis.speak(utterance);
    }

    async function uploadQuestionVideo(blob, questionId) {
        const form = document.getElementById("assessmentForm");
        if (!form) return null;
        const uploadUrl = form.dataset.uploadUrl;
        if (!uploadUrl) return null;

        const fd = new FormData();
        fd.append("question_id", String(questionId));
        fd.append("video_file", blob, `question_${questionId}.webm`);

        const res = await fetch(uploadUrl, {
            method: "POST",
            body: fd
        });

        if (!res.ok) return null;
        const data = await res.json();
        return data.video_path || null;
    }

    async function transcribeQuestionMedia(blob, questionId) {
        const form = document.getElementById("assessmentForm");
        if (!form) return null;
        const transcribeUrl = form.dataset.transcribeUrl;
        if (!transcribeUrl) return null;

        const fd = new FormData();
        fd.append("question_id", String(questionId));
        fd.append("media_file", blob, `question_${questionId}.webm`);

        try {
            const res = await fetch(transcribeUrl, {
                method: "POST",
                body: fd
            });
            const data = await res.json();
            if (!data.ok) return null;
            return String(data.transcript || "").trim() || null;
        } catch (err) {
            return null;
        }
    }

    async function stopQuestionRecordingAndStore() {
        const step = getCurrentStep();
        if (!step || !mediaRecorder || mediaRecorder.state !== "recording") return;

        await new Promise((resolve) => {
            const recorder = mediaRecorder;
            recorder.onstop = async function () {
                if (currentVideoChunks.length > 0) {
                    const blob = new Blob(currentVideoChunks, { type: "video/webm" });
                    const questionId = step.dataset.questionId;
                    const uploadedPath = await uploadQuestionVideo(blob, questionId);
                    const hidden = step.querySelector(".video-hidden");
                    if (hidden) hidden.value = uploadedPath || "";

                    if (speechBackend === "python_local") {
                        const serverTranscript = await transcribeQuestionMedia(blob, questionId);
                        if (serverTranscript) {
                            appendFinalTranscript(serverTranscript);
                            setQuestionTranscriptForCurrentStep();
                        }
                    }

                    setVideoStatus(
                        step,
                        uploadedPath
                            ? "Video captured and uploaded for this question."
                            : "Video capture completed, upload failed."
                    );
                }
                currentVideoChunks = [];
                resolve();
            };
            recorder.stop();
        });
    }

    function startQuestionRecording() {
        if (!stream || !window.MediaRecorder) return;
        currentVideoChunks = [];

        let options = { mimeType: "video/webm;codecs=vp8,opus" };
        if (!MediaRecorder.isTypeSupported(options.mimeType)) {
            options = { mimeType: "video/webm" };
        }

        try {
            mediaRecorder = new MediaRecorder(stream, options);
        } catch (err) {
            mediaRecorder = new MediaRecorder(stream);
        }

        mediaRecorder.ondataavailable = function (event) {
            if (event.data && event.data.size > 0) {
                currentVideoChunks.push(event.data);
            }
        };

        mediaRecorder.start();
        setVideoStatus(getCurrentStep(), "Recording video for this question...");
    }

    async function showStep(index) {
        const steps = getSteps();
        steps.forEach((step, idx) => step.classList.toggle("d-none", idx !== index));
        currentStepIndex = index;
        currentQuestionTranscript = "";
        currentQuestionInterim = "";

        const step = getCurrentStep();
        if (!step) return;

        questionSeconds = parseInt(step.dataset.questionTime || "0", 10);
        const questionTimerEl = document.getElementById("questionTimer");
        if (questionTimerEl) questionTimerEl.textContent = formatTime(questionSeconds);

        if (questionTimerHandle) clearInterval(questionTimerHandle);
        questionTimerHandle = setInterval(async function () {
            questionSeconds -= 1;
            if (questionTimerEl) questionTimerEl.textContent = formatTime(questionSeconds);
            if (questionSeconds <= 0) {
                clearInterval(questionTimerHandle);
                await moveToNextQuestion();
            }
        }, 1000);

        const autoReadEl = step.querySelector(".auto-read-question");
        if (autoReadEl && autoReadEl.checked) {
            speakText(step.dataset.questionText || "");
        }

        if (stream) {
            startQuestionRecording();
        }
    }

    async function moveToNextQuestion() {
        setQuestionTranscriptForCurrentStep();
        await stopQuestionRecordingAndStore();

        const steps = getSteps();
        if (currentStepIndex + 1 >= steps.length) {
            const form = document.getElementById("assessmentForm");
            if (form && !isSubmitting) {
                isSubmitting = true;
                form.submit();
            }
            return;
        }
        await showStep(currentStepIndex + 1);
    }

    function startAssessmentTimer() {
        const assessmentTimerEl = document.getElementById("assessmentTimer");
        if (!assessmentTimerEl) return;

        assessmentSeconds = parseInt(assessmentTimerEl.dataset.minutes || "0", 10) * 60;
        assessmentTimerEl.textContent = formatTime(assessmentSeconds);

        if (assessmentTimerHandle) clearInterval(assessmentTimerHandle);
        assessmentTimerHandle = setInterval(function () {
            assessmentSeconds -= 1;
            assessmentTimerEl.textContent = formatTime(assessmentSeconds);
            if (assessmentSeconds <= 0) {
                clearInterval(assessmentTimerHandle);
                const form = document.getElementById("assessmentForm");
                if (form && !isSubmitting) {
                    isSubmitting = true;
                    form.requestSubmit();
                }
            }
        }, 1000);
    }

    async function startCamera() {
        const videoEl = document.getElementById("previewVideo");
        if (!videoEl || !navigator.mediaDevices) return;
        const host = window.location.hostname;
        const isLocalhost = host === "localhost" || host === "127.0.0.1";
        if (!window.isSecureContext && !isLocalhost) {
            alert("Mobile may block camera on non-HTTPS URLs. If camera fails, open app via HTTPS tunnel.");
        }
        const attempts = [
            { video: { facingMode: { ideal: "user" } }, audio: true },
            { video: { facingMode: { ideal: "environment" } }, audio: true },
            { video: true, audio: true },
            { video: true, audio: false },
        ];

        let lastErr = null;
        for (const mediaConfig of attempts) {
            try {
                stream = await navigator.mediaDevices.getUserMedia(mediaConfig);
                videoEl.srcObject = stream;
                startQuestionRecording();
                return;
            } catch (err) {
                lastErr = err;
            }
        }

        const reason = lastErr && lastErr.name ? `${lastErr.name}: ${lastErr.message || ""}` : "Unknown camera error.";
        alert(`Camera access failed. ${reason}`);
    }

    async function stopCamera() {
        await stopQuestionRecordingAndStore();
        if (stream) stream.getTracks().forEach((track) => track.stop());
        stream = null;
    }

    function normalizeText(text) {
        return String(text || "").replace(/\s+/g, " ").trim();
    }

    function refreshTranscriptPreview() {
        const step = getCurrentStep();
        if (step) {
            const preview = step.querySelector(".transcript-preview");
            if (preview) {
                preview.value = `${currentQuestionTranscript} ${currentQuestionInterim}`.trim();
            }
        }
    }

    function appendFinalTranscript(text) {
        const chunk = normalizeText(text);
        if (!chunk) return;

        const currentLower = normalizeText(currentQuestionTranscript).toLowerCase();
        const chunkLower = chunk.toLowerCase();
        if (currentLower.endsWith(chunkLower)) {
            return;
        }

        currentQuestionTranscript = `${currentQuestionTranscript} ${chunk}`.trim();

        const full = document.getElementById("fullTranscript");
        if (full) {
            const fullLower = normalizeText(full.value).toLowerCase();
            if (!fullLower.endsWith(chunkLower)) {
                full.value = `${full.value} ${chunk}`.trim();
            }
        }

        refreshTranscriptPreview();
    }

    function startSpeech() {
        if (speechBackend === "manual") {
            alert("Speech recognition is disabled by admin settings. Please type your answer manually.");
            return;
        }
        if (speechBackend === "python_local") {
            alert("Python local speech backend is active. Transcript will be generated automatically after each question.");
            return;
        }

        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {
            alert("Speech recognition not supported in this browser.");
            return;
        }

        recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;

        recognition.onresult = function (event) {
            let interimText = "";
            for (let i = event.resultIndex; i < event.results.length; i++) {
                const segment = normalizeText(event.results[i][0].transcript);
                if (!segment) continue;
                if (event.results[i].isFinal) {
                    appendFinalTranscript(segment);
                } else {
                    interimText = `${interimText} ${segment}`.trim();
                }
            }
            currentQuestionInterim = normalizeText(interimText);
            refreshTranscriptPreview();
        };

        recognition.start();
    }

    function stopSpeech() {
        if (speechBackend === "python_local" || speechBackend === "manual") {
            return;
        }
        currentQuestionInterim = "";
        refreshTranscriptPreview();
        if (recognition) recognition.stop();
    }

    function bindAssessmentControls() {
        const form = document.getElementById("assessmentForm");
        if (!form) return;
        speechBackend = (form.dataset.speechBackend || "browser").toLowerCase();

        const nextBtn = document.getElementById("nextQuestion");
        const startCam = document.getElementById("startCamera");
        const stopCam = document.getElementById("stopCamera");
        const startSpeechBtn = document.getElementById("startSpeech");
        const stopSpeechBtn = document.getElementById("stopSpeech");

        if (speechBackend === "manual" || speechBackend === "python_local") {
            if (startSpeechBtn) startSpeechBtn.classList.add("disabled");
            if (stopSpeechBtn) stopSpeechBtn.classList.add("disabled");
        }

        if (nextBtn) {
            nextBtn.addEventListener("click", async function () {
                await moveToNextQuestion();
            });
        }
        if (startCam) startCam.addEventListener("click", startCamera);
        if (stopCam) {
            stopCam.addEventListener("click", async function () {
                await stopCamera();
            });
        }
        if (startSpeechBtn) startSpeechBtn.addEventListener("click", startSpeech);
        if (stopSpeechBtn) stopSpeechBtn.addEventListener("click", stopSpeech);

        form.addEventListener("submit", async function (event) {
            if (isSubmitting) return;
            event.preventDefault();
            isSubmitting = true;
            setQuestionTranscriptForCurrentStep();
            stopSpeech();
            await stopCamera();
            form.submit();
        });

        document.querySelectorAll(".read-question-now").forEach((btn) => {
            btn.addEventListener("click", function () {
                const step = getCurrentStep();
                if (!step) return;
                speakText(step.dataset.questionText || "");
            });
        });

        showStep(0);
        startAssessmentTimer();
    }

    document.addEventListener("DOMContentLoaded", bindAssessmentControls);
})();
