document.addEventListener("DOMContentLoaded", () => {

    const livePreview = document.querySelector("#dna-live-preview");
    const stepsContainer = document.querySelector("#builder-steps");
    const progressLine = document.querySelector("#builder-progress-line");
    const previewDrawer = document.querySelector("#preview-drawer");
    const drawerToggle = document.querySelector("#drawer-toggle");
    const drawerBadgeCount = document.querySelector("#drawer-badge-count");

    let builderState = {
        display_name: null,
        legal_name: null,
        owner_email: null,
        owner_password: null,
        country: null,
        currency: null,
        entity_type: null,
        tax_id: null,
        sector: null,
        sub_sector: null,
        business_model: null,
        capabilities: [] // مصفوفة القدرات التراكمية
    };

    // 🌟 مصفوفة تتبع خطوات السجل (تأمين العودة خطوة للخلف للسيستم أونر)
    let stepsHistory = [];
    let currentStepName = "basic_info";

    // التحكم في الـ Drawer التفاعلي السفلي على الموبايل
    if (drawerToggle && previewDrawer) {
        drawerToggle.addEventListener("click", () => {
            previewDrawer.classList.toggle("expanded");
        });
    }

    function updateProgressBar(stepName) {
        if (!progressLine || !drawerBadgeCount) return;
        const badges = document.querySelectorAll(".p-badge");
        badges.forEach(b => b.classList.remove("active"));
        
        if (stepName === "start" || !stepName || stepName === "basic_info") {
            progressLine.style.width = "40%";
            document.querySelector("#badge-step-1")?.classList.add("active");
            drawerBadgeCount.textContent = "تحديد القطاع";
        } else if (stepName === "sector" || stepName === "sub_sector") {
            progressLine.style.width = "65%";
            document.querySelector("#badge-step-2")?.classList.add("active");
            drawerBadgeCount.textContent = "نموذج العمل";
        } else if (stepName === "business_model" || stepName === "capabilities") {
            progressLine.style.width = "90%";
            document.querySelector("#badge-step-3")?.classList.add("active");
            drawerBadgeCount.textContent = "تجميع القدرات الذكية";
        }
    }

    function formatDNA(state) {
        let lines = [];
        
        if (state.display_name) {
            lines.push(`<div class="preview-item info"><strong><span class="uie-icon uie-icon-sm" data-icon="building"></span> المنشأة:</strong> ${state.display_name} (${state.entity_type === 'company' ? 'شركة' : 'مؤسسة'})</div>`);
        }
        if (state.sector) {
            lines.push(`<div class="preview-item sector"><strong><span class="uie-icon uie-icon-sm" data-icon="globe"></span> النطاق الحيوي:</strong> ${state.sector}</div>`);
        }
        if (state.sub_sector) {
            lines.push(`<div class="preview-item sub-sector"><strong><span class="uie-icon uie-icon-sm" data-icon="target"></span> النشاط التخصصي:</strong> ${state.sub_sector}</div>`);
        }

        if (state.business_model) {
            const bm = { "products": "بيع منتجات", "services": "خدمات", "projects": "مشاريع", "hybrid": "نموذج هجين متكامل" };
            lines.push(`<div class="preview-item model"><strong><span class="uie-icon uie-icon-sm" data-icon="settings"></span> استراتيجية التشغيل:</strong> ${bm[state.business_model] || state.business_model}</div>`);
        }

        if (state.capabilities?.length > 0) {
            const capsMap = {
                "inventory": "📦 حزمة المستودعات والمخازن الذكية",
                "sales_orders": "🧾 موديول المبيعات والطلبات المتكاملة",
                "customers": "👥 محرك إدارة علاقات العملاء (CRM)",
                "suppliers": "🧑‍💼 لوحة الموردين وحسابات المشتريات"
            };
            let translated = state.capabilities.map(c => `<span class="cap-pill">${capsMap[c] || c}</span>`).join("");
            lines.push(`<div class="preview-item caps"><strong><span class="uie-icon uie-icon-sm" data-icon="zap"></span> القدرات والترابط المالي المعماري:</strong><div class="caps-flex">${translated}</div></div>`);
        }

        return lines.length > 0 ? lines.join("") : "في انتظار توليد خارطة هيكلة البيانات...";
    }

    function collectBasicInfo() {
        builderState.display_name = document.querySelector("#company_display_name").value.trim();
        builderState.legal_name = document.querySelector("#company_legal_name").value.trim();
        builderState.owner_email = document.querySelector("#owner_email").value.trim();
        builderState.owner_password = document.querySelector("#owner_password").value.trim();
        builderState.country = document.querySelector("#company_country").value;
        builderState.currency = document.querySelector("#company_currency").value;
        builderState.entity_type = document.querySelector("#entity_type").value;
        builderState.tax_id = document.querySelector("#tax_id").value.trim();

        if (!builderState.display_name || !builderState.owner_email || !builderState.owner_password) {
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("يرجى تعبئة الحقول الأساسية للهيكل القانوني وتعيين المالك.") : console.info("يرجى تعبئة الحقول الأساسية للهيكل القانوني وتعيين المالك."));
            return false;
        }
        return true;
    }

    async function sendStepToBackend(step, value, isGoingBack = false) {
        try {
            // تتبع الخطوات الحالية وتأمين زر الرجوع بالمستعرض للموبايل
            if (!isGoingBack && currentStepName !== step) {
                stepsHistory.push({
                    stepName: currentStepName,
                    stateSnapshot: JSON.parse(JSON.stringify(builderState))
                });
                window.history.pushState({ isBuilder: true }, "");
            }

            currentStepName = step;

            const response = await fetch("/system-owner/api/company_builder/step", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ step, value, state: builderState })
            });

            const data = await response.json();
            
            // في خطوة القدرات نمنع الباك إند من إجبارية التصفير للفرونت إند المتعدد
            if (step === "business_model") {
                builderState.sector = data.state.sector;
                builderState.sub_sector = data.state.sub_sector;
                builderState.business_model = data.state.business_model;
            } else if (step !== "capabilities") {
                builderState = data.state;
            }

            livePreview.innerHTML = formatDNA(builderState);
            updateProgressBar(step);
            renderNextStep(data.next_step, step === "business_model");

        } catch (err) {
            console.error("Error operational flow:", err);
        }
    }

    // 🌟 دالة الرجوع للخلف الموحدة
    function goBackOneStep() {
        if (stepsHistory.length === 0) {
            window.location.reload();
            return;
        }

        const previous = stepsHistory.pop();
        builderState = previous.stateSnapshot;
        currentStepName = previous.stepName;

        livePreview.innerHTML = formatDNA(builderState);
        updateProgressBar(currentStepName);

        if (currentStepName === "basic_info") {
            window.location.reload(); 
        } else {
            let lastValue = null;
            if (currentStepName === "start") lastValue = null;
            else if (currentStepName === "sector") lastValue = builderState.sector;
            else if (currentStepName === "sub_sector") lastValue = builderState.sub_sector;
            else if (currentStepName === "business_model") lastValue = builderState.business_model;

            sendStepToBackend(currentStepName, lastValue, true);
        }
    }

    // الاستماع لزر الرجوع الفعلي بالموبايل للسيستم أونر
    window.addEventListener("popstate", (event) => {
        if (currentStepName !== "basic_info") {
            event.preventDefault();
            goBackOneStep();
            window.history.pushState({ isBuilder: true }, "");
        }
    });

    function renderNextStep(step, isCapabilitiesStep = false) {
        // حماية تخطي خطوة القدرات التلقائي
        if (step.type === "done" && builderState.capabilities.length < 4 && !document.querySelector("#confirm-caps-btn") && builderState.business_model && !isCapabilitiesStep) {
            showFinalizeScreen();
            return;
        }

        if (step.type === "done") {
            showFinalizeScreen();
            return;
        }

        stepsContainer.innerHTML = "";
        stepsContainer.style.opacity = 0;
        setTimeout(() => { stepsContainer.style.opacity = 1; }, 100);

        if (step.type === "options") {
            
            const feedbackSuggest = document.createElement("div");
            feedbackSuggest.className = "smart-suggestion-box";
            feedbackSuggest.innerHTML = `<i class="fa fa-lightbulb-o"></i> ${step.name === "capabilities" ? "يرجى تحديد مصفوفة الموديولات والقدرات للشركة، يمكنك اختيار موديول واحد أو تفعيلها جميعاً." : "النظام يقترح عليك النطاق الأكثر توافقاً وتنافسية لنشاط منشأتك الحالية."}`;
            stepsContainer.appendChild(feedbackSuggest);

            // صف التحكم الفاخر بالأزرار
            const actionRow = document.createElement("div");
            actionRow.className = "builder-action-row-premium";
            actionRow.style.display = "flex";
            actionRow.style.gap = "15px";
            actionRow.style.marginTop = "25px";

            const inlineBackBtn = document.createElement("button");
            inlineBackBtn.className = "btn-builder-back-outline";
            inlineBackBtn.style.padding = "12px 25px";
            inlineBackBtn.style.cursor = "pointer";
            inlineBackBtn.innerHTML = `<i class="fa fa-arrow-right"></i> خطوة للخلف`;
            inlineBackBtn.addEventListener("click", goBackOneStep);
            actionRow.appendChild(inlineBackBtn);

            const optionsGrid = document.createElement("div");
            optionsGrid.className = "modern-options-grid";

            let confirmBtn = null;
            if (step.name === "capabilities") {
                confirmBtn = document.createElement("button");
                confirmBtn.id = "confirm-caps-btn";
                confirmBtn.className = "btn-builder-finalize-gold";
                confirmBtn.style.flex = "1";
                confirmBtn.style.display = builderState.capabilities.length > 0 ? "block" : "none";
                confirmBtn.textContent = "تأكيد مصفوفة القدرات الحية والانتقال للإنهاء ⚡";
                confirmBtn.addEventListener("click", () => {
                    showFinalizeScreen();
                });
                actionRow.appendChild(confirmBtn);
            }

            step.options.forEach(opt => {
                const box = document.createElement("div");
                box.className = "builder-option-card-premium";

                // تطهير النص العربي فقط من أي رموز زائدة مع الاحتفاظ بتصميم السيستم أونر
                let cleanLabel = opt.label_ar || opt.label || opt.value;
                cleanLabel = cleanLabel.replace(/[\u001b\u002b\u003a\u003d\u2000-\u3300\ud83c-\udbff\udc00-\udfff]/g, '').trim();

                box.innerHTML = `
                    <div class="card-icon-wrapper">${opt.icon || '⬤'}</div>
                    <div class="card-label-text">${cleanLabel}</div>
                    <div class="selection-indicator"></div>
                `;

                if (step.name === "capabilities" && builderState.capabilities.includes(opt.value)) {
                    box.classList.add("active");
                }

                box.addEventListener("click", () => {
                    if (step.name === "capabilities") {
                        // دعم الاختيار المتعدد المطور للسيستم أونر
                        if (builderState.capabilities.includes(opt.value)) {
                            builderState.capabilities = builderState.capabilities.filter(c => c !== opt.value);
                            box.classList.remove("active");
                        } else {
                            builderState.capabilities.push(opt.value);
                            box.classList.add("active");
                        }
                        
                        if (confirmBtn) {
                            confirmBtn.style.display = builderState.capabilities.length > 0 ? "block" : "none";
                        }
                        livePreview.innerHTML = formatDNA(builderState);
                    } else {
                        box.classList.add("active");
                        sendStepToBackend(step.name, opt.value);
                    }
                });

                optionsGrid.appendChild(box);
            });
            
            stepsContainer.appendChild(optionsGrid);
            stepsContainer.appendChild(actionRow);
        }
    }

    // شاشة الإنهاء النهائية الفاخرة للسيستم أونر
    function showFinalizeScreen() {
        stepsHistory.push({
            stepName: currentStepName,
            stateSnapshot: JSON.parse(JSON.stringify(builderState))
        });
        window.history.pushState({ isBuilder: true }, "");

        progressLine.style.width = "100%";
        drawerBadgeCount.textContent = "الـ DNA مكتمل بالكامل";
        
        stepsContainer.innerHTML = `
            <div class="finalize-wrapper-premium">
                <div class="success-blueprint-icon"><span class="uie-icon uie-icon-sm" data-icon="target"></span></div>
                <h3>ميثاق الـ DNA للمنشأة جاهز تماماً</h3>
                <p>النظام قام بهيكلة كافة الجداول والصلاحيات والموديلات المتوافقة مع الرؤية المحددة للشركة.</p>
                <div style="display:flex; gap:15px; width:100%; max-width:400px; margin:0 auto;">
                    <button id="final-screen-back-btn" class="btn-builder-back-outline" style="padding:12px 20px; cursor:pointer;">رجوع</button>
                    <button id="finalize-btn" class="btn-builder-finalize-gold" style="flex:1;">إطلاق الكيان الرقمي وتأسيس النظام الفوري</button>
                </div>
            </div>
        `;
        document.querySelector("#finalize-btn").addEventListener("click", finalizeCompany);
        document.querySelector("#final-screen-back-btn").addEventListener("click", goBackOneStep);
    }

    async function finalizeCompany() {
        try {
            const response = await fetch("/system-owner/api/company_builder/finalize", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(builderState)
            });

            const data = await response.json();
            if (data.success) {
                window.location.href = "/system-owner/companies";
            }
        } catch (err) {
            console.error("Finalize error architecture:", err);
        }
    }

    const firstNextBtn = document.querySelector("#basic-next-btn");
    if (firstNextBtn) {
        firstNextBtn.addEventListener("click", () => {
            if (collectBasicInfo()) {
                window.history.pushState({ isBuilder: true }, "");
                sendStepToBackend("start", null);
            }
        });
    }
});
