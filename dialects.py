# ==============================================================================
# DIALECTS.PY - Data Type Mapping by SQL Engine
# ==============================================================================

# Central dictionary of supported dialects
SQL_DIALECTS = {
    "ansi": {
        "description": "ANSI SQL Standard (Universal)",
        "types": {
            "string": "VARCHAR(255)",
            "varchar": "VARCHAR(255)",
            "int": "INTEGER",
            "integer": "INTEGER",
            "double": "NUMERIC(10,2)",
            "decimal": "NUMERIC(10,2)",
            "boolean": "BOOLEAN",
            "date": "DATE",
            "datetime": "TIMESTAMP",
            "timestamp": "TIMESTAMP",
            "time": "TIME",
            "enum": "VARCHAR(50)",
            "text": "CLOB",       # Character Large Object for long texts in ANSI standard
            "float": "FLOAT"
        },
        "default": "VARCHAR(255)"
    },
    
    "mysql": {
        "description": "MySQL / MariaDB",
        "types": {
            "string": "VARCHAR(255)",
            "varchar": "VARCHAR(255)",
            "int": "INT",           # MySQL prefers INT over INTEGER
            "integer": "INT",
            "double": "DECIMAL(10,2)",
            "decimal": "DECIMAL(10,2)",
            "boolean": "TINYINT(1)",# MySQL does not have a real BOOLEAN, uses TINYINT(1)
            "date": "DATE",
            "datetime": "DATETIME", # DATETIME is more common than TIMESTAMP in MySQL
            "timestamp": "TIMESTAMP",
            "time": "TIME",
            "enum": "VARCHAR(50)",  # Keep VARCHAR instead of real ENUM to avoid syntax errors without values
            "text": "TEXT",         # MySQL uses TEXT for long texts
            "float": "FLOAT"
        },
        "default": "VARCHAR(255)"
    }
}

def resolve_sql_type(raw_type, dialect_name="ansi"):
    """
    Receives a raw UML type (e.g., 'string', 'int') and returns the correct SQL type
    based on the chosen dialect. Performs a partial ('fuzzy') match.
    """
    if not raw_type:
        return SQL_DIALECTS[dialect_name]["default"]
        
    raw_lower = str(raw_type).lower().strip()
    
    # Ensure the dialect exists (if not, fallback to ansi)
    if dialect_name not in SQL_DIALECTS:
        dialect_name = "ansi"
        
    dialect_dict = SQL_DIALECTS[dialect_name]
    
    # Search in the type list of the chosen dialect
    # Example: if raw_lower is "integer(10)", the word "integer" will match.
    for keyword, sql_type in dialect_dict["types"].items():
        if keyword in raw_lower:
            return sql_type
            
    # If no match is found, return the dialect's default type
    return dialect_dict["default"]