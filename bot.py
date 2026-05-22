"""
Instagram AI Bot - مربوط مع OpenRouter
يستقبل رسائل Instagram ويرد عليها باستخدام الذكاء الاصطناعي
"""

import os
import json
import hmac
import hashlib
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

# =============================================
# ⚙️ الإعدادات - ضع بياناتك هنا
# =============================================
CONFIG = {
    # رمز التحقق - اختره أنت وضعه في إعدادات Meta Webhook
    "VERIFY_TOKEN": "my_secret_verify_token_123",

    # رمز وصول الصفحة (Page Access Token) من Meta
    "PAGE_ACCESS_TOKEN": "EAAN8qb2KyxoBRu6tFfRjHd9aGdZAEjhVloZCfwYUyru52kyur068gKrnbFglYw5mWs8pDGZCsfhZAUyb3j2MrrInV3X9qjmvZBuxlnqmnlIZBYIczodIi2VzZAqZB9EvxcZBK8sYOcCjj5bkTaL5YtjKPyu3ZAH8s6oHm44tec2KacgFvqfdXIM5haG8FfkPkrx4IhZAERbyAZDZD",

    # سر التطبيق من Meta (App Secret) - مطلوب للتحقق من الطلبات
    "APP_SECRET": "4071c607e2f80afc3b6dc2f60e92cc00",

    # مفتاح OpenRouter API
    "OPENROUTER_API_KEY": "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",

    # النموذج المستخدم في OpenRouter
    "AI_MODEL": "nvidia/nemotron-3-super-120b-a12b:free",  # يمكن تغييره

    # شخصية البوت (System Prompt)
    "BOT_SYSTEM_PROMPT": """أنت مساعد ذكي ومفيد على Instagram.
تتحدث باللغة العربية بشكل أساسي، وتستطيع الرد بالإنجليزية إذا تحدث المستخدم بها.
كن ودوداً، مختصراً، ومفيداً في ردودك.
لا تتجاوز 200 كلمة في كل رد.""",

    # معرف الصفحة
    "PAGE_ID": "1103892549475368",

    # معرف حساب Instagram
    "INSTAGRAM_ACCOUNT_ID": "17841467821196145",
}

# =============================================
# 🤖 الاتصال بـ OpenRouter
# =============================================
def get_ai_response(user_message: str, conversation_history: list = None) -> str:
    """الحصول على رد من OpenRouter AI"""
    
    if not CONFIG["OPENROUTER_API_KEY"] or CONFIG["OPENROUTER_API_KEY"] == "YOUR_OPENROUTER_API_KEY_HERE":
        return "⚠️ يرجى إضافة مفتاح OpenRouter API في الإعدادات."

    messages = [{"role": "system", "content": CONFIG["BOT_SYSTEM_PROMPT"]}]
    
    if conversation_history:
        messages.extend(conversation_history[-6:])  # آخر 6 رسائل فقط
    
    messages.append({"role": "user", "content": user_message})

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {CONFIG['OPENROUTER_API_KEY']}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://instagram-bot.local",
                "X-Title": "Instagram AI Bot",
            },
            json={
                "model": CONFIG["AI_MODEL"],
                "messages": messages,
                "max_tokens": 500,
                "temperature": 0.7,
            },
            timeout=30,
        )
        
        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        else:
            print(f"❌ OpenRouter Error: {response.status_code} - {response.text}")
            return "عذراً، حدث خطأ في معالجة طلبك. حاول مرة أخرى."
            
    except requests.exceptions.Timeout:
        return "عذراً، استغرق الرد وقتاً طويلاً. حاول مرة أخرى."
    except Exception as e:
        print(f"❌ Exception: {e}")
        return "عذراً، حدث خطأ غير متوقع."

# =============================================
# 📨 إرسال الرسائل عبر Instagram API
# =============================================
def send_instagram_message(recipient_id: str, message_text: str) -> bool:
    """إرسال رسالة عبر Instagram Messaging API"""
    
    url = f"https://graph.facebook.com/v25.0/{CONFIG['INSTAGRAM_ACCOUNT_ID']}/messages"
    
    payload = {
        "recipient": {"id": recipient_id},
        "message": {"text": message_text},
        "messaging_type": "RESPONSE",
    }
    
    try:
        response = requests.post(
            url,
            params={"access_token": CONFIG["PAGE_ACCESS_TOKEN"]},
            json=payload,
            timeout=10,
        )
        
        if response.status_code == 200:
            print(f"✅ رسالة أُرسلت إلى {recipient_id}")
            return True
        else:
            print(f"❌ فشل الإرسال: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ خطأ في الإرسال: {e}")
        return False

# =============================================
# 🔐 التحقق من صحة الطلبات
# =============================================
def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """التحقق من أن الطلب قادم من Meta"""
    if not CONFIG["APP_SECRET"] or CONFIG["APP_SECRET"] == "YOUR_APP_SECRET_HERE":
        return True  # تخطي التحقق في بيئة التطوير
    
    expected = "sha256=" + hmac.new(
        CONFIG["APP_SECRET"].encode("utf-8"),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected, signature)

