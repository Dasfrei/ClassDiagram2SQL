# ==============================================================================
# SQL_GENERATOR.PY - Phase 3: The Builder & Auditor
# ==============================================================================
import hashlib
from dialects import resolve_sql_type

def generate_sql(classes_dict, metadata=None, dialect="ansi"):
    """
    Generates extremely clean SQL DDL focused only on execution.
    Uses dialects.py to map UML data types to the specified SQL dialect.
    Metadata is kept to a minimal header.
    """
    sql_lines = []
    alter_statements = []
    
    # 1. BUILD MINIMAL SQL HEADER
    if metadata:
        sql_lines.append("-- ==============================================================================")
        sql_lines.append("-- DATABASE SCHEMA GENERATED AUTOMATICALLY")
        sql_lines.append("-- ==============================================================================")
        sql_lines.append(f"-- Source File  : {metadata.get('filename', 'Unknown')}")
        sql_lines.append(f"-- Generated On : {metadata.get('timestamp', 'Unknown')}")
        sql_lines.append(f"-- Dialect      : {dialect.upper()}")
        sql_lines.append("-- ==============================================================================\n")

    # 2. MAP ACTUAL PRIMARY KEYS (Crucial for Inheritance)
    pk_map = {}
    for node_id, data in classes_dict.items():
        table_name = data['table_name'].upper().strip()
        pk_col = next((col['name'].upper() for col in data['columns'] if col.get('is_pk')), f"{table_name}_ID")
        pk_map[table_name] = pk_col

    # 3. GENERATE TABLES AND COLUMNS
    for node_id, data in classes_dict.items():
        table_name = data['table_name'].upper().strip()
        sql_lines.append(f"create table {table_name}")
        sql_lines.append("(")
        
        col_defs = []
        pk_cols = []

        # Check if a primary key was defined in the diagram
        pk_found = any(col.get('is_pk') for col in data['columns'])
        
        # Injects a default Primary Key if none was found (Safety fallback)
        if not pk_found:
            standard_pk = f"{table_name}_ID"
            col_defs.append(f"   {standard_pk.ljust(35)} integer         not null")
            pk_cols.append(standard_pk)

        for col in data['columns']:
            if not col['name'].strip():
                continue

            name = col['name'].upper()
            raw_type = str(col['type']).lower()
            
            # ------------------------------------------------------------------
            # NEW: Professional Data Type Mapping using dialects.py
            # ------------------------------------------------------------------
            sql_type = resolve_sql_type(raw_type, dialect)

            unique_attr = " unique" if col.get('is_unique') else ""
            
            # Handle Nullability constraints
            if "not null" in raw_type: 
                nullability = "not null"
            elif "null" in raw_type: 
                nullability = "null"
            else: 
                # PKs are always NOT NULL, other fields default to NULL
                nullability = "not null" if col.get('is_pk') else "null"

            col_defs.append(f"   {name.ljust(35)} {sql_type.ljust(15)} {nullability}{unique_attr}")

            if col.get('is_pk'):
                pk_cols.append(name)

            # 4. FOREIGN KEY CONSTRAINTS (Prepared for later ALTER TABLE)
            if col.get('is_fk'):
                ref_table = col['references_table'].upper()
                
                constraint_name = name if name.startswith("FK_") else f"FK_{table_name}_{name}"
                
                # Prevent database length limits crash (Max 63 characters for Postgres/MySQL)
                if len(constraint_name) > 63:
                    hash_str = hashlib.md5(constraint_name.encode()).hexdigest()[:6]
                    constraint_name = f"{constraint_name[:56]}_{hash_str}"
                
                ref_pk = pk_map.get(ref_table, f"{ref_table}_ID")
                delete_rule = "restrict" 
                
                alter_statements.append(
                    f"alter table {table_name}\n"
                    f"   add constraint {constraint_name} foreign key ({name})\n"
                    f"   references {ref_table}({ref_pk})\n"
                    f"   on delete {delete_rule} on update cascade\n;"
                )

        sql_lines.append(",\n".join(col_defs))
        
        # 5. INJECT PRIMARY KEY CONSTRAINTS AT THE END OF TABLE CREATION
        if pk_cols:
            sql_lines.append(",\n\n")
            unique_pks = list(dict.fromkeys(pk_cols)) # Remove duplicates safely
            pk_constraint_name = f"PK_{table_name}"
            
            # Prevent PK name length crash
            if len(pk_constraint_name) > 63:
                hash_str = hashlib.md5(pk_constraint_name.encode()).hexdigest()[:6]
                pk_constraint_name = f"{pk_constraint_name[:56]}_{hash_str}"
                
            sql_lines.append(f"   constraint {pk_constraint_name} primary key ({', '.join(unique_pks)})")
            
        sql_lines.append("\n);\n")

    # 6. APPEND ALL ALTER TABLE STATEMENTS (To avoid circular dependencies)
    if alter_statements:
        sql_lines.append("\n" + "\n".join(alter_statements))

    return "\n".join(sql_lines)

