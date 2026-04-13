# ==============================================================================
# PARSER_XML.PY - Phase 1: The Reader (Extreme Memory Performance Edition)
# ==============================================================================

import xml.etree.ElementTree as ET
import json
import unicodedata
import re
from validator import Msg  # Import the centralized message catalog

def slugify_name(text):
    """Remove accents, spaces and special characters, returning pure UPPER_CASE."""
    if not text: return ""
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    text = re.sub(r'[-\s]+', '_', text)
    text = re.sub(r'[^\w\s]', '', text)
    return text.upper().strip('_')

# --- Helper Functions for Namespace-agnostic Streaming ---

def _get_attr(elem, attr_suffix):
    """Safely fetch attributes ignoring XML namespaces (e.g., rdf:about or about)."""
    if elem is None: return None
    for key, val in elem.attrib.items():
        if key.endswith(attr_suffix):
            return val
    return None

def _get_child(elem, tag_suffix):
    """Find the first child element matching a tag suffix."""
    for child in elem:
        if child.tag.split('}')[-1] == tag_suffix:
            return child
    return None

def _get_child_text(elem, tag_suffix):
    """Extract text from a child element matching a tag suffix."""
    child = _get_child(elem, tag_suffix)
    return child.text.strip() if child is not None and child.text else ""

def _has_type(elem, type_string):
    """Check if the element has a <type> child matching the string."""
    for child in elem:
        if child.tag.split('}')[-1] == 'type':
            if child.text and type_string in child.text:
                return True
    return False

# --------------------------------------------------------

def parse_simple(file_path):
    """
    Parses complex classes into tables using a memory-efficient event stream.
    Returns a tuple: (tables_dictionary, warnings_list)
    """
    tables = {}
    warnings_list = []
    
    # Initialize streaming parser
    context = ET.iterparse(file_path, events=('start', 'end'))
    context = iter(context)
    try:
        _, root = next(context)
    except StopIteration:
        return tables, warnings_list

    for event, elem in context:
        if event == 'end':
            # Identify the node id. Signavio uses rdf:about
            node_id = _get_attr(elem, 'about')
            
            # If it has no node_id, it's a child element. 
            # DO NOT clear it here; let the parent read it first!
            if not node_id:
                continue

            # ------------------------------------------------------------------
            # FIX: Detect Native Signavio Interfaces
            # ------------------------------------------------------------------
            if _has_type(elem, 'Interface'):
                # Signavio stores the name of native interfaces in the <title> tag
                raw_name = _get_child_text(elem, 'title') or "Unnamed Interface"
                clean_name = raw_name.replace('<', '').replace('>', '') # Remove << >>
                warnings_list.append(Msg.WARN_INTERFACE.format(name=clean_name))
                elem.clear()
                root.clear()
                continue
            
            # Check if this node is a ComplexClass
            if _has_type(elem, 'ComplexClass'):
                
                raw_name = _get_child_text(elem, 'classname')
                table_name = slugify_name(raw_name)
                
                # Fallback Interface Kill Switch 
                # (Catches normal classes erroneously named "Interface" by the user)
                if "INTERFACE" in table_name:
                    warnings_list.append(Msg.WARN_INTERFACE.format(name=raw_name or table_name))
                    elem.clear()
                    root.clear()
                    continue
                
                # Ghost Class handling
                if not table_name:
                    table_name = f"UNNAMED_{node_id[-4:].upper()}"

                columns = []
                seen_cols = set()
                attributes_text = _get_child_text(elem, 'attributescomplex')
                
                if attributes_text:
                    try:
                        data = json.loads(attributes_text)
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
                        pass # Ignore invalid JSON structures

                tables[node_id] = {
                    "raw_name": raw_name,  # Passed to validator to check for silent renames
                    "table_name": table_name,
                    "columns": columns
                }

            # **Crucial Step for Extreme Memory Performance**
            # Now that the main parent block is fully processed, we can safely clear it.
            elem.clear()
            root.clear()

    return tables, warnings_list


