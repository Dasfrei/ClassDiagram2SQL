# ==============================================================================
# MAIN.PY
# ==============================================================================
import sys
import os
import datetime
import tkinter as tk
from tkinter import filedialog

# Import Phase 1 (The Reader)
from parser_signavio import parse_simple, parse_relationships

# Import Phase 1.5 (The Strict Gatekeeper)
import validator

# Import Visuals & Debugging (The Presenter)
from archive.display_utils import print_text_report, export_to_json

# Import Phase 2 (The Brain)
from rules_engine import apply_relational_rules

# Import Phases 3 & 4 (The Printer & Auditor)
from sql_generator import generate_sql, generate_audit_report, save_sql_file

def main():
    print("==================================================")
    print(" SAP SIGNAVIO UML TO SQL ENGINE - STARTING...")
    print("==================================================\n")
    
    # ---------------------------------------------------------
    # UI: REQUEST INPUT FILE
    # ---------------------------------------------------------
    print(">>> Waiting for XML file selection...")
    
    root = tk.Tk()
    root.withdraw() # Hide the main tkinter window
    
    xml_file = filedialog.askopenfilename(
        title="Select the source XML file",
        filetypes=[("XML Files", "*.xml"), ("All Files", "*.*")]
    )
    
    if not xml_file:
        print("\n[WARNING] No file selected. Exiting program.")
        sys.exit()
        
    print(f"[OK] Selected file: {xml_file}\n")
    
    # Try-except block to catch and display modeling errors cleanly
    try:
        # ---------------------------------------------------------
        # PHASE 1: EXTRACTION (Parse XML)
        # ---------------------------------------------------------
        print(">>> PHASE 1: Reading XML File...")
        
        tables_dict = parse_simple(xml_file)
        relations_list = parse_relationships(xml_file)
        
        print(f"[SUCCESS] Extracted {len(tables_dict)} Classes and {len(relations_list)} Relationships.")

        print("\n>>> Generating PRE-RULES Report (Phase 1)...")
        print_text_report(tables_dict, relations_list)
        export_to_json(tables_dict, relations_list, "debug_parsed_data.json")

        # ---------------------------------------------------------
        # PHASE 1.5: STRICT VALIDATION (The Gatekeeper)
        # ---------------------------------------------------------
        print("\n>>> PHASE 1.5: Strict Model Validation...")
        # The validator now returns a list of warnings (e.g., Type fallbacks)
        warnings_list = validator.validate_model(tables_dict, relations_list)
        print("[SUCCESS] The UML model is structurally sound and strictly valid!")

        # ---------------------------------------------------------
        # PHASE 2: SEMANTIC ANALYSIS (Apply Mapping Rules)
        # ---------------------------------------------------------
        print("\n>>> PHASE 2: Applying Relational Transformation Rules...")
        tables_dict = apply_relational_rules(tables_dict, relations_list)
        print("[SUCCESS] Relational structures created in memory.")

        # ---------------------------------------------------------
        # DEBUG: SHOW POST-RULES RESULTS
        # ---------------------------------------------------------
        print("\n==================================================")
        print(" POST-RULES REPORT (Phase 2 Output)")
        print_text_report(tables_dict, relations_list)

        # ---------------------------------------------------------
        # PHASE 3 & 4: SQL & AUDIT GENERATION
        # ---------------------------------------------------------
        print("\n>>> PHASE 3 & 4: Generating SQL and Audit Files...")
        
        # Build timestamps and dynamic filenames
        now = datetime.datetime.now().astimezone()
        readable_time = now.strftime("%Y-%m-%d %H:%M:%S %z")
        compact_date = now.strftime("%Y%m%d")
        
        # Extract just the filename without the path or extension
        base_filename = os.path.splitext(os.path.basename(xml_file))[0] 
        
        metadata = {
            "filename": os.path.basename(xml_file),
            "timestamp": readable_time,
            "warnings": warnings_list
        }
        
        # Generate both outputs
        sql_code = generate_sql(tables_dict, metadata) 
        audit_report = generate_audit_report(tables_dict, metadata)
        
        # Define output filenames
        sql_filename = f"{base_filename}_{compact_date}.sql"
        audit_filename = f"{base_filename}_{compact_date}_Audit.txt"
        
        # Save SQL using your existing function
        save_sql_file(sql_code, sql_filename)
        
        # Save Audit Report using standard file I/O
        with open(audit_filename, "w", encoding="utf-8") as f:
            f.write(audit_report)
        print(f"[SUCCESS] Audit Report saved as: {audit_filename}")
        
        print("\n==================================================")
        print(" EXECUTION FINISHED!")
        print("==================================================\n")

    except ValueError as ve:
        # Specifically catches errors from validator.py and displays them cleanly
        print("\n" + "!" * 80)
        print(" [!] VALIDATION FAILED: MODELING ERROR DETECTED")
        print("!" * 80)
        print(f"\n{ve}\n")
        print("!" * 80)
        print(" -> PROCESS HALTED. Please fix the error in Signavio and try again.\n")
        sys.exit(1)
        
    except Exception as e:
        # Catches other unexpected technical errors (Python bugs, corrupted files, etc.)
        print("\n" + "X" * 80)
        print(f" [X] CRITICAL SYSTEM ERROR: {str(e)}")
        print("X" * 80 + "\n")
        sys.exit(1)

if __name__ == "__main__":
    main()