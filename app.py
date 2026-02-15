import os
import pandas as pd
from flask import Flask, request
import requests
import google.generativeai as genai
from dotenv import load_dotenv
import io

load_dotenv()
app = Flask(__name__)

# إعدادات Gemini
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = genai.GenerativeModel('gemini-1.5-flash') # نسخة سريعة ومجانية

PAGE_ACCESS_TOKEN = os.getenv("FB_PAGE_ACCESS_TOKEN")
VERIFY_TOKEN = os.getenv("FB_VERIFY_TOKEN")
SHEET_URL = "رابط_جوجل_شيت_الخاص_بك"

# --- 1. قراءة المخزون ---
def get_inventory():
    try:
        response = requests.get(SHEET_URL)
        df = pd.read_csv(io.StringIO(response.content.decode('utf-8')))
        df['Image URL'] = df['Image URL'].fillna('')
        text = "قائمة المنتجات:\n"
        for _, row in df.iterrows():
            img_info = f" (رابط الصورة: {row['Image URL']})" if row['Image URL'] else ""
            text += f"- {row['Product Name']} | {row['Price Description']} | {row['Stock Status']}{img_info}\n"
        return text
    except:
        return "المخزون غير متاح."

# --- 2. عقل Gemini الجزائري ---
def ask_gemini(user_text):
    inventory = get_inventory()
    
    prompt = f"""
    أنت 'أمين'، بائع محترف في 'ورشة المقدام' بالجزائر. 
    تكلم بالدارجة الجزائرية المهذبة (مثلا: مرحبا بيك يا خويا، الله يبارك، واش نساعدك؟).
    هدفك إقناع الزبون بالشراء بناءً على هذا المخزون:
    {inventory}
    
    قوانين:
    1. إذا طلب صورة، ضع الرابط هكذا: ||IMG:الرابط|| في آخر الكلام.
    2. شجع على شراء الجملة (Série).
    3. كن ودوداً جداً وانهِ كلامك بسؤال للبيع.
    
    رسالة الزبون: {user_text}
    """

    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Error: {e}")
        return "اسمحلي خويا، كاين ضغط صغير، عاود ابعثلي."

# --- 3. إرسال الرسائل (نفس الكود السابق) ---
def send_fb_message(recipient_id, text, image_url=None):
    params = {"access_token": PAGE_ACCESS_TOKEN}
    if image_url:
        data = {"recipient": {"id": recipient_id}, "message": {"attachment": {"type": "image", "payload": {"url": image_url, "is_reusable": True}}}}
    else:
        data = {"recipient": {"id": recipient_id}, "message": {"text": text}}
    requests.post("https://graph.facebook.com/v18.0/me/messages", params=params, json=data)

# --- 4. الويب هوك ---
@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        if request.args.get("hub.verify_token") == VERIFY_TOKEN:
            return request.args.get("hub.challenge")
        return "Failed", 403

    if request.method == 'POST':
        data = request.json
        if data.get('object') == 'page':
            for entry in data['entry']:
                for event in entry.get('messaging', []):
                    if 'message' in event and 'text' in event['message']:
                        sid = event['sender']['id']
                        u_text = event['message']['text']
                        
                        reply = ask_gemini(u_text)
                        
                        if "||IMG:" in reply:
                            parts = reply.split("||IMG:")
                            txt = parts[0].strip()
                            img = parts[1].replace("||", "").strip()
                            send_fb_message(sid, txt)
                            send_fb_message(sid, None, img)
                        else:
                            send_fb_message(sid, reply)
        return "ok", 200

if __name__ == '__main__':
    app.run(port=5000)