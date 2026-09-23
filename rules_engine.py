# ==============================================================================
# RULES_ENGINE.PY
# ==============================================================================
from validator import Msg, is_many, has_finite_bound, describe_cardinality_mapping
import itertools
_FKG_SEQ = itertools.count(1)   # one fk_group per injected FK, even to the same table

def _get_pk_type(class_data):
    """
    Extracts the data type of the Primary Key from a given class.
    Defaults to 'integer' if no explicit PK is found.
    """
    for col in class_data.get('columns', []):
        if col.get('is_pk'):
            raw_type = str(col.get('type', 'integer')).lower()
            clean_type = raw_type.replace(' primary key', '').replace(' not null', '').replace(' null', '').strip()
            return clean_type
    return "integer"

def _get_pk_col_name(class_data):
    """
    Returns the actual PK column name from a class, or 'ID' if none is defined yet.
    The 'ID' fallback is intentional: tables with no user-defined pk_ attribute will
    receive a surrogate named TABLE_ID from sql_generator, so FK column names that
    fall back here remain consistent with the eventual surrogate column name.
    """
    return next(
        (c['name'] for c in class_data.get('columns', []) if c.get('is_pk')),
        'ID'
    )

def _get_pk_cols(class_data):
    """
    [COMPOSITE FK SUPPORT] Returns ALL PK columns as a list of column dicts.
    Used to detect composite PKs and inject multi-column FK groups.
    Returns an empty list if no PK columns are found.
    """
    return [c for c in class_data.get('columns', []) if c.get('is_pk')]

def _is_name_match(col_name, table_name):
    """
    [NAME MATCHING HELPER] Checks if a column name matches a table name.
    Allows substring matching (e.g. 'perfil' matches 'perfilacesso')
    but requires at least 3 characters to prevent greedy false positives.
    [FIX] Excludes generic single-word names (id, cod, num, key, ref...)
    that are too common to make meaningful matches — they always fall back
    to positional order, preventing false positives like pk_id matching PRODUTO.
    """
    GENERIC_NAMES = {'id', 'cod', 'num', 'key', 'ref', 'seq', 'nr', 'no'}
    c = col_name.lower().replace('pk_', '').replace('fk_', '').strip('_')
    t = table_name.lower()
    if c in GENERIC_NAMES: return False   # too generic — never name-match
    if c == t: return True
    if len(c) >= 3 and ((c in t) or (t in c)): return True
    return False

def _match_pk_cols_to_classes(user_pk_cols, source_class, target_class):
    """
    [NAME MATCHING] Maps user-defined pk_ columns to source or target class
    by checking if the class table name is a substring of the pk_ column name.
    Supports N >= 2 pk_ columns (N-ary association classes).

    Returns (assignments, ambiguous_cols, matched_by_name):
      assignments     : dict {col_name → 'source' | 'target'}
      ambiguous_cols  : list of descriptive strings for unresolved columns
      matched_by_name : True if all cols were resolved without ambiguity
    """
    s_name = source_class['table_name']
    t_name = target_class['table_name']
    assignments    = {}
    ambiguous_cols = []

    for pk_col in user_pk_cols:
        col_name  = pk_col['name']
        src_match = _is_name_match(col_name, s_name)
        tgt_match = _is_name_match(col_name, t_name)

        if src_match and not tgt_match:
            assignments[col_name] = 'source'
        elif tgt_match and not src_match:
            assignments[col_name] = 'target'
        elif src_match and tgt_match:
            ambiguous_cols.append(
                f"'{col_name}' (matches both {s_name.upper()} and {t_name.upper()})")
        else:
            ambiguous_cols.append(
                f"'{col_name}' (matches neither {s_name.upper()} nor {t_name.upper()} "
                f"— generic name or unrelated prefix?)")

    matched_by_name = len(ambiguous_cols) == 0
    return assignments, ambiguous_cols, matched_by_name

def _is_many(card):
    """Delegates to validator.is_many (shared definition)."""
    return is_many(card)

def _get_safe_column_name(target_class, base_name, warnings_list):
    """
    Anti-collision logic: Ensures the column name does not already exist in the table.
    If it exists, appends _2, _3, etc., until a unique name is found.
    Logs a warning to the audit report if an automatic rename was required.
    """
    existing = [col.get('name').upper() for col in target_class.get('columns', []) if col.get('name')]
    safe_name = base_name.upper()
    
    if safe_name in existing:
        counter = 2
        while safe_name in existing:
            safe_name = f"{base_name.upper()}_{counter}"
            counter += 1
            
        table_name = target_class.get('table_name', 'Unknown')
        warnings_list.append(Msg.WARN_COLLISION.format(table=table_name, col=safe_name))
        
    return safe_name

def inject_foreign_key(classes_dict, target_id, referenced_id, warnings_list, role_name="", is_unique=False, is_pk=False, is_nullable=False, on_delete="restrict"):
    """
    Injects a cleanly named Foreign Key column into the target table.
    Uses the universal anti-collision mechanism to prevent duplicate column names.
    [COMPOSITE FK SUPPORT] When the referenced class has a composite PK,
    injects N FK columns tagged with a shared fk_group identifier so that
    sql_generator can emit a single multi-column ALTER TABLE constraint.
    """
    target_class = classes_dict.get(target_id)
    referenced_class = classes_dict.get(referenced_id)
    if not target_class or not referenced_class: return

    ref_name = referenced_class['table_name'].upper()
    null_status = "null" if is_nullable else "not null"

    # --------------------------------------------------------------------------
    # [NEW] MANUAL PK REUSE (TERNARY/N-ARY ASSOCIATIONS)
    # Check if the target class already has a manual pk_ column that matches
    # the referenced table's name. If so, convert it to an FK instead of
    # injecting a new duplicate column.
    # --------------------------------------------------------------------------
    # Guard: never reuse a manual pk_ as FK when the call is self-referencing
    # (target == referenced). A column like pk_NúmeroDaSecção on SECCAO must
    # not be converted to an FK pointing to SECCAO itself just because the
    # string "seccao" appears inside "numerodaseccao".
    _is_self_ref_call = (target_id == referenced_id)

    for existing_col in target_class['columns']:
        # We only hijack manual PKs that are not already FKs
        if (existing_col.get('is_pk') and not existing_col.get('is_fk')
                and not _is_self_ref_call):
            if _is_name_match(existing_col['name'], ref_name):
                pk_col_name = _get_pk_col_name(referenced_class)
                pk_type = _get_pk_type(referenced_class)
                
                # --- EDGE CASE 1: STRICT TYPE MATCHING ---
                # Check if the user's manual PK type matches the referenced PK type.
                # If not, throw a fatal error to prevent invalid SQL generation.
                user_raw_type = str(existing_col.get('type', 'varchar(255)')).lower()
                user_clean_type = user_raw_type.replace(' not null', '').replace(' null', '').strip()
                
                if pk_type not in user_clean_type and user_clean_type not in pk_type:
                    raise ValueError(Msg.ERR_FK_TYPE_MISMATCH.format(
                        table=target_class['table_name'],
                        col=existing_col['name'],
                        user_type=user_clean_type,
                        ref_table=referenced_class['table_name'],
                        ref_type=pk_type
                    ))
                
                # Transform the existing manual PK into an active FK
                existing_col['is_fk'] = True
                existing_col['references_table'] = referenced_class['table_name']
                existing_col['references_pk'] = pk_col_name
                existing_col['on_delete'] = on_delete
                
                warnings_list.append(Msg.WARN_PK_REUSED.format(
                    table=target_class['table_name'], 
                    col=existing_col['name'], 
                    ref_table=referenced_class['table_name']
                ))
                return

    # --- COMPOSITE PK PATH ---
    pk_cols = _get_pk_cols(referenced_class)
    if len(pk_cols) > 1:
        group_id = f"fkg_{ref_name}_{id(target_class)}_{next(_FKG_SEQ)}"
        for pk_col in pk_cols:
            pk_col_name = pk_col['name']
            if role_name:
                clean_role = role_name.strip().replace(" ", "_").upper()
                raw_fk_name = f"FK_{clean_role}_{ref_name}_{pk_col_name}"
            else:
                raw_fk_name = f"FK_{ref_name}_{pk_col_name}"
            fk_col_name = _get_safe_column_name(target_class, raw_fk_name, warnings_list)
            pk_raw_type = str(pk_col.get('type', 'integer')).lower()
            pk_type = pk_raw_type.replace(' not null', '').replace(' null', '').strip()
            target_class['columns'].append({
                "name": fk_col_name,
                "type": f"{pk_type} {null_status}",
                "is_fk": True,
                "fk_group": group_id,
                "references_table": referenced_class['table_name'],
                "references_pk": pk_col_name,
                "is_unique": False,
                "fk_unique": is_unique,   # 1:1 -> the column group is unique as a whole
                "is_pk": is_pk,
                "on_delete": on_delete
            })
        return

    # --- SINGLE PK PATH ---
    pk_col = _get_pk_col_name(referenced_class)

    # --------------------------------------------------------------------------
    # CLEAN FOREIGN KEY NAMING LOGIC
    # --------------------------------------------------------------------------
    if role_name:
        clean_role = role_name.strip().replace(" ", "_").upper()
        raw_fk_name = f"FK_{clean_role}_{ref_name}_{pk_col}"
    else:
        raw_fk_name = f"FK_{ref_name}_{pk_col}"

    fk_name = _get_safe_column_name(target_class, raw_fk_name, warnings_list)

    pk_type = _get_pk_type(referenced_class)

    new_fk_column = {
        "name": fk_name,
        "type": f"{pk_type} {null_status}",
        "is_fk": True,
        "references_table": referenced_class['table_name'],
        "references_pk": pk_col,
        "is_unique": is_unique,
        "is_pk": is_pk,
        "on_delete": on_delete
    }

    target_class['columns'].append(new_fk_column)