# =============================================
# 🗄️ تخزين بسيط للمحادثات (في الذاكرة)
# للإنتاج استخدم Redis أو قاعدة بيانات
# =============================================
conversation_store = {}

def get_conversation_history(user_id: str) -> list:
    return conversation_store.get(user_id, [])

def update_conversation_history(user_id: str, role: str, content: str):
    if user_id not in conversation_store:
        conversation_store[user_id] = []
    conversation_store[user_id].append({"role": role, "content": content})
    # احتفظ بآخر 20 رسالة فقط
    if len(conversation_store[user_id]) > 20:
        conversation_store[user_id] = conversation_store[user_id][-20:]

# =============================================
# 🌐 Webhook Routes
# =============================================

@app.route("/webhook", methods=["GET"])
def verify_webhook():
    """التحقق من Webhook عند الربط مع Meta"""
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == CONFIG["VERIFY_TOKEN"]:
        print("✅ Webhook تم التحقق منه بنجاح!")
        return challenge, 200
    else:
        print("❌ فشل التحقق من Webhook - تحقق من VERIFY_TOKEN")
        return "Forbidden", 403


@app.route("/webhook", methods=["POST"])
def handle_webhook():
    """استقبال الأحداث من Meta"""
    
    # التحقق من التوقيع
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not verify_webhook_signature(request.data, signature):
        print("❌ توقيع غير صحيح!")
        return "Unauthorized", 401

    data = request.get_json()
    
    if not data:
        return "Bad Request", 400

    print(f"📩 حدث جديد: {json.dumps(data, indent=2, ensure_ascii=False)}")

    # معالجة رسائل Instagram
    if data.get("object") == "instagram":
        for entry in data.get("entry", []):
            for messaging in entry.get("messaging", []):
                process_instagram_message(messaging)

    # معالجة رسائل Facebook Page
    elif data.get("object") == "page":
        for entry in data.get("entry", []):
            for messaging in entry.get("messaging", []):
                process_page_message(messaging)

    return jsonify({"status": "ok"}), 200


def process_instagram_message(messaging: dict):
    """معالجة رسالة Instagram واردة"""
    
    sender_id = messaging.get("sender", {}).get("id")
    recipient_id = messaging.get("recipient", {}).get("id")
    message = messaging.get("message", {})
    
    # تجاهل رسائل البوت نفسه
    if sender_id == CONFIG["INSTAGRAM_ACCOUNT_ID"]:
        return
    
    # استخراج النص
    message_text = message.get("text", "")
    
    if not message_text:
        # رسالة صوتية أو صورة
        if message.get("attachments"):
            send_instagram_message(sender_id, "شكراً! أستطيع الرد على الرسائل النصية فقط حالياً. 📝")
        return
    
    print(f"💬 رسالة من {sender_id}: {message_text}")
    
    # جلب تاريخ المحادثة
    history = get_conversation_history(sender_id)
    
    # الحصول على رد AI
    ai_reply = get_ai_response(message_text, history)
    
    # تحديث التاريخ
    update_conversation_history(sender_id, "user", message_text)
    update_conversation_history(sender_id, "assistant", ai_reply)
    
    # إرسال الرد
    send_instagram_message(sender_id, ai_reply)


def process_page_message(messaging: dict):
    """معالجة رسالة Facebook Page (اختياري)"""
    sender_id = messaging.get("sender", {}).get("id")
    message = messaging.get("message", {})
    message_text = message.get("text", "")
    
    if not message_text or sender_id == CONFIG["PAGE_ID"]:
        return
    
    print(f"💬 رسالة Facebook من {sender_id}: {message_text}")
    # يمكنك إضافة معالجة Facebook هنا إذا أردت


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "status": "🟢 البوت يعمل",
        "bot": "Instagram AI Bot",
        "model": CONFIG["AI_MODEL"],
        "page_id": CONFIG["PAGE_ID"],
    })


@app.route("/test", methods=["GET"])
def test_ai():
    """اختبار الاتصال بـ OpenRouter"""
    reply = get_ai_response("مرحبا، هل أنت تعمل؟")
    return jsonify({"ai_response": reply})


# =============================================
# 🚀 تشغيل الخادم
# =============================================
if __name__ == "__main__":
    print("=" * 50)
    print("🤖 Instagram AI Bot يبدأ...")
    print(f"📄 معرف الصفحة: {CONFIG['PAGE_ID']}")
    print(f"📸 معرف Instagram: {CONFIG['INSTAGRAM_ACCOUNT_ID']}")
    print(f"🧠 نموذج AI: {CONFIG['AI_MODEL']}")
    print(f"🔑 OpenRouter: {'✅ مضبوط' if CONFIG['OPENROUTER_API_KEY'] != 'YOUR_OPENROUTER_API_KEY_HERE' else '❌ يحتاج مفتاح'}")
    print("=" * 50)
    print("📌 Webhook URL: http://your-server.com/webhook")
    print(f"🔐 Verify Token: {CONFIG['VERIFY_TOKEN']}")
    print("=" * 50)
    
    app.run(host="0.0.0.0", port=5000, debug=True)