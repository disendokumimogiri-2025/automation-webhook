from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from datetime import datetime
import tempfile

import requests
import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT, TA_JUSTIFY
from datetime import datetime
import requests
from io import BytesIO


BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"
HF_API = "https://router.huggingface.co/v1/chat/completions"
HF_TOKEN = os.getenv("HF_TOKEN")
MODEL = "moonshotai/Kimi-K2-Instruct-0905"


def format_currency(amount):
    """Format number as Indonesian Rupiah"""
    if amount is None:
        return "Rp 0"
    return f"Rp {amount:,.0f}".replace(",", ".")


def send_document(file_path: str, caption: str = ""):
    url = f"{BASE_URL}/sendDocument"

    try:
        with open(file_path, "rb") as f:
            files = {"document": f}
            data = {
                "chat_id": CHAT_ID,
                "caption": caption
            }
            response = requests.post(url, data=data, files=files)
            return response.json()
    except Exception as e:
        print(f"Error sending document: {e}")
        return None


def download_image(url, max_width=15*mm, max_height=15*mm):
    """Download image from URL and return ReportLab Image object"""
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            img_data = BytesIO(response.content)
            img = RLImage(img_data)

            # Calculate aspect ratio
            aspect = img.imageHeight / img.imageWidth

            # Resize to fit within max dimensions
            if img.imageWidth > max_width:
                img.drawWidth = max_width
                img.drawHeight = max_width * aspect

            if img.drawHeight > max_height:
                img.drawHeight = max_height
                img.drawWidth = max_height / aspect

            return img
    except Exception as e:
        print(f"Error downloading image: {e}")
    return None


