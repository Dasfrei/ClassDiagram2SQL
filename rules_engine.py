# ==============================================================================
# RULES_ENGINE.PY
# ==============================================================================

def _get_pk_type(class_data):
    """
    Helper function that finds the exact data type of a table's Primary Key.
    Ensures that Foreign Keys inherit the same data type (e.g., integer, varchar(50)).
    """
    for col in class_data.get('columns', []):
        if col.get('is_pk'):
            # Gets the type and cleans up possible constraints already attached to it
            raw_type = str(col.get('type', 'integer')).lower()
            clean_type = raw_type.replace(' primary key', '').replace(' not null', '').replace(' null', '').strip()
            return clean_type
    return "integer" # Safety fallback

def inject_foreign_key(classes_dict, target_id, referenced_id, role_name="", is_unique=False, is_pk=False, is_nullable=False):
    target_class = classes_dict.get(target_id)
    referenced_class = classes_dict.get(referenced_id)
    
    if not target_class or not referenced_class: return
    
    ref_name = referenced_class['table_name'].upper()
    target_name = target_class['table_name'].upper()
    
    # --- NEW NAMING LOGIC: fk_sourcecolumnname_targettable_columnname ---
    source_column_name = f"{ref_name}_ID"
    target_table = target_name
    column_base_name = f"{role_name.upper()}_{ref_name}_ID" if role_name else f"{ref_name}_ID"
    
    fk_name = f"FK_{source_column_name}_{target_table}_{column_base_name}"
    # --------------------------------------------------------------------
    
    # Define nullability based on minimum cardinality
    null_status = "null" if is_nullable else "not null"
    
    # Fetch the original data type of the referenced PK
    pk_type = _get_pk_type(referenced_class)
    
    new_fk_column = {
        "name": fk_name,
        "type": f"{pk_type} {null_status}", 
        "is_fk": True,
        "references_table": referenced_class['table_name'],
        "references_pk": f"{ref_name}_ID",
        "is_unique": is_unique,
        "is_pk": is_pk 
    }
    
    target_class['columns'].append(new_fk_column)

def create_junction_table(classes_dict, source_id, target_id, rel_name=None, role_start="", role_end=""):
    """Creates a standard associative junction table for N:M relationships, handling self-relationships."""
    source_class = classes_dict.get(source_id)
    target_class = classes_dict.get(target_id)
    
    if not source_class or not target_class: return
    
    s_name = source_class['table_name'].upper()
    t_name = target_class['table_name'].upper()
    
    # Extract PK types from both tables
    s_pk_type = _get_pk_type(source_class)
    t_pk_type = _get_pk_type(target_class)
    
    # 1. Resolve Table and Base Column Names
    if source_id == target_id:
        # IT'S A SELF-RELATIONSHIP (E.g., PERSON -> PERSON)
        table_name = s_name
        clean_rel_name = rel_name.strip().replace(" ", "_").upper() if rel_name else "RELACOES"
        table_name = f"{table_name}_{clean_rel_name}"
        col1_base_name = role_start.strip().replace(" ", "_").upper() + "_ID" if role_start else f"{s_name}_ID_1"
        col2_base_name = role_end.strip().replace(" ", "_").upper() + "_ID" if role_end else f"{t_name}_ID_2"
    else:
        # IT'S A NORMAL RELATIONSHIP (E.g., PERSON -> PROJECT)
        table_name = f"{s_name}_{t_name}"
        if rel_name:
            clean_rel_name = rel_name.strip().replace(" ", "_").upper()
            table_name = f"{table_name}_{clean_rel_name}"
            
        col1_base_name = f"{s_name}_ID"
        col2_base_name = f"{t_name}_ID"

    # --- NEW NAMING LOGIC APPLIED TO JUNCTIONS ---
    fk_name_1 = f"FK_{s_name}_ID_{table_name}_{col1_base_name}"
    fk_name_2 = f"FK_{t_name}_ID_{table_name}_{col2_base_name}"
    # ---------------------------------------------

    # 3. Create a UNIQUE key for the dictionary
    new_table_id = f"junction_{table_name}"
    
    # 4. Inject the new table into the dictionary
    classes_dict[new_table_id] = {
        "table_name": table_name,
        "columns": [
            {
                "name": fk_name_1,
                "type": f"{s_pk_type} not null", # Dynamically Injected Type
                "is_fk": True,
                "references_table": source_class['table_name'],
                "references_pk": f"{s_name}_ID",
                "is_pk": True
            },
            {
                "name": fk_name_2,
                "type": f"{t_pk_type} not null", # Dynamically Injected Type
                "is_fk": True,
                "references_table": target_class['table_name'],
                "references_pk": f"{t_name}_ID",
                "is_pk": True
            }
        ]
    }

