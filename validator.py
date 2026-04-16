# ==============================================================================
# VALIDATOR.PY - THE ULTIMATE GATEKEEPER & MESSAGE CATALOG
# ==============================================================================
import re

class Msg:
    """ Centralized Message Registry for all Errors and Warnings in the system """
    
    # ------------------ CRITICAL ERRORS (Halt Execution) ------------------
    ERR_EMPTY_MODEL = "Modeling Error: No UML classes found in the diagram."
    ERR_UNNAMED_CLASS = "Modeling Error: Class (ID: {id}) has no name. Every class needs a name."
    ERR_DUPLICATE_CLASS = "Modeling Error: The class name '{name}' is used more than once."
    ERR_RESERVED_CLASS = "Modeling Error: '{name}' is a reserved SQL keyword. Please rename this class."
    ERR_RESERVED_ATTR = "Modeling Error: Attribute '{attr}' in class '{name}' is a reserved SQL keyword. Please rename it."
    ERR_DUPLICATE_ATTR = "Modeling Error: Class '{name}' has two attributes named '{attr}'."
    ERR_MISSING_CARD = (
        "Modeling Error: The relationship between '{src}' and '{tgt}' has no multiplicity defined.\n"
        "-> Solution: Please specify the cardinalities (e.g., '1', '*', '0..1') at both ends of the relationship in your modeling tool."
    
    )
    ERR_SWAPPED_FIELDS = (
        "Modeling Error: Swapped Role and Cardinality fields detected between '{src}' and '{tgt}'.\n"
        "-> Solution: Please ensure cardinalities (e.g., '1', '*') are placed in the Cardinality fields and role names are in the Role fields in your modeling tool."
    )
    # Updated with Edge ID for better traceability
    ERR_DANGLING_REL = "Modeling Error: A '{rel_type}' line (ID: {edge_id}) is floating and not connected to a class at both ends."
    
    # Multi-line formatted messages with universal tool language
    ERR_UNSUPPORTED_REL = (
        "Modeling Error: Unsupported relationship '{rel_type}' found between '{src}' and '{tgt}'.\n"
        "-> Solution: Use 'Undirected Association' instead.\n"
        "-> Tip: If you already deleted this, make sure it was removed from the underlying model tree/explorer, not just erased from the visual canvas."
    )
    ERR_CARD_INHERITANCE = "Modeling Error: Inheritance between '{src}' and '{tgt}' cannot have numbers/cardinalities."
    ERR_CARD_SYNTAX = "Modeling Error: Invalid cardinality '{card}' between '{src}' and '{tgt}'. Use '1', '*', '0..1', etc."
    ERR_ISOLATED_CLASS = "Modeling Error: Class '{name}' is isolated. It must be connected to another class."
    ERR_CIRCULAR_INHERIT = "Modeling Error: Circular inheritance detected in class '{name}'."
    
    # Multi-line formatted message for ambiguous relationships
    ERR_AMBIGUOUS_REL = (
        "Modeling Error: Multiple lines between '{c1}' and '{c2}' need Role Names to stay unique.\n"
        "-> Tip: If you meant to delete the extra lines, ensure you removed them from the project's data tree/explorer, not just the visual canvas."
    )

    # ------------------ WARNINGS (Engine Interventions) -----------------------
    # Naming and Type fallbacks
    WARN_NORMALIZATION = "[Class Renamed] Class '{raw}' was cleaned to '{clean}' for SQL safety."
    WARN_EMPTY_TABLE = "[Empty Class] Class '{name}' has no attributes. Only an ID will be generated."
    WARN_TYPE_FALLBACK = "[Type Replaced] Attribute '{attr}' in '{name}' has an unknown type '{orig}'. Using 'varchar(255)'."
    
    # Warnings triggered by other modules (Parser, Rules Engine, SQL Gen)
    WARN_INTERFACE = "[Skipped Interface] The class '{name}' was ignored because it is marked as an Interface."
    WARN_COLLISION = "[Column Renamed] Multiple relationships in '{table}'. Column renamed to '{col}' to prevent collision."
    WARN_JUNCTION = "[Table Added] Created intermediate table '{table}' to resolve a Many-to-Many (*..*) relationship."
    WARN_INJECTED_PK = "[PK Added] Table '{table}' lacked a Primary Key. The system injected '{pk}'."
    
    # Advanced structural interventions
    WARN_TRUNCATION = "[Name Shortened] The constraint '{original}' exceeded database limits (63 chars). It was safely hashed to '{hashed}'."
    WARN_SELF_REF = "[Recursive FK] Detected a self-referencing relationship on table '{table}'. Foreign keys were adapted automatically."
    WARN_ID_HEURISTIC = "[PK Detected] Column '{col}' in '{table}' was marked as Primary Key by naming convention (id* prefix). To make this explicit and suppress this warning, set the attribute type to e.g. 'integer pk' in your modeling tool."
    
    # ------------------ INFO MESSAGES -----------------------
    # Inform the user how many distinct models or packages were merged and list the classes
    INFO_MODEL_MERGE = "[Merge] Successfully processed {pkg_count} package(s) ({pkg_names}) unifying {cls_count} classes: {cls_names}."