def create_preinvoice_pdf(data, output_path):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=15*mm,
        leftMargin=15*mm,
        topMargin=15*mm,
        bottomMargin=15*mm
    )

    elements = []
    styles = getSampleStyleSheet()

    # ===== CUSTOM STYLES =====
    title_style = ParagraphStyle(
        'InvoiceTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=8,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        leading=28
    )

    subtitle_style = ParagraphStyle(
        'Subtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#666666'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica'
    )

    section_heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontSize=11,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=8,
        spaceBefore=5,
        fontName='Helvetica-Bold',
        borderWidth=0,
        borderColor=colors.HexColor('#3498db'),
        borderPadding=0,
        leftIndent=0
    )

    info_label_style = ParagraphStyle(
        'InfoLabel',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#555555'),
        fontName='Helvetica-Bold'
    )

    info_value_style = ParagraphStyle(
        'InfoValue',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#1a1a1a'),
        fontName='Helvetica'
    )

    # ===== HEADER SECTION =====
    # Company/Brand Name (optional - you can customize this)
    company_name = Paragraph("LUMBUNG MATARAMAN SRIHARJO", ParagraphStyle(
        'CompanyName',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#2c3e50'),
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        spaceAfter=3
    ))
    elements.append(company_name)

    company_tagline = Paragraph("Agriwisata Dengan Kearifan Lokal", ParagraphStyle(
        'CompanyTagline',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#7f8c8d'),
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique',
        spaceAfter=15
    ))
    elements.append(company_tagline)

    # Main Title
    title = Paragraph("PRE-INVOICE", title_style)
    elements.append(title)

    subtitle = Paragraph(
        "Dokumen ini merupakan invoice sementara dan menunggu konfirmasi", subtitle_style)
    elements.append(subtitle)

    # ===== INVOICE INFO SECTION =====
    invoice_number = data.get(
        'invoiceNumber', 'INV-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    invoice_date = data.get('date', datetime.now().strftime('%d-%m-%y'))
    customer_name = data.get('name', '-')

    # Try to parse the date properly
    try:
        parsed_date = datetime.strptime(invoice_date, '%d-%m-%y')
        formatted_date = parsed_date.strftime('%d %B %Y')
    except:
        formatted_date = invoice_date

    # Create info box
    info_box_data = [
        [Paragraph('<b>Nomor Invoice:</b>', info_label_style),
         Paragraph(invoice_number, info_value_style),
         Paragraph('<b>Tanggal:</b>', info_label_style),
         Paragraph(formatted_date, info_value_style)],
        [Paragraph('<b>Pelanggan:</b>', info_label_style),
         Paragraph(customer_name, info_value_style),
         Paragraph('<b>Status:</b>', info_label_style),
         Paragraph('<font color="#e67e22"><b>DRAFT</b></font>', info_value_style)]
    ]

    info_table = Table(info_box_data, colWidths=[28*mm, 60*mm, 22*mm, 60*mm])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))

    elements.append(info_table)
    elements.append(Spacer(1, 12*mm))

    # ===== ITEMS SECTION =====
    section_title = Paragraph("RINCIAN PRODUK", section_heading_style)
    elements.append(section_title)

    # Decorative line under section title
    line_data = [['']]
    line_table = Table(line_data, colWidths=[180*mm])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor("#3498db")),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
    ]))
    elements.append(line_table)

    # ===== PRODUCTS TABLE =====
    books = data.get('bookItems', [])

    if books:
        # Table header
        table_data = [[
            Paragraph('<b>No</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Gambar</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Nama Produk</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Qty</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Harga Awal</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Harga Diajukan</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Total</b>', ParagraphStyle('TableHeader',
                      parent=styles['Normal'], fontSize=9, alignment=TA_CENTER))
        ]]

        subtotal = 0
        total_discount = 0

        for idx, book in enumerate(books, 1):
            name = book.get('name', '-')
            count = book.get('count', 0) or 0
            price_original = book.get('price', 0) or 0
            price_offered = book.get('priceOffered', 0) or 0
            image_url = book.get('imageUrl')

            amount = count * price_offered
            discount_per_item = (price_original - price_offered) * count
            subtotal += amount
            total_discount += discount_per_item

            # Download and prepare image
            img = download_image(image_url) if image_url else None

            # Prepare row data
            row = [
                Paragraph(f'<b>{idx}</b>', ParagraphStyle('CellCenter',
                          parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
                img if img else Paragraph(
                    '-', ParagraphStyle('CellCenter', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER)),
                Paragraph(name, ParagraphStyle(
                    'CellLeft', parent=styles['Normal'], fontSize=9, alignment=TA_LEFT)),
                Paragraph(str(count), ParagraphStyle(
                    'CellCenter', parent=styles['Normal'], fontSize=9, alignment=TA_CENTER)),
                Paragraph(format_currency(price_original), ParagraphStyle(
                    'CellRight', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT)),
                Paragraph(f'<font color="#27ae60"><b>{format_currency(price_offered)}</b></font>', ParagraphStyle(
                    'CellRight', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT)),
                Paragraph(f'<b>{format_currency(amount)}</b>', ParagraphStyle(
                    'CellRight', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT))
            ]

            table_data.append(row)

        # Calculate totals
        tax_rate = data.get('taxRate', 0)
        additional_discount = data.get('discount', 0) or 0

        tax_amount = subtotal * (tax_rate / 100) if tax_rate else 0
        total = subtotal + tax_amount - additional_discount

        # Add spacing row
        table_data.append([
            '', '', '', '', '', '', ''
        ])

        # Add summary rows
        table_data.append([
            '', '', '', '', '',
            Paragraph('<b>Subtotal:</b>', ParagraphStyle('SummaryLabel',
                      parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT)),
            Paragraph(f'<b>{format_currency(subtotal)}</b>', ParagraphStyle(
                'SummaryValue', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT))
        ])

        if total_discount > 0:
            table_data.append([
                '', '', '', '', '',
                Paragraph('<font color="#27ae60">Hemat dari harga awal:</font>', ParagraphStyle(
                    'SummaryLabel', parent=styles['Normal'], fontSize=8, alignment=TA_RIGHT)),
                Paragraph(f'<font color="#27ae60">- {format_currency(total_discount)}</font>', ParagraphStyle(
                    'SummaryValue', parent=styles['Normal'], fontSize=8, alignment=TA_RIGHT))
            ])

        if additional_discount > 0:
            table_data.append([
                '', '', '', '', '',
                Paragraph('<font color="#e67e22">Diskon tambahan:</font>', ParagraphStyle(
                    'SummaryLabel', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT)),
                Paragraph(f'<font color="#e67e22">- {format_currency(additional_discount)}</font>', ParagraphStyle(
                    'SummaryValue', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT))
            ])

        if tax_amount > 0:
            table_data.append([
                '', '', '', '', '',
                Paragraph(f'PPN ({tax_rate}%):', ParagraphStyle(
                    'SummaryLabel', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT)),
                Paragraph(format_currency(tax_amount), ParagraphStyle(
                    'SummaryValue', parent=styles['Normal'], fontSize=9, alignment=TA_RIGHT))
            ])

        # Total row
        table_data.append([
            '', '', '', '', '',
            Paragraph('<b>TOTAL PEMBAYARAN:</b>', ParagraphStyle('TotalLabel',
                      parent=styles['Normal'], fontSize=10, alignment=TA_RIGHT)),
            Paragraph(f'<b>{format_currency(total)}</b>', ParagraphStyle(
                'TotalValue', parent=styles['Normal'], fontSize=10, alignment=TA_RIGHT))
        ])

        # Create table with dynamic column widths
        items_table = Table(
            table_data,
            colWidths=[10*mm, 18*mm, 55*mm, 12*mm, 27*mm, 30*mm, 28*mm],
            repeatRows=1  # Repeat header on new pages
        )

        items_table.setStyle(TableStyle([
            # Header styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 10),

            # Body styling
            ('VALIGN', (0, 1), (-1, -6), 'MIDDLE'),
            ('TOPPADDING', (0, 1), (-1, -6), 8),
            ('BOTTOMPADDING', (0, 1), (-1, -6), 8),
            ('LEFTPADDING', (0, 1), (-1, -6), 5),
            ('RIGHTPADDING', (0, 1), (-1, -6), 5),

            # Alternating row colors for better readability
            ('ROWBACKGROUNDS', (0, 1), (-1, -6),
             [colors.white, colors.HexColor('#f8f9fa')]),

            # Grid for data rows only
            ('GRID', (0, 0), (-1, -6), 0.5, colors.HexColor('#dee2e6')),

            # Summary section styling
            ('TOPPADDING', (0, -5), (-1, -2), 5),
            ('BOTTOMPADDING', (0, -5), (-1, -2), 5),
            ('BACKGROUND', (5, -5), (-1, -2), colors.HexColor('#f8f9fa')),

            # Total row styling
            ('BACKGROUND', (5, -1), (-1, -1), colors.HexColor('#2c3e50')),
            ('TEXTCOLOR', (5, -1), (-1, -1), colors.whitesmoke),
            ('TOPPADDING', (5, -1), (-1, -1), 10),
            ('BOTTOMPADDING', (5, -1), (-1, -1), 10),
            ('FONTSIZE', (5, -1), (-1, -1), 11),

            # Borders for summary section
            ('LINEABOVE', (5, -5), (-1, -5), 1.5, colors.HexColor('#3498db')),
            ('LINEABOVE', (5, -1), (-1, -1), 2, colors.HexColor('#2c3e50')),
            ('GRID', (5, -5), (-1, -1), 0.5, colors.HexColor('#bdc3c7')),
        ]))

        elements.append(items_table)
    else:
        # No items message
        no_items = Paragraph(
            '<i>Tidak ada produk yang diajukan.</i>',
            ParagraphStyle('NoItems', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor(
                '#7f8c8d'), alignment=TA_CENTER)
        )
        elements.append(no_items)

    elements.append(Spacer(1, 10*mm))

    # ===== NOTES SECTION =====
    notes_heading = Paragraph("CATATAN PENTING", section_heading_style)
    elements.append(notes_heading)

    line_table2 = Table([['']], colWidths=[180*mm])
    line_table2.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor("#3498db")),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
    ]))
    elements.append(line_table2)

    notes_text = data.get(
        'invoiceNotes',
        'Ini adalah <b>pre-invoice</b> dan <b>belum merupakan tagihan resmi</b>. '
        'Dokumen ini menunggu konfirmasi dari pihak terkait untuk menyelesaikan pembelian. '
        'Harga yang tertera dapat berubah sesuai kesepakatan akhir.'
    )

    notes_box_data = [[
        Paragraph(notes_text, ParagraphStyle(
            'NotesText',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#2c3e50'),
            alignment=TA_JUSTIFY,
            leading=12
        ))
    ]]

    notes_box = Table(notes_box_data, colWidths=[180*mm])
    notes_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff3cd')),
        ('BORDER', (0, 0), (-1, -1), 1, colors.HexColor('#ffc107')),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
    ]))

    elements.append(notes_box)
    elements.append(Spacer(1, 12*mm))

    # ===== PAYMENT INFO SECTION =====
    payment_heading = Paragraph("INFORMASI PEMBAYARAN", section_heading_style)
    elements.append(payment_heading)

    line_table3 = Table([['']], colWidths=[180*mm])
    line_table3.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor("#3498db")),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
    ]))
    elements.append(line_table3)

    payment_info_text = """
    <b>Transfer Bank:</b><br/>
    Bank BCA - 1234567890<br/>
    a.n. LUMBUNG MATARAMAN SRIHARJO<br/><br/>
    <b>E-Wallet:</b><br/>
    GoPay / OVO / Dana: 081234567890<br/><br/>
    <i>Mohon konfirmasi pengajuan pemesanan.</i>
    """

    payment_para = Paragraph(payment_info_text, ParagraphStyle(
        'PaymentInfo',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#2c3e50'),
        leading=12
    ))
    elements.append(payment_para)

    elements.append(Spacer(1, 15*mm))

    # ===== FOOTER =====
    footer_line = Table([['']], colWidths=[180*mm])
    footer_line.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, 0), 1, colors.HexColor("#dee2e6")),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
    ]))
    elements.append(footer_line)

    footer_text = Paragraph(
        "Terima kasih atas kepercayaan Anda kepada kami!<br/>"
        "<font size=8>Dokumen ini dibuat secara otomatis pada "
        f"{datetime.now().strftime('%d %B %Y pukul %H:%M:%S')}</font>",
        ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            alignment=TA_CENTER,
            fontSize=9,
            textColor=colors.HexColor('#7f8c8d'),
            leading=11
        )
    )
    elements.append(footer_text)

    # Build PDF
    doc.build(elements)
    print(f"✓ Pre-invoice PDF successfully created: {output_path}")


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

        preinvoice_file = tempfile.NamedTemporaryFile(
            delete=False, suffix='.pdf')

        try:
            create_preinvoice_pdf(data, preinvoice_file)
            preinvoice_caption = f"Pre-Invoice Pengajuan Pemesanan\n📅 {datetime.now().strftime('%d %B %Y, %H:%M')}"
            result = send_document(preinvoice_file.name, preinvoice_caption)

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