def transform_to_associative_table(classes_dict, source_id, target_id, assoc_class_id):
    """Transforms an existing class into an Associative Junction Table."""
    source_class = classes_dict.get(source_id)
    target_class = classes_dict.get(target_id)
    assoc_class = classes_dict.get(assoc_class_id)
    
    if not all([source_class, target_class, assoc_class]): return
    
    s_name = source_class['table_name'].upper()
    t_name = target_class['table_name'].upper()
    target_table = assoc_class['table_name'].upper()
    
    # Extract PK types from both tables
    s_pk_type = _get_pk_type(source_class)
    t_pk_type = _get_pk_type(target_class)
    
    # --- NEW NAMING LOGIC APPLIED TO ASSOCIATIVE CLASSES ---
    fk_name_1 = f"FK_{s_name}_ID_{target_table}_{s_name}_ID"
    fk_name_2 = f"FK_{t_name}_ID_{target_table}_{t_name}_ID"
    # -------------------------------------------------------
    
    # Add Parent IDs to the Associative Class (e.g., Enrollment) as FK/PKs
    assoc_class['columns'].append({
        "name": fk_name_1,
        "type": f"{s_pk_type} not null", # Dynamically Injected Type
        "is_fk": True,
        "references_table": source_class['table_name'],
        "references_pk": f"{s_name}_ID",
        "is_pk": True
    })
    
    assoc_class['columns'].append({
        "name": fk_name_2,
        "type": f"{t_pk_type} not null", # Dynamically Injected Type
        "is_fk": True,
        "references_table": target_class['table_name'],
        "references_pk": f"{t_name}_ID",
        "is_pk": True
    })
    
    # Disable the original ID of the associative class to prioritize the Composite Key
    for col in assoc_class['columns']:
        if col['name'] == f"{assoc_class['table_name'].upper()}_ID":
            col['is_pk'] = False

