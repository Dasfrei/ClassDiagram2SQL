# ==============================================================================
# SQL_GENERATOR.PY - Phase 3: The Builder & Auditor
# ==============================================================================
import hashlib
import re
from dialects import resolve_sql_type
from validator import Msg

def generate_sql(classes_dict, metadata=None, dialect="ansi"):
    """
    Generates extremely clean SQL DDL focused only on execution.
    Uses dialects.py to map UML data types to the specified SQL dialect.
    Metadata is kept to a minimal header.
    
    Returns a tuple: (sql_string, warnings_list)
    """
    sql_lines = []
    alter_statements = []
    warnings_list = []  # Added to track automatic changes in this phase
    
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
    # Tables with a single-column PK go into pk_map and can be FK targets.
    # Tables with a composite PK go into composite_pk_tables — any FK pointing
    # at them is ambiguous (which columns to include?) and will be skipped with
    # a warning rather than generating invalid SQL.
    pk_map = {}
    composite_pk_tables = {}

    for node_id, data in classes_dict.items():
        table_name = data['table_name'].upper().strip()
        pk_cols = [col['name'].upper() for col in data['columns'] if col.get('is_pk')]

        if len(pk_cols) == 1:
            pk_map[table_name] = pk_cols[0]
        elif len(pk_cols) > 1:
            composite_pk_tables[table_name] = pk_cols
        else:
            # No PK yet — surrogate will be injected below; register the expected name
            pk_map[table_name] = f"{table_name}_ID"

    # 3. GENERATE TABLES AND COLUMNS
    # schema_data is built in parallel and reflects the actual state after all
    # sql_generator decisions: surrogates injected, skipped FKs removed, types resolved.
    # This is returned alongside the SQL so the frontend preview stays in sync.
    schema_data = {}

    for node_id, data in classes_dict.items():
        table_name = data['table_name'].upper().strip()
        sql_lines.append(f"create table {table_name}")
        sql_lines.append("(")
        
        col_defs = []
        pk_cols = []
        schema_cols = []  # tracks the final column state for schema_data
        # Tracks constraint names already emitted for this table to prevent
        # duplicate constraint names that would cause a runtime SQL error.
        emitted_constraints = set()

        # Work on a local copy so repeated calls (e.g. dialect switches) never
        # mutate the shared classes_dict and double-inject the surrogate PK.
        columns = list(data['columns'])

        # Check if a primary key was defined in the diagram
        pk_found = any(col.get('is_pk') for col in columns)

        # Injects a default Primary Key if none was found (Safety fallback)
        if not pk_found:
            standard_pk = f"{table_name}_ID"

            # Record the intervention in the global warnings list
            warnings_list.append(Msg.WARN_INJECTED_PK.format(table=table_name, pk=standard_pk))

            columns.insert(0, {
                "name": standard_pk,
                "type": "integer not null",
                "is_pk": True
            })

        for col in columns:
            if not col['name'].strip():
                continue

            name = col['name'].upper()
            raw_type = str(col['type']).lower()
            
            # ------------------------------------------------------------------
            # Professional Data Type Mapping using dialects.py
            # ------------------------------------------------------------------
            sql_type = resolve_sql_type(raw_type, dialect)
            # Do NOT write resolved_type back to col — col is part of the shared
            # processed_classes dict. Writing here would mutate it permanently,
            # causing a MySQL dialect call to overwrite ANSI types for any
            # subsequent call (e.g. generate_audit_report).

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
            fk_skipped = False
            if col.get('is_fk'):
                ref_table = col['references_table'].upper()

                # Guard: if the referenced table has a composite PK, a single-column
                # FK cannot reference it validly. Skip generation and warn instead.
                if ref_table in composite_pk_tables:
                    warnings_list.append(Msg.WARN_COMPOSITE_PK_TARGET.format(
                        table=table_name,
                        col=name,
                        ref_table=ref_table,
                        pks=', '.join(composite_pk_tables[ref_table])
                    ))
                    fk_skipped = True
                else:
                    clean_col_name = name.replace("FK_", "") if name.startswith("FK_") else name
                    constraint_name = f"FK_{table_name}_{clean_col_name}"
                    
                    # Prevent database length limits crash (Max 63 characters for Postgres/MySQL)
                    if len(constraint_name) > 63:
                        original_name = constraint_name
                        hash_str = hashlib.md5(constraint_name.encode()).hexdigest()[:6]
                        constraint_name = f"{constraint_name[:56]}_{hash_str}"
                        warnings_list.append(Msg.WARN_TRUNCATION.format(original=original_name, hashed=constraint_name))

                    # Deduplicate constraint names within the same table.
                    # Collision can occur when an inherited PK column (e.g. PESSOA_ID)
                    # and a separately injected FK column (e.g. FK_PESSOA_ID) both clean
                    # to the same base name. Append a numeric suffix to make them unique.
                    if constraint_name in emitted_constraints:
                        suffix = 2
                        base = constraint_name
                        while f"{base}_{suffix}" in emitted_constraints:
                            suffix += 1
                        constraint_name = f"{base}_{suffix}"
                        if len(constraint_name) > 63:
                            hash_str = hashlib.md5(constraint_name.encode()).hexdigest()[:6]
                            constraint_name = f"{constraint_name[:56]}_{hash_str}"
                    emitted_constraints.add(constraint_name)
                    
                    ref_pk = pk_map.get(ref_table, f"{ref_table}_ID")
                    delete_rule = col.get('on_delete', 'restrict')
                    
                    alter_statements.append(
                        f"alter table {table_name}\n"
                        f"   add constraint {constraint_name} foreign key ({name})\n"
                        f"   references {ref_table}({ref_pk})\n"
                        f"   on delete {delete_rule} on update cascade\n;"
                    )

            # Record column final state for schema_data
            schema_col = {
                "name": name,
                "type": sql_type.upper(),
                "is_pk": bool(col.get('is_pk')),
                "is_fk": bool(col.get('is_fk')) and not fk_skipped,
                "is_unique": bool(col.get('is_unique')),
            }
            if col.get('is_fk') and not fk_skipped:
                schema_col["references_table"] = col['references_table']
            schema_cols.append(schema_col)

        schema_data[node_id] = {
            "table_name": data['table_name'],
            "columns": schema_cols
        }

        sql_lines.append(",\n".join(col_defs))
        
        # 5. INJECT PRIMARY KEY CONSTRAINTS AT THE END OF TABLE CREATION
        if pk_cols:
            sql_lines.append(",\n\n")
            unique_pks = list(dict.fromkeys(pk_cols)) # Remove duplicates safely
            pk_constraint_name = f"PK_{table_name}"
            
            # Prevent PK name length crash
            if len(pk_constraint_name) > 63:
                original_pk_name = pk_constraint_name # Grava o original
                hash_str = hashlib.md5(pk_constraint_name.encode()).hexdigest()[:6]
                pk_constraint_name = f"{pk_constraint_name[:56]}_{hash_str}"
                # Dispara o aviso
                warnings_list.append(Msg.WARN_TRUNCATION.format(original=original_pk_name, hashed=pk_constraint_name))
                
            sql_lines.append(f"   constraint {pk_constraint_name} primary key ({', '.join(unique_pks)})")
            
        sql_lines.append("\n);\n")

    # 6. APPEND ALL ALTER TABLE STATEMENTS (To avoid circular dependencies)
    if alter_statements:
        sql_lines.append("\n" + "\n".join(alter_statements))

    # Return the final SQL string, captured warnings, and the post-generation
    # schema_data which reflects surrogates and skipped FKs accurately.
    return "\n".join(sql_lines), warnings_list, schema_data

