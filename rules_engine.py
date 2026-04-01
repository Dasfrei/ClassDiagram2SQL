# ==============================================================================
# RULES_ENGINE.PY
# ==============================================================================

def inject_foreign_key(classes_dict, target_id, referenced_id, role_name="", is_unique=False, is_pk=False, is_nullable=False):
    target_class = classes_dict.get(target_id)
    referenced_class = classes_dict.get(referenced_id)
    
    if not target_class or not referenced_class: return
    
    ref_name = referenced_class['table_name'].upper()
    
    # --- CORREÇÃO: NOMES DE CHAVES ESTRANGEIRAS LIMPOS ---
    fk_name = f"{role_name.upper()}_{ref_name}_ID" if role_name else f"{ref_name}_ID"
    # -----------------------------------------------------
    
    # Define a nulidade com base na cardinalidade mínima
    null_status = "null" if is_nullable else "not null"
    
    new_fk_column = {
        "name": fk_name,
        "type": f"integer {null_status}", 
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
    
    # 1. Resolver Nomes da Tabela e Colunas
    if source_id == target_id:
        # É UM AUTO-RELACIONAMENTO (Ex: PESSOA -> PESSOA)
        table_name = s_name
        
        # O Nome da Relação é obrigatório para não ficar com o nome da base
        clean_rel_name = rel_name.strip().replace(" ", "_").upper() if rel_name else "RELACOES"
        table_name = f"{table_name}_{clean_rel_name}"
        
        # Colunas e PKs exclusivas
        col1_name = role_start.strip().replace(" ", "_").upper() + "_ID" if role_start else f"{s_name}_ID_1"
        col2_name = role_end.strip().replace(" ", "_").upper() + "_ID" if role_end else f"{t_name}_ID_2"
        
    else:
        # É UMA RELAÇÃO NORMAL (Ex: PESSOA -> PROJETO)
        table_name = f"{s_name}_{t_name}"
        if rel_name:
            clean_rel_name = rel_name.strip().replace(" ", "_").upper()
            table_name = f"{table_name}_{clean_rel_name}"
            
        col1_name = f"{s_name}_ID"
        col2_name = f"{t_name}_ID"

    # 3. Criar uma chave ÚNICA para o dicionário
    new_table_id = f"junction_{table_name}"
    
    # 4. Injetar a nova tabela no dicionário
    classes_dict[new_table_id] = {
        "table_name": table_name,
        "columns": [
            {
                "name": col1_name,
                "type": "integer not null",
                "is_fk": True,
                "references_table": source_class['table_name'],
                "references_pk": f"{s_name}_ID",
                "is_pk": True
            },
            {
                "name": col2_name,
                "type": "integer not null",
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
    
    # Add Parent IDs to the Associative Class (Inscrição) as FK/PKs
    assoc_class['columns'].append({
        "name": f"{s_name}_ID",
        "type": "integer not null",
        "is_fk": True,
        "references_table": source_class['table_name'],
        "references_pk": f"{s_name}_ID",
        "is_pk": True
    })
    
    assoc_class['columns'].append({
        "name": f"{t_name}_ID",
        "type": "integer not null",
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
        
        # CENÁRIO 1: Evitar Tabelas com o mesmo nome globalmente
        t_name = base_t_name
        counter = 2
        while t_name in used_table_names:
            t_name = f"{base_t_name}_{counter}"
            counter += 1
            
        used_table_names.add(t_name)
        data['table_name'] = t_name # Atualiza permanentemente no dicionário
        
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