document.addEventListener("DOMContentLoaded", function () {
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("xmlFile");
    const dropText = document.getElementById("dropText");
    const uploadForm = document.getElementById("uploadForm");
    
    const statusArea = document.getElementById("statusArea");
    const statusTitle = document.getElementById("statusTitle");
    const statusMessage = document.getElementById("statusMessage");
    
    const sqlOutput = document.getElementById("sqlOutput");
    const treeOutput = document.getElementById("treeOutput"); // Selecionar a árvore
    
    // Botões
    const btnCopy = document.getElementById("btnCopy");
    const btnDownloadSql = document.getElementById("btnDownloadSql");
    const btnDownloadZip = document.getElementById("btnDownloadZip");

    let currentSQL = ""; 
    let currentAudit = "";
    let fileBaseName = "";
    let fileDate = "";

    /**
 * Updates the UI when a file is selected or changed.
 * Resets previous results to ensure the user doesn't see stale data.
 */
function updateFileDisplay() {
    if (fileInput.files.length > 0) {
        // Update the drop zone text with the file name
        dropText.innerHTML = `<strong>File Selected:</strong><br>${fileInput.files[0].name} <br><small class="text-success fw-bold">Ready to generate!</small>`;
        dropZone.classList.add("file-selected");

        // --- PREVIOUS RESULTS CLEANUP ---
        // Reset the output containers to their initial "waiting" state
        if (treeOutput) {
            treeOutput.innerHTML = "Waiting for generation...";
            treeOutput.classList.add("text-muted");
        }
        if (sqlOutput) {
            sqlOutput.textContent = "Waiting for generation...";
            sqlOutput.classList.add("text-muted");
        }

        // Hide action buttons until the new generation is successful
        btnCopy.classList.add("d-none");
        btnDownloadSql.classList.add("d-none");
        btnDownloadZip.classList.add("d-none");
        
        // Hide any existing status alerts from previous attempts
        statusArea.classList.add("d-none");

    } else {
        // Reset drop zone to default message if no file is present
        dropText.innerHTML = `<i class="bi bi-cloud-arrow-up display-6 d-block mb-2"></i>Drag & Drop your Signavio XML here<br>or click to browse`;
        dropZone.classList.remove("file-selected");
    }
}

/**
 * Event Listeners for File Selection
 */

// Handle file drop event
dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        // This call now handles the full UI cleanup
        updateFileDisplay(); 
    }
});

