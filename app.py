from flask import Flask, render_template, request, jsonify
import os
import datetime

# Import custom modules
import parser_xml
import validator
import rules_engine
import sql_generator

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'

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

    if file and file.filename.endswith('.xml'):
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        
        try:
            # 1. PARSE
            classes_dict = parser_xml.parse_simple(filepath)
            relationships_list = parser_xml.parse_relationships(filepath)
            
            # 2. STRICT VALIDATION
            warnings_list = validator.validate_model(classes_dict, relationships_list)
            
            # 3. RULES ENGINE
            processed_classes = rules_engine.apply_relational_rules(classes_dict, relationships_list)
            
            # Formats for timestamps and filenames
            now = datetime.datetime.now().astimezone()
            readable_time = now.strftime("%Y-%m-%d %H:%M:%S %z")
            compact_date = now.strftime("%Y%m%d")
            base_filename = os.path.splitext(file.filename)[0] # Removes .xml
            
            metadata = {
                "filename": file.filename,
                "timestamp": readable_time,
                "warnings": warnings_list
            }
            
            # Generate both outputs
            sql_output = sql_generator.generate_sql(processed_classes, metadata)
            audit_output = sql_generator.generate_audit_report(processed_classes, metadata)
            
            os.remove(filepath)
            
            # Send everything to the frontend
            return jsonify({
                'sql': sql_output,
                'audit': audit_output,
                'base_name': base_filename,
                'compact_date': compact_date,
                'schema_data': processed_classes  # <--- NOVA LINHA: Enviamos a estrutura para a UI!
            })
            
        except ValueError as ve:
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': str(ve)}), 400
            
        except Exception as e:
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': f"Internal server error: {str(e)}"}), 500
            
    return jsonify({'error': 'Invalid format. Please upload an XML file.'}), 400

if __name__ == '__main__':
    app.run(debug=True, port=5000)