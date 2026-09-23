# ==============================================================================
# VALIDATOR.PY 
# ==============================================================================
import re


def open_tolerant(file_path):
    """Read a model file into a text stream, tolerating a file that declares
    UTF-8 but contains Latin-1 bytes (common when the export path or a name
    has accented characters, e.g. '2\u00ba Ano'). Latin-1 maps every byte, so
    no file is rejected over an encoding glitch. The XML encoding declaration
    is removed because the content is already decoded to Unicode. Shared by
    both parsers so the tolerance lives in a single place."""
    import io
    with open(file_path, 'rb') as _f:
        raw = _f.read()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        text = raw.decode('latin-1')
    text = re.sub(r'(<\?xml[^>]*?)\s+encoding=["\'][^"\']*["\']', r'\1', text, count=1)
    return io.StringIO(text)


_CARD_SINGLE = re.compile(r'^(\*|[nmNM]|\d+)$')
_CARD_RANGE = re.compile(r'^(\d+)\.\.(\*|[nmNM]|\d+)$')


def normalize_cardinality(card):
    """Canonical form of a UML multiplicity: surrounding and inner spaces removed,
    and a range whose bounds are equal collapsed to one number ('1..1' -> '1'),
    so every downstream check sees the same notation whatever the tool wrote."""
    c = re.sub(r'\s+', '', card or '')
    m = _CARD_RANGE.match(c)
    if m and m.group(2).isdigit() and m.group(1) == m.group(2):
        return m.group(1)
    return c


def is_valid_cardinality(card):
    """True for a well-formed multiplicity with an upper bound of at least 1:
    '1', '*', 'n', '6', '0..1', '1..*', '2..5'. False for '0', '0..0', '1..',
    'x', or a range whose upper bound is below its lower bound."""
    c = normalize_cardinality(card)
    if _CARD_SINGLE.match(c):
        return not c.isdigit() or int(c) >= 1
    m = _CARD_RANGE.match(c)
    if not m:
        return False
    low, up = m.group(1), m.group(2)
    if up.isdigit():
        return int(up) >= 1 and int(up) >= int(low)
    return True


def normalize_relationships(relationships):
    """Entry-point normalization shared by both parsers.
    1) Multiplicities are put in canonical form (see normalize_cardinality).
    2) A composition is oriented whole -> part. The whole is the end whose
       multiplicity is at most one; when a tool exports it as the target
       (BOUML follows the memberEnd order), source and target are swapped
       together with their multiplicities and roles, so the validator and the
       rules engine, which read the source as the whole, see it correctly."""
    for rel in relationships:
        if rel.get('type') in ('Generalization', 'Annotation Edge'):
            continue
        rel['cardinality_start'] = normalize_cardinality(rel.get('cardinality_start', ''))
        rel['cardinality_end'] = normalize_cardinality(rel.get('cardinality_end', ''))
        is_comp = (rel.get('type') == 'Composition'
                   or rel.get('aggregation', 'none') == 'composite')
        if (is_comp and rel['source_id'] != rel['target_id']
                and is_many(rel['cardinality_start'])
                and not is_many(rel['cardinality_end'])):
            rel['source_id'], rel['target_id'] = rel['target_id'], rel['source_id']
            rel['cardinality_start'], rel['cardinality_end'] = \
                rel['cardinality_end'], rel['cardinality_start']
            rel['role_start'], rel['role_end'] = \
                rel.get('role_end', ''), rel.get('role_start', '')
    return relationships


def is_many(card):
    """Shared 'many-side' test for a UML multiplicity, used by the validator and
    the rules engine. True for '*', 'n', 'm', ranges ending in those, and finite
    counts/upper bounds > 1 ('6', '3..5'). '0' and '1' are not many."""
    c = (card or '').strip().lower()
    if c in ('*', 'n', 'm') or c.endswith('..*') or c.endswith('..n') or c.endswith('..m'):
        return True
    if '..' in c:
        upper = c.split('..')[-1].strip()
        if upper.isdigit() and int(upper) > 1:
            return True
    if c.isdigit() and int(c) > 1:
        return True
    return False


def has_finite_bound(card):
    """True if the multiplicity has a finite numeric bound SQL can't enforce
    ('6', '2..8'). Unbounded forms ('*', '1..*') return False. Drives WARN_CARDINALITY."""
    c = (card or '').strip().lower()
    if not c:
        return False
    if c in ('*', 'n', 'm') or c.endswith('..*') or c.endswith('..n') or c.endswith('..m'):
        return False
    if '..' in c:
        upper = c.split('..')[-1].strip()
        return upper.isdigit() and int(upper) > 1
    return c.isdigit() and int(c) > 1


def describe_cardinality_mapping(card_start, card_end, is_self=False):
    """Describe how a relationship with finite bounds is mapped: '1'--'8' -> 1:N,
    '8'--'1' -> N:1, '4'--'8' -> N:M. Only the many/one shape is used, not the numbers."""
    ms, me = is_many(card_start), is_many(card_end)
    scope = "reflexive " if is_self else ""
    if ms and me:
        shape = "N:M" if not is_self else "reflexive N:M"
        return f"{shape} (a junction table is created)"
    if (not ms) and me:
        return f"{scope}1:N (a foreign key is added on the '{card_end}' side)"
    if ms and (not me):
        return f"{scope}N:1 (a foreign key is added on the '{card_start}' side)"
    return f"{scope}1:1 (a foreign key with a UNIQUE constraint is added)"