def create_junction_table(classes_dict, source_id, target_id, warnings_list, rel_name=None, role_start="", role_end=""):
    """
    Creates an intermediate table for Many-to-Many (N:M) relationships.
    Handles self-referencing N:M tables cleanly.
    [BUG 1 FIX] Supports composite PK on source or target: injects N FK columns
    per side with fk_group so sql_generator emits a multi-column ALTER TABLE.
    """
    source_class = classes_dict.get(source_id)
    target_class = classes_dict.get(target_id)
    if not source_class or not target_class: return

    s_name = source_class['table_name'].upper()
    t_name = target_class['table_name'].upper()

    s_pk_type = _get_pk_type(source_class)
    t_pk_type = _get_pk_type(target_class)
    s_pk_col  = _get_pk_col_name(source_class)
    t_pk_col  = _get_pk_col_name(target_class)
    s_pk_cols = _get_pk_cols(source_class)
    t_pk_cols = _get_pk_cols(target_class)

    # Handling self-referencing Many-to-Many
    if source_id == target_id:
        table_name = s_name
        clean_rel_name = rel_name.strip().replace(" ", "_").upper() if rel_name else s_name
        table_name = f"{table_name}_{clean_rel_name}"
        col1_base_name = role_start.upper() + f"_{s_name}_{s_pk_col}" if role_start else f"{s_name}_{s_pk_col}_1"
        col2_base_name = role_end.upper()   + f"_{s_name}_{s_pk_col}" if role_end else f"{s_name}_{s_pk_col}_2"
        fk_name_1 = f"FK_{col1_base_name}"
        fk_name_2 = f"FK_{col2_base_name}"
    else:
        table_name = f"{s_name}_{t_name}"
        if rel_name:
            clean_rel_name = rel_name.strip().replace(" ", "_").upper()
            table_name = f"{table_name}_{clean_rel_name}"
        fk_name_1 = f"FK_{s_name}_{s_pk_col}"
        fk_name_2 = f"FK_{t_name}_{t_pk_col}"

    new_table_id = f"junction_{table_name}"
    existing_names = {v['table_name'].upper() for v in classes_dict.values()}
    base_table_name = table_name
    counter = 2
    while table_name.upper() in existing_names:
        table_name = f"{base_table_name}_{counter}"
        counter += 1
    new_table_id = f"junction_{table_name}"

    # [C10 FIX] For a self-referencing junction with a COMPOSITE PK, both sides
    # reference the same class with the same PK columns, so the composite branch
    # below would emit identical column names (MySQL error 1060, duplicate
    # column). Mirror what the simple branch already does for self-references:
    # qualify each side with its role name when present, else with a _1/_2
    # suffix. These qualifiers are used ONLY in the composite self-ref case; the
    # non-self, single-side composite naming is unchanged.
    _self_ref = (source_id == target_id)
    _side1_role = role_start.upper() if (role_start and _self_ref) else ""
    _side2_role = role_end.upper() if (role_end and _self_ref) else ""

    def _composite_fk_name(side, cls_name, pk_col_name):
        """Distinct FK column name for a composite side.
        side: 1 (source) or 2 (target). Only self-refs need disambiguation."""
        if not _self_ref:
            return f"FK_{cls_name}_{pk_col_name}"
        _role = _side1_role if side == 1 else _side2_role
        if _role:
            return f"FK_{_role}_{cls_name}_{pk_col_name}"
        return f"FK_{cls_name}_{pk_col_name}_{side}"

    # Build junction columns — support composite PK on either side
    junction_columns = []

    if len(s_pk_cols) > 1:
        # [C10 FIX part 2] In a self-reference s_name == t_name and new_table_id
        # is identical, so a plain fkg_{name}_{table_id} would collide with the
        # target side, fusing both sides into ONE composite FK group. The
        # generator would then emit a single constraint referencing the target's
        # PK twice (references T(A, B, A, B)) — invalid SQL. Qualify the group by
        # side, mirroring _composite_fk_name, so each side gets its own FK.
        group_id = f"fkg_{s_name}_1_{new_table_id}" if _self_ref else f"fkg_{s_name}_{new_table_id}"
        for pk_col in s_pk_cols:
            pk_col_name = pk_col['name']
            pk_raw_type = str(pk_col.get('type', 'integer')).lower()
            pk_type = pk_raw_type.replace(' not null', '').replace(' null', '').strip()
            junction_columns.append({
                "name": _composite_fk_name(1, s_name, pk_col_name),
                "type": f"{pk_type} not null",
                "is_fk": True,
                "fk_group": group_id,
                "references_table": source_class['table_name'],
                "references_pk": pk_col_name,
                "is_pk": True,
                "on_delete": "restrict"
            })
    else:
        junction_columns.append({
            "name": fk_name_1,
            "type": f"{s_pk_type} not null",
            "is_fk": True,
            "references_table": source_class['table_name'],
            "references_pk": s_pk_col,
            "is_pk": True,
            "on_delete": "restrict"
        })

    if len(t_pk_cols) > 1:
        # [C10 FIX part 2] See the source-side note above: qualify by side so a
        # self-reference produces two distinct FK groups (one per side) instead
        # of one fused group referencing the PK twice.
        group_id = f"fkg_{t_name}_2_{new_table_id}" if _self_ref else f"fkg_{t_name}_{new_table_id}"
        for pk_col in t_pk_cols:
            pk_col_name = pk_col['name']
            pk_raw_type = str(pk_col.get('type', 'integer')).lower()
            pk_type = pk_raw_type.replace(' not null', '').replace(' null', '').strip()
            junction_columns.append({
                "name": _composite_fk_name(2, t_name, pk_col_name),
                "type": f"{pk_type} not null",
                "is_fk": True,
                "fk_group": group_id,
                "references_table": target_class['table_name'],
                "references_pk": pk_col_name,
                "is_pk": True,
                "on_delete": "restrict"
            })
    else:
        junction_columns.append({
            "name": fk_name_2,
            "type": f"{t_pk_type} not null",
            "is_fk": True,
            "references_table": target_class['table_name'],
            "references_pk": t_pk_col,
            "is_pk": True,
            "on_delete": "restrict"
        })

    classes_dict[new_table_id] = {
        "table_name": table_name,
        "columns": junction_columns
    }
    warnings_list.append(Msg.WARN_JUNCTION.format(table=table_name))

