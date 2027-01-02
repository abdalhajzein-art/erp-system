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
        capabilities: []
    };

    // 🌟 مصفوفة لتتبع تاريخ الخطوات (لأجل العودة للخلف بدقة)
    let stepsHistory = []; 
    let currentStepName = "basic_info"; // الخطوة الحالية

    // التحكم في الـ Drawer التفاعلي السفلي على الموبايل
    if (drawerToggle && previewDrawer) {
        drawerToggle.addEventListener("click", () => {
            previewDrawer.classList.toggle("expanded");
        });
    }

    // شريط التقدم الفاخر المتزامن مع الخطوات
    function updateProgressBar(stepName) {
        if (!progressLine || !drawerBadgeCount) return;
        
        const badges = document.querySelectorAll(".p-badge");
        badges.forEach(b => b.classList.remove("active"));
        
        if (stepName === "start" || !stepName || stepName === "basic_info") {
            progressLine.style.width = "40%";
            document.querySelector("#badge-step-1")?.classList.add("active");
            drawerBadgeCount.textContent = "تحديد القطاع الأساسي";
        } else if (stepName === "sector" || stepName === "sub_sector") {
            progressLine.style.width = "65%";
            document.querySelector("#badge-step-2")?.classList.add("active");
            drawerBadgeCount.textContent = "نموذج التشغيل";
        } else if (stepName === "business_model" || stepName === "capabilities") {
            progressLine.style.width = "90%";
            document.querySelector("#badge-step-3")?.classList.add("active");
            drawerBadgeCount.textContent = "تجميع القدرات الحية";
        }
    }

    // بناء قالب الـ DNA المشكل حياً داخل الـ Drawer السفلي
    function formatDNA(state) {
        let lines = [];
        
        if (state.display_name) {
            lines.push(`<div class="preview-item info"><strong><span class="uie-icon uie-icon-sm" data-icon="building"></span> المنشأة:</strong> ${state.display_name}</div>`);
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
            lines.push(`<div class="preview-item caps"><strong><span class="uie-icon uie-icon-sm" data-icon="zap"></span> القدرات المحددة:</strong><div class="caps-flex">${translated}</div></div>`);
        }

        return lines.length > 0 ? lines.join("") : "في انتظار توليد خارطة هيكلة البيانات...";
    }

    // تجميع وقراءة خطوة البيانات الأساسية الأولى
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
            (window.UIE && window.UIE.notify ? window.UIE.notify.info("يرجى تعبئة الحقول الأساسية للهيكل القانوني وتعيين حساب الإدارة.") : console.info("يرجى تعبئة الحقول الأساسية للهيكل القانوني وتعيين حساب الإدارة."));
            return false;
        }
        return true;
    }

    // إرسال الخطوة حياً واستقبال التبعيات من الباك إند
    async function sendStepToBackend(step, value, isGoingBack = false) {
        try {
            // تتبع الخطوات الحالية وحقن حالة بالمتصفح لمنع خروج زر الموبايل
            if (!isGoingBack && currentStepName !== step) {
                stepsHistory.push({
                    stepName: currentStepName,
                    stateSnapshot: JSON.parse(JSON.stringify(builderState))
                });
                window.history.pushState({ isBuilder: true }, "");
            }

            currentStepName = step;

            const response = await fetch("/api/public/company_builder/step", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ step, value, state: builderState })
            });

            const data = await response.json();
            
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

    // 🌟 محرك الرجوع للخلف المشترك (لزر الشاشة وزر الموبايل الحقيقي)
    function goBackOneStep() {
        if (stepsHistory.length === 0) {
            // إذا كان في أول خطوة يرجع طبيعي لصفحة البداية
            window.location.reload();
            return;
        }

        const previous = stepsHistory.pop();
        builderState = previous.stateSnapshot;
        currentStepName = previous.stepName;

        livePreview.innerHTML = formatDNA(builderState);
        updateProgressBar(currentStepName);

        if (currentStepName === "basic_info") {
            // إرجاع واجهة الفورم الأساسية الأولى كاملة
            window.location.reload(); 
        } else {
            // إعادة بناء الخطوة السابقة عبر الباك إند بسلاسة
            let lastValue = null;
            if (currentStepName === "start") lastValue = null;
            else if (currentStepName === "sector") lastValue = builderState.sector;
            else if (currentStepName === "sub_sector") lastValue = builderState.sub_sector;
            else if (currentStepName === "business_model") lastValue = builderState.business_model;

            sendStepToBackend(currentStepName, lastValue, true);
        }
    }

    // 🌟 الاستماع لزر الرجوع الحقيقي للموبايل ومنعه من الخروج المفاجئ
    window.addEventListener("popstate", (event) => {
        if (currentStepName !== "basic_info") {
            // منع المتصفح من العودة للخلف وخسارة الصفحة، وتنفيذ الرجوع الداخلي للخطوات
            event.preventDefault();
            goBackOneStep();
            // إعادة حقن الحالة للحماية المستمرة
            window.history.pushState({ isBuilder: true }, "");
        }
    });

    // رندر وحقن الخيارات الجديدة التفاعلية مع دعم أزرار الرجوع والتأكيد
    function renderNextStep(step, isCapabilitiesStep = false) {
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
            feedbackSuggest.innerHTML = `<i class="fa fa-lightbulb-o"></i> ${step.name === "capabilities" ? "يمكنك اختيار موديول واحد، أو عدة موديولات معاً لبناء بيئتك الرقمية الحرة الحصينة." : "النظام يقترح عليك النطاق الأكثر توافقاً وتنافسية لنشاط منشأتك الحالية."}`;
            stepsContainer.appendChild(feedbackSuggest);

            // 🌟 إنشاء شريط تحكم سفلي للأزرار (الرجوع والتأكيد) ليكون المظهر فخماً ومتناسقاً
            const actionRow = document.createElement("div");
            actionRow.className = "builder-action-row-premium";
            actionRow.style.display = "flex";
            actionRow.style.gap = "15px";
            actionRow.style.marginTop = "25px";

            // زر الرجوع الفاخر المدمج بالواجهة
            const inlineBackBtn = document.createElement("button");
            inlineBackBtn.className = "btn-builder-back-outline"; // سياخذ التنسيق الشفاف الفخم لديك
            inlineBackBtn.style.padding = "12px 25px";
            inlineBackBtn.style.cursor = "pointer";
            inlineBackBtn.innerHTML = ` <i class="fa fa-arrow-right"></i> خطوة للخلف`;
            inlineBackBtn.addEventListener("click", goBackOneStep);
            actionRow.appendChild(inlineBackBtn);

            const optionsGrid = document.createElement("div");
            optionsGrid.className = "modern-options-grid";

            // زر تأكيد القدرات 
            let confirmBtn = null;
            if (step.name === "capabilities") {
                confirmBtn = document.createElement("button");
                confirmBtn.id = "confirm-caps-btn";
                confirmBtn.className = "btn-builder-finalize-gold";
                confirmBtn.style.flex = "1";
                confirmBtn.style.display = builderState.capabilities.length > 0 ? "block" : "none";
                confirmBtn.textContent = "تأكيد حزمة القدرات والانتقال للإنهاء ⚡";
                confirmBtn.addEventListener("click", () => {
                    showFinalizeScreen();
                });
                actionRow.appendChild(confirmBtn);
            }

            step.options.forEach(opt => {
                const box = document.createElement("div");
                box.className = "builder-option-card-premium";

                let cleanLabel = opt.label_ar || opt.label || opt.value;
                cleanLabel = cleanLabel.replace(/[\u001b\u002b\u003a\u003d\u2000-\u3300\ud83c-\udbff\udc00-\udfff]/g, '').trim();

                box.innerHTML = `<div class="card-label-text">${cleanLabel}</div>`;

                if (step.name === "capabilities" && builderState.capabilities.includes(opt.value)) {
                    box.classList.add("active");
                }

                box.addEventListener("click", () => {
                    if (step.name === "capabilities") {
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
            stepsContainer.appendChild(actionRow); // حقن شريط الأزرار الفخم في الأسفل
        }
    }

    // شاشة الإنهاء النهائية
    function showFinalizeScreen() {
        // دفع حالة أخيرة للتأمين ضد زر الرجوع بالموبايل عند شاشة الإنهاء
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
                <p>النظام قام بهيكلة كافة الجداول والصلاحيات والموديلات المتوافقة مع الرؤية المحددة الحرة.</p>
                <div style="display:flex; gap:15px; width:100%; max-width:400px; margin:0 auto;">
                    <button id="final-screen-back-btn" class="btn-builder-back-outline" style="padding:12px 20px; cursor:pointer;">رجوع</button>
                    <button id="finalize-btn" class="btn-builder-finalize-gold" style="flex:1;">إطلاق الكيان الرقمي وتأسيس النظام الفوري</button>
                </div>
            </div>
        `;
        document.querySelector("#finalize-btn").addEventListener("click", finalizeCompany);
        document.querySelector("#final-screen-back-btn").addEventListener("click", goBackOneStep);
    }

    // الإرسال النهائي وتفعيل التوجيه المباشر والدخول التلقائي للـ Dashboard
    async function finalizeCompany() {
        try {
            const response = await fetch("/api/public/company_builder/finalize", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(builderState)
            });

            const data = await response.json();
            if (data.success) {
                window.location.href = data.redirect_url || "/dashboard";
            } else {
                (window.UIE && window.UIE.notify ? window.UIE.notify.info(data.message || "حدث خطأ أثناء التأسيس النهائي الكيان.") : console.info(data.message || "حدث خطأ أثناء التأسيس النهائي الكيان."));
            }
        } catch (err) {
            console.error("Finalize error architecture:", err);
        }
    }

    // تفعيل أول نقرة لزر الأساسيات لبدء التدفق التفاعلي
    const firstNextBtn = document.querySelector("#basic-next-btn");
    if (firstNextBtn) {
        firstNextBtn.addEventListener("click", () => {
            if (collectBasicInfo()) {
                // دفع أول حالة تاريخ للمستعرض
                window.history.pushState({ isBuilder: true }, "");
                sendStepToBackend("start", null);
            }
        });
    }
});