class Msg:
    """ Centralized Message Registry for all Errors and Warnings in the system """

    # ------------------ CRITICAL ERRORS (Halt Execution) ------------------
    ERR_EMPTY_MODEL = "Modeling Error: No UML classes found in the diagram."
    ERR_UNNAMED_CLASS = "Modeling Error: Class (ID: {id}) has no name. Every class needs a name."
    ERR_DUPLICATE_CLASS = "Modeling Error: The class name '{name}' is used more than once."
    ERR_RESERVED_CLASS = "Modeling Error: '{name}' is a reserved SQL keyword. Rename this class."
    ERR_RESERVED_ATTR = "Modeling Error: Attribute '{attr}' in class '{name}' is a reserved SQL keyword. Rename it."
    ERR_DUPLICATE_ATTR = "Modeling Error: Class '{name}' has two attributes named '{attr}'."
    ERR_MISSING_CARD = (
        "Modeling Error: The relationship between '{src}' and '{tgt}' has no multiplicity defined.\n"
        "-> Specify the cardinalities (e.g., '1', '*', '0..1') at both ends."
    )
    ERR_SWAPPED_FIELDS = (
        "Modeling Error: Swapped Role and Cardinality fields detected between '{src}' and '{tgt}'.\n"
        "-> Cardinalities (e.g., '1', '*') go in the Cardinality fields; role names go in the Role fields."
    )
    ERR_INVALID_CARD = (
        "Modeling Error: The relationship between '{src}' and '{tgt}' has an invalid multiplicity ('{card}').\n"
        "-> Use a number or '*' ('1', '*', '6'), or a range 'min..max' with max of at least 1 ('0..1', '1..*', '2..5')."
    )
    ERR_DANGLING_REL = (
        "Modeling Error: A '{rel_type}' line is floating and not connected at both ends.\n"
        "-> It is partially attached to: '{node_name}'.\n"
        "-> Fix: Connect it properly to complete the relationship."
    )

    ERR_CONFLICTING_PK = (
    "Modeling Error: Class '{name}' has a conflicting Primary Key.\n"
    "-> Inherited PK (from parent): {inherited}\n"
    "-> Your pk_ attribute: {user_col}\n"
    "A class can only have one PK. This blocks all Foreign Keys pointing to '{name}'.\n"
    "-> Fix: Remove 'pk_{user_col}' from '{name}' and let it inherit the PK from the parent class."
    )

    ERR_HYBRID_PK = (
    "Modeling Error: Class '{name}' has a hybrid Primary Key from two incompatible sources.\n"
    "-> It is a subclass (inherits its identity from parent '{parent}').\n"
    "-> It is also the part of a composition (becomes a weak entity of '{whole}'), "
    "which would add the whole's key to its PK.\n"
    "A class cannot take its identity simultaneously from inheritance and from "
    "existence-dependence on a whole.\n"
    "-> Fix: choose one — either remove the generalization (let it be a plain weak "
    "entity) or model the link to '{whole}' as a plain association instead of a composition."
    )

    ERR_FK_TYPE_MISMATCH = (
        "Modeling Error: Type mismatch in Association Class '{table}'.\n"
        "-> Your attribute '{col}' is typed as '{user_type}'.\n"
        "-> But it references '{ref_table}', which has a Primary Key of type '{ref_type}'.\n"
        "-> Fix: Foreign Keys must have the exact same data type as the Primary Key they reference."
    )
    
    ERR_ASSOC_AMBIGUOUS_NARY = (
        "Modeling Error: Ambiguous PKs in N-ary Association Class '{table}'.\n"
        "-> You defined 3 or more 'pk_' attributes, but their names do not match the target tables.\n"
        "-> Fix: Rename your attributes to include the target table names (e.g., 'pk_utilizador' for table 'UTILIZADOR')."
    )
    
    ERR_UNSUPPORTED_REL = (
        "Modeling Error: Unsupported relationship '{rel_type}' between '{src}' and '{tgt}'.\n"
        "-> Use an Undirected Association instead."
    )
    ERR_CARD_INHERITANCE = "Modeling Error: Inheritance between '{src}' and '{tgt}' cannot have numbers/cardinalities."

    ERR_COMPOSITION_NM = ("Modeling Error: The composition between '{src}' and '{tgt}' has a many-to-many "
                          "multiplicity (both ends greater than 1). A composition means the part belongs "
                          "to exactly one whole, so it cannot be N:M. Fix: use an Aggregation or a plain "
                          "Association if both sides can have multiple instances.")

    ERR_ISOLATED_CLASS = "Modeling Error: Class '{name}' is isolated. It must be connected to another class."

    ERR_CIRCULAR_INHERIT = "Modeling Error: Circular inheritance detected in class '{name}'."


    ERR_CIRCULAR_DEPENDENCY = (
        "Modeling Error: Circular key dependency detected among classes: {names}.\n"
        "-> These classes form a cycle in which each depends on the composite "
        "primary key of the next — through compositions (weak entities) and/or "
        "association classes — so no class's key can be formed first.\n"
        "-> Fix: break the cycle — at least one of these relationships should not "
        "propagate a key (e.g. a plain association instead of a composition, or "
        "an independent primary key on one of the classes)."
    )
    
    ERR_AMBIGUOUS_REL = (
        "Modeling Error: Multiple lines between '{c1}' and '{c2}' require distinct Role Names.\n"
        "-> Add a role name to each line, or remove the duplicates."
    )

    #  TYPE PARAMETER VALIDATION ERRORS ==============
    
    # String type errors (VARCHAR, CHAR, NVARCHAR, STRING, VARBINARY)
    ERR_STRING_ZERO_LENGTH = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> String types must have length ≥ 1. Use VARCHAR(1) or higher."
    )
    ERR_STRING_NEGATIVE_LENGTH = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> String types cannot have negative length. Use a positive value (e.g., VARCHAR(50))."
    )
    
    # Numeric type errors (DECIMAL, NUMERIC)
    ERR_DECIMAL_ZERO_PRECISION = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> DECIMAL/NUMERIC precision must be ≥ 1. Use DECIMAL(10,2) or similar."
    )
    ERR_DECIMAL_NEGATIVE_PRECISION = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> DECIMAL/NUMERIC cannot have negative precision. Use positive values (e.g., DECIMAL(10,2))."
    )
    ERR_DECIMAL_NEGATIVE_SCALE = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> DECIMAL/NUMERIC cannot have negative scale. Use DECIMAL(10,2) with scale ≥ 0."
    )
    ERR_DECIMAL_SCALE_EXCEEDS_PRECISION = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> DECIMAL/NUMERIC scale ({scale}) cannot exceed precision ({precision}).\n"
        "-> Fix: Use DECIMAL({precision},{scale}) where scale ≤ precision (e.g., DECIMAL(10,2))."
    )

    # Numeric (integer/float) parameter error
    ERR_NUMERIC_INVALID_PARAM = (
        "Modeling Error: Invalid type '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> Numeric type parameter must be a positive integer. Use e.g. INT or INT(11)."
    )
    
    # General type errors
    ERR_PK_NO_TYPE = (
        "Modeling Error: Primary Key attribute '{attr}' in class '{name}' has no data type defined.\n"
        "-> The PK is the spine of the table and every FK that references it inherits its type.\n"
        "-> Specify a type (e.g., INT, BIGINT, VARCHAR(36))."
    )
    ERR_MALFORMED_TYPE = (
        "Modeling Error: Invalid type syntax '{type}' for attribute '{attr}' in class '{name}'.\n"
        "-> Use proper SQL type syntax (e.g., VARCHAR(50), DECIMAL(10,2), INT)."
    )
    




    # Warnings for excessive but technically valid values
    WARN_EXCESSIVE_STRING_LENGTH = (
        "[Type Warning] Attribute '{attr}' in '{name}' has type '{type}' with length {length}.\n"
        "-> MySQL VARCHAR limit is 65,535 bytes. Consider using TEXT for very long strings."
    )
    WARN_EXCESSIVE_CHAR_LENGTH = (
        "[Type Warning] Attribute '{attr}' in '{name}' has type '{type}' with length {length}.\n"
        "-> CHAR is best for short fixed-length strings. MySQL CHAR limit is 255. Consider VARCHAR for longer values."
    )
    WARN_EXCESSIVE_DECIMAL_PRECISION = (
        "[Type Warning] Attribute '{attr}' in '{name}' has type '{type}' with precision {precision}.\n"
        "-> MySQL DECIMAL precision limit is 65. ANSI SQL standard is 38."
    )
    WARN_EXCESSIVE_DECIMAL_SCALE = (
        "[Type Warning] Attribute '{attr}' in '{name}' has type '{type}' with scale {scale}.\n"
        "-> MySQL DECIMAL scale limit is 30."
    )
    
    # ============== END TYPE VALIDATION ERRORS ==============

    # ------------------ WARNINGS (Engine Interventions) -----------------------
    WARN_NORMALIZATION = "[Class Renamed] Class '{raw}' was cleaned to '{clean}' for SQL safety."
    WARN_EMPTY_TABLE = "[Empty Class] Class '{name}' has no attributes. A surrogate primary key ('{name}_ID') will be injected."
    WARN_TYPE_FALLBACK = "[Type Replaced] Attribute '{attr}' in '{name}' has an unknown type '{orig}'. Using 'varchar(255)'."
    WARN_TYPE_FALLBACK_EMPTY = "[Type Replaced] Attribute '{attr}' in '{name}' has no type defined. Using 'varchar(255)'."
    WARN_STRING_MISSING_LENGTH = "[Type Replaced] Attribute '{attr}' in '{name}' is a string type without a length. Using 'varchar(255)'."
    WARN_DECIMAL_MISSING_PARAMS = "[Type Replaced] Attribute '{attr}' in '{name}' is a decimal type without parameters. Using 'decimal(10,2)'."
    
    ERR_INTERFACE = (
        "Modeling Error: The class '{name}' is marked as an Interface.\n"
        "-> Interfaces cannot be converted to database tables. Remove this class from your diagram."
    )
    WARN_COLLISION = "[Column Renamed] Multiple relationships in '{table}'. Column renamed to '{col}' to prevent collision. No action needed."
    WARN_JUNCTION = "[Table Added] Intermediate table '{table}' was created to resolve a Many-to-Many (*..*) relationship."
    WARN_CARDINALITY = ("[Bounds Not Enforced] Relationship between '{src}' and '{tgt}' uses a finite multiplicity "
                        "('{cs}'--'{ce}'). It was mapped as {mapping}. "
                        "Note: the numeric bounds are not enforced by the database; validate exact counts in the application.")
    WARN_INJECTED_PK = "[PK Added] Table '{table}' lacked a primary key. '{pk}' was injected."
    WARN_WEAK_ENTITY_USER_PK = "[Composite Identity] {child}: identity extended to composite primary key ({pk_names}, {user_pks}) — composition with {parent} (own key retained)."
    WARN_WEAK_ENTITY_SEQUENCE = "[Weak Entity] {child}: composite primary key ({pk_names}, {seq}) — composition with {parent} (auto-injected sequence)."
    
    WARN_TRUNCATION = "[Name Shortened] The constraint '{original}' exceeded the 63-character database limit. It was safely hashed to '{hashed}'."
    WARN_SELF_REF = "[Recursive FK] A self-referencing relationship was detected on table '{table}'. Foreign keys were adapted automatically."

    WARN_FK_INTEGRITY = ("[Integrity Check] Foreign key on table '{table}' references "
                         "'{ref_table}({ref_col})', which is not a valid primary/unique "
                         "key of that table. The generated SQL may fail to execute.")

    WARN_IDENTIFIER_LENGTH = ("[Name Too Long] The following identifier(s) exceed the "
                              "{limit}-character limit for {dialect} and may be rejected: "
                              "{details}. This name was left unchanged; shorten it in your model "
                              "(shorten the class names or reduce the composition-chain depth) to avoid rejection by {dialect}.")

    ERR_MIXED_PK_CONVENTION = (
        "Modeling Error: Class '{name}' mixes two primary key conventions in the same class.\n"
        "-> Some attributes are marked as primary keys by the modelling tool and others use the pk_ name prefix.\n"
        "Both are treated as primary key columns, which can silently produce an unintended composite primary key.\n"
        "-> Fix: use a single convention for the whole class. Apply either the tool marking on every primary key, "
        "or the pk_ prefix on every primary key."
    )

    ERR_MULTIPLE_PKS = (
    "Modeling Error: Class '{name}' has {count} pk_ attributes ({cols}).\n"
    "-> This tool requires a single-column Primary Key so tables can be cleanly referenced by Foreign Keys.\n"
    "-> Solution: Keep only one pk_ attribute (typically pk_id), or remove all and let the tool inject a surrogate key."
    )
    
    WARN_MODEL_MERGE = "[BOUML Merge] Model read from {pkg_count} package(s) ({pkg_names}): {cls_count} classes processed."

    WARN_PK_REUSED = "[PK Reused] Table '{table}': manual primary key '{col}' was reused as a foreign key to '{ref_table}'."
    
    WARN_ASSOC_MATCH = "[PK Matched] Table '{table}': user-defined composite primary key matched by column name.\n-> '{col1}' → {t1}({pk1})\n-> '{col2}' → {t2}({pk2})"
    WARN_OPTIONAL_WHOLE = "[Optional Whole] Composition '{whole}' - '{part}': the whole has multiplicity 0..1, so '{part}' can exist without it. '{part}' keeps its own primary key; the link is an optional foreign key, deleted together with the whole."
    WARN_ASSOC_FOLDED = "[Fields Merged] Association class '{assoc}' sits on a {kind} relationship, so no separate table was created; its attributes were added to '{table}': {cols}."
    WARN_ASSOC_KEPT = "[Key Adjusted] Association class '{assoc}' sits on a 1:N relationship but is linked to other classes, so it was kept as a table; its primary key is the foreign key to '{many}' only, so each '{many}' row has at most one '{one}'."
    
    WARN_ASSOC_SELF_REF = "[Self-Ref Assoc] Table '{table}': a self-referencing association was detected. A safe positional fallback was applied:\n-> '{col1}' → {t1}({pk1})\n-> '{col2}' → {t2}({pk2})"
    
    WARN_ASSOC_POSITIONAL = "[Order Assumed] Table '{table}': composite primary key names did not cleanly match table names. Positional order was assumed:\n-> '{col1}' → {t1}({pk1})\n-> '{col2}' → {t2}({pk2})\n-> Verify if this matches your diagram."

    WARN_INFERRED_PK = "[Inferred PK] '{table}': primary key column '{col}' was inferred from the {marker}."