# tambah route /chat
abtImogiriAndLumbungMataraman = '''
Imogiri bukan sekadar nama kecamatan di Bantul, melainkan detak jantung sejarah dan spiritualitas bagi masyarakat Yogyakarta. Dikenal luas sebagai tempat peristirahatan terakhir raja-raja Mataram, kawasan ini memancarkan aura keagungan masa lalu yang berpadu dengan ketenangan alam. Menapaki tangga menuju makam raja atau sekadar menikmati suasana pedesaan yang asri memberikan pengalaman retrospektif yang mendalam tentang bagaimana budaya Jawa dijaga dan dihormati selama berabad-abad.

Di balik kemegahan sejarahnya, Imogiri juga merupakan rumah bagi para seniman batik tulis kelas dunia. Di desa-desa wisata seperti Giriloyo, tradisi membatik diwariskan turun-temurun, menghasilkan lembaran kain yang sarat makna filosofis. Goresan malam di atas kain mori yang dilakukan oleh tangan-tangan terampil warga lokal tidak hanya menciptakan keindahan visual, tetapi juga menjadi bukti ketahanan ekonomi kreatif yang berbasis pada kearifan lokal.

Keindahan Imogiri semakin lengkap dengan bentang alamnya yang memukau, mulai dari hutan pinus yang menyejukkan hingga bukit-bukit yang menawarkan panorama di atas awan. Lanskap geografis yang berbukit ini tidak hanya menjadi daya tarik wisata, tetapi juga menjadi fondasi bagi kehidupan agraris masyarakat setempat yang hidup selaras dengan alam, menjaga keseimbangan ekosistem sebagai bagian dari filosofi hidup mereka.

Semangat pelestarian alam dan kemandirian pangan ini tecermin kuat dalam konsep Lumbung Mataraman. Sebagai destinasi eduwisata dan pusat pertanian, Lumbung Mataraman hadir untuk menghidupkan kembali kejayaan lumbung pangan berbasis budaya. Di sini, pengunjung diajak memahami pentingnya ketahanan pangan melalui metode pertanian lestari, penanaman varietas lokal, dan pemanfaatan lahan pekarangan yang optimal, mengingatkan kita pada filosofi "memayu hayuning bawana" atau memperindah alam semesta.

Menggabungkan kunjungan ke Imogiri dan Lumbung Mataraman adalah sebuah perjalanan menyelami jiwa Bantul yang sesungguhnya. Keduanya menawarkan harmoni yang sempurna antara penghormatan terhadap leluhur, pelestarian seni budaya, dan inovasi pertanian berkelanjutan. Bagi siapa pun yang datang, tempat ini menawarkan pelajaran berharga tentang bagaimana masa lalu, masa kini, dan masa depan dapat berjalan beriringan dalam satu napas kebudayaan.
'''


