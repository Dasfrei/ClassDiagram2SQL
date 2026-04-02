from flask import Flask, render_template, request, jsonify
import os

# Import dos teus módulos
import parser_xml
import validator      # O nosso Cão de Guarda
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
            # 1. PARSE
            classes_dict = parser_xml.parse_simple(filepath)
            relationships_list = parser_xml.parse_relationships(filepath)
            
            # ==========================================================
            # 2. VALIDAÇÃO ESTRITA
            # Se encontrar erro, dispara ValueError e foge para o "except"
            # ==========================================================
            validator.validate_model(classes_dict, relationships_list)
            
            # 3. REGRAS E SQL (Só corre se a validação disser "True")
            processed_classes = rules_engine.apply_relational_rules(classes_dict, relationships_list)
            sql_output = sql_generator.generate_sql(processed_classes)
            
            # Apaga o ficheiro temporário e devolve o SQL
            os.remove(filepath)
            return jsonify({'sql': sql_output})
            
        except ValueError as ve:
            # === É AQUI QUE O ERRO DO VALIDATOR É APANHADO ===
            if os.path.exists(filepath):
                os.remove(filepath)
            # Retorna Status 400 (Bad Request) para o JavaScript mostrar o erro a vermelho
            return jsonify({'error': str(ve)}), 400
            
        except Exception as e:
            # Falhas catastróficas imprevistas
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': f"Erro interno do servidor: {str(e)}"}), 500
            
    return jsonify({'error': 'Formato inválido. Por favor envie um ficheiro XML.'}), 400

if __name__ == '__main__':
    # O debug=True força o Flask a reiniciar sempre que mudas o código
    app.run(debug=True, port=5000)