# ==============================================================================
# TYPE VALIDATION FUNCTIONS
# ==============================================================================

def validate_string_type(raw_type, attr_name, class_name):
    """
    Validates VARCHAR, CHAR, NVARCHAR, STRING, VARBINARY type parameters.
    Returns: (is_valid, error_message, warnings_list)
    """
    warnings = []
    
    # Pattern: varchar(N), char(N), nvarchar(N), string(N), varbinary(N)
    # Must appear in order of specificity: nvarchar before varchar!
    pattern = r'(nvarchar|varchar|varbinary|char|string)\s*\(([+-]?\d+)\)'
    match = re.search(pattern, raw_type, re.IGNORECASE)
    
    if match:
        type_keyword = match.group(1).lower()
        length_str = match.group(2)
        length = int(length_str)
        
        # Check for zero length
        if length == 0:
            return (False, Msg.ERR_STRING_ZERO_LENGTH.format(
                type=raw_type, attr=attr_name, name=class_name
            ), warnings, None)
        
        # Check for negative length
        if length < 0:
            return (False, Msg.ERR_STRING_NEGATIVE_LENGTH.format(
                type=raw_type, attr=attr_name, name=class_name
            ), warnings, None)
        
        # Check for excessive VARCHAR length (warn, don't error)
        if type_keyword in ['varchar', 'nvarchar', 'varbinary'] and length > 65535:
            warnings.append(Msg.WARN_EXCESSIVE_STRING_LENGTH.format(
                attr=attr_name, name=class_name, type=raw_type, length=length
            ))
        
        # Check for excessive CHAR length (warn, don't error)
        if type_keyword == 'char' and length > 255:
            warnings.append(Msg.WARN_EXCESSIVE_CHAR_LENGTH.format(
                attr=attr_name, name=class_name, type=raw_type, length=length
            ))
        
        return (True, None, warnings, None)
    
    # Check for missing parentheses: varchar, char, etc. without (N).
    # Missing length is "information omitted", not "actively wrong": apply the
    # canonical default (varchar(255)) with a warning instead of blocking.
    if re.search(r'\b(varchar|char|nvarchar|varbinary|string)\b', raw_type, re.IGNORECASE):
        if '(' not in raw_type:
            warnings.append(Msg.WARN_STRING_MISSING_LENGTH.format(
                attr=attr_name, name=class_name
            ))
            return (True, None, warnings, 'varchar(255)')

    # Not a string type - no validation needed
    return (True, None, warnings, None)


