from flask import Flask, render_template, request, jsonify, send_file
import os
import datetime
import io
import zipfile
import traceback
import tempfile
from werkzeug.utils import secure_filename

# Import custom modules
import parser_factory
import validator
import rules_engine
import sql_generator
import uuid

app = Flask(__name__)

# Uses the system temp directory: /tmp on Vercel/Linux, %TEMP% on Windows
app.config['UPLOAD_FOLDER'] = tempfile.gettempdir()
MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB

#Generates a ZIP file entirely in memory (no disk writes)
def create_zip_in_memory(sql_content, audit_content):
    memory_file = io.BytesIO()
    with zipfile.ZipFile(memory_file, 'w') as zf:
        zf.writestr('database_schema.sql', sql_content)
        zf.writestr('Audit_Report.txt', audit_content)
    memory_file.seek(0)
    return memory_file

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/convert', methods=['POST'])
def convert_xml():
    if 'file' not in request.files:
        return jsonify({'error': 'No file received.'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Empty file name.'}), 400

    chosen_tool = request.form.get('tool', 'signavio')
    chosen_dialect = request.form.get('dialect', 'ansi')

    # File size validation
    file.seek(0, 2)
    file_size = file.tell()
    file.seek(0)
    
    if file_size > MAX_FILE_SIZE_BYTES:
        return jsonify({'error': f'File too large ({file_size // 1024} KB). Max is 2 MB.'}), 413

    if file and parser_factory.is_valid_extension(file.filename, chosen_tool):
        safe_filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{safe_filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)
        try:
            global_warnings = []
            active_parser = parser_factory.get_parser(chosen_tool)

            format_error = parser_factory.sniff_file_format(filepath, chosen_tool)
            if format_error:
                raise ValueError(format_error)
            
            # PARSE
            classes_dict, parse_warns_1 = active_parser.parse_simple(filepath)
            relationships_list, parse_warns_2 = active_parser.parse_relationships(filepath)
            global_warnings.extend(parse_warns_1 + parse_warns_2)
            
            # VALIDATION & RULES
            val_warnings = validator.validate_model(classes_dict, relationships_list)
            global_warnings.extend(val_warnings)
            
            processed_classes, rule_warnings, mapping_log = rules_engine.apply_relational_rules(classes_dict, relationships_list)
            global_warnings.extend(rule_warnings)
            
            # METADATA (ISCTE)
            now = datetime.datetime.now().astimezone()
            metadata = {
                'filename': safe_filename,
                'timestamp': now.strftime("%Y-%m-%d %H:%M:%S %z"),
                'source_tool': "SAP Signavio (XML)" if chosen_tool == 'signavio' else "BOUML (XMI)",
                'version': '1.0',
                'author': 'Daniel Freire',
                'institution': 'ISCTE University Institute of Lisbon',
                'supervisors': ['António Trigo', 'Bráulio Alturas'],
                'contact': 'dasfe@iscte-iul.pt'
            }
            
            # GENERATE SQL
            sql_code, sql_warnings, schema_data = sql_generator.generate_sql(
                processed_classes, 
                metadata=metadata, 
                dialect=chosen_dialect
            )
            global_warnings.extend(sql_warnings)

            # SAFETY NET: passive FK integrity check over the generated SQL.
            # Adds warnings to the audit report if any FK references a
            # non-existent target column; does NOT alter the SQL or block.
            fk_integrity_warnings = sql_generator.check_fk_integrity(sql_code)
            global_warnings.extend(fk_integrity_warnings)

            # SAFETY NET: passive identifier-length check. Warns (in the audit
            # report) about column/table/constraint names that exceed the
            # selected dialect's identifier limit. Does NOT alter the SQL or block.
            length_warnings = sql_generator.check_identifier_lengths(sql_code, chosen_dialect)
            global_warnings.extend(length_warnings)
            
            # GENERATE AUDIT
            audit_text = sql_generator.generate_audit_report(
                processed_classes, 
                metadata, 
                dialect=chosen_dialect, 
                schema_data=schema_data, 
                warnings_list=global_warnings,
                mapping_log=mapping_log
            )
            
            return jsonify({
                'sql': sql_code,
                'audit': audit_text,
                'base_name': os.path.splitext(safe_filename)[0],
                'compact_date': now.strftime("%Y%m%d_%H%M%S"),
                'schema_data': schema_data,
                'warnings': global_warnings
            })

        except ValueError as ve:
            return jsonify({'error': str(ve)}), 400
        except Exception as e:
            traceback.print_exc()
            return jsonify({'error': f"Internal server error: {str(e)}"}), 500
        finally:
            if os.path.exists(filepath):
                os.remove(filepath)
            
    return jsonify({'error': 'Invalid format for the selected tool.'}), 400

@app.route('/download', methods=['POST'])
def download_zip():
    """Receives the generated content and returns a ZIP without writing to disk"""
    data = request.get_json(silent=True) or {}
    sql_content = data.get('sql', '-- No SQL generated')
    audit_content = data.get('audit', 'No Audit report generated')
    filename = data.get('filename', 'ClassDiagram2SQL_Result')

    zip_stream = create_zip_in_memory(sql_content, audit_content)
    
    return send_file(
        zip_stream,
        mimetype='application/zip',
        as_attachment=True,
        download_name=f"{filename}.zip"
    )

if __name__ == '__main__':
    app.run(debug=True, port=5000)