def apply_relational_rules(classes_dict, relationships_list):
    """
    Main logic to transform the conceptual UML model into a Relational Model.
    Phases:
    1. Pre-scan for Inheritance: Identify children to manage PK naming.
    2. Phase A: ID Standardization (Avoids duplicate PKs in subclasses).
    3. Phase B: Recursive Attribute Optimization (Removes shadowed columns in lineage).
    4. Phase C: Associative Class Mapping (N:M with attributes).
    5. Phase C.5: Conflict Radar (Counts relationships between same pairs).
    6. Phase D: Relationship Processing (1:1, 1:N, N:M, Generalization).
    """
    
    # --- PRE-SCAN: Identify subclasses (Generalization children) ---
    subclasses_ids = set()
    parent_map = {} # Maps {child_id: parent_id}
    
    for rel in relationships_list:
        if rel['type'] == 'Generalization':
            subclasses_ids.add(rel['target_id'])
            parent_map[rel['target_id']] = rel['source_id']

    # --- PHASE A: ID Standardization & Name Collisions ---
    used_table_names = set()
    
    for node_id, data in classes_dict.items():
        base_t_name = data['table_name'].upper()
        
        # SCENARIO 1: Avoid Tables with the same name globally
        t_name = base_t_name
        counter = 2
        while t_name in used_table_names:
            t_name = f"{base_t_name}_{counter}"
            counter += 1
            
        used_table_names.add(t_name)
        data['table_name'] = t_name # Update permanently in the dictionary
        
        is_subclass = node_id in subclasses_ids
        
        for col in data['columns']:
            if col['name'].lower().startswith('id') or col['name'].lower() == 'id':
                if is_subclass:
                    col['is_pk'] = False
                    print(f"[RULES] Manual ID in subclass {t_name} downgraded to regular column.")
                else:
                    col['name'] = f"{t_name}_ID"
                    col['is_pk'] = True

    # --- PHASE B: Recursive Attribute Optimization ---
    for child_id in subclasses_ids:
        child_class = classes_dict.get(child_id)
        if not child_class:
            continue

        def get_all_ancestor_columns(curr_id):
            all_ancestor_cols = set()
            visited = set()
            p_id = parent_map.get(curr_id)
            
            while p_id:
                if p_id in visited:
                    print(f"[ERROR] Circular inheritance detected at node {p_id}! Breaking loop.")
                    break
                visited.add(p_id)
                parent_data = classes_dict.get(p_id)
                if parent_data:
                    for c in parent_data['columns']:
                        all_ancestor_cols.add(c['name'].upper())
                p_id = parent_map.get(p_id)
            return all_ancestor_cols

        ancestor_attribute_names = get_all_ancestor_columns(child_id)
        
        new_columns = []
        for col in child_class['columns']:
            is_redundant = col['name'].upper() in ancestor_attribute_names
            is_structural = col.get('is_pk') or col.get('is_fk')

            if is_redundant and not is_structural:
                print(f"[OPTIMIZATION] Removed shadowed attribute '{col['name']}' from {child_class['table_name']}")
                continue
            new_columns.append(col)
        
        child_class['columns'] = new_columns

    # --- PHASE C: Pre-scan for Associative Classes ---
    associative_map = {}
    for rel in relationships_list:
        if rel['type'] == 'Annotation Edge':
            associative_map[rel['source_id']] = rel['target_id']

    # --- PHASE C.5: Conflict Radar (Pre-scan for ALL pairs) ---
    pair_counts = {}
    valid_rel_types = ['UndirectedAssociation', 'Aggregation', 'Composition']
    
    for rel in relationships_list:
        if rel['type'] in valid_rel_types:
            pair = tuple(sorted([rel['source_id'], rel['target_id']]))
            pair_counts[pair] = pair_counts.get(pair, 0) + 1

    # --- PHASE D: Relationship Processing ---
    for rel in relationships_list:
        rel_type = rel['type']
        if rel_type not in valid_rel_types and rel_type != 'Generalization':
            continue 

        c_start = rel.get('cardinality_start', '')
        c_end = rel.get('cardinality_end', '')
        
        # 1. Generalization (Inheritance)
        if rel_type == 'Generalization':
            inject_foreign_key(classes_dict, rel['target_id'], rel['source_id'], is_pk=True)
            
        # 2. Associations, Aggregations, and Compositions
        elif rel_type in valid_rel_types:
            pair = tuple(sorted([rel['source_id'], rel['target_id']]))
            is_conflict = pair_counts.get(pair, 0) > 1
            rel_name = rel.get('name', '').strip().replace(" ", "_")
            
            # SCENARIO: N:M
            if c_start == '*' and c_end == '*':
                assoc_class_id = associative_map.get(rel.get('edge_id'))
                if assoc_class_id:
                    transform_to_associative_table(classes_dict, rel['source_id'], rel['target_id'], assoc_class_id)
                else:
                    r_start = rel.get('role_start', '')
                    r_end = rel.get('role_end', '')
                    create_junction_table(classes_dict, rel['source_id'], rel['target_id'], rel_name, r_start, r_end)
            
            # SCENARIO: 1:1
            elif c_start in ['1', '0..1'] and c_end in ['1', '0..1']:
                is_nullable = c_start.startswith('0')
                role = rel_name if (is_conflict and rel_name) else rel.get('role_end', '')
                inject_foreign_key(classes_dict, rel['target_id'], rel['source_id'], role, is_unique=True, is_nullable=is_nullable)
            
            # SCENARIO: 1:N
            elif c_start in ['1', '0..1', ''] and c_end == '*':
                is_nullable = c_start.startswith('0')
                role = rel_name if (is_conflict and rel_name) else rel.get('role_end', '')
                inject_foreign_key(classes_dict, rel['target_id'], rel['source_id'], role, is_nullable=is_nullable)
            
            # SCENARIO: N:1
            elif c_start == '*' and c_end in ['1', '0..1', '']:
                is_nullable = c_end.startswith('0')
                role = rel_name if (is_conflict and rel_name) else rel.get('role_start', '')
                inject_foreign_key(classes_dict, rel['source_id'], rel['target_id'], role, is_nullable=is_nullable)
                
    return classes_dict