def validate_decimal_type(raw_type, attr_name, class_name):
    """
    Validates DECIMAL, NUMERIC type parameters.
    Returns: (is_valid, error_message, warnings_list)
    """
    warnings = []
    
    # Pattern: decimal(precision, scale) or numeric(precision, scale)
    pattern = r'(decimal|numeric)\s*\(\s*([+-]?\d+)\s*,\s*([+-]?\d+)\s*\)'
    match = re.search(pattern, raw_type, re.IGNORECASE)
    
    if match:
        type_keyword = match.group(1)
        precision = int(match.group(2))
        scale = int(match.group(3))
        
        # Check for zero precision
        if precision == 0:
            return (False, Msg.ERR_DECIMAL_ZERO_PRECISION.format(
                type=raw_type, attr=attr_name, name=class_name
            ), warnings, None)
        
        # Check for negative precision
        if precision < 0:
            return (False, Msg.ERR_DECIMAL_NEGATIVE_PRECISION.format(
                type=raw_type, attr=attr_name, name=class_name
            ), warnings, None)
        
        # Check for negative scale
        if scale < 0:
            return (False, Msg.ERR_DECIMAL_NEGATIVE_SCALE.format(
                type=raw_type, attr=attr_name, name=class_name
            ), warnings, None)
        
        # Check scale > precision
        if scale > precision:
            return (False, Msg.ERR_DECIMAL_SCALE_EXCEEDS_PRECISION.format(
                type=raw_type, attr=attr_name, name=class_name,
                scale=scale, precision=precision
            ), warnings, None)
        
        # Check for excessive precision (warn, don't error)
        if precision > 65:
            warnings.append(Msg.WARN_EXCESSIVE_DECIMAL_PRECISION.format(
                attr=attr_name, name=class_name, type=raw_type, precision=precision
            ))
        
        # Check for excessive scale (warn, don't error)
        if scale > 30:
            warnings.append(Msg.WARN_EXCESSIVE_DECIMAL_SCALE.format(
                attr=attr_name, name=class_name, type=raw_type, scale=scale
            ))
        
        return (True, None, warnings, None)
    
    # Check for decimal/numeric without parameters. Missing parameters is
    # "information omitted", not "actively wrong": apply the canonical default
    # (decimal(10,2)) with a warning instead of blocking.
    if re.search(r'\b(decimal|numeric)\b', raw_type, re.IGNORECASE):
        if '(' not in raw_type:
            warnings.append(Msg.WARN_DECIMAL_MISSING_PARAMS.format(
                attr=attr_name, name=class_name
            ))
            return (True, None, warnings, 'decimal(10,2)')
    
    # Not a decimal type - no validation needed
    return (True, None, warnings, None)


