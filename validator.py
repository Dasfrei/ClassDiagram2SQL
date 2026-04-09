# ==============================================================================
# VALIDATOR.PY - THE ULTIMATE GATEKEEPER
# ==============================================================================
import re

def validate_model(classes_dict, relationships_list):
    """
    Complete structural validation of the UML model before SQL generation.
    Returns a list of non-critical warnings (auto-corrected issues).
    Raises ValueError for critical modeling errors that cannot be auto-corrected.
    """
    warnings_list = []
    
    # 1. Validate Unnamed Classes (Ghost Entities)
    for node_id, data in classes_dict.items():
        name = data.get('table_name', '').strip()
        if not name or name.upper().startswith('UNNAMED'):
            raise ValueError(
                f"Modeling Error: A class is missing a name (Internal ID: '{node_id}'). "
                "All classes must have a valid name to become database tables."
            )

    # 2. Validate Duplicate Class Names (Naming Collisions)
    seen_classes = set()
    for node_id, data in classes_dict.items():
        name = data['table_name'].upper().strip()
        if name in seen_classes:
            raise ValueError(
                f"Modeling Error: The class name '{name}' is duplicated in the diagram. "
                "Database table names must be strictly unique."
            )
        seen_classes.add(name)

    # 3. Validate Data Types & Handle Missing Types (Soft Warning)
    valid_types = [
        # Strings & Text
        'string', 'varchar', 'char', 'nchar', 'nvarchar', 'text', 'tinytext', 'mediumtext', 'longtext', 'clob',
        # Integers
        'int', 'integer', 'tinyint', 'smallint', 'mediumint', 'bigint',
        # Decimals & Floating Point
        'double', 'decimal', 'numeric', 'float', 'real',
        # Logical
        'boolean', 'bool',
        # Date & Time
        'date', 'datetime', 'timestamp', 'time', 'year', 'interval',
        # Binary & Large Objects
        'blob', 'tinyblob', 'mediumblob', 'longblob', 'binary', 'varbinary',
        # Modern & Special
        'enum', 'set', 'json', 'uuid'
    ]
    
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        seen_attrs = set()
        
        for col in data.get('columns', []):
            attr_name = col.get('name', '').strip().upper()
            if not attr_name: continue
            
            # Check for duplicate attributes within the same class
            if attr_name in seen_attrs:
                raise ValueError(f"Modeling Error: Class '{c_name}' has a duplicate attribute named '{attr_name}'.")
            seen_attrs.add(attr_name)
            
            raw_type = str(col.get('type', '')).lower()
            
            # If the provided type is not in our allowed list, fallback to varchar(255) safely
            if not any(v in raw_type for v in valid_types):
                original_type = col.get('type', 'Missing/Empty')
                col['type'] = 'varchar(255)' # Automatic mutation for SQL safety
                warnings_list.append(
                    f"[Type Fallback] Attribute '{attr_name}' in class '{c_name}' has an unrecognized type '{original_type}'. "
                    "Auto-converted to 'varchar(255)' to ensure SQL compatibility."
                )

    # 4. Validate Dangling Relationships (Floating Lines)
    for rel in relationships_list:
        src = rel.get('source_id')
        tgt = rel.get('target_id')
        if not src or not tgt:
            raise ValueError(
                f"Modeling Error: A relationship line of type '{rel.get('type')}' is dangling. "
                "All relationship lines must be clearly connected to a class at both ends."
            )

    # 5. Validate Unsupported Relationship Types (Pedagogical & Signavio-specific)
    sql_supported_types = [
        'UndirectedAssociation', 
        'Aggregation', 
        'Composition', 
        'Generalization', 
        'Annotation Edge'
    ]

    for rel in relationships_list:
        rel_type = rel.get('type')
        if rel_type and rel_type not in sql_supported_types:
            raise ValueError(
                f"Modeling Error: The relationship type '{rel_type}' is not supported for SQL generation. "
                "If you want to create a standard connection (Foreign Key), please use 'Undirected Association'."
            )

    # 6. Validate Isolated Classes (The "Documento/Bibliografia" Rule)
    connected_nodes = set()
    for rel in relationships_list:
        connected_nodes.add(rel.get('source_id'))
        connected_nodes.add(rel.get('target_id'))
        
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        if node_id not in connected_nodes:
            raise ValueError(
                f"Modeling Error: Class '{c_name}' is completely isolated. "
                "A table without any relationships cannot participate in the relational database."
            )

    # 7. Validate Circular Inheritance
    inheritance_map = {rel['source_id']: rel['target_id'] for rel in relationships_list if rel['type'] == 'Generalization'}
    for start_node in inheritance_map:
        visited = set()
        current = start_node
        while current in inheritance_map:
            if current in visited:
                c_name = classes_dict.get(current, {}).get('table_name', 'Unknown')
                raise ValueError(
                    f"Modeling Error: Circular inheritance detected involving class '{c_name}'. "
                    "A class cannot inherit from itself or its descendants."
                )
            visited.add(current)
            current = inheritance_map[current]

    # 8. Validate Empty Model
    if not classes_dict:
        raise ValueError("Modeling Error: The diagram contains no valid UML classes.")

    # 9. Validate SQL Reserved Keywords
    reserved = {'TABLE', 'SELECT', 'UPDATE', 'DELETE', 'INSERT', 'INTO', 'USER', 'ORDER', 'GROUP', 'CREATE', 'INDEX', 'KEY'}
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        if c_name in reserved:
            raise ValueError(f"Modeling Error: The class name '{c_name}' is a reserved SQL keyword. Please rename it.")
            
        for col in data.get('columns', []):
            attr_name = col['name'].upper()
            if attr_name in reserved:
                raise ValueError(f"Modeling Error: Attribute '{attr_name}' in class '{c_name}' is a reserved SQL keyword. Please rename it.")

    # 10. Validate Ambiguous Multiple Relationships (Missing Roles)
    relationship_pairs = {}
    for rel in relationships_list:
        if rel['type'] in ['Association', 'UndirectedAssociation', 'Aggregation', 'Composition']:
            pair = tuple(sorted([str(rel['source_id']), str(rel['target_id'])]))
            if pair not in relationship_pairs: 
                relationship_pairs[pair] = []
            relationship_pairs[pair].append(rel)

    for pair, rels in relationship_pairs.items():
        if len(rels) > 1:
            for rel in rels:
                # If there are multiple lines between the same two classes, they MUST have names or roles
                if not rel.get('role_start') and not rel.get('role_end') and not rel.get('name'):
                    c1_name = classes_dict.get(pair[0], {}).get('table_name', 'Unknown')
                    c2_name = classes_dict.get(pair[1], {}).get('table_name', 'Unknown')
                    raise ValueError(
                        f"Modeling Error: There are multiple unlabeled relationships between '{c1_name}' and '{c2_name}'. "
                        "You must provide Role Names (e.g., 'Visitor', 'Home') to prevent database column collisions."
                    )

    # 11. Validate Cardinality Syntax (Regex check for *, 1, 0..1, 1..*, etc.)
    for rel in relationships_list:
        if rel['type'] in ['Association', 'UndirectedAssociation', 'Aggregation', 'Composition']:
            for m in [rel.get('cardinality_start', ''), rel.get('cardinality_end', '')]:
                if m and not re.match(r'^(\d+|\*|[NM]|(\d+\.\.(\d+|\*|[NM])))$', m.replace('[','').replace(']','').strip()):
                    src_name = classes_dict.get(rel['source_id'], {}).get('table_name', 'Unknown')
                    tgt_name = classes_dict.get(rel['target_id'], {}).get('table_name', 'Unknown')
                    raise ValueError(
                        f"Modeling Error: Invalid cardinality format '{m}' found on the relationship between '{src_name}' and '{tgt_name}'. "
                        "Please use standard formats like '1', '*', '0..1', or '1..*'."
                    )
    # 12. Warning: Check for significantly altered names (Slugify transparency)
    # This matches the slugify_name logic from parser_xml.py
    for node_id, data in classes_dict.items():
        original_name = data.get('raw_name', '') # Ensure parser_xml saves this
        clean_name = data['table_name']
        if original_name and original_name.upper() != clean_name:
            warnings_list.append(f"[Normalization] Class '{original_name}' was renamed to '{clean_name}' for SQL compatibility.")

    # 13. Warning: Check for Classes without attributes (Empty Tables)
    for node_id, data in classes_dict.items():
        # Subtracting 1 if an ID was already injected
        attrs = [c for c in data.get('columns', []) if not c.get('is_pk') and not c.get('is_fk')]
        if not attrs:
            warnings_list.append(f"[Empty Table] Class '{data['table_name']}' has no attributes. It will be created as a technical-only table.")

    # 14. Error: Check for Cardinalities on Generalization (Invalid UML)
    for rel in relationships_list:
        if rel['type'] == 'Generalization':
            if rel.get('cardinality_start') or rel.get('cardinality_end'):
                src_name = classes_dict.get(rel['source_id'], {}).get('table_name', 'Unknown')
                tgt_name = classes_dict.get(rel['target_id'], {}).get('table_name', 'Unknown')
                raise ValueError(
                    f"Modeling Error: Generalization (Inheritance) between '{src_name}' and '{tgt_name}' cannot have cardinalities. "
                    "Remove the numbers from the inheritance line."
                )
    return warnings_list