def generate_audit_report(classes_dict, metadata):
    """
    Generates a detailed text report with statistics, warnings, and the data dictionary.
    """
    # Calculate Statistics
    total_tables = len(classes_dict)
    total_columns = sum(len(data.get('columns', [])) for data in classes_dict.values())
    avg_columns = round(total_columns / total_tables, 1) if total_tables > 0 else 0
    total_fks = sum(1 for data in classes_dict.values() for col in data.get('columns', []) if col.get('is_fk'))
    total_unique = sum(1 for data in classes_dict.values() for col in data.get('columns', []) if col.get('is_unique'))
    
    report_lines = []
    report_lines.append("==============================================================================")
    report_lines.append("                    AUDIT REPORT & GENERATION SUMMARY                        ")
    report_lines.append("==============================================================================")
    report_lines.append(f"Source File  : {metadata.get('filename', 'Unknown')}")
    report_lines.append(f"Generated On : {metadata.get('timestamp', 'Unknown')}")
    report_lines.append("Engine       : U2S Schema") # Updated to your new brand!
    report_lines.append("==============================================================================\n")
    
    report_lines.append("[1. EXECUTIVE SUMMARY]")
    report_lines.append(f"- Tables Created     : {total_tables}")
    report_lines.append(f"- Total Columns      : {total_columns} (Avg: {avg_columns} per table)")
    report_lines.append(f"- Foreign Keys       : {total_fks}")
    report_lines.append(f"- Unique Constraints : {total_unique} (1:1 Relationships)\n")

    warnings = metadata.get('warnings', [])
    if warnings:
        report_lines.append("[2. VALIDATION WARNINGS & FALLBACKS]")
        for w in warnings:
            report_lines.append(f"(!) {w}")
        report_lines.append("\n")
        
    report_lines.append("[3. DATA DICTIONARY BLUEPRINT]")
    for node_id, data in classes_dict.items():
        report_lines.append(f"\nTABLE: {data['table_name'].upper()}")
        for col in data['columns']:
            if not col['name'].strip(): continue
            flags = []
            if col.get('is_pk'): flags.append("PK")
            if col.get('is_fk'): flags.append(f"FK -> {col['references_table'].upper()}")
            if col.get('is_unique'): flags.append("UNIQUE")
            
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            report_lines.append(f"  - {col['name'].upper()} ({col['type']}){flag_str}")

    report_lines.append("\n==============================================================================")
    report_lines.append("END OF REPORT")
    
    # Return the generated string to be printed or saved
    return "\n".join(report_lines)

def save_sql_file(sql_content, filename="database_schema.sql"):
    """
    Saves the final SQL buffer to a file on disk.
    """
    with open(filename, "w", encoding="utf-8") as f:
        f.write(sql_content)
    print(f"\n[SUCCESS] SQL script saved as: {filename}")