import requests
from flask import Flask, request, Response
import re
import base64
import time

app = Flask(__name__)

# --- הגדרות ---
GEMINI_API_KEY = 'AIzaSyDl6bBcpl-CQdupFbkT4AtuZMFCAlyZ75k' 
YEMOT_NUMBER = '0773363481'
YEMOT_PASSWORD = '8553876'

@app.route('/test', methods=['GET', 'POST'])
@app.route('/', methods=['GET', 'POST'])
def test():
    phone_number = request.values.get('ApiPhone', 'unknown')
    raw_val = request.values.get('val', '')
    file_name = raw_val.split('/')[-1] if '/' in raw_val else raw_val
    
    if not file_name:
        return Response("id_list_message=t-לא זוהתה הקלטה", mimetype='text/plain')

    # ניתוב לשלוחה 5
    full_path = f"ivr2:/5/{file_name}"
    download_url = f"https://www.call2all.co.il/ym/api/DownloadFile?token={YEMOT_NUMBER}:{YEMOT_PASSWORD}&path={full_path}"
    
    audio_content = None
    print(f"\n--- עיבוד שיחה ב-Gemini 2.0: {file_name} ---")

    for i in range(5):
        try:
            res = requests.get(download_url, timeout=15)
            if res.status_code == 200 and len(res.content) > 500:
                audio_content = res.content
                print("הורדה הצליחה!")
                break
        except: pass
        time.sleep(1.5)

    if not audio_content:
        return Response("id_list_message=t-שגיאה בהורדה", mimetype='text/plain')

    # שליחה ל-Gemini 2.0 Flash
    audio_b64 = base64.b64encode(audio_content).decode('utf-8')
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
    
    payload = {
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": "audio/wav", "data": audio_b64}},
                {"text": "הקשב ותמלל את השאלה, ענה עליה בקצרה מאוד בעברית."}
            ]
        }],
        "generationConfig": {
            "maxOutputTokens": 50 # מגביל את אורך התשובה כדי לחסוך במכסה
        }
    }

    try:
        response = requests.post(url, json=payload, timeout=30)
        data = response.json()
        
        if 'candidates' in data:
            answer = data['candidates'][0]['content']['parts'][0]['text']
            clean = re.sub(r'[*#_]', '', answer)
            clean = re.sub(r'[^\u0590-\u05FF\s0-9.,?!-]', '', clean).strip()
            print(f"תשובה סופית: {clean}")
            return Response(f"id_list_message=t-{clean}", mimetype='text/plain')
        
        # הדפסת שגיאה מפורטת לטרמינל
        print(f"שגיאת API: {data}")
        if 'error' in data and data['error']['code'] == 429:
            return Response("id_list_message=t-המכסה החינמית הסתיימה, נסה שוב בעוד דקה", mimetype='text/plain')
        return Response("id_list_message=t-סליחה, גוגל לא החזיר תשובה", mimetype='text/plain')

    except Exception as e:
        print(f"שגיאת שרת: {e}")
        return Response("id_list_message=t-תקלה בחיבור", mimetype='text/plain')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)