def validate_numeric_type(raw_type, attr_name, class_name):
    """
    Validates integer/float numeric type parameters (INT, BIGINT, FLOAT, DOUBLE,
    SMALLINT, TINYINT, MEDIUMINT, REAL). DECIMAL/NUMERIC are handled separately.
    Applies the shared principle: an absent parameter is the canonical form and
    passes; a present-but-invalid parameter (non-positive-integer) blocks.
    Returns: (is_valid, error_message, warnings_list, replacement_type_or_None)
    """
    warnings = []
    numeric_kw = r'\b(int|integer|bigint|smallint|tinyint|mediumint|float|double|real)\b'
    # A numeric type carrying a parameter, e.g. INT(11), FLOAT(-3), INT(abc).
    param_match = re.search(numeric_kw + r'\s*\(([^)]*)\)', raw_type, re.IGNORECASE)
    if param_match:
        inner = param_match.group(2).strip()
        # Valid: a single positive integer (MySQL display width, e.g. INT(11)).
        if re.fullmatch(r'\+?\d+', inner) and int(inner) > 0:
            return (True, None, warnings, None)
        # Present but invalid: non-integer, zero, or negative.
        return (False, Msg.ERR_NUMERIC_INVALID_PARAM.format(
            type=raw_type, attr=attr_name, name=class_name
        ), warnings, None)
    # Absent parameter (INT, BIGINT without parentheses) is the canonical form.
    return (True, None, warnings, None)