def validate_model(classes_dict, relationships_list):
    """ Performs a full audit of the UML model using the Centralized Message Catalog. """
    warnings_list = []
    
    if not classes_dict: raise ValueError(Msg.ERR_EMPTY_MODEL)

    seen_classes = set()
    
    # --------------------------------------------------------------------------
    # 1. CLASS & ATTRIBUTE VALIDATION
    # --------------------------------------------------------------------------
    for node_id, data in classes_dict.items():
        name = data.get('table_name', '').strip()
        
        # Check for unnamed classes
        if not name or name.upper().startswith('UNNAMED'):
            raise ValueError(Msg.ERR_UNNAMED_CLASS.format(id=node_id))

        # Check for duplicate class names
        if name.upper() in seen_classes:
            raise ValueError(Msg.ERR_DUPLICATE_CLASS.format(name=name))
        seen_classes.add(name.upper())

        # Check for reserved SQL keywords in class names
        reserved = {'TABLE', 'SELECT', 'UPDATE', 'DELETE', 'INSERT', 'USER', 'ORDER', 'GROUP', 'CREATE'}
        if name.upper() in reserved:
            raise ValueError(Msg.ERR_RESERVED_CLASS.format(name=name))

        # Detect silent renames (Normalization)
        raw_name = data.get('raw_name', '')
        if raw_name and raw_name.upper() != name:
            warnings_list.append(Msg.WARN_NORMALIZATION.format(raw=raw_name, clean=name))

    # Supported SQL data types
    valid_types = [
        'string', 'varchar', 'nvarchar', 'char', 'text', 'clob', 
        'int', 'integer', 'tinyint', 'smallint', 'mediumint', 'bigint', 
        'decimal', 'numeric', 'double', 'real', 'float', 
        'boolean', 'bool', 
        'date', 'time', 'datetime', 'timestamp', 'year', 
        'blob', 'binary', 'varbinary', 'json', 'uuid', 'enum'
    ]

    # Association class targets are empty by design — the rules engine injects
    # their FK/PK columns later via transform_to_associative_table.
    # Suppress WARN_EMPTY_TABLE for these to avoid a misleading false positive.
    assoc_class_targets = {
        rel['target_id']
        for rel in relationships_list
        if rel['type'] == 'Annotation Edge'
    }
    
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        seen_attrs = set()
        
        user_attrs = data.get('columns', [])
        if not user_attrs and node_id not in assoc_class_targets:
            warnings_list.append(Msg.WARN_EMPTY_TABLE.format(name=c_name))

        for col in data.get('columns', []):
            attr_name = col.get('name', '').strip().upper()
            if not attr_name: continue
            
            # Check for duplicate attributes within the same class
            if attr_name in seen_attrs:
                raise ValueError(Msg.ERR_DUPLICATE_ATTR.format(name=c_name, attr=attr_name))
            seen_attrs.add(attr_name)

            # Check for reserved SQL keywords in attribute names
            if attr_name in reserved:
                raise ValueError(Msg.ERR_RESERVED_ATTR.format(attr=attr_name, name=c_name))

            # ------------------------------------------------------------------
            # EXPLICIT PK ANNOTATION: detect 'pk' keyword in the type string.
            # Runs before the type validation so 'integer pk' is not flagged.
            # Accepts: 'integer pk', 'bigint pk', 'pk', '(pk)', 'INTEGER PK', etc.
            # Strips the 'pk' marker and sets is_pk=True on the column dict.
            # ------------------------------------------------------------------
            raw_type_for_pk = str(col.get('type', ''))
            if re.search(r'\bpk\b', raw_type_for_pk, re.IGNORECASE):
                col['is_pk'] = True
                cleaned = re.sub(r'\bpk\b', '', raw_type_for_pk, flags=re.IGNORECASE)
                cleaned = cleaned.strip(' ()')
                col['type'] = cleaned if cleaned.strip() else 'integer'

            # Validate data types and fallback to varchar if unknown
            raw_type = str(col.get('type', '')).lower()
            if not any(v in raw_type for v in valid_types):
                original = col.get('type', 'None')
                col['type'] = 'varchar(255)'
                warnings_list.append(Msg.WARN_TYPE_FALLBACK.format(attr=attr_name, name=c_name, orig=original))

    # --------------------------------------------------------------------------
    # 2. RELATIONSHIP VALIDATION
    # --------------------------------------------------------------------------
    sql_supported = ['UndirectedAssociation', 'Aggregation', 'Composition', 'Generalization', 'Annotation Edge']
    connected_nodes = set()
    
    for rel in relationships_list:
        rel_type = rel.get('type')
        src_id = rel.get('source_id')
        tgt_id = rel.get('target_id')
        src_name = classes_dict.get(src_id, {}).get('table_name', 'Unknown')
        tgt_name = classes_dict.get(tgt_id, {}).get('table_name', 'Unknown')

        # Prevent dangling relationships (not connected at both ends)
        if not src_id or not tgt_id:
            raise ValueError(Msg.ERR_DANGLING_REL.format(
                rel_type=rel_type, 
                edge_id=rel.get('edge_id', 'Unknown')
            ))
        
        connected_nodes.add(src_id)
        connected_nodes.add(tgt_id)

        # Block unsupported relationships (like Dependencies or Realizations)
        if rel_type not in sql_supported:
            raise ValueError(Msg.ERR_UNSUPPORTED_REL.format(
                rel_type=rel_type, 
                src=src_name, 
                tgt=tgt_name
            ))

        # ----------------------------------------------------------------------
        # STRICT MULTIPLICITY CHECK: Block execution if cardinalities are missing
        # ----------------------------------------------------------------------
        # ----------------------------------------------------------------------
        # STRICT MULTIPLICITY CHECK: Block execution if cardinalities are missing
        # ----------------------------------------------------------------------
        if rel_type in ['UndirectedAssociation', 'Aggregation', 'Composition']:
            c_start = str(rel.get('cardinality_start', '')).strip()
            c_end = str(rel.get('cardinality_end', '')).strip()
            r_start = str(rel.get('role_start', '')).strip() # <--- Extrai os roles
            r_end = str(rel.get('role_end', '')).strip()     # <--- Extrai os roles
            
            # If both ends are completely empty, halt execution!
            if not c_start and not c_end:
                raise ValueError(Msg.ERR_MISSING_CARD.format(src=src_name, tgt=tgt_name))
                
            # ------------------------------------------------------------------
            # Swapped Fields Detection with Class Names for Better Error Messages
            # ------------------------------------------------------------------
            valid_cards = ['*', '1', '0..1', '1..*', '0..*', 'n', 'm']
            
            # If the Role has a cardinality symbol and the Cardinality doesn't, they're swapped!
            if (r_start.lower() in valid_cards and c_start.lower() not in valid_cards) or \
               (r_end.lower() in valid_cards and c_end.lower() not in valid_cards):
                raise ValueError(Msg.ERR_SWAPPED_FIELDS.format(src=src_name, tgt=tgt_name))

        # Prevent Generalizations from having numerical cardinalities
        if rel_type == 'Generalization' and (rel.get('cardinality_start') or rel.get('cardinality_end')):
            raise ValueError(Msg.ERR_CARD_INHERITANCE.format(src=src_name, tgt=tgt_name))

        # Validate cardinality syntax (e.g., '1', '*', '0..1')
        for m in [rel.get('cardinality_start', ''), rel.get('cardinality_end', '')]:
            if m and not re.match(r'^(\d+|\*|[NM]|(\d+\.\.(\d+|\*|[NM])))$', m.replace('[','').replace(']','').strip()):
                raise ValueError(Msg.ERR_CARD_SYNTAX.format(card=m, src=src_name, tgt=tgt_name))

    # --------------------------------------------------------------------------
    # 3. STRUCTURAL INTEGRITY VALIDATION
    # --------------------------------------------------------------------------
    
    # Check for isolated classes (not connected to anything)
    for node_id, data in classes_dict.items():
        if node_id not in connected_nodes:
            raise ValueError(Msg.ERR_ISOLATED_CLASS.format(name=data['table_name']))

    # Detect circular inheritance (A -> B -> A)
    inheritance_map = {rel['source_id']: rel['target_id'] for rel in relationships_list if rel['type'] == 'Generalization'}
    for start_node in inheritance_map:
        visited = set()
        curr = start_node
        while curr in inheritance_map:
            if curr in visited:
                name = classes_dict.get(curr, {}).get('table_name', 'Unknown')
                raise ValueError(Msg.ERR_CIRCULAR_INHERIT.format(name=name))
            visited.add(curr)
            curr = inheritance_map[curr]

    # Detect ambiguous parallel relationships (Multiple lines between same classes without roles)
    pair_counts = {}
    for rel in relationships_list:
        if rel['type'] in ['UndirectedAssociation', 'Aggregation', 'Composition']:
            pair = tuple(sorted([str(rel['source_id']), str(rel['target_id'])]))
            pair_counts[pair] = pair_counts.get(pair, 0) + 1

    for pair, count in pair_counts.items():
        if count > 1:
            c1 = classes_dict.get(pair[0], {}).get('table_name', 'Unknown')
            c2 = classes_dict.get(pair[1], {}).get('table_name', 'Unknown')
            for rel in [r for r in relationships_list if tuple(sorted([r['source_id'], r['target_id']])) == pair]:
                if not rel.get('role_start') and not rel.get('role_end') and not rel.get('name'):
                    raise ValueError(Msg.ERR_AMBIGUOUS_REL.format(c1=c1, c2=c2))

    return warnings_list