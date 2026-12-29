# مشتل العائلة — Flask

تشغيل التطبيق:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export FLASK_SECRET_KEY='ضع-قيمة-سرية-خاصة-هنا'
export ConnectionStrings__Neon='postgresql://...'
python app.py
```

يرتبط التطبيق بجداول PostgreSQL الموجودة (`product`, `buy_request`, `buy_request_item`) من دون تعديل المخطط. رقم واتساب اختياري عبر `WhatsApp__BusinessPhone`.
