# ==============================================================================
# PARSER_FACTORY.PY - The Tool Router
# ==============================================================================
import parser_signavio
import parser_bouml

# Central registry of supported tools
SUPPORTED_TOOLS = {
    "signavio": {
        "name": "SAP Signavio (XML)",
        "module": parser_signavio
    },
    "bouml": {
        "name": "BOUML (XMI)",
        "module": parser_bouml
    }
}

def get_parser(tool_key):
    """ Returns the correct module based on the selected tool. """
    tool_key = tool_key.lower().strip()
    if tool_key not in SUPPORTED_TOOLS:
        raise ValueError(f"Error: The tool '{tool_key}' is not currently supported.")
    return SUPPORTED_TOOLS[tool_key]["module"]

def is_valid_extension(filename, tool_key):
    """ Validates the file extension according to the selected tool. """
    return filename.lower().endswith('.xml') or filename.lower().endswith('.xmi')

def sniff_file_format(filepath, chosen_tool):
    """
    Reads the first few lines of the file to detect its true format "DNA",
    preventing confusing errors if the user selects the wrong tool.
    """
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            # Read only the first 2048 characters for performance
            head = f.read(2048).lower()
            
        # Tool DNA Signatures
        is_signavio = 'signavio' in head or 'oryx' in head or 'rdf:rdf' in head
        is_xmi = 'xmi:xmi' in head or 'uml:model' in head
        
        if chosen_tool == 'signavio' and is_xmi and not is_signavio:
            return "Tool Mismatch: You selected 'SAP Signavio', but uploaded an XMI file. Please change the Source Tool to 'BOUML'."
        
        if chosen_tool == 'bouml' and is_signavio and not is_xmi:
            return "Tool Mismatch: You selected 'BOUML', but uploaded a Signavio file. Please change the Source Tool to 'SAP Signavio'."
            
        if not is_signavio and not is_xmi:
            return "Unsupported File Format: This file doesn't look like a valid SAP Signavio or BOUML diagram. Did you export the wrong file?"
            
    except Exception:
        pass # If we can't read it, let the parser try and fail normally
        
    return None # Signature matches the tool!