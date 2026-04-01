# ==============================================================================
# DISPLAY_UTILS.PY - Visuals and Debugging Tools
# ==============================================================================

import json

def print_text_report(classes_dict, relationships_list):
    """
    Prints a clean, text-based dictionary/YAML style report in the console.
    This format is minimalist, professional, and free of special characters.
    """
    print("\n==================================================")
    print(" PHASE 1: PARSING REPORT")
    print("==================================================")
    
    # ---------------------------------------------------------
    # 1. Print Classes and Attributes
    # ---------------------------------------------------------
    print("\nClasses:")
    
    for node_id, data in classes_dict.items():
        # Print the Class Name
        print(f"  {data['table_name']}:")
        
        # If the class has no attributes
        if len(data['columns']) == 0:
            print("    (No attributes)")
            continue
            
        # Loop through attributes and print them in key: value format
        for col in data['columns']:
            # Handle empty types
            attr_type = col['type'] if col['type'] else "NOT_DEFINED"
            print(f"    {col['name']}: {attr_type}")
            
    # ---------------------------------------------------------
    # 2. Print Relationships
    # ---------------------------------------------------------
    print("\nRelationships:")
    
    for rel in relationships_list:
        # Translate IDs into readable Class Names
        source_name = classes_dict.get(rel['source_id'], {}).get('table_name', 'Unknown')
        target_name = classes_dict.get(rel['target_id'], {}).get('table_name', 'Unknown')
        
        print(f"  - Type: {rel['type']}")
        print(f"    From: {source_name} ({rel['cardinality_start']})")
        print(f"    To:   {target_name} ({rel['cardinality_end']})")
        
        # Only print roles if they exist in the XML
        if rel['role_start'] or rel['role_end']:
            print(f"    Roles: {rel['role_start']} -> {rel['role_end']}")
            
    print("\n==================================================\n")


def export_to_json(classes_dict, relationships_list, filename="debug_parsed_data.json"):
    """
    Exports the parsed data to a perfectly formatted JSON file. 
    """
    debug_data = {
        "summary": {
            "total_classes": len(classes_dict),
            "total_relationships": len(relationships_list)
        },
        "classes": classes_dict,
        "relationships": relationships_list
    }
    
    with open(filename, 'w', encoding='utf-8') as file:
        json.dump(debug_data, file, indent=4)
        
    print(f"[LOG] Debug file saved to: {filename}")