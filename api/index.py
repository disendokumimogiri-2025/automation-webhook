from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from datetime import datetime
import tempfile
from helper import telegram
# telegram.create_preinvoice_pdf, telegram.send_document

app = Flask(__name__)
CORS(app)

@app.route('/sendReport', methods=['POST'])
def send_report():
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'msg': 'No data sent'
            }), 400
        
        bookItems = data.get('bookItems', [])
        if not bookItems:
            return jsonify({
                'success': False,
                'msg': 'Book datas is required'
            }), 400
        
        preinvoice_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        
        try:
            telegram.create_preinvoice_pdf(data, preinvoice_file)
            preinvoice_caption = f"Pre-Invoice Pengajuan Pemesanan\n📅 {datetime.now().strftime('%d %B %Y, %H:%M')}"
            result = telegram.send_document(preinvoice_file.name, preinvoice_caption)
            
            os.unlink(preinvoice_file.name)
            
            if (result):
                return jsonify({
                    "msg": "data send successfully",
                    "result": result
                }), 200
                
        except Exception as e:
            if os.path.exists(preinvoice_file.name):
                os.unlink(preinvoice_file.name)
            raise e
            
    except Exception as e:
        return jsonify({
            'msg': f'Error: {str(e)}'
        }), 500

@app.route('/', methods=['GET'])
def index():
    return jsonify({
        'message': 'Book Submission API',
        'version': '1.0.0',
    }), 200

# For Vercel
app.debug = False

if __name__ == '__main__':
    app.run(debug=True)