(function () {
    function initAssessmentCreateFilter() {
        const categoryEl = document.getElementById("assessmentCategory");
        const helperEl = document.getElementById("questionFilterHelper");
        const hiddenSelect = document.getElementById("questionIds");
        if (!categoryEl || !helperEl || !hiddenSelect) return;

        function filterQuestions() {
            const selectedCategory = categoryEl.value;
            Array.from(helperEl.options).forEach((opt) => {
                const isMatch = opt.dataset.categoryId === selectedCategory;
                opt.hidden = !isMatch;
                if (!isMatch) opt.selected = false;
            });
            syncToHidden();
        }

        function syncToHidden() {
            const selected = new Set(
                Array.from(helperEl.selectedOptions).map((opt) => String(opt.value))
            );
            Array.from(hiddenSelect.options).forEach((opt) => {
                opt.selected = selected.has(String(opt.value));
            });
        }

        categoryEl.addEventListener("change", filterQuestions);
        helperEl.addEventListener("change", syncToHidden);

        filterQuestions();
    }

    function initStartNow() {
        const startNowEl = document.getElementById("startNow");
        const startDatetimeEl = document.getElementById("startDatetimeIst");
        if (!startNowEl || !startDatetimeEl) return;

        function nowForInput() {
            const d = new Date();
            const pad = (n) => String(n).padStart(2, "0");
            return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
        }

        function sync() {
            if (startNowEl.checked) {
                startDatetimeEl.value = nowForInput();
                startDatetimeEl.readOnly = true;
            } else {
                startDatetimeEl.readOnly = false;
            }
        }

        startNowEl.addEventListener("change", sync);
        sync();
    }

    document.addEventListener("DOMContentLoaded", function () {
        initAssessmentCreateFilter();
        initStartNow();
    });
})();
