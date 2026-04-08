# ==============================================================================
# DIALECTS.PY - Data Type Mapping by SQL Engine (Comprehensive Edition)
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
        # Fallback seguro caso raw_type venha vazio
        fallback_dialect = dialect_name if dialect_name in SQL_DIALECTS else "ansi"
        return SQL_DIALECTS[fallback_dialect]["default"]
        
    raw_lower = str(raw_type).lower().strip()
    
    if dialect_name not in SQL_DIALECTS:
        dialect_name = "ansi"
        
    dialect_dict = SQL_DIALECTS[dialect_name]
    
    # ==============================================================================
    # CORREÇÃO: Extração de Limites de Strings (VARCHAR/CHAR)
    # ==============================================================================
    if "varchar" in raw_lower or "char" in raw_lower or "string" in raw_lower:
        # Procura por padrões como varchar(100), char(50), string(10)
        match = re.search(r'(?:varchar|char|string)\s*\((\d+)\)', raw_lower)
        
        if match:
            length = match.group(1) # Extrai apenas o número (ex: 100)
            
            # Vai buscar a palavra correta para o dialecto (ex: VARCHAR, VARCHAR2, etc.)
            base_sql_type = dialect_dict["types"].get("varchar", "VARCHAR") 
            
            # Remove qualquer default que venha do dicionário (ex: "VARCHAR(255)" torna-se "VARCHAR")
            base_name = base_sql_type.split('(')[0] 
            
            return f"{base_name}({length})"
    # ==============================================================================

    # Due to dictionary ordering, longer specific words are matched first!
    for keyword, sql_type in dialect_dict["types"].items():
        if keyword in raw_lower:
            return sql_type
            
    return dialect_dict["default"]