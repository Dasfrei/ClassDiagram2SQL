# ==============================================================================
# VALIDATOR.PY - THE ULTIMATE GATEKEEPER (11 BLOCKS)
# ==============================================================================
import re

def validate_model(classes_dict, relationships_list):
    """
    Complete structural validation of the UML model before SQL generation.
    Returns a list of non-critical warnings.
    """
    warnings_list = []
    
    # 1. Validate Unnamed Classes (Ghost Entities)
    for node_id, data in classes_dict.items():
        name = data.get('table_name', '').strip()
        if not name or name.upper().startswith('UNNAMED'):
            raise ValueError(
                f"Modeling Error: A class node (Internal ID: '{node_id}') is missing a name. "
                "In UML and Databases, all entities must have a valid identifier."
            )

    # 2. Validate Duplicate Class Names (Naming Collisions)
    seen_classes = set()
    for node_id, data in classes_dict.items():
        name = data['table_name'].upper().strip()
        if name in seen_classes:
            raise ValueError(
                f"Modeling Error: The class name '{name}' is duplicated. "
                "Database table names must be strictly unique globally."
            )
        seen_classes.add(name)

    # 3. Validate Data Types & Handle Missing Types (Soft Warning)
    # UPDATED: Added 'text', 'timestamp', 'time', and 'float' to prevent false-positive warnings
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
            
            if attr_name in seen_attrs:
                raise ValueError(f"Modeling Error: Table '{c_name}' has duplicate attribute '{attr_name}'.")
            seen_attrs.add(attr_name)
            
            raw_type = str(col.get('type', '')).lower()
            
            # If the provided type is not in our allowed list, fallback to varchar(255)
            if not any(v in raw_type for v in valid_types):
                original_type = col.get('type', 'Missing/Empty')
                col['type'] = 'varchar(255)' # Automatic mutation for SQL safety
                warnings_list.append(
                    f"[Type Fallback] In Table '{c_name}', the attribute '{attr_name}' had an unrecognized type ('{original_type}'). "
                    "Justification: System auto-converted to 'varchar(255)' to ensure SQL compatibility."
                )

    # 4. Validate Dangling Relationships (Floating Lines)
    for rel in relationships_list:
        src = rel.get('source_id')
        tgt = rel.get('target_id')
        if not src or not tgt:
            raise ValueError(
                f"Modeling Error: A relationship of type '{rel.get('type')}' is dangling. "
                "All lines must be attached to classes at both ends."
            )

    # 5. Validate Unsupported Relationship Types (Pedagogical & Signavio-specific)
    # We refined this list based on actual SAP Signavio UML Stencil types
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
            supported_str = ", ".join([f"'{t}'" for t in sql_supported_types])
            
            raise ValueError(
                f"Modeling Error: The relationship type '{rel_type}' is not supported for SQL generation. "
                f"Currently, the engine only supports the following structural links: {supported_str}. "
                f"\n\nNote: SAP Signavio does not have a specific 'Association Class' connector. "
                "You must use an 'Annotation Edge' to link an association line to its attribute class. "
                f"\n\nAction: Please replace '{rel_type}' with 'Undirected Association' "
                "if you intended to create a standard Foreign Key relationship."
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
                f"Modeling Error: The class '{c_name}' is completely isolated. "
                "A table without any relationships cannot participate in the schema (no Foreign Keys)."
            )

    # 7. Validate Circular Inheritance
    inheritance_map = {rel['source_id']: rel['target_id'] for rel in relationships_list if rel['type'] == 'Generalization'}
    for start_node in inheritance_map:
        visited = set()
        current = start_node
        while current in inheritance_map:
            if current in visited:
                raise ValueError("Modeling Error: Circular inheritance detected. A class cannot inherit from itself.")
            visited.add(current)
            current = inheritance_map[current]

    # 8. Validate Empty Model
    if not classes_dict:
        raise ValueError("Modeling Error: The diagram contains no valid UML classes.")

    # 9. Validate SQL Reserved Keywords
    reserved = {'TABLE', 'SELECT', 'UPDATE', 'DELETE', 'INSERT', 'INTO', 'USER', 'ORDER', 'GROUP', 'CREATE', 'INDEX', 'KEY'}
    for node_id, data in classes_dict.items():
        if data['table_name'].upper() in reserved:
            raise ValueError(f"Modeling Error: '{data['table_name']}' is a reserved SQL keyword.")
        for col in data.get('columns', []):
            if col['name'].upper() in reserved:
                raise ValueError(f"Modeling Error: Attribute '{col['name']}' in '{data['table_name']}' is a reserved SQL keyword.")

    # 10. Validate Ambiguous Multiple Relationships (Missing Roles)
    relationship_pairs = {}
    for rel in relationships_list:
        if rel['type'] in ['Association', 'UndirectedAssociation', 'Aggregation', 'Composition']:
            pair = tuple(sorted([str(rel['source_id']), str(rel['target_id'])]))
            if pair not in relationship_pairs: relationship_pairs[pair] = []
            relationship_pairs[pair].append(rel)

    for pair, rels in relationship_pairs.items():
        if len(rels) > 1:
            for rel in rels:
                if not rel.get('role_start') and not rel.get('role_end') and not rel.get('name'):
                    raise ValueError("Modeling Error: Multiple relationships between same classes require Role Names to prevent column collisions.")

    # 11. Validate Cardinality Syntax (Regex)
    for rel in relationships_list:
        if rel['type'] in ['Association', 'UndirectedAssociation', 'Aggregation', 'Composition']:
            for m in [rel.get('cardinality_start', ''), rel.get('cardinality_end', '')]:
                if m and not re.match(r'^(\d+|\*|[NM]|(\d+\.\.(\d+|\*|[NM])))$', m.replace('[','').replace(']','').strip()):
                    raise ValueError(f"Modeling Error: Invalid cardinality format '{m}'. Use '1', '*', '0..1', '1..*', etc.")

    return warnings_list