def call_llm(messages, max_tokens=200):
    res = requests.post(
        HF_API,
        headers={
            "Authorization": f"Bearer {HF_TOKEN}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0,
        },
        timeout=30
    )
    return res.json()["choices"][0]["message"]["content"].strip()


@app.route("/chat", methods=["POST"])
def chat():
    user_prompt = request.json.get("prompt")

    if not user_prompt:
        return jsonify({"error": "prompt is required"}), 400

    summary = call_llm([
        {
            "role": "system",
            "content": (
                "Kamu bertugas MERINGKAS maksud pertanyaan user "
                "dalam SATU KALIMAT pendek tanpa menambah informasi."
            )
        },
        {
            "role": "user",
            "content": user_prompt
        }
    ], max_tokens=50)

    relevance = call_llm([
        {
            "role": "system",
            "content": "Jawab HANYA dengan YES atau NO."
        },
        {
            "role": "user",
            "content": f"""
KONTEKS:
{abtImogiriAndLumbungMataraman}

RINGKASAN PERTANYAAN USER:
{summary}

ATURAN:
- Jika pertanyaan meminta PENJELASAN, DEFINISI, atau DESKRIPSI
  tentang Imogiri atau Lumbung Mataraman → YES
- Contoh:
  "apa itu lumbung mataraman"
  "jelaskan kepada saya tentang imogiri"
  "ceritakan imogiri"
- Jika topik di luar budaya, sejarah, wisata, batik,
  atau pertanian Bantul → NO

Jawaban:
"""
        }
    ], max_tokens=5)

    if relevance != "YES":
        return jsonify({
            "answer": "aduh maaf saya kurang tahu ya",
            "relevant": False
        })

    answer = call_llm([
        {
            "role": "system",
            "content": (
                "Kamu adalah asisten wisata dan budaya Bantul.\n"
                "- Jika user bertanya 'apa itu' atau 'jelaskan', "
                "jawab dengan PENJELASAN DESKRIPTIF.\n"
                "- Jawab HANYA berdasarkan konteks.\n"
                "- Jangan mengarang di luar konteks."
            )
        },
        {
            "role": "user",
            "content": f"""
KONTEKS:
{abtImogiriAndLumbungMataraman}

PERTANYAAN:
{user_prompt}
"""
        }
    ], max_tokens=300)

    return jsonify({
        "answer": answer,
        "relevant": True,
        "summary": summary
    })


# For Vercel
app.debug = False

if __name__ == '__main__':
    app.run(debug=True)
