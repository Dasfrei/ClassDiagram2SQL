document.addEventListener("DOMContentLoaded", function () {
    // --- UI Element Selectors ---
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("xmlFile");
    const dropText = document.getElementById("dropText");
    const uploadForm = document.getElementById("uploadForm");
    
    const toolSelect = document.getElementById("source-tool");
    const dialectSelect = document.getElementById("sql-dialect");
    const statusArea = document.getElementById("statusArea");
    const statusTitle = document.getElementById("statusTitle");
    const statusMessage = document.getElementById("statusMessage");
    
    const sqlOutput = document.getElementById("sqlOutput");
    const treeOutput = document.getElementById("treeOutput");
    const auditOutput = document.getElementById("auditOutput");
    const auditCountBadge = document.getElementById("auditCount");
    
    const searchContainer = document.getElementById("searchContainer");
    const schemaSearch = document.getElementById("schemaSearch");

    const btnCopy = document.getElementById("btnCopy");
    const btnDownloadSql = document.getElementById("btnDownloadSql");
    const btnDownloadZip = document.getElementById("btnDownloadZip");

    // --- State Management ---
    let currentSQL = ""; 
    let currentAudit = "";
    let fileBaseName = "";
    let fileDate = "";

    /**
     * Updates file preview in the drop zone
     */
    function updateFileDisplay() {
        if (fileInput.files.length > 0) {
            const file = fileInput.files[0];
            dropText.innerHTML = `<strong>File Selected:</strong><br>${escapeHtml(file.name)}<br><small class="text-success fw-bold">Ready for generation</small>`;
            dropZone.classList.add("file-selected");
        } else {
            dropText.innerHTML = `<i class="bi bi-cloud-arrow-up display-6 d-block mb-2"></i>Drag & Drop your XML/XMI file here<br>or click to browse`;
            dropZone.classList.remove("file-selected");
        }
    }

    // --- Interaction Listeners ---
    dropZone.addEventListener("click", () => fileInput.click());
    dropZone.addEventListener("dragover", (e) => { e.preventDefault(); dropZone.classList.add("dragover"); });
    dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
    dropZone.addEventListener("drop", (e) => { 
        e.preventDefault(); 
        dropZone.classList.remove("dragover"); 
        if (e.dataTransfer.files.length) { 
            fileInput.files = e.dataTransfer.files; 
            updateFileDisplay(); 
        } 
    });
    fileInput.addEventListener("change", updateFileDisplay);

    // --- Backend Integration (Form Submission) ---
    uploadForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!fileInput.files.length) {
            showStatus("error", "Error", "Please select a file first.");
            return;
        }

        const MAX_SIZE = 2 * 1024 * 1024; // 2 MB
        if (fileInput.files[0].size > MAX_SIZE) {
        showStatus("error", "File Too Large",
            `The selected file is ${(fileInput.files[0].size / 1024).toFixed(0)} KB. Maximum allowed size is 2 MB.`);
        return;
        }

        const formData = new FormData(uploadForm);
        const btnConvert = document.getElementById("btnConvert");
        btnConvert.innerText = "Processing...";
        btnConvert.disabled = true;

        try {
            const response = await fetch('/convert', { method: 'POST', body: formData });
            const data = await response.json();

            if (response.ok) {
                // Clear Previous Audit Content
                auditOutput.innerHTML = "";
                auditCountBadge.classList.add("d-none");

                // --- Process Model Interventions (Warnings) ---
                if (data.warnings && data.warnings.length > 0) {
                    auditCountBadge.innerText = data.warnings.length;
                    auditCountBadge.classList.remove("d-none");

                    // 1. Parse all warnings and assign colours + severity
                    // Colours encode NATURE, not severity:
                    //   Red    → FK Skipped (SQL incomplete — action required)
                    //   Orange → Structural adaptations user should verify
                    //            (Recursive FK, Name Shortened, Type Warning, Order Assumed)
                    //   Green  → Engine handled it automatically and correctly
                    //            (Added, Renamed, Replaced, Merge, Collision,
                    //             Reused, Matched, Detected, Self-Ref, BOUML)
                    //   Grey   → Purely informational, no action needed
                    let parsedWarnings = [];
                    data.warnings.forEach(w => {
                        const match = w.match(/^\[(.*?)\]\s*([\s\S]*)$/);
                        let tag = "Info", msg = w, badgeClass = "bg-secondary", severity = 99;
                        if (match) {
                            tag = match[1];
                            msg = match[2];
                            if (tag.includes("FK Skipped")) {
                                badgeClass = "bg-danger";             // Red   — action required
                                severity = 1;
                            } else if (tag.includes("Recursive") || tag.includes("Shortened") ||
                                       tag.includes("Type Warning") || tag.includes("Order Assumed")) {
                                badgeClass = "bg-warning text-dark";  // Orange — verify / structural
                                severity = 2;
                            } else if (tag.includes("Added") || tag.includes("Renamed") ||
                                       tag.includes("Replaced") || tag.includes("Merge") ||
                                       tag.includes("Collision") || tag.includes("Reused") ||
                                       tag.includes("Matched") || tag.includes("Detected") ||
                                       tag.includes("Self-Ref") || tag.includes("BOUML") ||
                                       tag.includes("Stereotype")) {
                                badgeClass = "bg-success";            // Green  — engine handled it
                                severity = 3;
                            } else {
                                badgeClass = "bg-secondary";          // Grey   — informational
                                severity = 4;
                            }
                        }
                        parsedWarnings.push({ tag, msg, badgeClass, severity });
                    });

                    // 2. Sort: severity first, then alphabetically by tag to group identical tags
                    parsedWarnings.sort((a, b) =>
                        a.severity !== b.severity
                            ? a.severity - b.severity
                            : a.tag.localeCompare(b.tag)
                    );

                    // 3. Helper to render a single warning row
                    function renderWarningItem(item) {
                        return `<li class="list-group-item d-flex justify-content-start align-items-start p-3">
                            <span class="badge ${item.badgeClass} me-3 mt-1 flex-shrink-0" style="min-width: 120px;">${escapeHtml(item.tag)}</span>
                            <div class="text-dark text-break fw-medium" style="font-size: 0.88rem;">${escapeHtml(item.msg)}</div>
                        </li>`;
                    }

                    // 4. Option B: split into two sections
                    //    Section 1 — "Action Required": FK Skipped items (SQL is incomplete for these)
                    //    Section 2 — "Engine Notes":    everything else (SQL is correct and complete)
                    const actionItems  = parsedWarnings.filter(w => w.severity === 1);
                    const engineItems  = parsedWarnings.filter(w => w.severity !== 1);
                    const hasProblems  = actionItems.length > 0;

                    let warningsHtml = "";

                    if (hasProblems) {
                        warningsHtml += `
                        <div class="mb-3 p-3 border-start border-4 border-danger rounded" style="background:rgba(220,53,69,.07)">
                            <h6 class="fw-bold mb-1 text-danger">Action Required (${actionItems.length})</h6>
                            <p class="small mb-0 text-danger-emphasis">These relationships exist in your diagram but could not be enforced in the SQL. Fix these in your modeling tool and regenerate.</p>
                        </div>
                        <ul class="list-group shadow-sm mb-4">${actionItems.map(renderWarningItem).join("")}</ul>`;
                    }

                    if (engineItems.length > 0) {
                        warningsHtml += `
                        <div class="mb-3 p-3 border-start border-4 border-success rounded" style="background:rgba(25,135,84,.07)">
                            <h6 class="fw-bold mb-1 text-success">Engine Notes (${engineItems.length})</h6>
                            <p class="small mb-0 text-success-emphasis">These are automatic adjustments made during generation:</p>
                        </div>
                        <ul class="list-group shadow-sm mb-4">${engineItems.map(renderWarningItem).join("")}</ul>`;
                    }

                    auditOutput.innerHTML = warningsHtml;

                    // 5. Status banner: green when SQL is complete, warning only if FKs were skipped
                    if (hasProblems) {
                        showStatus("warning", "SQL Generated — Model Has Issues ⚠️",
                            `SQL was generated but <strong>${actionItems.length} relationship(s)</strong> could not be enforced due to composite Primary Keys. Check the <strong>Action Required</strong> section in the Audit Log.`);
                    } else {
                        showStatus("success", "SQL Generated Successfully ✅",
                            `The engine made <strong>${engineItems.length}</strong> automatic adjustment(s). Check the <strong>Audit Log</strong> for details.`);
                    }
                } else {
                    auditOutput.innerHTML = `
                        <div class="text-center p-5 mt-4">
                            <i class="bi bi-check-circle text-success display-1"></i>
                            <h5 class="mt-3 fw-bold">Clean Audit!</h5>
                            <p class="text-muted">The UML diagram complies with all structural rules. No interventions were needed.</p>
                        </div>`;
                    showStatus("success", "Validation Successful! ✅", "The diagram was generated without warnings or errors.");
                }

                // Update SQL and Schema Preview
                currentSQL = data.sql;
                currentAudit = data.audit;
                fileBaseName = data.base_name;
                fileDate = data.compact_date;

                sqlOutput.textContent = currentSQL;
                treeOutput.innerHTML = renderSchemaTree(data.schema_data);
                
                // Show action buttons and tools
                searchContainer.classList.remove("d-none");
                btnCopy.classList.remove("d-none");
                btnDownloadSql.classList.remove("d-none");
                btnDownloadZip.classList.remove("d-none");

            } else {
                // Clear previous outputs to avoid confusion
                currentSQL = "";
                currentAudit = "";
                sqlOutput.textContent = "";
                treeOutput.innerHTML = "";
                auditOutput.innerHTML = "";
                auditCountBadge.classList.add("d-none");
                
                // Hide action buttons since there's no valid SQL
                searchContainer.classList.add("d-none");
                btnCopy.classList.add("d-none");
                btnDownloadSql.classList.add("d-none");
                btnDownloadZip.classList.add("d-none");
                
                showStatus("error", "Error", data.error);
            }
        } catch (err) {
            // Also clear outputs on system errors (network failures, etc.)
            currentSQL = "";
            currentAudit = "";
            sqlOutput.textContent = "";
            treeOutput.innerHTML = "";
            auditOutput.innerHTML = "";
            auditCountBadge.classList.add("d-none");
            searchContainer.classList.add("d-none");
            btnCopy.classList.add("d-none");
            btnDownloadSql.classList.add("d-none");
            btnDownloadZip.classList.add("d-none");
            
            showStatus("error", "System Error", err.message);
        } finally {
            btnConvert.innerText = "Generate SQL";
            btnConvert.disabled = false;
        }
    });

    // --- Auxiliary Functions ---
    function showStatus(type, title, msg) {
        msg = String(msg).replace(/\n/g, '<br>'); 
        statusArea.className = `alert shadow-sm alert-${type === "error" ? "danger" : (type === "warning" ? "warning" : "success")}`;
        statusTitle.innerText = title;
        statusMessage.innerHTML = msg;
        statusArea.classList.remove("d-none");
    }

    function renderSchemaTree(data) {
        if (!data) return "No data available.";
        let html = '<ul class="list-unstyled">';
        Object.values(data).forEach(table => {
            html += `<li class="mb-4 schema-table-item">
                <div class="fw-bold text-primary border-bottom pb-1 mb-2">${escapeHtml(table.table_name)}</div>
                <ul class="list-unstyled ps-3 small font-monospace">`;
            // Build a per-column map of every FK target from the table-level
            // fk_constraints list, so a column that participates in more than one
            // FK (e.g. the vertex of a diamond inheritance) shows one badge per
            // parent instead of only its primary parent. Falls back to the legacy
            // per-column references_table when fk_constraints is absent.
            const fkTargetsByCol = {};
            (table.fk_constraints || []).forEach(fk => {
                (fk.columns || []).forEach(cn => {
                    const key = String(cn).toUpperCase();
                    (fkTargetsByCol[key] = fkTargetsByCol[key] || []).push(fk.references_table);
                });
            });
            table.columns.forEach(col => {
                let badges = col.is_pk ? '<span class="badge bg-warning text-dark ms-2">PK</span>' : '';
                if (col.is_fk) {
                    const targets = fkTargetsByCol[String(col.name).toUpperCase()]
                        || (col.references_table ? [col.references_table] : []);
                    targets.forEach(t => {
                        badges += `<span class="badge bg-info text-dark ms-2">FK -> ${escapeHtml(t)}</span>`;
                    });
                }
                badges += col.is_unique ? '<span class="badge bg-secondary ms-1">UNIQUE</span>' : '';
                html += `<li class="mb-1"><strong>${escapeHtml(col.name)}</strong> (${escapeHtml(col.type)})${badges}</li>`;
            });
            html += `</ul></li>`;
        });
        return html + '</ul>';
    }

    function escapeHtml(s) { return String(s).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":"&#039;"}[m])); }

    // --- Search and Copy Handlers ---
    schemaSearch.addEventListener("input", (e) => {
        const term = e.target.value.toLowerCase();
        document.querySelectorAll(".schema-table-item").forEach(el => {
            el.style.display = el.innerText.toLowerCase().includes(term) ? "" : "none";
        });
    });

    btnCopy.addEventListener("click", () => { 
        navigator.clipboard.writeText(currentSQL); 
        btnCopy.innerText = "Copied!"; 
        setTimeout(() => btnCopy.innerText = "Copy SQL", 2000); 
    });

    // --- ZIP Download Handler (Dynamic Naming & Truncation) ---
    btnDownloadZip.addEventListener("click", () => {
        if (typeof JSZip === 'undefined') {
            alert("Error: JSZip library is not loaded.");
            return;
        }

        const zip = new JSZip();
        const engine = dialectSelect ? dialectSelect.value.toUpperCase() : "ANSI";

        // Logic to truncate the original filename if it's too long
        const maxNameLength = 20;
        const displayName = fileBaseName.length > maxNameLength 
            ? fileBaseName.substring(0, maxNameLength) + "_etc" 
            : fileBaseName;

        // Add files to the archive using original names for clarity inside the ZIP
        zip.file(`${displayName}_${engine}.sql`, currentSQL);
        zip.file(`${displayName}_Audit_Report.txt`, currentAudit);

        // Generate the ZIP with the requested format
        zip.generateAsync({ type: "blob" }).then(blob => {
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            
            // Format: ClassDiagram2SQL_OriginalFile_20260418_143005.zip
            a.download = `ClassDiagram2SQL_${displayName}_${fileDate}.zip`;
            
            a.click();
            URL.revokeObjectURL(url);
        });
    });

    // --- Single SQL Download Handler (Matching the new naming style) ---
    btnDownloadSql.addEventListener("click", () => {
        const engine = dialectSelect ? dialectSelect.value.toUpperCase() : "ANSI";
        const blob = new Blob([currentSQL], { type: "text/sql" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        
        // Also apply truncation to the single file download for consistency
        const maxNameLength = 25;
        const displayName = fileBaseName.length > maxNameLength 
            ? fileBaseName.substring(0, maxNameLength) 
            : fileBaseName;

        // Format: ClassDiagram2SQL_OriginalFile_ANSI_20260418_143005.sql
        a.download = `ClassDiagram2SQL_${displayName}_${engine}_${fileDate}.sql`;
        a.click();
        URL.revokeObjectURL(url);
    });
});