def validate_type_parameters(raw_type, attr_name, class_name):
    """
    Master validation function for all type parameter checks.
    Returns: (is_valid, error_message, warnings_list, replacement_type_or_None)
    The 4th element, when not None, is a canonical default the caller should
    write back to the column (used when a parameter was omitted).
    """
    if not raw_type or not str(raw_type).strip():
        # Empty type: the caller is responsible for deciding whether this is an
        # error (pk_ columns) or a fallback (regular columns). Return valid here
        # so the caller's explicit check runs first.
        return (True, None, [], None)
    
    raw_type_clean = str(raw_type).strip().lower()
    warnings = []
    
    # Check for malformed syntax (double parentheses, brackets, etc.)
    if re.search(r'(\(\(|\)\)|[\[\]])', raw_type_clean):
        return (False, Msg.ERR_MALFORMED_TYPE.format(
            type=raw_type, attr=attr_name, name=class_name
        ), warnings, None)
    
    # Validate string types
    is_valid, error, string_warnings, string_repl = validate_string_type(raw_type_clean, attr_name, class_name)
    warnings.extend(string_warnings)
    if not is_valid:
        return (False, error, warnings, None)
    if string_repl:
        return (True, None, warnings, string_repl)
    
    # Validate decimal types
    is_valid, error, decimal_warnings, decimal_repl = validate_decimal_type(raw_type_clean, attr_name, class_name)
    warnings.extend(decimal_warnings)
    if not is_valid:
        return (False, error, warnings, None)
    if decimal_repl:
        return (True, None, warnings, decimal_repl)
    
    # Validate numeric (integer/float) parameters
    is_valid, error, numeric_warnings, _ = validate_numeric_type(raw_type_clean, attr_name, class_name)
    warnings.extend(numeric_warnings)
    if not is_valid:
        return (False, error, warnings, None)
    
    # All validations passed
    return (True, None, warnings, None)


# ==============================================================================
# MAIN VALIDATION FUNCTION (Unchanged structure, enhanced type checking)
# ==============================================================================