def parse_relationships(file_path):
    """
    Extracts ALL relationship edges in a single pass using streaming.
    Achieves O(1) memory footprint for the XML reading phase.
    Returns a tuple: (relationships_list, warnings_list)
    """
    relationships = []
    warnings_list = []
    
    # We store sources and raw edges temporarily to assemble them later
    line_sources = {}
    raw_edges = []

    all_visible_types = [
        'UndirectedAssociation', 'Association', 'DirectedAssociation', 
        'Aggregation', 'Composition', 'Generalization', 
        'Annotation Edge', 'Dependency', 'Realization'
    ]

    context = ET.iterparse(file_path, events=('start', 'end'))
    context = iter(context)
    try:
        _, root = next(context)
    except StopIteration:
        return relationships, warnings_list

    for event, elem in context:
        if event == 'end':
            node_id = _get_attr(elem, 'about')
            
            # If it's a child element, leave it alone until the parent finishes
            if not node_id:
                continue

            # STEP A: Map the Sources dynamically
            # Elements often contain <outgoing rdf:resource="..."/>
            for child in elem:
                if child.tag.split('}')[-1] == 'outgoing':
                    line_id = _get_attr(child, 'resource')
                    if line_id:
                        line_sources[line_id] = node_id

            # STEP B: Extract Relationship Data if the node represents an edge
            rel_type = _get_child_text(elem, 'type')
            
            if rel_type in all_visible_types:
                # 1. Get Target ID
                out_node = _get_child(elem, 'outgoing')
                target_id = _get_attr(out_node, 'resource') if out_node is not None else None
                
                # 2. Extract edge data (Source ID is attached in Step C)
                raw_edges.append({
                    "edge_id": node_id,
                    "type": rel_type,
                    "target_id": target_id,
                    "cardinality_start": _get_child_text(elem, 'cardinalitystart'),
                    "cardinality_end": _get_child_text(elem, 'cardinalityend'),
                    "role_start": _get_child_text(elem, 'rolestart'),
                    "role_end": _get_child_text(elem, 'roleend'),
                    "name": slugify_name(_get_child_text(elem, 'name'))
                })

            # **Crucial Step for Extreme Memory Performance**
            # Clear the main block from memory once evaluated
            elem.clear()
            root.clear()

    # STEP C: Reconstruct Edges (Stitching Sources and applying De-twister logic)
    for edge in raw_edges:
        edge_id = edge["edge_id"]
        
        card_start = edge["cardinality_start"]
        card_end = edge["cardinality_end"]
        role_start = edge["role_start"]
        role_end = edge["role_end"]

        # Captura os IDs originais que vêm do XML
        actual_source_id = line_sources.get(edge_id)
        actual_target_id = edge["target_id"]

        # ------------------------------------------------------------------
        # FIX: Signavio Generalization Inversion
        # O Signavio exporta as setas de herança com Target e Source trocados.
        # Precisamos de os inverter para que o Source seja sempre a classe Filha,
        # respeitando a norma universal UML.
        # ------------------------------------------------------------------
        if edge["type"] == 'Generalization':
            actual_source_id, actual_target_id = actual_target_id, actual_source_id


        # Signavio "De-twister" (Correction for swapped fields)
        valid_cards = ['*', '1', '0..1', '1..*', '0..*', 'n', 'm']
        swapped = False
        
        if role_start in valid_cards and card_start not in valid_cards:
            card_start, role_start = role_start, card_start
            swapped = True
        if role_end in valid_cards and card_end not in valid_cards:
            card_end, role_end = role_end, card_end
            swapped = True
            
        if swapped:
            rel_name_display = edge["name"] or "Unnamed Edge"
            warnings_list.append(Msg.WARN_DE_TWISTER.format(name=rel_name_display))

        relationships.append({
            "edge_id": edge_id,
            "type": edge["type"],
            "source_id": actual_source_id,
            "target_id": actual_target_id,  
            "cardinality_start": card_start,
            "cardinality_end": card_end,
            "role_start": role_start,
            "role_end": role_end,
            "name": edge["name"]
        })

    return relationships, warnings_list