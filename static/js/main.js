document.addEventListener("DOMContentLoaded", function () {
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("xmlFile");
    const dropText = document.getElementById("dropText");
    const uploadForm = document.getElementById("uploadForm");
    
    const statusArea = document.getElementById("statusArea");
    const statusTitle = document.getElementById("statusTitle");
    const statusMessage = document.getElementById("statusMessage");
    
    const sqlOutput = document.getElementById("sqlOutput");
    
    // Buttons
    const btnCopy = document.getElementById("btnCopy");
    const btnDownloadSql = document.getElementById("btnDownloadSql");
    const btnDownloadZip = document.getElementById("btnDownloadZip");

    // Global variables to hold data
    let currentSQL = ""; 
    let currentAudit = "";
    let fileBaseName = "";
    let fileDate = "";

    function updateFileDisplay() {
        if (fileInput.files.length > 0) {
            dropText.innerHTML = `<strong>File Selected:</strong><br>${fileInput.files[0].name} <br><small class="text-success fw-bold">Ready to generate!</small>`;
            dropZone.classList.add("file-selected");
        } else {
            dropText.innerHTML = `<i class="bi bi-cloud-arrow-up display-6 d-block mb-2"></i>Drag & Drop your Signavio XML here<br>or click to browse`;
            dropZone.classList.remove("file-selected");
        }
    }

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
            const response = await fetch('/convert', { method: 'POST', body: formData });
            const data = await response.json();

            if (response.ok) {
                showStatus("success", "Validation Successful!", "The diagram complies with all structural rules. Files generated successfully.");
                
                // Store payloads
                currentSQL = data.sql;
                currentAudit = data.audit;
                fileBaseName = data.base_name;
                fileDate = data.compact_date;

                sqlOutput.textContent = currentSQL;
                sqlOutput.classList.remove("text-muted");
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
            showStatus("error", "Connection Error", "Could not communicate with the server. Please check if the Flask app is running.");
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

    // Download Single SQL
    btnDownloadSql.addEventListener("click", () => {
        const blob = new Blob([currentSQL], { type: "text/sql" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${fileBaseName}_${fileDate}.sql`;
        a.click();
        URL.revokeObjectURL(url);
    });

    // Download ZIP (SQL + Audit Report)
    btnDownloadZip.addEventListener("click", () => {
        const zip = new JSZip();
        
        // Add files to ZIP
        zip.file(`${fileBaseName}_${fileDate}.sql`, currentSQL);
        zip.file(`${fileBaseName}_${fileDate}_Audit.txt`, currentAudit);
        
        // Generate and trigger download
        zip.generateAsync({ type: "blob" }).then(function (content) {
            const url = URL.createObjectURL(content);
            const a = document.createElement("a");
            a.href = url;
            a.download = `UML2SQL_Export_${fileBaseName}_${fileDate}.zip`;
            a.click();
            URL.revokeObjectURL(url);
        });
    });
});