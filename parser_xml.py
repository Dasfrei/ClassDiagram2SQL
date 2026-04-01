# ==============================================================================
# PARSER_XML.PY - Phase 1: The Reader
# ==============================================================================

from bs4 import BeautifulSoup
import json
import unicodedata
import re

def slugify_name(text):
    """Remove acentos, espaços e caracteres especiais, retornando UPPER_CASE puro."""
    if not text: return ""
    # Remove acentos (ex: Inscrição -> Inscricao)
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    # Substitui espaços, hífens e quebras de linha por underscore
    text = re.sub(r'[-\s]+', '_', text)
    # Remove qualquer coisa que não seja letra, número ou underscore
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
        
        # --- NEW: INTERFACE KILL SWITCH ---
        type_node = block.find('type') 
        if type_node and "Interface" in type_node.text:
            continue 
        # ----------------------------------

        # --- CENÁRIO 3 E 5: LIMPEZA DE NOME E CLASSES FANTASMAS ---
        name_tag = block.find('classname')
        raw_name = name_tag.text if name_tag and name_tag.text else ""
        table_name = slugify_name(raw_name)
        
        if not table_name:
            # Usa os últimos 4 caracteres do ID para garantir nome único
            table_name = f"UNNAMED_{node_id[-4:].upper()}"
        # ----------------------------------------------------------

        if "INTERFACE" in table_name:
            continue

        columns = []
        seen_cols = set() # Registo de colunas usadas nesta tabela
        attributes_tag = block.find('attributescomplex')
        
        if attributes_tag and attributes_tag.text:
            try:
                data = json.loads(attributes_tag.text)
                for item in data.get("items", []):
                    col_raw = item.get("name", "")
                    col_clean = slugify_name(col_raw)
                    
                    if not col_clean:
                        continue # Ignora colunas vazias
                        
                    # --- CENÁRIO 2: ATRIBUTOS DUPLICADOS NA MESMA CLASSE ---
                    original_col_name = col_clean
                    counter = 2
                    while col_clean in seen_cols:
                        col_clean = f"{original_col_name}_{counter}"
                        counter += 1
                        
                    seen_cols.add(col_clean)
                    # -------------------------------------------------------
                    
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
    Reads the XML file, maps which class shot which line, 
    and extracts all relationship edges (target, type, cardinalities, roles, and name).
    Includes a 'fixer' for inverted cardinalities/roles from Signavio.
    """
    relationships = []

    # Open the file and create the "soup"
    with open(file_path, 'r', encoding='utf-8') as file:
        soup = BeautifulSoup(file, 'xml')

    # ==========================================
    # STEP A: Map the Sources (Which class owns the line?)
    # ==========================================
    line_sources = {}
    for desc in soup.find_all('Description'):
        source_id = desc.get('rdf:about')
        for out in desc.find_all('outgoing'):
            line_id = out.get('rdf:resource')
            if line_id:
                line_sources[line_id] = source_id

    # ==========================================
    # STEP B: Extract Relationship Data
    # ==========================================
    supported_types = [
        'UndirectedAssociation','Aggregation', 
        'Composition', 'Generalization', 'naryAssociation', 'Annotation Edge'
    ]

    for tag in soup.find_all('type'):
        rel_type = tag.text.strip() if tag.text else ""
        
        if rel_type in supported_types:
            block = tag.parent
            edge_id = block.get('rdf:about')
            
            # 1. Get Target ID
            target_tag = block.find('outgoing')
            target_id = target_tag.get('rdf:resource') if target_tag else None
            
            # 2. Get Source ID
            source_id = line_sources.get(edge_id)

            # 3. Get Cardinalities (Raw)
            c_start_tag = block.find('cardinalitystart')
            card_start = c_start_tag.text.strip() if c_start_tag and c_start_tag.text else ""
            
            c_end_tag = block.find('cardinalityend')
            card_end = c_end_tag.text.strip() if c_end_tag and c_end_tag.text else ""

            # 4. Get Roles (Raw)
            r_start_tag = block.find('rolestart')
            role_start = r_start_tag.text.strip() if r_start_tag and r_start_tag.text else ""
            
            r_end_tag = block.find('roleend')
            role_end = r_end_tag.text.strip() if r_end_tag and r_end_tag.text else ""

            # ==========================================================
            # CORREÇÃO: "DESENTORTADOR" DE SIGNAVIO
            # Se o utilizador trocou os campos no diagrama, nós corrigimos aqui.
            # ==========================================================
            valid_cards = ['*', '1', '0..1', '1..*', '0..*', 'n', 'm']
            
            # Verificar inversão no Start (Início da linha)
            if role_start in valid_cards and card_start not in valid_cards:
                # Se o role parece uma cardinalidade e a cardinalidade parece um nome... troca!
                card_start, role_start = role_start, card_start
                
            # Verificar inversão no End (Fim da linha)
            if role_end in valid_cards and card_end not in valid_cards:
                card_end, role_end = role_end, card_end
            # ==========================================================

            # 5. Get Name
            name_tag = block.find('name')
            rel_name = name_tag.text.strip() if name_tag and name_tag.text else ""

            # 6. Store in the list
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