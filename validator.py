# ==============================================================================
# VALIDATOR.PY - Phase 0
# ==============================================================================

def validate_model(classes_dict, relationships_list):
    """
    Analyzes the extracted UML model and raises a ValueError on the first detected error.
    Ensures that only structurally sound models proceed to the rules engine and SQL generation.
    """
    
    # 1. Validate Unnamed Classes (Ghost Entities)
    for node_id, data in classes_dict.items():
        name = data.get('table_name', '').strip()
        if not name or name.upper().startswith('UNNAMED'):
            raise ValueError(
                f"Modeling Error: A class node (Internal ID: '{node_id}') is missing a name. "
                "In UML and Relational Databases, all entities/tables must have a valid identifier. "
                "Please assign a clear name to this class in your Signavio diagram."
            )

    # 2. Validate Duplicate Class Names (Naming Collisions)
    seen_classes = set()
    for node_id, data in classes_dict.items():
        name = data['table_name'].upper().strip()
        if name in seen_classes:
            raise ValueError(
                f"Modeling Error: The class name '{name}' is duplicated in the diagram. "
                "In a relational database schema, table names must be strictly unique globally. "
                f"Please rename one of the '{name}' classes to prevent SQL creation conflicts."
            )
        seen_classes.add(name)

    # 3. Validate Duplicate Attributes and Invalid Data Types
    valid_types = ['string', 'integer', 'int', 'double', 'decimal', 'boolean', 'date', 'enum']
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        seen_attrs = set()
        
        for col in data.get('columns', []):
            attr_name = col.get('name', '').strip().upper()
            if not attr_name:
                continue # Skip visually empty rows in Signavio attributes
            
            # Check for duplicated columns within the same class
            if attr_name in seen_attrs:
                raise ValueError(
                    f"Modeling Error: The class '{c_name}' contains duplicate attributes named '{attr_name}'. "
                    "SQL specifications do not allow multiple columns with the exact same name in a single table. "
                    "Please rename or delete the duplicate attribute."
                )
            seen_attrs.add(attr_name)
            
            # Check for unrecognized data types
            raw_type = str(col.get('type', '')).lower()
            if not any(v in raw_type for v in valid_types):
                raise ValueError(
                    f"Modeling Error: The attribute '{attr_name}' in class '{c_name}' has an unrecognized or missing data type ('{col.get('type')}'). "
                    "To map safely to SQL, please use standard UML/SQL data types such as String, Integer, Double, Boolean, or Date."
                )

    # 4. Validate Dangling Relationships (Missing Source or Target)
    for rel in relationships_list:
        src = rel.get('source')
        tgt = rel.get('target')
        rel_type = rel.get('type', 'Unknown Relationship')
        rel_id = rel.get('id', 'Unknown ID')
        
        # A valid relationship must connect two nodes
        if not src or not tgt:
            raise ValueError(
                f"Modeling Error: A relationship of type '{rel_type}' is dangling or incomplete. "
                "In UML, lines/associations must successfully connect two distinct elements. "
                "Please verify your diagram and ensure all connection lines are properly attached to classes at both ends."
            )

    # 5. Validate Isolated Classes (Must have at least 1 relationship)
    # Gather all node IDs that are involved in any relationship
    connected_nodes = set()
    for rel in relationships_list:
        connected_nodes.add(rel.get('source'))
        connected_nodes.add(rel.get('target'))
        
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        if node_id not in connected_nodes:
            raise ValueError(
                f"Modeling Error: The class '{c_name}' is completely isolated. "
                "In a relational model, an entity without any relationships (associations or generalizations) "
                "cannot receive or provide Foreign Keys, rendering it detached from the schema. "
                f"Please connect '{c_name}' to at least one other class."
            )

    # 6. Validate Circular Inheritance (A inherits from B, B inherits from A)
    # Build a dictionary to map who inherits from whom
    inheritance_map = {}
    for rel in relationships_list:
        if rel['type'] == 'Generalization':
            inheritance_map[rel['source']] = rel['target']
            
    # Trace the inheritance path for each class
    for start_node in inheritance_map:
        visited = set()
        current = start_node
        while current in inheritance_map:
            if current in visited:
                c_name = classes_dict[current]['table_name'].upper() if current in classes_dict else "Unknown"
                raise ValueError(
                    f"Modeling Error: Circular inheritance detected involving the class '{c_name}'. "
                    "According to Object-Oriented Programming (OOP) and UML principles, a class cannot inherit from itself, "
                    "either directly or indirectly, as it creates an infinite loop. Please break the generalization cycle."
                )
            visited.add(current)
            current = inheritance_map[current]
        # 7. Validate Empty Model
    if not classes_dict:
        raise ValueError(
            "Modeling Error: The uploaded XML file does not contain any valid UML classes. "
            "Please ensure you have drawn the classes correctly and exported the right Signavio diagram."
        )

    # 8. Validate SQL Reserved Keywords (Classes, Attributes, and Relationships)
    reserved_keywords = {
        'TABLE', 'SELECT', 'UPDATE', 'DELETE', 'INSERT', 'INTO', 'VALUES', 'FROM', 
        'WHERE', 'JOIN', 'ORDER', 'GROUP', 'BY', 'USER', 'INDEX', 'CREATE', 'ALTER', 'DROP', 'KEY', 'PRIMARY'
    }
    
    # 8.1 Check Classes and Attributes
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper().strip()
        if c_name in reserved_keywords:
            raise ValueError(
                f"Modeling Error: The class name '{c_name}' is a strictly reserved SQL keyword. "
                "Using it will cause syntax errors when executing the database script. "
                "Please choose a different, non-reserved name for this class."
            )
            
        for col in data.get('columns', []):
            attr_name = col.get('name', '').upper().strip()
            if attr_name in reserved_keywords:
                raise ValueError(
                    f"Modeling Error: The attribute '{attr_name}' in class '{c_name}' is a reserved SQL keyword. "
                    "Using it as a column name will crash the database execution. "
                    "Please rename this attribute to something else."
                )

    # 8.2 Check Relationships (Names and Roles)
    for rel in relationships_list:
        rel_name = rel.get('name', '').upper().strip()
        role_src = rel.get('role_source', '').upper().strip()
        role_tgt = rel.get('role_target', '').upper().strip()
        
        # Check the Relationship Name (used for Junction Tables)
        if rel_name in reserved_keywords:
            raise ValueError(
                f"Modeling Error: The relationship name '{rel_name}' is a reserved SQL keyword. "
                "Because this name might be used to generate a junction table, it will cause SQL syntax errors. "
                "Please rename this relationship."
            )
            
        # Check the Roles (used for Foreign Key columns)
        if role_src in reserved_keywords or role_tgt in reserved_keywords:
            bad_role = role_src if role_src in reserved_keywords else role_tgt
            raise ValueError(
                f"Modeling Error: The role name '{bad_role}' used in a relationship is a reserved SQL keyword. "
                "Since roles are used to name Foreign Key columns, this will cause database execution to fail. "
                "Please use a different role name."
            )

    # 9. Validate Ambiguous Multiple Relationships (Same Source & Target, No Roles)
    relationship_pairs = {}
    for rel in relationships_list:
        if rel['type'] not in ['Association', 'Aggregation', 'Composition']:
            continue
            
        src = rel.get('source')
        tgt = rel.get('target')
        # Sort to treat A->B and B->A as the same pair of entities
        pair = tuple(sorted([str(src), str(tgt)]))
        
        if pair not in relationship_pairs:
            relationship_pairs[pair] = []
        relationship_pairs[pair].append(rel)

    for pair, rels in relationship_pairs.items():
        if len(rels) > 1: # There are multiple lines between the exact same two classes
            for rel in rels:
                role_src = rel.get('role_source', '').strip()
                role_tgt = rel.get('role_target', '').strip()
                name = rel.get('name', '').strip()
                
                # If there are multiple relationships, at least one distinguishing name or role MUST exist
                if not role_src and not role_tgt and not name:
                    c1_name = classes_dict.get(pair[0], {}).get('table_name', 'Unknown')
                    c2_name = classes_dict.get(pair[1], {}).get('table_name', 'Unknown')
                    raise ValueError(
                        f"Modeling Error: There are multiple relationships between '{c1_name}' and '{c2_name}', "
                        "but one or more of these lines are missing a Role Name or Association Name. "
                        "To prevent database column collisions, you must specify Role Names (e.g., 'Home', 'Away') "
                        "when connecting the same two classes multiple times."
                    )

    # 10. Validate Bizarre/Invalid Cardinality Syntax
    import re # Adiciona este import no topo do validator.py, se preferires
    
    for rel in relationships_list:
        if rel['type'] in ['Association', 'Aggregation', 'Composition']:
            multi_src = rel.get('multiplicity_source', '').strip().upper()
            multi_tgt = rel.get('multiplicity_target', '').strip().upper()
            
            def is_valid_multiplicity(m):
                if not m: return True # Vazio é permitido (o Signavio assume omissões)
                
                # Limpa parênteses retos (ex: [1..*] passa a 1..*)
                m_clean = m.replace('[', '').replace(']', '').strip()
                
                # Regra 1: Valor único exato -> Apenas números, '*', 'N' ou 'M'
                # Ex: 1, 5, *, N, M
                if re.match(r'^(\d+|\*|[NM])$', m_clean):
                    return True
                    
                # Regra 2: Intervalo exato -> Número seguido de ".." seguido de Número, '*', 'N' ou 'M'
                # Ex: 0..1, 1..*, 5..10, 0..N
                if re.match(r'^\d+\.\.(\d+|\*|[NM])$', m_clean):
                    return True
                    
                return False

            if not is_valid_multiplicity(multi_src) or not is_valid_multiplicity(multi_tgt):
                 raise ValueError(
                    f"Modeling Error: Unrecognized multiplicity/cardinality format detected ('{multi_src}' or '{multi_tgt}'). "
                    "Please use standard UML notations. Valid examples: '1', '*', '0..1', '1..*', or exact ranges like '5..10'."
                )

    # If the function reaches this point, the model passed all strict validations.
    return True