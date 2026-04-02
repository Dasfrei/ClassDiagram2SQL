document.addEventListener("DOMContentLoaded", function () {
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("xmlFile");
    const dropText = document.getElementById("dropText");
    const uploadForm = document.getElementById("uploadForm");
    
    const statusArea = document.getElementById("statusArea");
    const statusTitle = document.getElementById("statusTitle");
    const statusMessage = document.getElementById("statusMessage");
    
    const sqlOutput = document.getElementById("sqlOutput");
    const btnCopy = document.getElementById("btnCopy");
    const btnDownload = document.getElementById("btnDownload");

    let currentSQL = ""; 

    // --- BUG FIX: Function to handle UI updates when files change ---
    function updateFileDisplay() {
        if (fileInput.files.length > 0) {
            // File is present (Green state)
            dropText.innerHTML = `<strong>File Selected:</strong><br>${fileInput.files[0].name} <br><small class="text-success fw-bold">Ready to generate!</small>`;
            dropZone.classList.add("file-selected");
        } else {
            // User clicked cancel in file explorer (Reset to default state)
            dropText.innerHTML = `<i class="bi bi-cloud-arrow-up display-6 d-block mb-2"></i>Drag & Drop your Signavio XML here<br>or click to browse`;
            dropZone.classList.remove("file-selected");
        }
    }

    // --- Drag & Drop Logic ---
    dropZone.addEventListener("click", () => fileInput.click());

    dropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        if (!dropZone.classList.contains("file-selected")) {
            dropZone.classList.add("dragover");
        }
    });

    dropZone.addEventListener("dragleave", () => {
        dropZone.classList.remove("dragover");
    });

    dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        if (e.dataTransfer.files.length) {
            fileInput.files = e.dataTransfer.files;
            updateFileDisplay(); // Calls the fix
        }
    });

    // Detects when file explorer closes (either with a file or cancelled)
    fileInput.addEventListener("change", () => {
        updateFileDisplay(); // Calls the fix
    });

    // --- Form Submission Logic ---
    uploadForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        
        if (!fileInput.files.length) {
            showStatus("error", "Error", "Please select an XML file before generating SQL.");
            return;
        }

        const formData = new FormData();
        formData.append("file", fileInput.files[0]);

        // UI Loading Feedback
        const originalBtnText = document.getElementById("btnConvert").innerText;
        document.getElementById("btnConvert").innerText = "Processing...";
        document.getElementById("btnConvert").disabled = true;

        try {
            const response = await fetch('/convert', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (response.ok) {
                // SUCCESS
                showStatus("success", "Validation Successful!", "The diagram complies with all structural rules. SQL generated successfully.");
                currentSQL = data.sql;
                sqlOutput.textContent = currentSQL;
                sqlOutput.classList.remove("text-muted");
                btnCopy.classList.remove("d-none");
                btnDownload.classList.remove("d-none");
            } else {
                // VALIDATOR ERROR
                showStatus("error", "Modeling Error Detected", data.error);
                sqlOutput.textContent = "-- SQL generation aborted due to modeling constraints.\n-- Check the error message above and fix your diagram in SAP Signavio.";
                sqlOutput.classList.add("text-muted");
                btnCopy.classList.add("d-none");
                btnDownload.classList.add("d-none");
            }
        } catch (error) {
            showStatus("error", "Connection Error", "Could not communicate with the server. Please check if the Flask app is running.");
        } finally {
            document.getElementById("btnConvert").innerText = originalBtnText;
            document.getElementById("btnConvert").disabled = false;
        }
    });

    // --- UI Helpers ---
    function showStatus(type, title, message) {
        statusArea.classList.remove("d-none", "alert-danger", "alert-success");
        if (type === "error") {
            statusArea.classList.add("alert-danger");
        } else {
            statusArea.classList.add("alert-success");
        }
        statusTitle.innerText = title;
        statusMessage.innerHTML = message.replace(/\n/g, '<br>');
    }

    btnCopy.addEventListener("click", () => {
        navigator.clipboard.writeText(currentSQL);
        const originalText = btnCopy.innerText;
        btnCopy.innerText = "Copied!";
        setTimeout(() => btnCopy.innerText = originalText, 2000);
    });

    btnDownload.addEventListener("click", () => {
        const blob = new Blob([currentSQL], { type: "text/sql" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "database_schema.sql";
        a.click();
        URL.revokeObjectURL(url);
    });
});