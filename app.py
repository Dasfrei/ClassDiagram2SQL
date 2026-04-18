from flask import Flask, render_template, request, jsonify
import os
import datetime
import traceback  # Moved to the top for PEP 8 compliance
from werkzeug.utils import secure_filename  # Security import to prevent Path Traversal

# Import custom modules
import parser_factory
import validator
import rules_engine
import sql_generator


app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB

# Ensure the uploads directory exists before accepting files
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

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

    # Retrieve the selected tool from the frontend form (defaults to 'signavio')
    chosen_tool = request.form.get('tool', 'signavio')

    # Validate file extension using the dynamic logic in the parser factory
    
    file.seek(0, 2)  # seek to end
    file_size = file.tell()
    file.seek(0)     # reset
    if file_size > MAX_FILE_SIZE_BYTES:
        return jsonify({'error': f'File too large ({file_size // 1024} KB). Maximum allowed size is 2 MB.'}), 413
    if file and parser_factory.is_valid_extension(file.filename, chosen_tool):
        
        # 1. SECURITY: Sanitize the filename to prevent Path Traversal attacks
        safe_filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], safe_filename)
        file.save(filepath)
        
        try:
            chosen_dialect = request.form.get('dialect', 'ansi')
            
            # --- 0. INITIALIZE GLOBAL WARNINGS LIST ---
            global_warnings = []
            
            # --- 1. PARSE (Using the Factory) ---
            # Get the correct parser module for the selected tool
            active_parser = parser_factory.get_parser(chosen_tool)

            # Sniff the file content to prevent Tool Mismatch confusion!
            format_error = parser_factory.sniff_file_format(filepath, chosen_tool)
            if format_error:
                raise ValueError(format_error)
            
            # Execute parsing using the dynamically selected module
            classes_dict, parse_warns_1 = active_parser.parse_simple(filepath)
            relationships_list, parse_warns_2 = active_parser.parse_relationships(filepath)
            global_warnings.extend(parse_warns_1 + parse_warns_2)
            
            # 2. STRICT VALIDATION
            val_warnings = validator.validate_model(classes_dict, relationships_list)
            global_warnings.extend(val_warnings)
            
            # 3. RULES ENGINE
            processed_classes, rule_warnings = rules_engine.apply_relational_rules(classes_dict, relationships_list)
            global_warnings.extend(rule_warnings)
            
            # Formats for timestamps and filenames
            now = datetime.datetime.now().astimezone()
            readable_time = now.strftime("%Y-%m-%d %H:%M:%S %z")
            compact_date = now.strftime("%Y%m%d_%H%M%S")
            base_filename = os.path.splitext(safe_filename)[0]
            tool_display = "SAP Signavio (XML)" if chosen_tool == 'signavio' else "BOUML (XMI)"
            metadata = {
                'filename': safe_filename,
                'timestamp': readable_time,
                'source_tool': tool_display,
                'version': '1.0',
                'author': 'Daniel Freire',
                'institution': 'ISCTE University Institute of Lisbon',
                'supervisors': 'Assistant Professor António Trigo, Associate Professor Bráulio Alturas',
                'contact': 'dasfe@iscte-iul.pt'
            }
            
            # 4. GENERATE OUTPUTS
            sql_code, sql_warnings, schema_data = sql_generator.generate_sql(
            processed_classes, 
            metadata=metadata, 
            dialect=chosen_dialect
            )

            global_warnings.extend(sql_warnings)
            
            # PASS THE WARNINGS: Send the global_warnings to the audit text generator
            audit_text = sql_generator.generate_audit_report(
                processed_classes, 
                metadata, 
                dialect=chosen_dialect, 
                schema_data=schema_data, 
                warnings_list=global_warnings 
            )
            
            return jsonify({
                'sql': sql_code,
                'audit': audit_text,
                'base_name': base_filename,
                'compact_date': compact_date,
                'schema_data': schema_data,
                'warnings': global_warnings # The Frontend receives all aggregated messages!
            })
        except ValueError as ve:
            return jsonify({'error': str(ve)}), 400
            
        except Exception as e:
            traceback.print_exc() # Prints the exact line of the crash in your terminal
            return jsonify({'error': f"Internal server error: {str(e)}"}), 500
            
        finally:
            # 2. CLEANUP: The file is deleted regardless of success or failure!
            # This replaces the need to scatter os.remove() throughout the try/except blocks.
            if os.path.exists(filepath):
                os.remove(filepath)
            
    # Updated error message to be generic and adapt to the tool being used
    return jsonify({'error': 'Invalid format or unsupported file extension for the selected tool.'}), 400

if __name__ == '__main__':
    app.run(debug=True, port=5000)