def validate_model(classes_dict, relationships_list):
    """
    Phase 2: Enforces relational integrity rules and detects modeling errors.
    Enhanced with comprehensive type parameter validation.
    Returns: warnings_list
    """
    warnings_list = []
    
    if not classes_dict:
        raise ValueError(Msg.ERR_EMPTY_MODEL)
    
    seen_classes = set()
    # SQL reserved words — checked against both class names and attribute names.
    reserved = {
        # --- Original List ---
        'TABLE', 'SELECT', 'UPDATE', 'DELETE', 'INSERT', 'USER', 'ORDER', 'GROUP', 'CREATE',
        'PROCEDURE', 'FUNCTION', 'VIEW', 'INDEX', 'TRIGGER', 'DATABASE', 'SCHEMA', 'ALTER', 'DROP',
        'GRANT', 'REVOKE', 'FROM', 'WHERE', 'JOIN', 'AS', 'ON', 'IN', 'INTO', 'VALUES',

        # --- Common UML Traps (Business terms that double as SQL commands) ---
        'KEY', 'LIMIT', 'CONDITION', 'CALL', 'RETURN', 'SHOW', 'SET', 'MATCH', 'ACTION', 
        'SYSTEM', 'ROLE', 'OPTION',

        # --- Structure and Constraints ---
        'PRIMARY', 'FOREIGN', 'REFERENCES', 'CONSTRAINT', 'CHECK', 'DEFAULT', 'UNIQUE', 'COLUMN',

        # --- Data Types (Often accidentally used as attribute names) ---
        'DATE', 'TIME', 'TIMESTAMP', 'FLOAT', 'DOUBLE', 'DECIMAL', 'NUMERIC', 'INT', 
        'INTEGER', 'CHAR', 'VARCHAR', 'BLOB', 'TEXT',

        # --- Operators and Flow Control ---
        'AND', 'OR', 'NOT', 'IS', 'NULL', 'LIKE', 'BETWEEN', 'EXISTS', 'ANY', 'ALL', 'SOME',
        'CASE', 'WHEN', 'THEN', 'ELSE', 'END', 'IF',

        # --- Query Modifiers ---
        'ASC', 'DESC', 'DISTINCT', 'OUTER', 'INNER', 'LEFT', 'RIGHT', 'FULL', 
        'UNION', 'EXCEPT', 'INTERSECT', 'HAVING', 'BY', 'FOR', 'WITH'
    }

    for node_id, data in classes_dict.items():
        name = data.get('table_name', '').strip()
        
        if not name or name.upper().startswith('UNNAMED'):
            raise ValueError(Msg.ERR_UNNAMED_CLASS.format(id=node_id))

        if name.upper() in seen_classes:
            raise ValueError(Msg.ERR_DUPLICATE_CLASS.format(name=name))
        seen_classes.add(name.upper())

        if name.upper() in reserved:
            raise ValueError(Msg.ERR_RESERVED_CLASS.format(name=name))

        raw_name = data.get('raw_name', '')
        if raw_name and raw_name.upper() != name:
            warnings_list.append(Msg.WARN_NORMALIZATION.format(raw=raw_name, clean=name))

    valid_types = [
        'int', 'bigint', 'smallint', 'tinyint', 'mediumint',
        'varchar', 'char', 'text', 'tinytext', 'mediumtext', 'longtext',
        'decimal', 'numeric', 'float', 'double', 'real',
        'date', 'time', 'datetime', 'timestamp', 'year',
        'boolean', 'bool',
        'blob', 'tinyblob', 'mediumblob', 'longblob',
        'json', 'uuid', 'enum',
        'varbinary', 'nvarchar', 'clob', 'string', 'interval'
    ]

    assoc_class_targets = {
        rel['target_id']
        for rel in relationships_list
        if rel['type'] == 'Annotation Edge'
    }
    subclass_ids = {
        rel['source_id']
        for rel in relationships_list
        if rel['type'] == 'Generalization'
    }
    suppress_empty_warn = assoc_class_targets | subclass_ids
    
    for node_id, data in classes_dict.items():
        c_name = data['table_name'].upper()
        seen_attrs = set()
        
        user_attrs = data.get('columns', [])
        if not user_attrs and node_id not in suppress_empty_warn:
            warnings_list.append(Msg.WARN_EMPTY_TABLE.format(name=c_name))

        pk_prefixed = [col for col in data.get('columns', [])
                       if str(col.get('name', '')).upper().startswith('PK_')]

        if len(pk_prefixed) > 1:
            # Allow composite pk_ on non-subclass tables (user-defined composite PK).
            # Only block when the class is a subclass — because the child already
            # inherits a PK from its parent, and a second user-defined pk_ would
            # create a hybrid composite PK that breaks FK propagation (DD08).
            if node_id in subclass_ids:
                cols_str = ', '.join(str(c['name']) for c in pk_prefixed)
                raise ValueError(Msg.ERR_MULTIPLE_PKS.format(
                    name=c_name, count=len(pk_prefixed), cols=cols_str
                ))

        for pk_col in pk_prefixed:
            suffix = str(pk_col['name'])[3:]
            pk_col['name'] = suffix
            pk_col['is_pk'] = True

        for col in data.get('columns', []):
            attr_name = col.get('name', '').strip().upper()
            if not attr_name: continue
            
            if attr_name in seen_attrs:
                raise ValueError(Msg.ERR_DUPLICATE_ATTR.format(name=c_name, attr=attr_name))
            seen_attrs.add(attr_name)

            if attr_name in reserved:
                raise ValueError(Msg.ERR_RESERVED_ATTR.format(attr=attr_name, name=c_name))

            # ============ ENHANCED TYPE VALIDATION ============
            raw_type = str(col.get('type') or '').strip()
            is_pk_col = col.get('is_pk', False)

            # Empty type: strict for PKs, permissive fallback for regular columns.
            # PKs must have an explicit type because every FK that references this
            # table will inherit that type. A VARCHAR PK would propagate across the
            # entire schema silently, which is a structural integrity problem.
            if not raw_type:
                if is_pk_col:
                    raise ValueError(Msg.ERR_PK_NO_TYPE.format(
                        attr=attr_name, name=c_name
                    ))
                else:
                    col['type'] = 'varchar(255)'
                    warnings_list.append(Msg.WARN_TYPE_FALLBACK_EMPTY.format(
                        attr=attr_name, name=c_name
                    ))
                    continue  # Nothing more to validate for this column

            # Run comprehensive type parameter validation (varchar length, decimal scale, etc.)
            is_valid, error, type_warnings, replacement = validate_type_parameters(raw_type, attr_name, c_name)
            warnings_list.extend(type_warnings)

            if not is_valid:
                raise ValueError(error)

            # A parameter was omitted (string without length, decimal without
            # params): the validator returned a canonical default to write back.
            if replacement:
                col['type'] = replacement
                continue  # Default is valid by construction; nothing more to check.

            # Unknown type: always fall back to VARCHAR(255) with a warning
            raw_type_lower = raw_type.lower()
            if not any(v in raw_type_lower for v in valid_types):
                original = col.get('type', 'None')
                col['type'] = 'varchar(255)'
                warnings_list.append(Msg.WARN_TYPE_FALLBACK.format(
                    attr=attr_name, name=c_name, orig=original
                ))
            # ============ END ENHANCED TYPE VALIDATION ============

    # Relationship validation (unchanged)
    sql_supported = ['UndirectedAssociation', 'Aggregation', 'Composition', 'Generalization', 'Annotation Edge']
    connected_nodes = set()
    
    for rel in relationships_list:
        rel_type = rel.get('type')
        src_id = rel.get('source_id')
        tgt_id = rel.get('target_id')
        src_name = classes_dict.get(src_id, {}).get('table_name', 'Unknown')
        tgt_name = classes_dict.get(tgt_id, {}).get('table_name', 'Unknown')

        if not src_id or not tgt_id:
            # Identify which end is connected and get the name of the connected node for a clearer error message
            connected_node_id = src_id if src_id else tgt_id
            node_name = "Completely Floating Element"
            
            # Finding the name of the connected node/class if one end is connected
            if connected_node_id in classes_dict:
                node_name = classes_dict[connected_node_id].get('table_name', 'Unknown Class')
            
            raise ValueError(Msg.ERR_DANGLING_REL.format(
                rel_type=rel_type, 
                node_name=node_name
            ))
        
        connected_nodes.add(src_id)
        connected_nodes.add(tgt_id)

        if rel_type == 'Generalization':
            card_start = rel.get('cardinality_start', '').strip()
            card_end = rel.get('cardinality_end', '').strip()
            if card_start or card_end:
                raise ValueError(Msg.ERR_CARD_INHERITANCE.format(src=src_name, tgt=tgt_name))

        elif rel_type in sql_supported and rel_type != 'Annotation Edge':
            card_start = rel.get('cardinality_start', '').strip()
            card_end = rel.get('cardinality_end', '').strip()

            if not card_start or not card_end:
                raise ValueError(Msg.ERR_MISSING_CARD.format(src=src_name, tgt=tgt_name))

            if re.match(r'^[A-Za-z_]', card_start) and re.match(r'^[\d*]', rel.get('role_start', '')):
                raise ValueError(Msg.ERR_SWAPPED_FIELDS.format(src=src_name, tgt=tgt_name))
            if re.match(r'^[A-Za-z_]', card_end) and re.match(r'^[\d*]', rel.get('role_end', '')):
                raise ValueError(Msg.ERR_SWAPPED_FIELDS.format(src=src_name, tgt=tgt_name))

            # A multiplicity the rules engine cannot classify would otherwise make
            # the relationship vanish from the schema without any message.
            for _card in (card_start, card_end):
                if not is_valid_cardinality(_card):
                    raise ValueError(Msg.ERR_INVALID_CARD.format(src=src_name, tgt=tgt_name, card=_card))
            # Composition with N:M is semantically invalid: a part belongs to exactly
            # one whole. Block only when BOTH ends are "many" (*, n, m) — a composition
            # with one "many" end (1—* or *—1) is a valid 1:N in either orientation.
            # BOUML expresses composition as UndirectedAssociation + aggregation='composite'
            # rather than a distinct 'Composition' type, so resolve the aggregation here to
            # make this check fire for both parsers (Signavio emits 'Composition' directly).
            _resolved_type = rel_type
            if rel_type == 'UndirectedAssociation' and rel.get('aggregation', 'none') == 'composite':
                _resolved_type = 'Composition'
            if _resolved_type == 'Composition':
                start_many = is_many(card_start)
                end_many   = is_many(card_end)
                if start_many and end_many:
                    raise ValueError(Msg.ERR_COMPOSITION_NM.format(src=src_name, tgt=tgt_name))

        elif rel_type not in ['Annotation Edge']:
            raise ValueError(Msg.ERR_UNSUPPORTED_REL.format(rel_type=rel_type, src=src_name, tgt=tgt_name))

    # [HYBRID PK DETECTION] A class cannot take its identity both from inheritance
    # and from existence-dependence on a whole. This happens when a class is
    # simultaneously a SUBCLASS (source of a Generalization -> inherits the
    # parent's PK) and the PART of a non-self 1:N composition (target of a
    # Composition whose "many" end makes it a weak entity, adding the whole's key
    # to its PK). The result is a hybrid PK (inherited key + weak-entity FK).
    #
    # This is decided purely from the relationships, so it does NOT overlap with
    # ERR_CONFLICTING_PK (which fires for a subclass with a user-defined pk_).
    # It also does NOT catch the legitimate cases:
    #   - a subclass targeted by a plain association (FK not promoted to PK);
    #   - a weak entity that is not a subclass (normal composition);
    #   - a subclass whose SUPERCLASS is itself a weak entity — the subclass
    #     inherits a composite PK by inheritance but is not itself the part of a
    #     composition, so it is not in `weak_parts` (this is the FCP pattern and
    #     must pass).
    def _hybrid_resolved_type(_r):
        _t = _r.get('type')
        if _t == 'UndirectedAssociation':
            _agg = _r.get('aggregation', 'none')
            if _agg == 'composite': return 'Composition'
            if _agg == 'shared':    return 'Aggregation'
        return _t

    def _hybrid_is_many(_card):
        return is_many(_card)

    _subclass_ids = {r.get('source_id') for r in relationships_list
                     if r.get('type') == 'Generalization'}
    _weak_part_ids = {r.get('target_id') for r in relationships_list
                      if _hybrid_resolved_type(r) == 'Composition'
                      and r.get('source_id') != r.get('target_id')
                      and _hybrid_is_many(r.get('cardinality_end', ''))}
    for _cid in (_subclass_ids & _weak_part_ids):
        if _cid not in classes_dict:
            continue
        _name = classes_dict[_cid].get('table_name', 'Unknown')
        _parent = next((classes_dict.get(r.get('target_id'), {}).get('table_name', '?')
                        for r in relationships_list
                        if r.get('type') == 'Generalization' and r.get('source_id') == _cid), '?')
        _whole = next((classes_dict.get(r.get('source_id'), {}).get('table_name', '?')
                       for r in relationships_list
                       if _hybrid_resolved_type(r) == 'Composition'
                       and r.get('target_id') == _cid
                       and r.get('source_id') != r.get('target_id')
                       and _hybrid_is_many(r.get('cardinality_end', ''))), '?')
        raise ValueError(Msg.ERR_HYBRID_PK.format(name=_name, parent=_parent, whole=_whole))

    isolated = [
        classes_dict[n]['table_name']
        for n in classes_dict
        if n not in connected_nodes and n not in suppress_empty_warn
    ]
    if isolated:
        raise ValueError(Msg.ERR_ISOLATED_CLASS.format(name=isolated[0]))

    unique_pairs = {}
    for rel in relationships_list:
        if rel['type'] in sql_supported and rel['type'] != 'Generalization':
            src = rel.get('source_id')
            tgt = rel.get('target_id')
            key = tuple(sorted([src, tgt]))
            role_start = rel.get('role_start', '').strip()
            role_end = rel.get('role_end', '').strip()
            rel_name = rel.get('name', '').strip()

            if key not in unique_pairs:
                unique_pairs[key] = []
            unique_pairs[key].append((role_start, role_end, rel_name))

    for (id1, id2), roles_list in unique_pairs.items():
        if len(roles_list) > 1:
            all_have_roles = all(
                (r_start or r_end or r_name) for r_start, r_end, r_name in roles_list
            )
            if not all_have_roles:
                c1_name = classes_dict.get(id1, {}).get('table_name', 'Unknown')
                c2_name = classes_dict.get(id2, {}).get('table_name', 'Unknown')
                raise ValueError(Msg.ERR_AMBIGUOUS_REL.format(c1=c1_name, c2=c2_name))

    parents = {rel['source_id']: rel['target_id']
               for rel in relationships_list if rel['type'] == 'Generalization'}
    for child in parents:
        visited = set()
        current = child
        while current in parents:
            if current in visited:
                c_name = classes_dict.get(current, {}).get('table_name', 'Unknown')
                raise ValueError(Msg.ERR_CIRCULAR_INHERIT.format(name=c_name))
            visited.add(current)
            current = parents[current]

    return warnings_list