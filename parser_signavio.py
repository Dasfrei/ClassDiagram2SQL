# ==============================================================================
# PARSER_XML.PY - Phase 1: The Reader 
# ==============================================================================

import xml.etree.ElementTree as ET
import json
import unicodedata
import re
import validator
from validator import Msg  # Import the centralized message catalog




def slugify_name(text):
    """Remove accents, spaces and special characters, returning pure UPPER_CASE."""
    if not text: return ""
    text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
    text = re.sub(r'[-\s]+', '_', text)
    text = re.sub(r'[^\w\s]', '', text)
    return text.upper().strip('_')

#  Helper Functions for Namespace-agnostic Streaming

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
    context = ET.iterparse(validator.open_tolerant(file_path), events=('start', 'end'))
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
                raise ValueError(Msg.ERR_INTERFACE.format(name=clean_name))
            
            # Check if this node is a ComplexClass
            if _has_type(elem, 'ComplexClass'):
                
                raw_name = _get_child_text(elem, 'classname')
                table_name = slugify_name(raw_name)
                
                # Fallback Interface Kill Switch 
                # (Catches normal classes erroneously named "Interface" by the user)
                if "INTERFACE" in table_name:
                    raise ValueError(Msg.ERR_INTERFACE.format(name=raw_name or table_name))
                
                # Ghost Class handling
                if not table_name:
                    table_name = f"UNNAMED_{node_id[-4:].upper()}"

                columns = []
                seen_cols = set()
                _class_has_prefix_pk = False
                _class_has_marked_pk = False
                attributes_text = _get_child_text(elem, 'attributescomplex')
                
                if attributes_text:
                    try:
                        data = json.loads(attributes_text)
                        for item in data.get("items", []):
                            col_raw = item.get("name", "")
                            col_clean = slugify_name(col_raw)
                            
                            if not col_clean:
                                continue 

                            # [SIGNAVIO PK PROPERTY SUPPORT]
                            # Signavio has no per-attribute stereotype; the attribute
                            # editor exposes a free-text "Property" column instead,
                            # stored as {"property": "..."} in the attribute JSON.
                            # A value of "primary key" marks the attribute as the PK,
                            # mirroring the BOUML stereotype convention.
                            _is_marked_pk = str(item.get("property", "") or "").strip().lower() == 'primary key'

                            # [MIXED PK DETECTION] Record which conventions appear in
                            # this class, independently of the prefixing guard below.
                            if col_clean.upper().startswith('PK_'):
                                _class_has_prefix_pk = True
                            if _is_marked_pk:
                                _class_has_marked_pk = True

                            if _is_marked_pk and not col_clean.upper().startswith('PK_'):
                                col_clean = f"pk_{col_clean}"
                                warnings_list.append(
                                    Msg.WARN_INFERRED_PK.format(
                                        table=table_name,
                                        col=col_clean,
                                        marker="Signavio 'primary key' attribute property"
                                    )
                                )
                                
                            # The parser now only extracts the raw data.
                            # The validator.py file takes care of blocking duplicates!
                            columns.append({
                                "name": col_clean,
                                "type": item.get("type")
                            })
                    except Exception:
                        pass # Ignore invalid JSON structures

                if _class_has_prefix_pk and _class_has_marked_pk:
                    raise ValueError(Msg.ERR_MIXED_PK_CONVENTION.format(name=table_name))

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

    context = ET.iterparse(validator.open_tolerant(file_path), events=('start', 'end'))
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
        
        actual_source_id = line_sources.get(edge_id)
        actual_target_id = edge["target_id"]

        # ------------------------------------------------------------------
        # FIX: Signavio Generalization Inversion
        # ------------------------------------------------------------------
        if edge["type"] == 'Generalization':
            actual_source_id, actual_target_id = actual_target_id, actual_source_id

        # We pass the raw data directly. The validator.py file handles the error analysis!
        relationships.append({
            "edge_id": edge_id,
            "type": edge["type"],
            "source_id": actual_source_id,
            "target_id": actual_target_id,  
            "cardinality_start": edge["cardinality_start"],
            "cardinality_end": edge["cardinality_end"],
            "role_start": slugify_name(edge["role_start"]),
            "role_end": slugify_name(edge["role_end"]),
            "name": edge["name"]
        })
    return validator.normalize_relationships(relationships), warnings_list