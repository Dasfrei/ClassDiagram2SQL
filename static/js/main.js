document.addEventListener("DOMContentLoaded", function () {
    // --- UI Elements ---
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("xmlFile");
    const dropText = document.getElementById("dropText");
    const uploadForm = document.getElementById("uploadForm");
    
    // The Dialect Dropdown
    const dialectSelect = document.getElementById("sql-dialect");
    
    const statusArea = document.getElementById("statusArea");
    const statusTitle = document.getElementById("statusTitle");
    const statusMessage = document.getElementById("statusMessage");
    
    const sqlOutput = document.getElementById("sqlOutput");
    const treeOutput = document.getElementById("treeOutput");
    
    // --- Search Elements ---
    const searchContainer = document.getElementById("searchContainer");
    const schemaSearch = document.getElementById("schemaSearch");

    // --- Action Buttons ---
    const btnCopy = document.getElementById("btnCopy");
    const btnDownloadSql = document.getElementById("btnDownloadSql");
    const btnDownloadZip = document.getElementById("btnDownloadZip");

    // --- State Variables ---
    let currentSQL = ""; 
    let currentAudit = "";
    let fileBaseName = "";
    let fileDate = "";

    /**
     * Updates the UI when a file is selected or changed.
     */
    function updateFileDisplay() {
        if (fileInput.files.length > 0) {
            dropText.innerHTML = `<strong>File Selected:</strong><br>${fileInput.files[0].name} </small>`;
            dropZone.classList.add("file-selected");

            if (treeOutput) {
                treeOutput.innerHTML = "Waiting for generation...";
                treeOutput.classList.add("text-muted");
            }
            if (sqlOutput) {
                sqlOutput.textContent = "Waiting for generation...";
                sqlOutput.classList.add("text-muted");
            }

            btnCopy.classList.add("d-none");
            btnDownloadSql.classList.add("d-none");
            btnDownloadZip.classList.add("d-none");
            statusArea.classList.add("d-none");

            if (searchContainer) searchContainer.classList.add("d-none");
            if (schemaSearch) schemaSearch.value = "";

        } else {
            dropText.innerHTML = `<i class="bi bi-cloud-arrow-up display-6 d-block mb-2"></i>Drag & Drop your Signavio XML here<br>or click to browse`;
            dropZone.classList.remove("file-selected");
        }
    }

    dropZone.addEventListener("click", () => fileInput.click());
    dropZone.addEventListener("dragover", (e) => { 
        e.preventDefault(); 
        if (!dropZone.classList.contains("file-selected")) dropZone.classList.add("dragover"); 
    });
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

    // -------------------------------------------------------------------------
    // AUTO-RECALCULATE WHEN DIALECT CHANGES
    // -------------------------------------------------------------------------
    if (dialectSelect) {
        dialectSelect.addEventListener("change", () => {
            // Only auto-submit if a file is already loaded
            if (fileInput.files.length > 0) {
                // Programmatically click the submit button
                uploadForm.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
            }
        });
    }

    // --- Form Submission (API Call) ---
    uploadForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!fileInput.files.length) {
            showStatus("error", "Error", "Please select an XML file before generating SQL.");
            return;
        }

        const formData = new FormData();
        formData.append("file", fileInput.files[0]);
        
        if (dialectSelect) {
            formData.append("dialect", dialectSelect.value);
        }

        const btnConvert = document.getElementById("btnConvert");
        const originalBtnText = btnConvert.innerText;
        btnConvert.innerText = "Processing...";
        btnConvert.disabled = true;

        try {
            const response = await fetch('/convert', { method: 'POST', body: formData });
            const data = await response.json();

            if (response.ok) {
                if (data.warnings && data.warnings.length > 0) {
                    let warningsHtml = "The model was structurally sound, but the system made auto-corrections:<br><ul class='mt-2 mb-0 ps-3'>";
                    data.warnings.forEach(w => {
                        warningsHtml += `<li><small>${w}</small></li>`;
                    });
                    warningsHtml += "</ul>";
                    showStatus("warning", "Validation Successful (with Auto-Corrections) ⚠️", warningsHtml);
                } else {
                    showStatus("success", "Validation Successful! ✅", "The diagram complies with all structural rules. Files generated perfectly.");
                }
                
                currentSQL = data.sql;
                currentAudit = data.audit;
                fileBaseName = data.base_name;
                fileDate = data.compact_date;

                // 1. Update SQL Tab (updates data in background without forcing tab switch)
                sqlOutput.textContent = currentSQL;
                sqlOutput.classList.remove("text-muted");
                
                // 2. Update Tree Tab (updates data in background without forcing tab switch)
                if (treeOutput) {
                    treeOutput.innerHTML = renderSchemaTree(data.schema_data);
                    treeOutput.classList.remove("text-muted");
                    if (searchContainer) searchContainer.classList.remove("d-none");
                }

                // 3. Show Action Buttons
                btnCopy.classList.remove("d-none");
                btnDownloadSql.classList.remove("d-none");
                btnDownloadZip.classList.remove("d-none");

                // (The auto-switch code was deleted from here!)

            } else {
                showStatus("error", "Modeling Error Detected", data.error);
                sqlOutput.textContent = "-- SQL generation aborted due to modeling constraints.\n-- Check the error message above and fix your diagram in SAP Signavio.";
                sqlOutput.classList.add("text-muted");
            }
        } catch (error) {
            console.error("Browser Error:", error);
            showStatus("error", "System Error", `An error occurred in the browser: ${error.message}`);
        } finally {
            btnConvert.innerText = originalBtnText;
            btnConvert.disabled = false;
        }
    });

    /**
     * Helper to show alert messages
     */
    function showStatus(type, title, message) {
        statusArea.classList.remove("d-none", "alert-danger", "alert-success", "alert-warning");
        if (type === "error") statusArea.classList.add("alert-danger");
        else if (type === "warning") statusArea.classList.add("alert-warning");
        else statusArea.classList.add("alert-success");
        statusTitle.innerText = title;
        statusMessage.innerHTML = message;
    }

    // --- Action Button Listeners ---
    btnCopy.addEventListener("click", () => {
        navigator.clipboard.writeText(currentSQL);
        const originalText = btnCopy.innerText;
        btnCopy.innerText = "Copied!";
        setTimeout(() => btnCopy.innerText = originalText, 2000);
    });

    btnDownloadSql.addEventListener("click", () => {
        const blob = new Blob([currentSQL], { type: "text/sql" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        const engine = dialectSelect ? dialectSelect.value.toUpperCase() : "ANSI";
        a.download = `${fileBaseName}_${engine}_${fileDate}.sql`;
        a.click();
        URL.revokeObjectURL(url);
    });

    btnDownloadZip.addEventListener("click", () => {
        if (typeof JSZip === 'undefined') {
            alert("Error: JSZip library is not loaded.");
            return;
        }
        const engine = dialectSelect ? dialectSelect.value.toUpperCase() : "ANSI";
        const zip = new JSZip();
        zip.file(`${fileBaseName}_${engine}_${fileDate}.sql`, currentSQL);
        zip.file(`${fileBaseName}_Audit.txt`, currentAudit);
        zip.generateAsync({ type: "blob" }).then(function (content) {
            const url = URL.createObjectURL(content);
            const a = document.createElement("a");
            a.href = url;
            a.download = `U2S_Ambral_${engine}_${fileBaseName}_${fileDate}.zip`;
            a.click();
            URL.revokeObjectURL(url);
        });
    });

    /**
     * Function to build the visual schema tree HTML
     */
   function renderSchemaTree(schemaData) {
        if (!schemaData) {
            return '<div class="alert alert-warning">Warning: No schema data received from server.</div>';
        }

        let html = '<ul class="list-unstyled mb-0">';
        for (const [nodeId, table] of Object.entries(schemaData)) {
            html += `
                <li class="mb-4 schema-table-item">
                    <div class="fw-bold text-primary border-bottom border-primary pb-1 mb-2">
                        ${table.table_name || 'UNKNOWN_TABLE'}
                    </div>
                    <ul class="list-unstyled ps-4" style="font-family: monospace; font-size: 0.9rem;">
            `;
            
            if (table.columns && Array.isArray(table.columns)) {
                table.columns.forEach(col => {
                    if (!col.name || col.name.trim() === '') return;
                    
                    let badges = '';
                    if (col.is_pk) badges += '<span class="badge bg-warning text-dark ms-2">PK</span>'; 
                    if (col.is_fk) badges += `<span class="badge bg-info text-dark ms-2">FK -> ${col.references_table}</span>`; 
                    if (col.is_unique) badges += '<span class="badge bg-secondary ms-1">UNIQUE</span>'; 

                    // ---------------------------------------------------------
                    // NOVO: Usa o tipo traduzido pelo backend se existir!
                    // ---------------------------------------------------------
                    const displayType = col.resolved_type ? col.resolved_type : (col.type || 'Unknown');

                    html += `
                        <li class="mb-1">
                            <strong>${col.name}</strong> 
                            <span class="text-muted fw-bold">(${displayType})</span>
                            ${badges}
                        </li>
                    `;
                });
            } else {
                html += `<li class="text-muted fst-italic">No columns defined</li>`;
            }
            html += `</ul></li>`;
        }
        html += '</ul>';
        return html;
    }

    if (schemaSearch) {
        schemaSearch.addEventListener("input", function(e) {
            const searchTerm = e.target.value.toLowerCase();
            const tableItems = document.querySelectorAll(".schema-table-item");
            tableItems.forEach(item => {
                const textContent = item.textContent.toLowerCase();
                if (textContent.includes(searchTerm)) {
                    item.style.display = ""; 
                } else {
                    item.style.display = "none"; 
                }
            });
        });
    }
});