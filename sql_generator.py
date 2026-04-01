# ==============================================================================
# SQL_GENERATOR.PY - Phase 3: The Builder
# ==============================================================================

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
            
            # --- CORREÇÃO: MAPEAMENTO PROFISSIONAL DE TIPOS DE DADOS ---
            if "string" in raw_type: sql_type = "varchar(255)"
            elif "double" in raw_type or "decimal" in raw_type: sql_type = "numeric(10,2)"
            elif "boolean" in raw_type: sql_type = "boolean"
            elif "date" in raw_type: sql_type = "date"
            elif "enum" in raw_type: sql_type = "varchar(50)"
            else: sql_type = "varchar(255)" # <-- CENÁRIO 4: Fallback seguro (Texto aceita tudo)
            # -----------------------------------------------------------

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
                
                # --- CORREÇÃO: CONSTRAINT MAIS CURTA E ÚNICA ---
                # Evita colisões e ultrapassar o limite de 63 caracteres da BD
                constraint_name = f"FK_{table_name}_{name}"
                # -----------------------------------------------
                
                # FIX: Instead of assuming {ref_table}_ID, we look up the actual PK in our map
                ref_pk = pk_map.get(ref_table, f"{ref_table}_ID")
                
                # --- CENÁRIO 6: Proteção contra apagamento suicida (Auto-relacionamentos) ---
                delete_rule = "restrict" # Padrão seguro
                if table_name == ref_table:
                    delete_rule = "restrict" # Força sempre restrict se a tabela aponta para si própria
                # ----------------------------------------------------------------------------
                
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
            sql_lines.append(f"   constraint PK_{table_name} primary key ({', '.join(unique_pks)})")
            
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