# ==============================================================================
# DIALECTS.PY - Data Type Mapping by SQL Engine
# ==============================================================================
import re
SQL_DIALECTS = {
    "ansi": {
        "description": "ANSI SQL Standard (Universal)",
        "types": {
            # --- SPECIFIC/LONGER MATCHES FIRST (To prevent substring hijacking) ---
            "datetime": "TIMESTAMP",
            "timestamp": "TIMESTAMP",
            "tinytext": "VARCHAR(255)",
            "mediumtext": "CLOB",
            "longtext": "CLOB",
            "tinyint": "SMALLINT",
            "smallint": "SMALLINT",
            "mediumint": "INTEGER",
            "bigint": "BIGINT",
            "tinyblob": "BLOB",
            "mediumblob": "BLOB",
            "longblob": "BLOB",
            "varbinary": "VARBINARY",
            "varchar": "VARCHAR(255)",
            "nvarchar": "NVARCHAR(255)",
            "decimal": "NUMERIC(10,2)",
            "numeric": "NUMERIC(10,2)",
            "boolean": "BOOLEAN",
            "integer": "INTEGER",
            "double": "DOUBLE PRECISION",
            "string": "VARCHAR(255)",
            
            # --- SHORTER MATCHES LATER ---
            "text": "CLOB",
            "clob": "CLOB",
            "char": "CHAR(255)",
            "bool": "BOOLEAN",
            "date": "DATE",
            "time": "TIME",
            "year": "INTEGER",
            "blob": "BLOB",
            "json": "CLOB",         # ANSI has no strict JSON, CLOB is safe
            "uuid": "VARCHAR(36)",
            "enum": "VARCHAR(50)",
            "real": "REAL",
            "float": "FLOAT",
            "interval": "VARCHAR(255)",  # Not an ANSI column type; 'int' substring would hijack it
            "int": "INTEGER"
        },
        "default": "VARCHAR(255)"
    },
    
    "mysql": {
        "description": "MySQL / MariaDB",
        "types": {
            # --- SPECIFIC/LONGER MATCHES FIRST (To prevent substring hijacking) ---
            "datetime": "DATETIME",
            "timestamp": "TIMESTAMP",
            "tinytext": "TINYTEXT",
            "mediumtext": "MEDIUMTEXT",
            "longtext": "LONGTEXT",
            "tinyint": "TINYINT",
            "smallint": "SMALLINT",
            "mediumint": "MEDIUMINT",
            "bigint": "BIGINT",
            "tinyblob": "TINYBLOB",
            "mediumblob": "MEDIUMBLOB",
            "longblob": "LONGBLOB",
            "varbinary": "VARBINARY(255)",
            "varchar": "VARCHAR(255)",
            "nvarchar": "VARCHAR(255)",
            "decimal": "DECIMAL(10,2)",
            "numeric": "DECIMAL(10,2)",
            "boolean": "TINYINT(1)",
            "integer": "INT",
            "double": "DOUBLE",
            "string": "VARCHAR(255)",
            
            # --- SHORTER MATCHES LATER ---
            "text": "TEXT",
            "clob": "LONGTEXT",
            "char": "CHAR(255)",
            "bool": "TINYINT(1)",
            "date": "DATE",
            "time": "TIME",
            "year": "YEAR",
            "blob": "BLOB",
            "json": "JSON",
            "uuid": "CHAR(36)",
            "enum": "VARCHAR(50)",
            "real": "REAL",
            "float": "FLOAT",
            "interval": "VARCHAR(255)",  # Must appear before 'int' to prevent substring hijacking
            "int": "INT"
        },
        "default": "VARCHAR(255)"
    }
}

def resolve_sql_type(raw_type, dialect_name="ansi"):
    """
    Receives a raw UML type and returns the correct SQL type
    based on the chosen dialect.
    """
    if not raw_type:
        # Safe fallback when raw_type is empty or None
        fallback_dialect = dialect_name if dialect_name in SQL_DIALECTS else "ansi"
        return SQL_DIALECTS[fallback_dialect]["default"]
        
    raw_lower = str(raw_type).lower().strip()
    raw_lower = re.sub(r'\s+', ' ', raw_lower)
    
    if dialect_name not in SQL_DIALECTS:
        dialect_name = "ansi"
        
    dialect_dict = SQL_DIALECTS[dialect_name]
    
    # ==============================================================================
    # Size-preserving extractors: handles typed lengths and precisions.
    # Only runs when '(' is present, avoiding unnecessary regex work.
    # ==============================================================================
    if '(' in raw_lower:

        # String types with explicit length: nvarchar(N), varchar(N), char(N), string(N)
        # nvarchar must appear before varchar in the pattern to prevent partial match
        # (because 'varchar' is a substring of 'nvarchar').
        str_match = re.search(r'(nvarchar|varchar|char|string)\s*\((\d+)\)', raw_lower)
        if str_match:
            keyword  = str_match.group(1)
            length   = str_match.group(2)
            base_sql_type = dialect_dict["types"].get(keyword, dialect_dict["types"].get("varchar", "VARCHAR"))
            base_name = base_sql_type.split('(')[0]
            return f"{base_name}({length})"

        # Numeric/decimal types with explicit precision: numeric(p,s), decimal(p,s)
        num_match = re.search(r'(numeric|decimal)\s*\((\d+)\s*,\s*(\d+)\)', raw_lower)
        if num_match:
            keyword   = num_match.group(1)
            precision = f"{num_match.group(2)},{num_match.group(3)}"
            base_sql_type = dialect_dict["types"].get(keyword, "NUMERIC")
            base_name = base_sql_type.split('(')[0]
            return f"{base_name}({precision})"

    # ==============================================================================

    # Due to dictionary ordering, longer specific words are matched first!
    for keyword, sql_type in dialect_dict["types"].items():
        if keyword in raw_lower:
            return sql_type
            
    return dialect_dict["default"]


def get_base_sql_type(raw_type, dialect_name="ansi"):
    """
    Resolves a raw UML type and returns only the base SQL type family,
    stripping length and precision parameters.
    Used for FK-vs-PK type compatibility checks in association class pk_ attributes.

    Examples (ANSI dialect):
        'varchar(12)'  -> 'VARCHAR'
        'integer'      -> 'INTEGER'
        'int'          -> 'INTEGER'
        'bigint'       -> 'BIGINT'
        'decimal(5,2)' -> 'NUMERIC'
        'boolean'      -> 'BOOLEAN'

    The comparison uses the same dialect for both sides so that
    type aliases (e.g. 'int' and 'integer') resolve to the same base type
    and do not produce false-positive mismatch errors.
    """
    if not raw_type:
        return ""
    resolved = resolve_sql_type(raw_type, dialect_name)
    return resolved.split('(')[0].strip().upper()