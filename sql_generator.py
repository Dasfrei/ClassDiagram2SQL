# ==============================================================================
# SQL_GENERATOR.PY - Phase 3: The Builder
# ==============================================================================
import hashlib

def generate_sql(classes_dict):
    """
    Generates SQL DDL from a dictionary of classes and their metadata.
    Handles standard tables, primary keys, foreign keys, and inheritance.
    """
    sql_lines = []
    alter_statements = []
    
    # 1. Map Actual Primary Keys (Crucial for Inheritance)
    # Stores: {'TABLE_NAME': 'ACTUAL_PK_COLUMN_NAME'}
    # This allows child tables to reference the correct PK name of the parent.
    pk_map = {}
    for node_id, data in classes_dict.items():
        table_name = data['table_name'].upper().strip()
        # Look for a PK defined by the Rules Engine; otherwise, default to {TABLE}_ID
        pk_col = next((col['name'].upper() for col in data['columns'] if col.get('is_pk')), f"{table_name}_ID")
        pk_map[table_name] = pk_col

    sql_lines.append("-- ==================================================")
    sql_lines.append("-- SQL GENERATED - RELATIONAL MODEL (V3 - FULL EDGE CASES)")
    sql_lines.append("-- ==================================================\n")

    for node_id, data in classes_dict.items():
        table_name = data['table_name'].upper().strip()
        sql_lines.append(f"create table {table_name}")
        sql_lines.append("(")
        
        col_defs = []
        pk_cols = []

        # 2. Inject Default PK if no PK is inherited or explicitly defined
        pk_found = any(col.get('is_pk') for col in data['columns'])
        if not pk_found:
            standard_pk = f"{table_name}_ID"
            col_defs.append(f"   {standard_pk.ljust(35)} integer    not null")
            pk_cols.append(standard_pk)

        # 3. Process Columns from the dictionary
        for col in data['columns']:
            # Skip empty attribute entries (to avoid the "empty column" bug)
            if not col['name'].strip():
                continue

            name = col['name'].upper()
            raw_type = str(col['type']).lower()
            
            # --- PROFESSIONAL DATA TYPE MAPPING ---
            if "string" in raw_type or "varchar" in raw_type: sql_type = "varchar(255)"
            elif "int" in raw_type or "integer" in raw_type: sql_type = "integer"
            elif "double" in raw_type or "decimal" in raw_type: sql_type = "numeric(10,2)"
            elif "boolean" in raw_type: sql_type = "boolean"
            elif "date" in raw_type: sql_type = "date"
            elif "enum" in raw_type: sql_type = "varchar(50)"
            else: sql_type = "varchar(255)" # Safe fallback for unknown types
            # --------------------------------------

            # Check for UNIQUE constraint (1:1 relationships)
            unique_attr = " unique" if col.get('is_unique') else ""
            
            # Nullability logic based on Rules Engine or PK status
            if "not null" in raw_type: 
                nullability = "not null"
            elif "null" in raw_type: 
                nullability = "null"
            else: 
                nullability = "not null" if col.get('is_pk') else "null"

            col_defs.append(f"   {name.ljust(35)} {sql_type.ljust(15)} {nullability}{unique_attr}")

            if col.get('is_pk'):
                pk_cols.append(name)

            # 4. Handle Foreign Key Constraints (FIXED FOR INHERITANCE)
            if col.get('is_fk'):
                ref_table = col['references_table'].upper()
                
                # --- NEW CONSTRAINT NAMING LOGIC ---
                # If the column name already has the descriptive FK_ prefix, use it to avoid Double FK_
                if name.startswith("FK_"):
                    constraint_name = name
                else:
                    constraint_name = f"FK_{table_name}_{name}"
                
                # Safety Limit Check: Ensure it does not exceed 63 characters (PostgreSQL/Oracle limits)
                if len(constraint_name) > 63:
                    # Generate a short hash to guarantee uniqueness and append it to a truncated name
                    hash_str = hashlib.md5(constraint_name.encode()).hexdigest()[:6]
                    constraint_name = f"{constraint_name[:56]}_{hash_str}"
                # -----------------------------------
                
                # Look up the actual PK in our map
                ref_pk = pk_map.get(ref_table, f"{ref_table}_ID")
                
                # Self-referencing protection
                delete_rule = "restrict" 
                if table_name == ref_table:
                    delete_rule = "restrict" # Always force restrict on self-references
                
                alter_statements.append(
                    f"alter table {table_name}\n"
                    f"   add constraint {constraint_name} foreign key ({name})\n"
                    f"   references {ref_table}({ref_pk})\n"
                    f"   on delete {delete_rule} on update cascade\n;"
                )

        sql_lines.append(",\n".join(col_defs))
        
        # 5. Define Primary Key Constraint
        if pk_cols:
            sql_lines.append(",\n\n")
            unique_pks = list(dict.fromkeys(pk_cols)) # Remove duplicates
            
            pk_constraint_name = f"PK_{table_name}"
            # Ensure PK constraint name doesn't exceed database limits either
            if len(pk_constraint_name) > 63:
                hash_str = hashlib.md5(pk_constraint_name.encode()).hexdigest()[:6]
                pk_constraint_name = f"{pk_constraint_name[:56]}_{hash_str}"
                
            sql_lines.append(f"   constraint {pk_constraint_name} primary key ({', '.join(unique_pks)})")
            
        sql_lines.append("\n);\n")

    # 6. Append Alter Statements for Foreign Keys
    if alter_statements:
        sql_lines.append("\n" + "\n".join(alter_statements))

    return "\n".join(sql_lines)

def save_sql_file(sql_content, filename="database_schema.sql"):
    """Saves the final SQL buffer to a file on disk."""
    with open(filename, "w", encoding="utf-8") as f:
        f.write(sql_content)
    print(f"\n[SUCCESS] SQL script saved as: {filename}")