def generate_audit_report(classes_dict, metadata, dialect="ansi", schema_data=None):
    """
    Generates a detailed text report with advanced statistics, warnings, and the data dictionary.

    schema_data (optional): the post-generation dict returned by generate_sql().
    When provided, FK counts and the data dictionary reflect only the FKs that
    were actually emitted as ALTER TABLE statements — skipped FKs (composite PK
    targets) are excluded. If omitted, falls back to processed_classes, which
    includes skipped FKs and lacks injected surrogate PKs.
    """
    # Use schema_data for accurate stats if available; fall back to processed_classes.
    stat_source = schema_data if schema_data is not None else classes_dict
    total_tables = len(stat_source)
    
    # ---------------------------------------------------------
    # 1. ADVANCED METRICS TRACKERS
    # ---------------------------------------------------------
    total_columns = 0
    total_fks = 0
    total_unique = 0
    recursive_fks = 0
    natural_pks = 0
    artificial_pks = 0
    inheritance_chains = 0
    junction_tables = 0
    injected_pk_warnings = []
    
    type_counts = {
        "Text/String": 0,
        "Integer": 0,
        "Decimal/Numeric": 0,
        "Date/Time": 0,
        "Boolean": 0
    }

    # ---------------------------------------------------------
    # 2. CALCULATE METRICS
    # ---------------------------------------------------------
    for node_id, data in stat_source.items():
        table_name = data['table_name'].upper().strip()
        cols = data.get('columns', [])
        
        # Artificial vs Natural PKs Check
        pk_cols = [c for c in cols if c.get('is_pk')]
        if not pk_cols:
            # stat_source is schema_data: surrogates already present, this branch
            # will never be reached. When stat_source is processed_classes (no
            # schema_data provided) this still works correctly as before.
            artificial_pks += 1
            injected_pk_warnings.append(f"(!) [Auto-Correction] Table '{table_name}' had no Primary Key. System injected '{table_name}_ID (integer)'.")
            total_columns += 1
            type_counts["Integer"] += 1
        else:
            natural_pks += 1
            
        pk_fk_count = 0
        
        for col in cols:
            if not col['name'].strip(): continue
            total_columns += 1
            
            # Recursive FKs Check
            if col.get('is_fk'):
                total_fks += 1
                if col.get('references_table', '').upper() == table_name:
                    recursive_fks += 1
                    
            if col.get('is_unique'):
                total_unique += 1
                
            # Inheritance vs Junction Check
            if col.get('is_pk') and col.get('is_fk'):
                pk_fk_count += 1
                
            # Data Type Profiling (Using the dynamic dialect resolver)
            sql_type = resolve_sql_type(col.get('type', ''), dialect)
            sql_type_lower = sql_type.lower()
            
            if any(t in sql_type_lower for t in ["varchar", "char", "text", "clob"]): 
                type_counts["Text/String"] += 1
            elif "int" in sql_type_lower and "tinyint(1)" not in sql_type_lower: 
                type_counts["Integer"] += 1
            elif any(t in sql_type_lower for t in ["numeric", "decimal", "real", "double", "float"]): 
                type_counts["Decimal/Numeric"] += 1
            elif any(t in sql_type_lower for t in ["date", "time"]): 
                type_counts["Date/Time"] += 1
            elif "bool" in sql_type_lower or "tinyint(1)" in sql_type_lower: 
                type_counts["Boolean"] += 1

        # Heuristic for Structural Complexity
        if pk_fk_count == 1:
            inheritance_chains += 1
        elif pk_fk_count >= 2:
            junction_tables += 1

    avg_columns = round(total_columns / total_tables, 1) if total_tables > 0 else 0

    # When schema_data is provided, all tables already have PKs injected, so
    # artificial_pks stays 0 from the loop above. Recover the true count from
    # the [PK Added] warnings that were emitted during SQL generation.
    if schema_data is not None:
        pk_added_count = sum(1 for w in metadata.get('warnings', []) if '[PK Added]' in w)
        artificial_pks = pk_added_count
        natural_pks = total_tables - artificial_pks

    # ---------------------------------------------------------
    # 3. BUILD REPORT LINES
    # ---------------------------------------------------------
    report_lines = []
    report_lines.append("==============================================================================")
    report_lines.append("                    AUDIT REPORT & GENERATION SUMMARY                        ")
    report_lines.append("==============================================================================")
    report_lines.append(f"Source File  : {metadata.get('filename', 'Unknown')}")
    report_lines.append(f"Generated On : {metadata.get('timestamp', 'Unknown')}")
    report_lines.append(f"Engine       : ClassDiagram2SQL (Dialect: {dialect.upper()})")
    report_lines.append("==============================================================================\n")
    
    report_lines.append("[1. EXECUTIVE SUMMARY]")
    report_lines.append(f"- Tables Created              : {total_tables}")
    report_lines.append(f"- Total Columns               : {total_columns} (Avg: {avg_columns} per table)")
    report_lines.append(f"- Foreign Keys                : {total_fks}")
    report_lines.append(f"- Unique Constraints          : {total_unique} (1:1 Relationships)")
    report_lines.append(f"- Recursive Relationships     : {recursive_fks}")
    report_lines.append(f"- Primary Keys Source         : {natural_pks} Natural vs {artificial_pks} Artificial (Injected)")
    report_lines.append(f"- Inheritance Chains Resolved : {inheritance_chains}")
    report_lines.append(f"- Junction Tables (N:M)       : {junction_tables}\n")
    
    report_lines.append("[2. DATA TYPE PROFILING]")
    for t_name, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            report_lines.append(f"- {t_name.ljust(15)} : {count} columns")
    report_lines.append("\n")

    report_lines.append("[3. VALIDATION WARNINGS & FALLBACKS]")
    warnings = metadata.get('warnings', [])
    all_warnings = warnings + injected_pk_warnings  # Combina os warnings do parser com os do gerador
    
    if all_warnings:
        for w in all_warnings:
            report_lines.append(f"{w}")
    else:
        report_lines.append("    Status: PASSED WITH NO WARNINGS")
        report_lines.append("    No automatic interventions were necessary.")
        report_lines.append("    The UML diagram was perfectly structured.")
    report_lines.append("\n")
        
    report_lines.append("[4. DATA DICTIONARY BLUEPRINT]")
    for node_id, data in stat_source.items():
        table_name = data['table_name'].upper().strip()
        report_lines.append(f"\nTABLE: {table_name}")
        
        # Garante que a PK injetada aparece no dicionário também
        pk_cols = [c for c in data.get('columns', []) if c.get('is_pk')]
        if not pk_cols:
             report_lines.append(f"  - {table_name}_ID (injected > integer) [PK]")
             
        for col in data['columns']:
            if not col['name'].strip(): continue
            flags = []
            if col.get('is_pk'): flags.append("PK")
            if col.get('is_fk'): flags.append(f"FK -> {col.get('references_table', '').upper()}")
            if col.get('is_unique'): flags.append("UNIQUE")

            flag_str = f" [{', '.join(flags)}]" if flags else ""

            if schema_data is not None:
                # schema_data columns already carry the resolved SQL type
                sql_type = col.get('type', 'Unknown')
                report_lines.append(f"  - {col['name'].upper()} ({sql_type}){flag_str}")
            else:
                # processed_classes columns carry the raw UML type
                raw_type = str(col.get('type', 'Unknown'))
                sql_type = resolve_sql_type(raw_type, dialect)
                report_lines.append(f"  - {col['name'].upper()} ({raw_type} > {sql_type}){flag_str}")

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