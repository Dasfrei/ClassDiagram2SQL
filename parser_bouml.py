# ==============================================================================
# PARSER_BOUML.PY - Phase 1: The Reader (BOUML / XMI 2.x Edition)
# ==============================================================================
import xml.etree.ElementTree as ET
import unicodedata
import re
import validator
from validator import Msg




def slugify_name(text):
    """Remove accents, spaces and special characters, returning pure UPPER_CASE."""
    if not text: return ""
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    text = re.sub(r'[-\s]+', '_', text)
    text = re.sub(r'[^\w\s]', '', text)
    return text.upper().strip('_')

def _get_xmi_attr(elem, attr_suffix):
    """Safely fetch attributes ignoring XML namespaces (e.g., xmi:id or id)."""
    if elem is None: return None
    for key, val in elem.attrib.items():
        if key.endswith(attr_suffix):
            return val
    return None

def _find_child_by_tag(elem, tag_suffix):
    """Recursively finds the first child element matching a tag suffix."""
    for child in elem.iter():
        # Prevent matching the root element itself if it happens to share the suffix
        if child is not elem and child.tag.endswith(tag_suffix):
            return child
    return None

# --------------------------------------------------------

def parse_simple(file_path):
    """
    Parses XMI 2.x classes and attributes into tables.
    Returns a tuple: (tables_dictionary, warnings_list)
    """
    tables = {}
    warnings_list = []
    datatypes = {}
    
    # Initialize an empty list to keep track of discovered model or package names
    model_names = []
    
    context = ET.iterparse(validator.open_tolerant(file_path), events=('start', 'end'))
    context = iter(context)
    try:
        _, root = next(context)
    except StopIteration:
        return tables, warnings_list

    for event, elem in context:
        if event == 'end':
            xmi_type = _get_xmi_attr(elem, 'type')
            
            # Catch names of Models or Packages as the parser streams through the file
            if xmi_type in ['uml:Model', 'uml:Package']:
                m_name = elem.attrib.get('name', '')
                if m_name and m_name not in model_names:
                    model_names.append(m_name)
            
            # 1. Extract Data Types globally
            elif xmi_type == 'uml:DataType':
                dt_id = _get_xmi_attr(elem, 'id')
                dt_name = elem.attrib.get('name', 'varchar(255)')
                if dt_id: datatypes[dt_id] = dt_name
                elem.clear()

            # 2. Extract Standard Classes & Association Classes
            elif xmi_type in ['uml:Class', 'uml:AssociationClass', 'uml:Interface']:
                node_id = _get_xmi_attr(elem, 'id')
                if not node_id: continue
                
                raw_name = elem.attrib.get('name', '')
                table_name = slugify_name(raw_name)
                
                if not table_name:
                    table_name = f"UNNAMED_{node_id[-4:].upper()}"

                # Interface Kill Switch
                if xmi_type == 'uml:Interface' or "INTERFACE" in table_name:
                    raise ValueError(Msg.ERR_INTERFACE.format(name=raw_name or table_name))

                columns = []
                seen_cols = set()
                _class_has_prefix_pk = False
                _class_has_stereotype_pk = False
                
                # 3. Extract Attributes (uml:Property) inside the class
                for child in elem:
                    if _get_xmi_attr(child, 'type') == 'uml:Property':
                        # Skip properties that are Association ends (they belong to relationships)
                        if _get_xmi_attr(child, 'association'):
                            continue
                            
                        col_raw = child.attrib.get('name', '')
                        col_clean = slugify_name(col_raw)
                        if not col_clean: continue

                        # [MIXED PK DETECTION] Record which conventions appear in
                        # this class, independently of the pk_ prefixing guard below.
                        # A pk_-named attribute counts as the prefix convention; a
                        # 'primary key' stereotype counts as the stereotype convention.
                        if col_clean.upper().startswith('PK_'):
                            _class_has_prefix_pk = True
                        for ext in child:
                            if ext.tag.split('}')[-1] == 'Extension':
                                for stereo in ext:
                                    if (stereo.tag.split('}')[-1] == 'stereotype'
                                            and stereo.attrib.get('name', '').lower() == 'primary key'):
                                        _class_has_stereotype_pk = True
                                        break

                        # [BOUML PK STEREOTYPE SUPPORT]
                        # When gxmi pk prefix = no, BOUML marks PKs with:
                        #   <xmi:Extension extender="Bouml">
                        #     <stereotype name="primary key"/>
                        #   </xmi:Extension>
                        # instead of using the pk_ prefix convention.
                        # Detect this stereotype and prepend pk_ so the
                        # downstream pipeline treats it as a PK column.
                        if not col_clean.startswith('PK_'):
                            for ext in child:
                                if ext.tag.split('}')[-1] == 'Extension':
                                    for stereo in ext:
                                        if (stereo.tag.split('}')[-1] == 'stereotype'
                                                and stereo.attrib.get('name', '').lower() == 'primary key'):
                                            if not col_clean.startswith('pk_') and not col_clean.upper().startswith('PK_'):
                                                col_clean = f"pk_{col_clean}"
                                                # [LACUNA 4] Inform user that PK was inferred from stereotype
                                                warnings_list.append(
                                                    Msg.WARN_INFERRED_PK.format(
                                                        table=table_name,
                                                        col=col_clean,
                                                        marker="BOUML 'primary key' stereotype"
                                                    )
                                                )
                                            break
                        
                        # Handle duplicate attributes
                        original_col_name = col_clean
                        counter = 2
                        while col_clean in seen_cols:
                            col_clean = f"{original_col_name}_{counter}"
                            counter += 1
                        seen_cols.add(col_clean)
                        
                        # Extract Data Type reference
                        type_id = None
                        type_node = _find_child_by_tag(child, 'type')
                        if type_node is not None:
                            type_id = _get_xmi_attr(type_node, 'idref')
                            if not type_id:
                                href = type_node.attrib.get('href', '')
                                if href: type_id = href.split('#')[-1]
                                
                        columns.append({
                            "name": col_clean,
                            "raw_type_ref": type_id
                        })

                if _class_has_prefix_pk and _class_has_stereotype_pk:
                    raise ValueError(Msg.ERR_MIXED_PK_CONVENTION.format(name=table_name))

                tables[node_id] = {
                    "raw_name": raw_name,
                    "table_name": table_name,
                    "columns": columns
                }
                elem.clear()
                
    # 4. Resolve XMI Data Type IDs into actual SQL Strings
    for node_id, data in tables.items():
        for col in data['columns']:
            t_ref = col.pop('raw_type_ref', None)
            if t_ref and t_ref in datatypes:
                col['type'] = datatypes[t_ref]
            else:
                col['type'] = t_ref if t_ref else 'varchar(255)'

    # --------------------------------------------------------------------------
    # Generate the Explicit Merge Warning (With Truncation for UX)
    # --------------------------------------------------------------------------
    if model_names:
        class_names = [data['raw_name'] for data in tables.values() if data.get('raw_name')]
        total_classes = len(class_names)

        warnings_list.append(Msg.WARN_MODEL_MERGE.format(
            pkg_count=len(model_names),
            pkg_names=", ".join(model_names),
            cls_count=total_classes
        ))

    return tables, warnings_list


