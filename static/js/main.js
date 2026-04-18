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

                    let warningsHtml = `<div class='mb-3 p-3 bg-light border-start border-4 border-warning rounded'>
                        <h6 class='fw-bold mb-1'>Audit Summary</h6>
                        <p class='text-muted small mb-0'>The engine auto-corrected ${data.warnings.length} structural issues. Ordered by severity.</p>
                    </div><ul class='list-group shadow-sm mb-4'>`;
                    
                    // 1. Create an array to hold parsed and scored warnings
                    let parsedWarnings = [];

                    data.warnings.forEach(w => {
                        const match = w.match(/^\[(.*?)\]\s*(.*)$/);
                        let tag = "Info", msg = w, badgeClass = "bg-secondary", severity = 99; 

                        if (match) {
                            tag = match[1]; 
                            msg = match[2];
                            
                            // 2. Assign Semantic Colors and Severity Weights
                            if (tag.includes("FK Skipped")) {
                                badgeClass = "bg-danger"; // Red
                                severity = 1;             // Highest Priority
                            }
                            else if (tag.includes("Renamed") || tag.includes("Shortened") || tag.includes("Recursive") || tag.includes("Collision")) {
                                badgeClass = "bg-warning text-dark"; // Yellow
                                severity = 2;                        // High Priority
                            }
                            else if (tag.includes("Added") || tag.includes("Merge")) {
                                badgeClass = "bg-info text-dark"; // Cyan 
                                severity = 3;                     // Medium Priority
                            }
                            else {
                                // Empty Class, Type Replaced, etc.
                                badgeClass = "bg-secondary"; // Gray
                                severity = 4;                // Lowest Priority
                            }
                        }
                        parsedWarnings.push({ tag, msg, badgeClass, severity });
                    });

                    // 3. Sort the array: First by Severity, then Alphabetically by Tag to group them perfectly
                    parsedWarnings.sort((a, b) => {
                        if (a.severity !== b.severity) {
                            return a.severity - b.severity; // Ascending order (1 comes first)
                        }
                        return a.tag.localeCompare(b.tag);  // Alphabetical grouping for identical severities
                    });

                    // 4. Generate the HTML from the sorted list
                    parsedWarnings.forEach(item => {
                        warningsHtml += `
                            <li class="list-group-item d-flex justify-content-start align-items-start p-3">
                                <span class="badge ${item.badgeClass} me-3 mt-1 flex-shrink-0" style="min-width: 120px;">${escapeHtml(item.tag)}</span>
                                <div class="text-dark text-break fw-medium" style="font-size: 0.88rem;">${escapeHtml(item.msg)}</div>
                            </li>`;
                    });

                    auditOutput.innerHTML = warningsHtml + "</ul>";
                    showStatus("warning", "Audit Complete ⚠️", `Success with <strong>${data.warnings.length}</strong> automated corrections. Check the <strong>Audit Log</strong>.`);
                } else {
                    auditOutput.innerHTML = `
                        <div class="text-center p-5 mt-4">
                            <i class="bi bi-check-circle text-success display-1"></i>
                            <h5 class="mt-3 fw-bold">Clean Audit!</h5>
                            <p class="text-muted">The UML diagram complies with all structural rules. No interventions were needed.</p>
                        </div>`;
                    showStatus("success", "Validation Successful! ✅", "The diagram is perfectly structured.");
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
                showStatus("error", "Error", data.error);
            }
        } catch (err) {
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
            table.columns.forEach(col => {
                let badges = col.is_pk ? '<span class="badge bg-warning text-dark ms-2">PK</span>' : '';
                badges += col.is_fk ? `<span class="badge bg-info text-dark ms-2">FK -> ${escapeHtml(col.references_table)}</span>` : '';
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