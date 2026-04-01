# ==============================================================================
# MAIN.PY
# ==============================================================================
import sys
import tkinter as tk
from tkinter import filedialog

# Import Phase 1 (The Reader)
from parser_xml import parse_simple, parse_relationships

# Import Visuals & Debugging (The Presenter)
from display_utils import print_text_report, export_to_json

# Import Phase 2 (The Brain)
from rules_engine import apply_relational_rules

# Import Phases 3 & 4 (The Printer)
from sql_generator import generate_sql, save_sql_file

def main():
    print("==================================================")
    print(" SIGNAVIO XML TO SQL PARSER - STARTING...")
    print("==================================================\n")
    
    # ---------------------------------------------------------
    # UI: REQUEST INPUT FILE
    # ---------------------------------------------------------
    print(">>> Waiting for XML file selection...")
    
    root = tk.Tk()
    root.withdraw() 
    
    xml_file = filedialog.askopenfilename(
        title="Select the source XML file",
        filetypes=[("XML Files", "*.xml"), ("All Files", "*.*")]
    )
    
    if not xml_file:
        print("\n[WARNING] No file selected. Exiting program.")
        sys.exit()
        
    print(f"[OK] Selected file: {xml_file}\n")
    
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
    # PHASE 2: SEMANTIC ANALYSIS (Apply Mapping Rules)
    # ---------------------------------------------------------
    print("\n>>> PHASE 2: Applying Relational Transformation Rules...")
    tables_dict = apply_relational_rules(tables_dict, relations_list)
    print("[SUCCESS] Relational structures created in memory.")

    # ---------------------------------------------------------
    # DEBUG: SHOW POST-RULES RESULTS
    # ---------------------------------------------------------
    # Re-printing the report to verify injected Foreign Keys and IDs
    print("\n==================================================")
    print(" POST-RULES REPORT (Phase 2 Output)")
    print_text_report(tables_dict, relations_list)

    # ---------------------------------------------------------
    # PHASE 3 & 4: SQL GENERATION
    # ---------------------------------------------------------
    print("\n>>> PHASE 3 & 4: Generating SQL File...")
    sql_code = generate_sql(tables_dict) 
    save_sql_file(sql_code, "database_schema.sql")
    print("[SUCCESS] Database script ready!")
    
    print("\n==================================================")
    print(" EXECUTION FINISHED!")
    print("==================================================\n")


if __name__ == "__main__":
    main()