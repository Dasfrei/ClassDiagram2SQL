# ==============================================================================
# PARSER_BOUML.PY - OMG XMI 2.1 Extractor (Ultimate Agnostic Edition)
# ==============================================================================
import xml.etree.ElementTree as ET

def get_xmi_attr(elem, attr_name):
    """
    Safely extracts XML attributes by ignoring annoying namespace URIs.
    Example: If looking for 'id', it will successfully match 
    '{http://schema.omg.org/spec/XMI/2.1}id' or just 'id'.
    """
    for key, val in elem.attrib.items():
        if key.endswith(f"}}{attr_name}") or key == attr_name:
            return val
    return None

def parse_bouml_xmi(filepath):
    """
    Parses a BOUML XMI 2.1 file using a fully namespace-agnostic approach.
    """
    tree = ET.parse(filepath)
    root = tree.getroot()
    
    classes_dict = {}
    relationships_list = []
    datatype_map = {}
    attr_to_class_map = {}
    
    # We iterate through all elements safely, ignoring unpredictable namespace prefixes in tags
    all_elements = list(root.iter())

    # -------------------------------------------------------------------------
    # STEP 1: Build the Data Type Dictionary
    # -------------------------------------------------------------------------
    for elem in all_elements:
        if elem.tag.endswith('packagedElement') and get_xmi_attr(elem, 'type') == 'uml:DataType':
            dt_id = get_xmi_attr(elem, 'id')
            dt_name = elem.get('name')
            if dt_id and dt_name:
                datatype_map[dt_id] = dt_name

    # -------------------------------------------------------------------------
    # STEP 2: Extract Classes and Create Attribute-to-Class Mapping
    # -------------------------------------------------------------------------
    for cls in all_elements:
        if cls.tag.endswith('packagedElement') and get_xmi_attr(cls, 'type') in ['uml:Class', 'uml:AssociationClass']:
            class_id = get_xmi_attr(cls, 'id')
            class_name = cls.get('name')
            
            if not class_name:
                continue
                
            columns = []
            
            # Look for attributes explicitly inside this class
            for attr in list(cls):
                if attr.tag.endswith('ownedAttribute') and get_xmi_attr(attr, 'type') == 'uml:Property':
                    attr_id = get_xmi_attr(attr, 'id')
                    attr_name = attr.get('name')
                    
                    # Map this attribute ID to its parent class ID (Crucial for BOUML relationships)
                    if attr_id:
                        attr_to_class_map[attr_id] = class_id
                    
                    if not attr_name:
                        continue
                        
                    # Find the data type
                    attr_type = "varchar(255)" # Safe fallback
                    for child in list(attr):
                        if child.tag.endswith('type'):
                            type_ref = get_xmi_attr(child, 'idref')
                            if type_ref in datatype_map:
                                attr_type = datatype_map[type_ref]
                            break
                    
                    # Basic PK Detection (id, uuid, or id_tablename)
                    is_pk = attr_name.lower() in ['id', 'uuid', f'id_{class_name.lower()}']
                    
                    columns.append({
                        'name': attr_name,
                        'type': attr_type,
                        'is_pk': is_pk,
                        'is_fk': False,
                        'is_unique': False
                    })
                    
            classes_dict[class_id] = {
                'table_name': class_name,
                'columns': columns
            }
            
            # -------------------------------------------------------------------------
            # STEP 3: Extract Generalizations (Inheritance)
            # -------------------------------------------------------------------------
            for gen in list(cls):
                if gen.tag.endswith('generalization'):
                    parent_id = gen.get('general')
                    if parent_id:
                        relationships_list.append({
                            'type': 'Generalization',
                            'source_id': class_id,
                            'target_id': parent_id
                        })

    # -------------------------------------------------------------------------
    # STEP 4: Extract Standard Associations and Resolve Parent Classes
    # -------------------------------------------------------------------------
    for assoc in all_elements:
        if assoc.tag.endswith('packagedElement') and get_xmi_attr(assoc, 'type') == 'uml:Association':
            assoc_name = assoc.get('name', '').strip()
            
            # Find the memberEnds that connect the two attributes
            members = [m for m in list(assoc) if m.tag.endswith('memberEnd')]
            if len(members) == 2:
                mem1_id = get_xmi_attr(members[0], 'idref')
                mem2_id = get_xmi_attr(members[1], 'idref')
                
                # Resolve the attribute IDs back to the actual Class IDs using our map!
                target_class_id = attr_to_class_map.get(mem1_id)
                source_class_id = attr_to_class_map.get(mem2_id)
                
                if target_class_id and source_class_id:
                    relationships_list.append({
                        'type': 'UndirectedAssociation',
                        'source_id': source_class_id,
                        'target_id': target_class_id,
                        'name': assoc_name
                    })

    return classes_dict, relationships_list