// Handle manual file selection (click)
fileInput.addEventListener("change", updateFileDisplay);

    dropZone.addEventListener("click", () => fileInput.click());
    dropZone.addEventListener("dragover", (e) => { e.preventDefault(); if (!dropZone.classList.contains("file-selected")) dropZone.classList.add("dragover"); });
    dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
    dropZone.addEventListener("drop", (e) => { e.preventDefault(); dropZone.classList.remove("dragover"); if (e.dataTransfer.files.length) { fileInput.files = e.dataTransfer.files; updateFileDisplay(); } });
    fileInput.addEventListener("change", updateFileDisplay);

    uploadForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!fileInput.files.length) {
            showStatus("error", "Error", "Please select an XML file before generating SQL.");
            return;
        }

        const formData = new FormData();
        formData.append("file", fileInput.files[0]);

        const originalBtnText = document.getElementById("btnConvert").innerText;
        document.getElementById("btnConvert").innerText = "Processing...";
        document.getElementById("btnConvert").disabled = true;

        try {
            console.log("A enviar pedido para o Python...");
            const response = await fetch('/convert', { method: 'POST', body: formData });
            const data = await response.json();

            if (response.ok) {
                console.log("Resposta 200 OK recebida do Python. A atualizar UI...");
                showStatus("success", "Validation Successful!", "The diagram complies with all structural rules. Files generated successfully.");
                
                currentSQL = data.sql;
                currentAudit = data.audit;
                fileBaseName = data.base_name;
                fileDate = data.compact_date;

                // 1. Atualizar SQL
                sqlOutput.textContent = currentSQL;
                sqlOutput.classList.remove("text-muted");
                
                // 2. Atualizar Árvore (Verifica se o elemento HTML existe)
                if (treeOutput) {
                    treeOutput.innerHTML = renderSchemaTree(data.schema_data);
                    treeOutput.classList.remove("text-muted");
                    console.log("Árvore desenhada com sucesso!");
                } else {
                    console.error("ERRO HTML: Não encontrei a div com id='treeOutput'");
                }

                btnCopy.classList.remove("d-none");
                btnDownloadSql.classList.remove("d-none");
                btnDownloadZip.classList.remove("d-none");
            } else {
                showStatus("error", "Modeling Error Detected", data.error);
                sqlOutput.textContent = "-- SQL generation aborted due to modeling constraints.\n-- Check the error message above and fix your diagram in SAP Signavio.";
                sqlOutput.classList.add("text-muted");
                btnCopy.classList.add("d-none");
                btnDownloadSql.classList.add("d-none");
                btnDownloadZip.classList.add("d-none");
            }
        } catch (error) {
            console.error("CRASH NO JAVASCRIPT:", error);
            showStatus("error", "System Error", `An error occurred in the browser: ${error.message}`);
        } finally {
            document.getElementById("btnConvert").innerText = originalBtnText;
            document.getElementById("btnConvert").disabled = false;
        }
    });

    function showStatus(type, title, message) {
        statusArea.classList.remove("d-none", "alert-danger", "alert-success");
        statusArea.classList.add(type === "error" ? "alert-danger" : "alert-success");
        statusTitle.innerText = title;
        statusMessage.innerHTML = message.replace(/\n/g, '<br>');
    }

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
        a.download = `${fileBaseName}_${fileDate}.sql`;
        a.click();
        URL.revokeObjectURL(url);
    });

    btnDownloadZip.addEventListener("click", () => {
        if (typeof JSZip === 'undefined') {
            alert("Erro: A biblioteca JSZip não foi carregada no HTML.");
            return;
        }
        const zip = new JSZip();
        zip.file(`${fileBaseName}_${fileDate}.sql`, currentSQL);
        zip.file(`${fileBaseName}_${fileDate}_Audit.txt`, currentAudit);
        zip.generateAsync({ type: "blob" }).then(function (content) {
            const url = URL.createObjectURL(content);
            const a = document.createElement("a");
            a.href = url;
            a.download = `UML2SQL_Export_${fileBaseName}_${fileDate}.zip`;
            a.click();
            URL.revokeObjectURL(url);
        });
    });

   // Function to build the visual schema tree HTML
function renderSchemaTree(schemaData) {
    if (!schemaData) {
        console.warn("Python did not send schema_data!");
        return '<div class="alert alert-warning">Warning: No schema data received from server.</div>';
    }

    let html = '<ul class="list-unstyled mb-0">';
    for (const [nodeId, table] of Object.entries(schemaData)) {
        html += `
            <li class="mb-3">
                <div class="fw-bold text-primary border-bottom border-primary pb-1 mb-2">
                    <i class="bi bi-table"></i> 🗄️ ${table.table_name || 'UNKNOWN_TABLE'}
                </div>
                <ul class="list-unstyled ps-4" style="font-family: monospace; font-size: 0.9rem;">
        `;
        
        if (table.columns && Array.isArray(table.columns)) {
            table.columns.forEach(col => {
                if (!col.name || col.name.trim() === '') return;
                
                // NEW LOGIC: Cumulative icons instead of overwriting
                let icons = ''; 
                let badges = '';
                
                if (col.is_pk) { 
                    icons += '🔑'; 
                    badges += '<span class="badge bg-warning text-dark ms-2">PK</span>'; 
                }
                if (col.is_fk) { 
                    icons += '🔗'; 
                    badges += `<span class="badge bg-info text-dark ms-2">FK -> ${col.references_table}</span>`; 
                }
                
                // If it's a regular column (neither PK nor FK), use the page icon
                if (!col.is_pk && !col.is_fk) {
                    icons = '📄';
                }

                html += `
                    <li class="mb-1">
                        ${icons} <strong>${col.name}</strong> 
                        <span class="text-muted">(${col.type || 'Unknown'})</span>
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
});