def _fold_assoc_attributes(classes_dict, rel, assoc_class_id, c_start, c_end, warnings_list):
    """Association class over a 1:N or 1:1 relationship. The plain-association
    branch has already placed the FK: on the "many" side for 1:N, on the target
    for 1:1. That table has exactly one row per link, so the class's own
    attributes move onto it and no separate table is created. A name already
    used there gets the class name as prefix, so no attribute is lost."""
    assoc = classes_dict.get(assoc_class_id)
    if not assoc:
        return
    if _is_many(c_start) and not _is_many(c_end):
        holder_id = rel['source_id']
        kind = "1:N"
    else:
        holder_id = rel['target_id']
        kind = "1:N" if _is_many(c_end) else "1:1"
    holder = classes_dict.get(holder_id)
    if not holder or holder_id == assoc_class_id:
        return
    a_name = assoc['table_name'].upper()
    moved = []
    for col in assoc.get('columns', []):
        if col.get('is_fk') or col.get('references_table') or col.get('is_surrogate'):
            continue
        new_col = dict(col)
        new_col['is_pk'] = False          # it no longer identifies its own table
        base = str(col['name']).upper()
        if base.startswith('PK_'):
            base = base[3:]
        taken = {str(c.get('name', '')).upper() for c in holder.get('columns', [])}
        if base in taken:
            base = f"{a_name}_{base}"
        new_col['name'] = _get_safe_column_name(holder, base, warnings_list)
        holder['columns'].append(new_col)
        moved.append(new_col['name'])
    del classes_dict[assoc_class_id]
    warnings_list.append(Msg.WARN_ASSOC_FOLDED.format(
        assoc=a_name, kind=kind, table=holder['table_name'].upper(),
        cols=", ".join(moved) if moved else "(no attributes)"))


def transform_to_associative_table(classes_dict, source_id, target_id, assoc_class_id, warnings_list):
    """
    Transforms a standard class into an Associative Entity (UML Association Class).
    Injects foreign keys from the connected classes into it.
    If the class has no PK, the FKs become a composite PK. If it does, they remain standard FKs.
    [COMPOSITE FK SUPPORT] When source or target has a composite PK, injects N FK columns
    per side tagged with a shared fk_group so sql_generator emits a multi-column constraint.
    """
    source_class = classes_dict.get(source_id)
    target_class = classes_dict.get(target_id)
    assoc_class = classes_dict.get(assoc_class_id)
    if not all([source_class, target_class, assoc_class]): return

    s_name = source_class['table_name'].upper()
    t_name = target_class['table_name'].upper()
    a_name = assoc_class['table_name'].upper()

    s_pk_type = _get_pk_type(source_class)
    t_pk_type = _get_pk_type(target_class)

    # Detect user-defined PK columns — exclude already-injected FK columns
    # (those already have references_table set from a previous transform call)
    user_pk_cols = [col for col in assoc_class['columns']
                    if col.get('is_pk') and not col.get('references_table')]
    has_user_pk = bool(user_pk_cols)

    # [USER PK AS FK + NAME MATCHING]
    # When the user defined 2 OR MORE pk_ columns in the association class.
    if len(user_pk_cols) >= 2:
        assignments, ambiguous_cols, matched_by_name = _match_pk_cols_to_classes(
            user_pk_cols, source_class, target_class
        )
        
        # N-ary success: source and target are both mapped; any remaining pk_ keys
        # (e.g. pk_perfil for a third class) will be handled by inject_foreign_key.
        is_nary_success = ('source' in assignments.values()) and ('target' in assignments.values())
        
        src_pk_col = next((c for c in user_pk_cols if assignments.get(c['name']) == 'source'), user_pk_cols[0])
        tgt_pk_col = next((c for c in user_pk_cols if assignments.get(c['name']) == 'target'), user_pk_cols[1])
        
        # Retrieve the primary key column lists from the source and target classes
        s_pk_cols = _get_pk_cols(source_class)
        t_pk_cols = _get_pk_cols(target_class)

        # Safely extract the primary key names from the lists for reference assignment
        s_pk_name = s_pk_cols[0]['name'] if s_pk_cols else 'unknown'
        t_pk_name = t_pk_cols[0]['name'] if t_pk_cols else 'unknown'

        # Assign foreign key properties directly to the matched dictionary objects
        src_pk_col['is_fk'] = True
        src_pk_col['references_table'] = source_class['table_name']
        src_pk_col['references_pk']    = s_pk_name

        tgt_pk_col['is_fk'] = True
        tgt_pk_col['references_table'] = target_class['table_name']
        tgt_pk_col['references_pk']    = t_pk_name

        # --- AMBIGUITY AND FALLBACK HANDLING ---
        if is_nary_success:  # Use the smarter flag introduced above
            # Log successful name-based matching
            warnings_list.append(Msg.WARN_ASSOC_MATCH.format(
                table=a_name, 
                col1=src_pk_col['name'], t1=s_name, pk1=s_pk_name,
                col2=tgt_pk_col['name'], t2=t_name, pk2=t_pk_name
            ))
        else:
            if len(user_pk_cols) > 2:
                # Throw an error if 3 or more PKs exist and name mapping failed
                unmapped_cols = ", ".join([c['name'] for c in user_pk_cols])
                raise ValueError(Msg.ERR_ASSOC_AMBIGUOUS_NARY.format(
                    table=a_name, 
                    cols=unmapped_cols
                ))
            elif s_name == t_name:
                # Log self-referencing relationship fallback
                warnings_list.append(Msg.WARN_ASSOC_SELF_REF.format(
                    table=a_name, 
                    col1=src_pk_col['name'], t1=s_name, pk1=s_pk_name,
                    col2=tgt_pk_col['name'], t2=t_name, pk2=t_pk_name
                ))
            else:
                # Log standard binary positional fallback
                warnings_list.append(Msg.WARN_ASSOC_POSITIONAL.format(
                    table=a_name, 
                    col1=src_pk_col['name'], t1=s_name, pk1=s_pk_name,
                    col2=tgt_pk_col['name'], t2=t_name, pk2=t_pk_name
                ))

        # Remove the automatically generated surrogate ID column
        assoc_class['columns'] = [
            col for col in assoc_class['columns']
            if col['name'] != f"{a_name}_ID"
        ]
        return
    # --------------------------------------------------------------------------
    # Standard path: no user pk_ (or 1 pk_) — inject FK columns as usual
    # --------------------------------------------------------------------------

    # --- SOURCE SIDE ---
    s_pk_cols = _get_pk_cols(source_class)
    if len(s_pk_cols) > 1:
        # Composite PK on source: inject one FK column per PK column, grouped
        group_id = f"fkg_{s_name}_{id(assoc_class)}"
        for pk_col in s_pk_cols:
            pk_col_name = pk_col['name']
            fk_col_name = _get_safe_column_name(assoc_class, f"FK_{s_name}_{pk_col_name}", warnings_list)
            pk_raw_type = str(pk_col.get('type', 'integer')).lower()
            pk_type = pk_raw_type.replace(' not null', '').replace(' null', '').strip()
            assoc_class['columns'].append({
                "name": fk_col_name,
                "type": f"{pk_type} not null",
                "is_fk": True,
                "fk_group": group_id,
                "references_table": source_class['table_name'],
                "references_pk": pk_col_name,
                "is_pk": not has_user_pk
            })
    else:
        # Single PK on source (original path)
        s_pk_col = _get_pk_col_name(source_class)
        fk_name_1 = _get_safe_column_name(assoc_class, f"FK_{s_name}_{s_pk_col}", warnings_list)
        assoc_class['columns'].append({
            "name": fk_name_1,
            "type": f"{s_pk_type} not null",
            "is_fk": True,
            "references_table": source_class['table_name'],
            "references_pk": s_pk_col,
            "is_pk": not has_user_pk
        })

    # --- TARGET SIDE ---
    t_pk_cols = _get_pk_cols(target_class)
    if len(t_pk_cols) > 1:
        # Composite PK on target: inject one FK column per PK column, grouped
        group_id = f"fkg_{t_name}_{id(assoc_class)}"
        for pk_col in t_pk_cols:
            pk_col_name = pk_col['name']
            fk_col_name = _get_safe_column_name(assoc_class, f"FK_{t_name}_{pk_col_name}", warnings_list)
            pk_raw_type = str(pk_col.get('type', 'integer')).lower()
            pk_type = pk_raw_type.replace(' not null', '').replace(' null', '').strip()
            assoc_class['columns'].append({
                "name": fk_col_name,
                "type": f"{pk_type} not null",
                "is_fk": True,
                "fk_group": group_id,
                "references_table": target_class['table_name'],
                "references_pk": pk_col_name,
                "is_pk": not has_user_pk
            })
    else:
        # Single PK on target (original path)
        t_pk_col = _get_pk_col_name(target_class)
        fk_name_2 = _get_safe_column_name(assoc_class, f"FK_{t_name}_{t_pk_col}", warnings_list)
        assoc_class['columns'].append({
            "name": fk_name_2,
            "type": f"{t_pk_type} not null",
            "is_fk": True,
            "references_table": target_class['table_name'],
            "references_pk": t_pk_col,
            "is_pk": not has_user_pk
        })

    # STRICT ASSOCIATION CLASS: Deletes the auto-generated ID (surrogate injection)
    # ONLY if the user hasn't defined a natural PK.
    assoc_class['columns'] = [
        col for col in assoc_class['columns']
        if col['name'] != f"{assoc_class['table_name'].upper()}_ID"
    ]

