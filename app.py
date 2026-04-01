# app.py
from flask import Flask, render_template, request, jsonify
import os
import parser_xml
import rules_engine
import sql_generator

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'

# Garante que a pasta uploads existe
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/convert', methods=['POST'])
def convert_xml():
    if 'file' not in request.files:
        return jsonify({'error': 'Nenhum ficheiro recebido'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nome de ficheiro vazio'}), 400

    if file and file.filename.endswith('.xml'):
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        
        try:
            # 1. Extração (Phase 1)
            classes_dict = parser_xml.parse_simple(filepath)
            relationships_list = parser_xml.parse_relationships(filepath)
            
            # 2. Análise Semântica (Phase 2)
            processed_classes = rules_engine.apply_relational_rules(classes_dict, relationships_list)
            
            # 3. Geração SQL (Phase 3 & 4)
            sql_output = sql_generator.generate_sql(processed_classes)
            
            # Limpeza do ficheiro temporário
            os.remove(filepath)
            
            return jsonify({'sql': sql_output})
            
        except Exception as e:
            # Apaga o ficheiro mesmo se houver erro
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': f"Erro interno do motor: {str(e)}"}), 500
            
    return jsonify({'error': 'Formato inválido. Por favor envie um ficheiro XML.'}), 400

if __name__ == '__main__':
    app.run(debug=True, port=5000)