def parse_relationships(file_path):
    """
    Extracts Generalizations, Associations, and AssociationClasses from XMI.
    Returns a tuple: (relationships_list, warnings_list)
    """
    relationships = []
    warnings_list = []
    
    association_ends = {} 
    generalizations = []
    assoc_classes = []
    current_class_id = None

    context = ET.iterparse(validator.open_tolerant(file_path), events=('start', 'end'))
    context = iter(context)
    try:
        _, root = next(context)
    except StopIteration:
        return relationships, warnings_list

    for event, elem in context:
        # Keep track of which class we are inside for nested properties
        if event == 'start':
            xmi_type = _get_xmi_attr(elem, 'type')
            if xmi_type in ['uml:Class', 'uml:AssociationClass']:
                # ==============================================================================
                # FIX 1: Prevent nested <type> elements from wiping the memory of the parser
                # We only update current_class_id if the element ACTUALLY has an ID.
                # ==============================================================================
                node_id = _get_xmi_attr(elem, 'id')
                if node_id:
                    current_class_id = node_id

        if event == 'end':
            xmi_type = _get_xmi_attr(elem, 'type')
            
            # A. Extract Inheritance (Generalization)
            if xmi_type == 'uml:Generalization':
                gen_id = _get_xmi_attr(elem, 'id') or f"gen_{current_class_id}"
                target_id = elem.attrib.get('general')
                if current_class_id and target_id:
                    generalizations.append({
                        "edge_id": gen_id,
                        "type": "Generalization",
                        "source_id": current_class_id,
                        "target_id": target_id,
                        "cardinality_start": "", "cardinality_end": "",
                        "role_start": "", "role_end": "", "name": ""
                    })
                elem.clear()

            # B. Extract Association Ends (ownedAttribute inside a Class)
            elif xmi_type == 'uml:Property' and _get_xmi_attr(elem, 'association'):
                if elem.tag.endswith('ownedEnd'):
                    continue

                assoc_id = _get_xmi_attr(elem, 'association')
                if assoc_id:
                    type_node = _find_child_by_tag(elem, 'type')
                    target_id = _get_xmi_attr(type_node, 'idref') if type_node is not None else None
                    if not target_id: target_id = elem.attrib.get('type')
                    
                    lower_node = _find_child_by_tag(elem, 'lowerValue')
                    upper_node = _find_child_by_tag(elem, 'upperValue')
                    # Do not invent a default multiplicity. If an end has no
                    # lower/upper value in the XMI, leave it empty so the validator
                    # raises ERR_MISSING_CARD, matching the Signavio parser (which
                    # also yields '' for an absent cardinality).
                    lower = lower_node.attrib.get('value', '') if lower_node is not None else ''
                    upper = upper_node.attrib.get('value', '') if upper_node is not None else ''
                    
                    if assoc_id not in association_ends: association_ends[assoc_id] = []
                    association_ends[assoc_id].append({
                        'source_class': current_class_id,
                        'target_class': target_id,
                        'lower': lower,
                        'upper': upper,
                        'role': elem.attrib.get('name', ''),
                        'aggregation': elem.attrib.get('aggregation', 'none')
                    })
                elem.clear()

            # C. Extract Reverse Ends inside the standalone Association element
            elif xmi_type == 'uml:Association':
                assoc_id = _get_xmi_attr(elem, 'id')
                assoc_name = elem.attrib.get('name', '')
                
                for child in list(elem):
                    is_end = _get_xmi_attr(child, 'type') == 'uml:Property' or child.tag.endswith('ownedEnd')
                    if is_end:
                        type_node = _find_child_by_tag(child, 'type')
                        target_id = _get_xmi_attr(type_node, 'idref') if type_node is not None else None
                        if not target_id: target_id = child.attrib.get('type')
                        
                        lower_node = _find_child_by_tag(child, 'lowerValue')
                        upper_node = _find_child_by_tag(child, 'upperValue')
                        lower = lower_node.attrib.get('value', '1') if lower_node is not None else '1'
                        upper = upper_node.attrib.get('value', '1') if upper_node is not None else '1'
                        
                        if assoc_id not in association_ends: association_ends[assoc_id] = []
                        association_ends[assoc_id].append({
                            'source_class': None,
                            'target_class': target_id,
                            'lower': lower,
                            'upper': upper,
                            'role': child.attrib.get('name', '')
                        })
                
                if assoc_id not in association_ends: association_ends[assoc_id] = []
                association_ends[assoc_id].append({'_meta_name': assoc_name})
                elem.clear()

            # D. Track Association Classes
            elif xmi_type == 'uml:AssociationClass':
                assoc_id = _get_xmi_attr(elem, 'id')
                if assoc_id: 
                    assoc_classes.append(assoc_id)
                    
                    # Capture the AssociationClass name to use as the relationship name
                    #  preventing false positives in the Ambiguous Relationship validator
                    assoc_name = elem.attrib.get('name', '')
                    if assoc_id not in association_ends: 
                        association_ends[assoc_id] = []
                    association_ends[assoc_id].append({'_meta_name': assoc_name})
                    
                elem.clear()

            # E. Extract Unsupported Relationships
            elif xmi_type in ['uml:Dependency', 'uml:Realization', 'uml:Usage']:
                rel_id = _get_xmi_attr(elem, 'id')
                source_id = elem.attrib.get('client')
                target_id = elem.attrib.get('supplier')
                
                rel_mapped_type = xmi_type.split(':')[-1]
                
                if source_id and target_id:
                    relationships.append({
                        "edge_id": rel_id,
                        "type": rel_mapped_type,
                        "source_id": source_id,
                        "target_id": target_id,
                        "cardinality_start": "", "cardinality_end": "",
                        "role_start": "", "role_end": "", "name": ""
                    })
                elem.clear()

    # 5. Reconstruct the Universal Relationships
    def format_card(lower, upper):
                # An absent end (empty lower or upper) means the cardinality was
                # not defined; return '' so the validator raises ERR_MISSING_CARD
                # instead of producing a malformed value like '1..'.
                if not lower or not upper: return ''
                if lower == upper: return lower
                if upper == '*': return '*' if lower == '0' else f"{lower}..*"
                return f"{lower}..{upper}"
    
    for assoc_id, ends in association_ends.items():
        meta = next((e for e in ends if '_meta_name' in e), {'_meta_name': ''})
        real_ends = [e for e in ends if '_meta_name' not in e]

        if len(real_ends) >= 2:
            end1, end2 = real_ends[0], real_ends[1]
            
            source_id = end2.get('target_class') or end1.get('source_class')
            target_id = end1.get('target_class') or end2.get('source_class')

            if not source_id or not target_id:
                continue

            

            relationships.append({
                "edge_id": assoc_id,
                "type": "UndirectedAssociation",
                "aggregation": end1.get('aggregation', 'none') if end1.get('aggregation', 'none') != 'none' else end2.get('aggregation', 'none'),
                "source_id": source_id,
                "target_id": target_id,
                "cardinality_start": format_card(end2['lower'], end2['upper']),
                "cardinality_end": format_card(end1['lower'], end1['upper']),
                "role_start": slugify_name(end2['role']),
                "role_end": slugify_name(end1['role']),
                "name": slugify_name(meta['_meta_name'])
            })

    relationships.extend(generalizations)

    # ==============================================================================
    # FIX 2: Emulate Annotation Edges for Association Classes correctly mapped
    # ==============================================================================
    for ac_id in assoc_classes:
        rel = next((r for r in relationships if r['edge_id'] == ac_id), None)
        if rel:
            relationships.append({
                "edge_id": f"anno_{ac_id}",
                "type": "Annotation Edge",
                "source_id": ac_id,
                "target_id": ac_id, # FIX: Maps directly back to the Association Edge ID!
                "cardinality_start": "", "cardinality_end": "",
                "role_start": "", "role_end": "", "name": ""
            })
        
    return validator.normalize_relationships(relationships), warnings_list