# ==============================================================================
# PARSER_XML.PY - Phase 1: The Reader
# ==============================================================================

from bs4 import BeautifulSoup
import json
import unicodedata
import re

def slugify_name(text):
    """Remove accents, spaces and special characters, returning pure UPPER_CASE."""
    if not text: return ""
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    text = re.sub(r'[-\s]+', '_', text)
    text = re.sub(r'[^\w\s]', '', text)
    return text.upper().strip('_')


def parse_simple(file_path):
    tables = {}
    with open(file_path, 'r', encoding='utf-8') as file:
        soup = BeautifulSoup(file, 'xml')

    class_types = soup.find_all('type', string='ComplexClass')

    for tag in class_types:
        block = tag.parent
        node_id = block.get('rdf:about')
        
        # Interface Kill Switch
        type_node = block.find('type') 
        if type_node and "Interface" in type_node.text:
            continue 

        # Name cleaning and Ghost Class handling
        name_tag = block.find('classname')
        raw_name = name_tag.text if name_tag and name_tag.text else ""
        table_name = slugify_name(raw_name)
        
        if not table_name:
            table_name = f"UNNAMED_{node_id[-4:].upper()}"

        if "INTERFACE" in table_name:
            continue

        columns = []
        seen_cols = set() 
        attributes_tag = block.find('attributescomplex')
        
        if attributes_tag and attributes_tag.text:
            try:
                data = json.loads(attributes_tag.text)
                for item in data.get("items", []):
                    col_raw = item.get("name", "")
                    col_clean = slugify_name(col_raw)
                    
                    if not col_clean:
                        continue 
                        
                    # Handle duplicate attributes in the same class
                    original_col_name = col_clean
                    counter = 2
                    while col_clean in seen_cols:
                        col_clean = f"{original_col_name}_{counter}"
                        counter += 1
                        
                    seen_cols.add(col_clean)
                    
                    columns.append({
                        "name": col_clean,
                        "type": item.get("type")
                    })
            except Exception:
                pass
        
        tables[node_id] = {
            "table_name": table_name,
            "columns": columns
        }
    return tables

def parse_relationships(file_path):
    """
    Reads the XML file and extracts ALL relationship edges.
    The filtering of supported/unsupported types is now handled by the Validator
    to provide better feedback to the user.
    """
    relationships = []

    with open(file_path, 'r', encoding='utf-8') as file:
        soup = BeautifulSoup(file, 'xml')

    # STEP A: Map the Sources
    line_sources = {}
    for desc in soup.find_all('Description'):
        source_id = desc.get('rdf:about')
        for out in desc.find_all('outgoing'):
            line_id = out.get('rdf:resource')
            if line_id:
                line_sources[line_id] = source_id

    # STEP B: Extract Relationship Data
    # Expanded list to catch unsupported types (Dependency, Realization, etc.)
    # so the validator can explain WHY they are not supported.
   # Expandido para capturar tudo o que o utilizador possa desenhar
    # Adicionado 'DirectedAssociation' e 'Association' (variações do Signavio)
    all_visible_types = [
    'UndirectedAssociation', 'Association', 'DirectedAssociation',  # Adicionado aqui
    'Aggregation', 'Composition', 'Generalization', 
    'Annotation Edge', 'Dependency', 'Realization'
]
    for tag in soup.find_all('type'):
        rel_type = tag.text.strip() if tag.text else ""
        
        if rel_type in all_visible_types:
            block = tag.parent
            edge_id = block.get('rdf:about')
            
            # 1. Get Target ID
            target_tag = block.find('outgoing')
            target_id = target_tag.get('rdf:resource') if target_tag else None
            
            # 2. Get Source ID
            source_id = line_sources.get(edge_id)

            # 3. Get Cardinalities
            c_start_tag = block.find('cardinalitystart')
            card_start = c_start_tag.text.strip() if c_start_tag and c_start_tag.text else ""
            
            c_end_tag = block.find('cardinalityend')
            card_end = c_end_tag.text.strip() if c_end_tag and c_end_tag.text else ""

            # 4. Get Roles
            r_start_tag = block.find('rolestart')
            role_start = r_start_tag.text.strip() if r_start_tag and r_start_tag.text else ""
            
            r_end_tag = block.find('roleend')
            role_end = r_end_tag.text.strip() if r_end_tag and r_end_tag.text else ""

            # 5. Signavio "De-twister" (Correction for swapped fields)
            valid_cards = ['*', '1', '0..1', '1..*', '0..*', 'n', 'm']
            if role_start in valid_cards and card_start not in valid_cards:
                card_start, role_start = role_start, card_start
            if role_end in valid_cards and card_end not in valid_cards:
                card_end, role_end = role_end, card_end

            # 6. Get Name
            name_tag = block.find('name')
            rel_name = name_tag.text.strip() if name_tag and name_tag.text else ""

            # 7. Store in the list
            relationships.append({
                "edge_id": edge_id,
                "type": rel_type,
                "source_id": source_id,
                "target_id": target_id,
                "cardinality_start": card_start,
                "cardinality_end": card_end,
                "role_start": role_start,
                "role_end": role_end,
                "name": rel_name
            })

    return relationships