def _topological_order(edges):
    """
    [SHARED KAHN HELPER] Topologically orders the nodes of a directed graph.

    Receives `edges` as a list of (from_id, to_id) pairs, where the semantics are
    "from_id must be processed before to_id" (i.e. from_id -> to_id is a
    dependency edge). For inheritance this is (parent -> child); for chained
    compositions it is (whole -> part).

    Returns a tuple (ordered_ids, unordered_ids):
      - ordered_ids   : nodes in a valid topological order (dependency before dependent)
      - unordered_ids : nodes that could never reach in-degree 0 — non-empty ONLY
                        when the graph contains a cycle. Callers use this to detect
                        and block circular structures.

    This reproduces EXACTLY the inline Kahn algorithm previously embedded in the
    inheritance Pass 1: node discovery order follows the edge list, in-degree
    counts incoming dependency edges, the ready-queue is FIFO (pop(0)), and roots
    are seeded by iterating the discovered-node set in insertion order. Preserving
    this sequence is what keeps inheritance output byte-for-byte identical.
    """
    all_nodes   = set()
    in_degree   = {}   # node -> number of unresolved predecessors
    children_of = {}   # predecessor -> list of successors

    for (from_id, to_id) in edges:
        # Insertion order into all_nodes must mirror the original inline code,
        # which added the dependent (child/part) before the dependency
        # (parent/whole). Set iteration order depends on insertion order in
        # CPython for small sets via hashing, but to be safe we reproduce the
        # exact original sequence: dependent first, then dependency.
        all_nodes.add(to_id)
        all_nodes.add(from_id)
        in_degree[to_id]   = in_degree.get(to_id, 0) + 1
        in_degree.setdefault(from_id, 0)
        children_of.setdefault(from_id, []).append(to_id)

    queue = [n for n in all_nodes if in_degree[n] == 0]
    ordered_ids = []
    while queue:
        node = queue.pop(0)
        ordered_ids.append(node)
        for child in children_of.get(node, []):
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)

    # Any node never appended to ordered_ids is stuck in a cycle.
    unordered_ids = [n for n in all_nodes if n not in set(ordered_ids)]
    return ordered_ids, unordered_ids

