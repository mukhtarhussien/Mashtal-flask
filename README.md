# مشتل العائلة — Flask

تشغيل التطبيق:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export FLASK_SECRET_KEY='ضع-قيمة-سرية-خاصة-هنا'
export ADMIN_PASSWORD='ضع-كلمة-مرور-إدارة-قوية-هنا'
export ConnectionStrings__Neon='postgresql://...'
python app.py
```

كل جداول التطبيق موجودة ضمن مخطط PostgreSQL واحد هو `public`: `product` و`buy_request` و`buy_request_item`. أنشئها قبل التشغيل بهذا الأمر:

```sh
psql "$DATABASE_URL" -f schema.sql
```

صور المنتجات تُرفع من `/admin/products` بعد تسجيل الدخول بكلمة `ADMIN_PASSWORD`، وتُخزّن كبايتات داخل `public.product.image_data` مع نوعها في `image_mime_type`. تظهر معاينة محلية قبل الإرسال، والحد الأقصى 5 ميغابايت بصيغ PNG وJPG وWEBP وGIF. صفحة المتجر تعرض الصورة المحفوظة من قاعدة البيانات، أو الصورة الافتراضية إذا ما انرفعت صورة. ملف المخطط يضيف أعمدة التخزين لجداول موجودة أيضاً؛ بعد تشغيله سجّل الدخول وارفع صور المنتجات من جديد. أضف بيانات المنتجات إلى `public.product` يدوياً. رقم واتساب اختياري عبر `WhatsApp__BusinessPhone`.
