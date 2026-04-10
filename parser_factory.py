# ==============================================================================
# PARSER_FACTORY.PY - The Tool Router
# ==============================================================================
from fileinput import filename

import parser_signavio
import parser_bouml
# import tool3 ..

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
    """
    Returns the correct module based on the selected tool.
    Ensures there is no file 'guessing' or implicit fallback.
    """
    tool_key = tool_key.lower().strip()
    
    if tool_key not in SUPPORTED_TOOLS:
        raise ValueError(
            f"Error: The tool '{tool_key}' is not currently supported. "
            f"Valid tools: {', '.join(SUPPORTED_TOOLS.keys())}"
        )
        
    return SUPPORTED_TOOLS[tool_key]["module"]

def is_valid_extension(filename, tool_key):
    """
    Validates the file extension according to the selected tool.
    (e.g., Signavio uses .xml)
    """
    # For now, we assume everything uses XML/XMI, but you can expand the logic here
    # to check against specific tools (e.g., if tool_key == 'signavio': return endswith('.xml'))
    return filename.lower().endswith('.xml') or filename.lower().endswith('.xmi')