def apply_relational_rules(classes_dict, relationships_list):
    """
    Master function that iterates over all relationships and applies the
    correct business rules (Inheritance, 1:N, N:M, Associations).
    Returns a tuple: (processed_classes_dict, warnings_list)
    """
    warnings_list = [] # Initialize the list to track engine interventions
    mapping_log   = [] # Tracks structural decisions (weak entity, etc.) for audit
    subclasses_ids = set()
    parent_map = {}
    
    # Step 1: Map the inheritance chains
    # parent_map stores ALL parents per child to correctly handle multiple inheritance.
    # A dict-comprehension (single-value) would silently drop all but the last parent.
    for rel in relationships_list:
        if rel['type'] == 'Generalization':
            subclasses_ids.add(rel['source_id'])
            parent_map.setdefault(rel['source_id'], []).append(rel['target_id'])

    used_table_names = set()
    
    # Step 2: Validate tables and prepare PKs for inheritance
    for node_id, data in classes_dict.items():
        base_t_name = data['table_name'].upper()
        
        t_name = base_t_name
        counter = 2
        while t_name in used_table_names:
            t_name = f"{base_t_name}_{counter}"
            counter += 1
            
        used_table_names.add(t_name)
        data['table_name'] = t_name

    # Step 3: Remove redundant columns from Subclasses (Inherited attributes)
    for child_id in subclasses_ids:
        child_class = classes_dict.get(child_id)
        if not child_class: continue

        def get_all_ancestor_columns(curr_id):
            all_ancestor_cols = set()
            visited = set()
            # Use a queue so all branches of multiple inheritance are traversed,
            # not just the single-parent chain.
            queue = list(parent_map.get(curr_id, []))
            while queue:
                p_id = queue.pop(0)
                if p_id in visited:
                    continue
                visited.add(p_id)
                parent_data = classes_dict.get(p_id)
                if parent_data:
                    for c in parent_data['columns']:
                        all_ancestor_cols.add(c['name'].upper())
                queue.extend(parent_map.get(p_id, []))
            return all_ancestor_cols

        ancestor_attribute_names = get_all_ancestor_columns(child_id)
        
        new_columns = []
        for col in child_class['columns']:
            is_redundant = col['name'].upper() in ancestor_attribute_names
            is_structural = col.get('is_pk') or col.get('is_fk')
            if is_redundant and not is_structural:
                continue
            new_columns.append(col)
        child_class['columns'] = new_columns

    # Step 4: Map Association Entities
    associative_map = {}
    for rel in relationships_list:
        if rel['type'] == 'Annotation Edge':
            # source_id = the N:M association edge ID (in Signavio) or the
            # AssociationClass ID (in BOUML, where source == target == ac_id).
            # target_id = the AssociationClass node ID in both tools.
            # Pass 2 looks up by rel['edge_id'] of the N:M association, so
            # we key on source_id to make that lookup work for both parsers.
            associative_map[rel['source_id']] = rel['target_id']

    # Association classes that are also an end of some other relationship (or of
    # a generalization). These cannot be folded away over a 1:N relationship,
    # because other tables must still be able to reference them.
    _ac_ids = set(associative_map.values())
    _ac_edges = set(associative_map.keys())
    _ac_referenced = set()
    for _r in relationships_list:
        if _r['type'] == 'Annotation Edge' or _r.get('edge_id') in _ac_edges:
            continue
        for _end in (_r['source_id'], _r['target_id']):
            if _end in _ac_ids:
                _ac_referenced.add(_end)
    _ac_keep_adjust = []   # (assoc_class_id, rel) kept as a table over 1:N

    # Step 5: Detect conflicting parallel relationships (Multiple edges between same tables)
    pair_counts = {}
    valid_rel_types = ['UndirectedAssociation', 'Aggregation', 'Composition']
    for rel in relationships_list:
        # Classify before counting so conflict detection is consistent with Pass 2
        raw_type = rel['type']
        if raw_type == 'UndirectedAssociation':
            agg = rel.get('aggregation', 'none')
            if agg == 'composite': raw_type = 'Composition'
            elif agg == 'shared': raw_type = 'Aggregation'
        if raw_type in valid_rel_types:
            pair = tuple(sorted([rel['source_id'], rel['target_id']]))
            pair_counts[pair] = pair_counts.get(pair, 0) + 1

   # ==============================================================================
    # Step 6: Process Cardinalities and Generate Foreign Keys
    # FIX: TWO-PASS RELATIONSHIP PROCESSING (Prevents Race Conditions)
    # ==============================================================================
    
    # --------------------------------------------------------------------------
    # PASS 1: Resolve Inheritance (Generalization) First!
    # --------------------------------------------------------------------------
    # Generalizations must be processed parent-before-child. Without ordering,
    # a child processed before its parent calls _get_pk_type() on a parent whose
    # PK hasn't been injected yet, falling back to 'integer' regardless of the
    # parent's actual PK type. This produces int/varchar mismatches in the DB.
    #
    # Fix: topological sort of the inheritance edges using Kahn's algorithm.
    # Works identically for BOUML and Signavio because both produce the same
    # rel dict structure — only the source/target IDs differ by tool.
    # --------------------------------------------------------------------------

    # Collect only Generalization edges
    gen_rels_all = [r for r in relationships_list if r['type'] == 'Generalization']

    # [DEFERRED INHERITANCE] A generalization whose PARENT is the part of a 1:N
    # composition cannot be resolved here: the parent's composite PK is only
    # formed in Pass 2, when the composition injects the whole's key plus the
    # discriminator. Resolving it now would read an empty PK and fall back to a
    # surrogate <PARENT>_ID column that never exists, producing an invalid FK.
    # Such generalizations are deferred to Pass 4, after Pass 2 has finalized
    # every composite PK. Every other generalization keeps the original path,
    # so existing output stays byte-for-byte identical.
    _comp_part_ids = set()
    for _cr in relationships_list:
        _crt = _cr['type']
        if _crt == 'UndirectedAssociation' and _cr.get('aggregation', 'none') == 'composite':
            _crt = 'Composition'
        if (_crt == 'Composition'
                and _cr['source_id'] != _cr['target_id']
                and is_many(_cr.get('cardinality_end', ''))):
            _comp_part_ids.add(_cr['target_id'])
    # The deferral is transitive: if a parent is deferred, its own children must
    # be deferred too, because the parent's PK only exists after Pass 4 resolves
    # it. Iterate until the deferred set stops growing.
    _deferred_parent_ids = set(_comp_part_ids)
    while True:
        _newly = {r['source_id'] for r in gen_rels_all
                  if r['target_id'] in _deferred_parent_ids
                  and r['source_id'] not in _deferred_parent_ids}
        if not _newly:
            break
        _deferred_parent_ids |= _newly

    gen_rels = [r for r in gen_rels_all if r['target_id'] not in _deferred_parent_ids]
    _deferred_gen_rels = [r for r in gen_rels_all if r['target_id'] in _deferred_parent_ids]

    # Deferred generalizations must themselves run parent-before-child.
    _def_edges = [(r['target_id'], r['source_id']) for r in _deferred_gen_rels]
    if _def_edges:
        _def_order, _ = _topological_order(_def_edges)
        _def_rank = {nid: i for i, nid in enumerate(_def_order)}
        _deferred_gen_rels.sort(key=lambda r: _def_rank.get(r['source_id'], 0))

    # [REFACTORED] Kahn's topological sort now lives in the shared helper
    # _topological_order. Inheritance dependency direction is parent -> child,
    # so we pass edges as (parent_id, child_id) = (target_id, source_id).
    # The helper reproduces the exact node-discovery and queue behaviour of the
    # previous inline implementation, so the resulting order is identical.
    _gen_edges = [(r['target_id'], r['source_id']) for r in gen_rels]
    ordered_ids, _gen_unordered = _topological_order(_gen_edges)

    # Build a lookup: child_id → list of parent Generalization rels
    gen_by_child = {}
    for r in gen_rels:
        gen_by_child.setdefault(r['source_id'], []).append(r)

    # Process in topological order — parents are always resolved before children
    for node_id in ordered_ids:
        for rel in gen_by_child.get(node_id, []):
            parent_class = classes_dict.get(rel['target_id'])
            child_class  = classes_dict.get(rel['source_id'])

            if parent_class and child_class:
                parent_name     = parent_class['table_name'].upper()
                parent_pk_type  = _get_pk_type(parent_class)
                parent_pk_cols  = _get_pk_cols(parent_class)
                parent_pk_name  = next(
                    (c['name'] for c in parent_class['columns'] if c.get('is_pk')),
                    f"{parent_name}_ID"
                )

                # Check whether the child already has ANY PK column injected.
                # The old guard (parent_pk_name not in existing_cols) only prevented
                # duplicate injection when both parents share the same PK column name
                # (e.g. diamond inheritance where both paths lead to NIF). When two
                # parents have DIFFERENT PK names (e.g. RESEARCHER.ID and DOCTOR.NIF),
                # both passed the guard → both injected as is_pk=True → composite PK.
                has_any_pk = any(c.get('is_pk') for c in child_class['columns'])

                # [COMPOSITE PK SUPPORT] When the parent has a composite PK (2+ cols),
                # follow a dedicated path that propagates ALL columns with a shared
                # fk_group so the sql_generator emits one multi-column FK constraint.
                # The single-PK path below is left EXACTLY as it was (len == 1).
                if len(parent_pk_cols) > 1:
                    child_pk_names = [c['name'] for c in child_class['columns']]
                    if not has_any_pk:
                        # First (or only) parent: propagate every PK column as PK+FK.
                        group_id = f"inh_{parent_name}_{id(child_class)}"
                        for offset, pk_col in enumerate(parent_pk_cols):
                            pk_col_type = str(pk_col.get('type', 'integer')).lower()
                            pk_col_type = pk_col_type.replace(' not null', '').replace(' null', '').strip()
                            child_class['columns'].insert(offset, {
                                "name": pk_col['name'],
                                "type": f"{pk_col_type} not null",
                                "is_pk": True,
                                "is_fk": True,
                                "fk_group": group_id,
                                "references_table": parent_class['table_name'],
                                "references_pk": pk_col['name']
                            })
                    elif not any(pc['name'] in child_pk_names for pc in parent_pk_cols):
                        # Multiple inheritance with a composite-PK second parent whose
                        # column names differ from the existing ones: add them as plain
                        # multi-column FK (is_pk=False), mirroring the single-PK Case A.
                        user_defined_pks = [
                            c for c in child_class['columns']
                            if c.get('is_pk') and not c.get('is_fk')
                        ]
                        if user_defined_pks:
                            raise ValueError(Msg.ERR_CONFLICTING_PK.format(
                                name=child_class['table_name'],
                                inherited=parent_pk_cols[0]['name'],
                                user_col=user_defined_pks[0]['name'].lower()
                            ))
                        group_id = f"inhfk_{parent_name}_{id(child_class)}"
                        for pk_col in parent_pk_cols:
                            pk_col_type = str(pk_col.get('type', 'integer')).lower()
                            pk_col_type = pk_col_type.replace(' not null', '').replace(' null', '').strip()
                            fk_col_name = _get_safe_column_name(
                                child_class, f"FK_{parent_name}_{pk_col['name']}", warnings_list
                            )
                            child_class['columns'].append({
                                "name": fk_col_name,
                                "type": f"{pk_col_type} not null",
                                "is_pk": False,
                                "is_fk": True,
                                "fk_group": group_id,
                                "references_table": parent_class['table_name'],
                                "references_pk": pk_col['name']
                            })
                    else:
                        # Diamond with composite ancestor PK: columns already exist;
                        # register a multi-column extra_fk (list of column pairs).
                        child_class.setdefault('extra_fks', []).append({
                            "columns": [
                                {"column_name": pc['name'], "references_pk": pc['name']}
                                for pc in parent_pk_cols
                            ],
                            "references_table": parent_class['table_name'],
                            "on_delete": "restrict"
                        })
                    continue  # composite path handled; skip the single-PK logic below

                if not has_any_pk:
                    # First (or only) parent: inject as PK+FK — this becomes the
                    # child's primary key and FK spine.
                    child_class['columns'].insert(0, {
                        "name": parent_pk_name,
                        "type": f"{parent_pk_type} not null",
                        "is_pk": True,
                        "is_fk": True,
                        "references_table": parent_class['table_name'],
                        "references_pk": parent_pk_name
                    })
                elif parent_pk_name not in [c['name'] for c in child_class['columns']]:
                    # Distinguish between two cases that both reach this branch:
                    #
                    # Case A — Multiple inheritance (legitimate):
                    #   The child's existing PK was injected by a previous parent
                    #   (is_pk=True AND is_fk=True). A second parent with a different
                    #   PK name adds a plain FK to preserve referential integrity.
                    #   Example: WORKER_STUDENT inherits STUDENT (PK=NUM, is_fk=True)
                    #   then WORKER (PK=ID) → inject FK_WORKER_ID as is_pk=False.
                    #
                    # Case B — Conflicting user-defined PK (modeling error):
                    #   The child has a user-defined pk_ attribute (is_pk=True, is_fk=False).
                    #   Adding a Generalization on top creates a hybrid PK that silently
                    #   breaks every FK referencing this table. Block with an explicit error
                    #   so the modeler knows exactly what to fix.
                    user_defined_pks = [
                        c for c in child_class['columns']
                        if c.get('is_pk') and not c.get('is_fk')
                    ]
                    if user_defined_pks:
                        # Case B: raise early so the sql_generator defensive check
                        # is never reached. Provides a clearer error location and message.
                        raise ValueError(Msg.ERR_CONFLICTING_PK.format(
                            name=child_class['table_name'],
                            inherited=parent_pk_name,
                            user_col=user_defined_pks[0]['name'].lower()
                        ))
                    # Case A: legitimate multiple inheritance — inject as plain FK.
                    fk_col_name = _get_safe_column_name(
                        child_class,
                        f"FK_{parent_name}_{parent_pk_name}",
                        warnings_list
                    )
                    child_class['columns'].append({
                        "name": fk_col_name,
                        "type": f"{parent_pk_type} not null",
                        "is_pk": False,
                        "is_fk": True,
                        "references_table": parent_class['table_name'],
                        "references_pk": parent_pk_name
                    })
                else:
                    # Diamond inheritance — the PK column already exists (injected by
                    # the first parent path, e.g. STAFF.NIF for RESIDENT_INTERN).
                    # We must NOT add another column, but we DO need a second FK
                    # constraint so the DB enforces that this row also exists in
                    # the second parent table (e.g. RESIDENT_INTERN.NIF → PATIENT(NIF)).
                    # Without this, inserting a RESIDENT_INTERN whose NIF doesn't exist
                    # in PATIENT would silently succeed, breaking the inheritance contract.
                    child_class.setdefault('extra_fks', []).append({
                        "column_name": parent_pk_name,
                        "references_table": parent_class['table_name'],
                        "references_pk": parent_pk_name,
                        "on_delete": "restrict"
                    })

    # --------------------------------------------------------------------------
    # PASS 2: Resolve Standard Relationships (1:N, N:M, Associations)
    # --------------------------------------------------------------------------
    # [DETERMINISM FIX — GLOBAL DEPENDENCY ORDERING] A relationship must be
    # processed only after every relationship that finalizes a composite PK it
    # reads. Two kinds of relationship finalize a composite PK "late":
    #   (P1) a 1:N composition turns its `target` (the part) into a weak entity
    #        whose PK is the whole's FK(s) plus a discriminator;
    #   (P2) an N:M carrying an association class turns that association class
    #        into a table whose PK is the composite FKs of the two linked ends.
    # Any relationship that READS the PK of such a class (to build its own FK)
    # must run after the producer. Which side a relationship reads is fixed by
    # the direction of its inject_foreign_key / create_junction_table call:
    #   Composition / 1:N  -> reads the source (the "1"/whole)
    #   1:1                -> reads the source
    #   N:1                -> reads the target (the "1"); the FK goes INTO the
    #                         source, so a weak entity on the "many" side is NOT
    #                         read and creates no dependency (the imune case)
    #   N:M                -> reads BOTH ends
    #   composition whose whole is an association class -> reads that AC (P2)
    #
    # We build a directed graph over relationships (nodes = edge_id) with edges
    # "producer -> reader", topologically sort it with the shared Kahn helper,
    # and iterate Pass 2 in that order. The per-relationship processing block
    # below is UNCHANGED — only the iteration order is refined. This subsumes the
    # earlier composition->composition ordering (those are now P1 edges).
    #
    # Isolation: relationships with no dependency edge keep their original
    # relative order (stable sort on (topo_rank, original_index)), so models
    # without the late-PK pattern are byte-for-byte identical.

    def _resolved_type(_r):
        """Classify a relationship's effective type, mirroring the block below."""
        _t = _r['type']
        if _t == 'UndirectedAssociation':
            _agg = _r.get('aggregation', 'none')
            if _agg == 'composite': return 'Composition'
            if _agg == 'shared':    return 'Aggregation'
        return _t

    def _is_many_card(_c):
        return is_many(_c)

    def _reads_pk_classes(_r):
        """Set of class ids whose PK this relationship reads to build its FK."""
        _t = _r['type']
        if _t == 'Annotation Edge':
            return set()  # metadata only; the carrying N:M is the reader/producer
        _rt = _resolved_type(_r)
        _cs = _r.get('cardinality_start', '')
        _ce = _r.get('cardinality_end', '')
        if _rt == 'Composition':
            return {_r['source_id']}                          # reads whole (source)
        # An aggregation places its FK exactly like a plain association (N:M,
        # 1:N, N:1, 1:1), so it reads the same PKs.
        if _rt in ('UndirectedAssociation', 'Association', 'DirectedAssociation', 'Aggregation'):
            if _is_many_card(_cs) and _is_many_card(_ce):
                return {_r['source_id'], _r['target_id']}      # N:M reads both
            if _cs in ('1', '0..1', '') and _is_many_card(_ce):
                return {_r['source_id']}                        # 1:N reads the "1" (source)
            if _is_many_card(_cs) and _ce in ('1', '0..1', ''):
                return {_r['target_id']}                        # N:1 reads the "1" (target)
            if _cs in ('1', '0..1') and _ce in ('1', '0..1'):
                return {_r['source_id']}                        # 1:1 reads source
        return set()

    # Map each N:M edge that carries an association class -> the AC class id.
    _assoc_map = {}
    for _r in relationships_list:
        if _r['type'] == 'Annotation Edge':
            _assoc_map[_r['source_id']] = _r['target_id']

    # Producers of a late composite PK: class id -> edge_id that finalizes it.
    _pk_producer = {}
    for _r in relationships_list:
        # (P1) 1:N composition makes its target a weak entity
        if _resolved_type(_r) == 'Composition' and _r['source_id'] != _r['target_id']:
            if _is_many_card(_r.get('cardinality_end', '')):
                _pk_producer[_r['target_id']] = _r['edge_id']
        # (P2) N:M carrying an association class produces that AC's composite PK
        _acid = _assoc_map.get(_r.get('edge_id'))
        if _acid:
            _pk_producer[_acid] = _r['edge_id']

    # Build dependency edges producer_edge -> reader_edge.
    _dep_edges = []
    for _r in relationships_list:
        _r_edge = _r['edge_id']
        # reader reads the PK of a class finalized by another relationship
        for _cls in _reads_pk_classes(_r):
            _p = _pk_producer.get(_cls)
            if _p and _p != _r_edge:
                _dep_edges.append((_p, _r_edge))
        # a composition whose whole (source) is an association class depends on
        # the N:M that produces that AC — covered above because that composition
        # reads its source, which is the AC, whose producer is in _pk_producer.

    _pass2_order = list(relationships_list)  # default: unchanged

    if _dep_edges:
        _ordered_edges, _unordered_edges = _topological_order(_dep_edges)

        # ---- CYCLE DETECTION (generalized) ----
        if _unordered_edges:
            # A cycle may now involve compositions, associations and association
            # classes, so identify the classes touched by the cyclic edges and
            # raise the generalized dependency-cycle error.
            _by_edge = {_r['edge_id']: _r for _r in relationships_list}
            _cycle_class_ids = set()
            for _eid in _unordered_edges:
                _rr = _by_edge.get(_eid)
                if _rr:
                    _cycle_class_ids.add(_rr['source_id'])
                    _cycle_class_ids.add(_rr['target_id'])
            _cycle_names = ', '.join(sorted(
                classes_dict.get(_cid, {}).get('table_name', str(_cid))
                for _cid in _cycle_class_ids
                if _cid in classes_dict))
            raise ValueError(Msg.ERR_CIRCULAR_DEPENDENCY.format(names=_cycle_names))

        # Topological rank per edge_id; relationships not in the graph get a
        # sentinel rank so the stable sort keeps their original relative order.
        _rank = {eid: pos for pos, eid in enumerate(_ordered_edges)}
        _sentinel = -1  # unranked rels sort before ranked ones but keep orig order
        _pass2_order = [r for _i, r in sorted(
            enumerate(relationships_list),
            key=lambda ir: (_rank.get(ir[1]['edge_id'], _sentinel), ir[0]))]

    for rel in _pass2_order:
        rel_type = rel['type']

        # ----------------------------------------------------------------------
        # SEMANTIC CLASSIFICATION: Resolve raw aggregation flag into rel_type.
        # Parsers report the literal aggregation value from the source file.
        # The rules engine is the single place that interprets its meaning,
        # regardless of which parser or tool format produced the relationship.
        # ----------------------------------------------------------------------
        if rel_type == 'UndirectedAssociation':
            aggregation = rel.get('aggregation', 'none')
            if aggregation == 'composite':
                rel_type = 'Composition'
            elif aggregation == 'shared':
                rel_type = 'Aggregation'

        # Skip Generalizations (already processed) and unsupported types
        if rel_type not in valid_rel_types:
            continue 

        c_start = rel.get('cardinality_start', '')
        c_end = rel.get('cardinality_end', '')

        src_name = classes_dict.get(rel['source_id'], {}).get('table_name', 'Unknown')
        tgt_name = classes_dict.get(rel['target_id'], {}).get('table_name', 'Unknown')
            
        # Self-Referencing Check
        if rel['source_id'] == rel['target_id']:
            warnings_list.append(Msg.WARN_SELF_REF.format(table=src_name))
        
        pair = tuple(sorted([rel['source_id'], rel['target_id']]))
        is_conflict = pair_counts.get(pair, 0) > 1
        rel_name = rel.get('name', '').strip().replace(" ", "_")
        on_delete = "cascade" if rel_type == "Composition" else "restrict"

        # If either end has a finite bound ('6', '2..8'), the relationship is still
        # mapped (1:N/N:1/N:M) but SQL can't enforce the count — warn how it was read.
        # ASSOCIATION CLASS: the table it becomes depends on the multiplicity.
        #   N:M -> an intermediate table (its own row per link).
        #   1:N / 1:1 -> no table: the FK goes where the plain association puts
        #   it, and the class's attributes move onto that same table. Exception:
        #   over 1:N, a class that other relationships reference stays a table,
        #   keyed on the FK to the "many" side only.
        assoc_class_id = associative_map.get(rel.get('edge_id'))
        _ac_nm = bool(assoc_class_id) and _is_many(c_start) and _is_many(c_end)
        _ac_one_n = bool(assoc_class_id) and (_is_many(c_start) != _is_many(c_end))
        _ac_keep = _ac_one_n and assoc_class_id in _ac_referenced
        _ac_fold = bool(assoc_class_id) and not _ac_nm and not _ac_keep \
                   and assoc_class_id not in _ac_referenced

        if (not assoc_class_id or not (_ac_nm or _ac_keep)) \
           and (has_finite_bound(c_start) or has_finite_bound(c_end)):
            _is_self = (rel['source_id'] == rel['target_id'])
            _mapping = describe_cardinality_mapping(c_start, c_end, is_self=_is_self)
            warnings_list.append(Msg.WARN_CARDINALITY.format(
                src=src_name, tgt=tgt_name, cs=c_start, ce=c_end, mapping=_mapping))

        if assoc_class_id and (_ac_nm or _ac_keep or not _ac_fold):
            transform_to_associative_table(classes_dict, rel['source_id'], rel['target_id'], assoc_class_id, warnings_list)
            if _ac_keep:
                _ac_keep_adjust.append((assoc_class_id, rel))
            
        # Standard Many-to-Many (N:M)
        # _is_many() handles *, n, m, 0..*, 1..*, 0..n, etc. so that non-asterisk
        # many-side notations are not silently dropped.
        elif _is_many(c_start) and _is_many(c_end):
            r_start = rel.get('role_start', '')
            r_end = rel.get('role_end', '')
            create_junction_table(classes_dict, rel['source_id'], rel['target_id'], warnings_list, rel_name, r_start, r_end)
        
        # One-to-One (1:1)
        elif c_start in ['1', '0..1'] and c_end in ['1', '0..1']:
            is_self_reference = (rel['source_id'] == rel['target_id'])
            # Evaluate c_start (the opposite end to the FK injection) to determine
            # nullability — the FK is injected into the target, so its obligatoriness
            # is governed by the source-side minimum multiplicity. Mirrors the 1:N branch.
            is_nullable = True if is_self_reference else c_start.startswith('0')
            # Prefer role_end (canonical: FK goes into target), fall back to
            # role_start in case the student placed the role on the source end.
            role = (rel_name if (is_conflict and rel_name) else '') \
                   or rel.get('role_end', '') or rel.get('role_start', '')
            inject_foreign_key(classes_dict, rel['target_id'], rel['source_id'], warnings_list, role, is_unique=True, is_nullable=is_nullable, on_delete=on_delete)
        
       # One-to-Many (1:N)
        elif c_start in ['1', '0..1', ''] and is_many(c_end):
            is_self_reference = (rel['source_id'] == rel['target_id'])
            # Evaluate c_start (the "One" side) instead of c_end to determine nullability
            is_nullable = True if is_self_reference else c_start.startswith('0')
            # Prefer role_end (canonical: FK goes into target), fall back to
            # role_start in case the student placed the role on the source end.
            role = (rel_name if (is_conflict and rel_name) else '') \
                   or rel.get('role_end', '') or rel.get('role_start', '')
            _cols_before = {id(_c) for _c in classes_dict.get(rel['target_id'], {}).get('columns', [])}
            inject_foreign_key(classes_dict, rel['target_id'], rel['source_id'], warnings_list, role, is_nullable=is_nullable, on_delete=on_delete)
            if rel_type == 'Composition' and not is_self_reference and c_start.startswith('0'):
                # Optional whole (0..1): the part can exist on its own, so it cannot
                # take its identity from the whole. It keeps its own key; the link is
                # an optional FK that is still deleted with the whole (CASCADE).
                warnings_list.append(Msg.WARN_OPTIONAL_WHOLE.format(
                    whole=classes_dict.get(rel['source_id'], {}).get('table_name', '').upper(),
                    part=classes_dict.get(rel['target_id'], {}).get('table_name', '').upper()))

            # ── WEAK ENTITY (inline) ──────────────────────────────────────
            # For every Composition (non self-referencing) the child gets a
            # composite PK:  (FK_PARENT_ID, sequence_col)
            #
            # Case A — user defined pk_ attribute:
            #   sequence_col = the user pk_ column (already is_pk=True)
            #   Action: promote FK_PARENT_ID to also be part of the PK.
            #
            # Case B — no user-defined pk_:
            #   sequence_col = auto-injected CHILD_SEQUENCE_NUMBER (integer not null)
            #   Action: inject sequence column, promote FK_PARENT_ID to PK.
            # ---------------------------------------------------------------
            if rel_type == 'Composition' and not is_self_reference and not c_start.startswith('0'):
                _child_data  = classes_dict.get(rel['target_id'], {})
                _parent_name = classes_dict.get(rel['source_id'], {}).get('table_name', '').upper()

                # Locate ALL FK columns just injected for this composition.
                # When the parent has a composite PK, inject_foreign_key injects
                # multiple FK columns (one per PK column). All of them must be
                # promoted to is_pk=True to form the correct composite PK of the
                # weak entity — not just the first one found.
                _parent_fk_cols = [
                    _col for _col in _child_data.get('columns', [])
                    if (id(_col) not in _cols_before      # only this composition's FK
                        and _col.get('is_fk')
                        and _col.get('references_table', '').upper() == _parent_name
                        and not _col.get('is_pk')
                        and not _col.get('is_weak_entity_pk'))
                ]

                if _parent_fk_cols:
                    _user_pks = [c for c in _child_data.get('columns', [])
                                 if c.get('is_pk') and not c.get('is_fk')]

                    if _user_pks:
                        # ── Case A: explicit pk_ ──────────────────────────
                        for _fk_col in _parent_fk_cols:
                            _fk_col['is_pk'] = True
                            _fk_col['is_weak_entity_pk'] = True
                        _parent_pk_names = ', '.join(
                            c['name'].upper() for c in _parent_fk_cols)
                        _we_msg_a = Msg.WARN_WEAK_ENTITY_USER_PK.format(
                            child=_child_data['table_name'],
                            pk_names=_parent_pk_names,
                            user_pks=', '.join(c['name'].upper() for c in _user_pks),
                            parent=_parent_name)
                        warnings_list.append(_we_msg_a)
                        mapping_log.append(_we_msg_a)
                    else:
                        # ── Case B: no user pk_ → inject SEQUENCE_NUMBER ──
                        _base = f"{_child_data['table_name'].upper()}_SEQUENCE_NUMBER"
                        _safe = _get_safe_column_name(_child_data, _base, warnings_list)
                        _seq_col = {
                            "name":              _safe,
                            "type":              "integer not null",
                            "is_pk":             True,
                            "is_weak_entity_pk": True
                        }
                        _child_data['columns'].append(_seq_col)
                        for _fk_col in _parent_fk_cols:
                            _fk_col['is_pk'] = True
                            _fk_col['is_weak_entity_pk'] = True
                        _parent_pk_names = ', '.join(
                            c['name'].upper() for c in _parent_fk_cols)
                        _we_msg_b = Msg.WARN_WEAK_ENTITY_SEQUENCE.format(
                            child=_child_data['table_name'],
                            pk_names=_parent_pk_names,
                            seq=_safe,
                            parent=_parent_name)
                        warnings_list.append(_we_msg_b)
                        mapping_log.append(_we_msg_b)
            # ── end WEAK ENTITY ───────────────────────────────────────────

        # Many-to-One (N:1)
        elif is_many(c_start) and c_end in ['1', '0..1', '']:
            is_self_reference = (rel['source_id'] == rel['target_id'])
            # Evaluate c_end (the "One" side) instead of c_start to determine nullability
            is_nullable = True if is_self_reference else c_end.startswith('0')
            # Prefer role_start (canonical: FK goes into source), fall back to
            # role_end in case the student placed the role on the target end.
            role = (rel_name if (is_conflict and rel_name) else '') \
                   or rel.get('role_start', '') or rel.get('role_end', '')
            inject_foreign_key(classes_dict, rel['source_id'], rel['target_id'], warnings_list, role, is_nullable=is_nullable, on_delete=on_delete)

        # Association class over 1:N or 1:1: the branch above placed the FK;
        # the class's own attributes now join the table that holds it.
        if _ac_fold:
            _fold_assoc_attributes(classes_dict, rel, assoc_class_id, c_start, c_end, warnings_list)

    # --------------------------------------------------------------------------
    # PASS 3: Re-process deferred association classes with composite PK targets
    # --------------------------------------------------------------------------
    # When an association class (e.g. RespostaAluno) references a target that is
    # itself an association class (e.g. RespostaQuestao), the target may not yet
    # have its composite PK injected when Pass 2 processes it — because the
    # Questao—Aluno association that builds RespostaQuestao's PK may appear later
    # in the XML. In that case, transform_to_associative_table fell back to the
    # single-PK path (returning 'ID') and injected a stale single FK column.
    # This pass detects those stale single-column FKs and replaces them with the
    # correct composite FK group now that all PKs are fully resolved.
    # --------------------------------------------------------------------------
    for rel in relationships_list:
        if rel['type'] != 'Annotation Edge':
            continue
        assoc_class_id = rel['target_id']
        assoc_class = classes_dict.get(assoc_class_id)
        if not assoc_class:
            continue

        # Find the N:M edge this annotation points to
        nm_edge_id = rel['source_id']
        nm_rel = next((r for r in relationships_list if r.get('edge_id') == nm_edge_id), None)
        if not nm_rel:
            continue

        src_class = classes_dict.get(nm_rel['source_id'])
        tgt_class = classes_dict.get(nm_rel['target_id'])
        if not src_class or not tgt_class:
            continue

        # Check if either side now has a composite PK (more than one is_pk col)
        s_pk_cols = _get_pk_cols(src_class)
        t_pk_cols = _get_pk_cols(tgt_class)

        if len(s_pk_cols) <= 1 and len(t_pk_cols) <= 1:
            continue  # Nothing to fix — both sides are single-PK

        s_name = src_class['table_name'].upper()
        t_name = tgt_class['table_name'].upper()

        # Identify which sides have composite PKs
        composite_side_names = set()
        if len(s_pk_cols) > 1: composite_side_names.add(s_name)
        if len(t_pk_cols) > 1: composite_side_names.add(t_name)

        # If ALL FKs pointing to composite-PK sides already have fk_group,
        # Pass 2 handled them correctly — nothing to fix here.
        composite_fks = [
            c for c in assoc_class['columns']
            if c.get('is_fk')
            and c.get('references_table', '').upper() in composite_side_names
        ]
        if composite_fks and all(c.get('fk_group') for c in composite_fks):
            continue  # Already correctly injected in Pass 2

        # Remove stale FKs pointing to the composite-PK side (no fk_group)
        # and also the corresponding single-PK side FKs (to avoid _2 duplication
        # when transform re-injects them).
        both_side_names = {s_name, t_name}
        stale_cols = [
            c for c in assoc_class['columns']
            if c.get('is_fk')
            and not c.get('fk_group')
            and c.get('references_table', '').upper() in both_side_names
        ]

        if not stale_cols:
            continue  # Already correctly handled or nothing to fix

        # Remove stale columns
        stale_names = {c['name'] for c in stale_cols}
        assoc_class['columns'] = [
            c for c in assoc_class['columns'] if c['name'] not in stale_names
        ]

        # Re-run transform with all PKs now available
        has_user_pk = any(
            c.get('is_pk') and not c.get('is_fk')
            for c in assoc_class['columns']
        )
        transform_to_associative_table(
            classes_dict,
            nm_rel['source_id'],
            nm_rel['target_id'],
            assoc_class_id,
            warnings_list
        )


    # --------------------------------------------------------------------------
    # PASS 3b: Association classes kept as a table over a 1:N relationship
    # --------------------------------------------------------------------------
    # Referenced by other relationships, these could not be folded. Their key is
    # narrowed to the FK towards the "many" side, and the FK towards the "one"
    # side becomes a mandatory non-key column — so each "many" row links to at
    # most one "one" row, as the multiplicity requires. Runs after Pass 3 so a
    # composite-key re-run cannot undo it.
    for _ac_id, _arel in _ac_keep_adjust:
        _ac = classes_dict.get(_ac_id)
        if not _ac or _arel['source_id'] == _arel['target_id']:
            continue
        _start_many = _is_many(_arel.get('cardinality_start', ''))
        _many_id = _arel['source_id'] if _start_many else _arel['target_id']
        _one_id = _arel['target_id'] if _start_many else _arel['source_id']
        _one, _many = classes_dict.get(_one_id), classes_dict.get(_many_id)
        if not _one or not _many:
            continue
        _one_name = _one['table_name'].upper()
        _changed = False
        for _c in _ac['columns']:
            if _c.get('is_fk') and _c.get('is_pk') \
               and str(_c.get('references_table', '')).upper() == _one_name:
                _c['is_pk'] = False
                _t = str(_c.get('type', 'integer')).lower().replace(' not null', '').replace(' null', '').strip()
                _c['type'] = f"{_t} not null"
                _changed = True
        if _changed:
            warnings_list.append(Msg.WARN_ASSOC_KEPT.format(
                assoc=_ac['table_name'].upper(), many=_many['table_name'].upper(), one=_one_name))

    # --------------------------------------------------------------------------
    # PASS 4: Resolve deferred inheritance (parent is a composition part)
    # --------------------------------------------------------------------------
    # These generalizations were skipped in Pass 1 because the parent's primary
    # key is only finalized by Pass 2 (the composition injects the whole's key
    # plus a discriminator). Now that every composite PK exists, propagate it to
    # the child exactly like the composite-PK path in Pass 1 does.
    for _rel in _deferred_gen_rels:
        _parent = classes_dict.get(_rel['target_id'])
        _child  = classes_dict.get(_rel['source_id'])
        if not _parent or not _child:
            continue

        _parent_name    = _parent['table_name'].upper()
        _parent_pk_cols = _get_pk_cols(_parent)
        if not _parent_pk_cols:
            continue

        _has_any_pk = any(c.get('is_pk') for c in _child['columns'])
        _child_col_names = [c['name'] for c in _child['columns']]

        if not _has_any_pk:
            # First (or only) parent: propagate every PK column as PK+FK.
            _group_id = f"inh_{_parent_name}_{id(_child)}"
            for _offset, _pk_col in enumerate(_parent_pk_cols):
                _pk_type = str(_pk_col.get('type', 'integer')).lower()
                _pk_type = _pk_type.replace(' not null', '').replace(' null', '').strip()
                _child['columns'].insert(_offset, {
                    "name": _pk_col['name'],
                    "type": f"{_pk_type} not null",
                    "is_pk": True,
                    "is_fk": True,
                    "fk_group": _group_id,
                    "references_table": _parent['table_name'],
                    "references_pk": _pk_col['name']
                })
        elif not any(_pc['name'] in _child_col_names for _pc in _parent_pk_cols):
            # Multiple inheritance: the child's PK already came from another
            # parent. Mirror Pass 1's Case A — add this parent's key as a plain
            # multi-column FK (is_pk=False) so the link is not lost. A
            # user-defined pk_ on the child still conflicts and blocks.
            _user_pks = [c for c in _child['columns']
                         if c.get('is_pk') and not c.get('is_fk')]
            if _user_pks:
                raise ValueError(Msg.ERR_CONFLICTING_PK.format(
                    name=_child['table_name'],
                    inherited=_parent_pk_cols[0]['name'],
                    user_col=_user_pks[0]['name'].lower()
                ))
            _group_id = f"inhfk_{_parent_name}_{id(_child)}"
            for _pk_col in _parent_pk_cols:
                _pk_type = str(_pk_col.get('type', 'integer')).lower()
                _pk_type = _pk_type.replace(' not null', '').replace(' null', '').strip()
                _fk_name = _get_safe_column_name(
                    _child, f"FK_{_parent_name}_{_pk_col['name']}", warnings_list
                )
                _child['columns'].append({
                    "name": _fk_name,
                    "type": f"{_pk_type} not null",
                    "is_pk": False,
                    "is_fk": True,
                    "fk_group": _group_id,
                    "references_table": _parent['table_name'],
                    "references_pk": _pk_col['name']
                })
        else:
            # Diamond: the parent's columns are already present on the child;
            # register a multi-column extra_fk, as Pass 1 does.
            _child.setdefault('extra_fks', []).append({
                "columns": [
                    {"column_name": _pc['name'], "references_pk": _pc['name']}
                    for _pc in _parent_pk_cols
                ],
                "references_table": _parent['table_name'],
                "on_delete": "restrict"
            })

    return classes_dict, warnings_list, mapping_log
    # Return BOTH the dictionary and the warnings