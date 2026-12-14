# AI Handwriting Grader (خدمة التصحيح)

خدمة مستقلة (FastAPI) تقرأ أوراق الطلاب بخط اليد، وتقدّر الكلمات الغامضة من السياق، ثم تصحّح بحسب معايير.

## خط المعالجة
1. `reader.read_pages`: قراءة الصور → كلمات + ثقة + بدائل.
2. `reader.resolve_uncertain`: الكلمات دون العتبة تُرجَّح من الأسطر المجاورة فقط. تصير `inferred` أو `needs_review`.
3. `segment.assign`: توزيع الأسطر على الأسئلة (يرى نص الأسئلة فقط). إن فشل النموذج يُستخدم ترقيم الطالب احتياطياً.
4. `grader.grade_question`: تصحيح كل سؤال حسب معاييره ومادته. الدرجة تُحسب بالكود وتُقصّ على حدّها الأعلى.
5. `verify.check`: إن وُجد `expected_answer` يُقارن الجواب النهائي للطالب بالكود (عددياً مع `answer_tolerance` المطلقة، أو نصياً).
6. `requires_review=true` إذا اعتمد معيار على كلمة غير مؤكدة، أو ارتفعت نسبة الغموض، أو لم توجد إجابة، أو لم يتطابق الجواب النهائي،
   أو كان السؤال علمياً (رياضيات/فيزياء/كيمياء) ما دام `SCIENCE_ALWAYS_REVIEW=true`.

**قاعدة أمان:** الإجابة النموذجية والمعايير تدخل خطوة التصحيح فقط، ولا تدخل القراءة ولا حل الغموض ولا التقسيم.
**الخصوصية:** الخدمة لا تحفظ الصور، تحفظ النتيجة فقط في SQLite.

## التشغيل
```
cp .env.example .env   # املأ القيم
# بيئة مستقلة: إصدارات الخدمة تتعارض مع academic_backend لو ثُبّتت في Python العام.
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt   # لينكس/ماك: .venv/bin/python
.venv\Scripts\python -m uvicorn app.main:app --port 8000
.venv\Scripts\python -m pytest
```

## API
- `POST /grade` (header: `X-API-Key`) — multipart: `payload` (JSON نصاً) + `files` (1..6 صور). يرجع `202 {job_id}`.
- `POST /regrade` (header: `X-API-Key`) — JSON: `{external_id, question, lines, callback_url?}`. يعيد تصحيح سؤال واحد
  من أسطر محفوظة لدى المنصة (بعد نقل سطر مثلاً) دون صور. يرجع `202 {job_id}`، والنتيجة `QuestionResult`.
- `GET /grade/{job_id}` — الحالة: queued / processing / done / failed + النتيجة (لـ grade و regrade).
- Webhook (اختياري، `callback_url` ضمن `ALLOWED_CALLBACK_HOSTS`، ويتطلب `WEBHOOK_SECRET`):
  POST بجسم `{job_id, external_id, kind: grade|regrade, status, result|error}`، مع header
  `X-Signature: sha256=<HMAC-SHA256(body, WEBHOOK_SECRET)>`. يُعاد 3 مرات.

مثال `payload` (عدة أسئلة):
```json
{"external_id":"submission-123","subject":"physics","language":"ar",
 "questions":[
   {"id":"41","text":"عرّف السرعة","model_answer":"...",
    "rubric":[{"id":"c1","description":"يذكر ...","max_points":2}]},
   {"id":"42","text":"احسب السرعة ...","model_answer":"...","expected_answer":"20","answer_tolerance":0.5,
    "rubric":[{"id":"c1","description":"القانون","max_points":1},{"id":"c2","description":"الناتج","max_points":2}]}],
 "callback_url":"https://your-platform.com/api/v1/grading/callback"}
```
الصيغة القديمة (`question` + `model_answer` + `rubric`) ما زالت مقبولة وتُعامل كسؤال واحد معرّفه `q1`.

النتيجة: `questions[]` لكل سؤال (`lines`، `criteria`، `total_score`، `requires_review`، `review_reasons`، `verification`)،
و`transcript` بأسطر عليها `question_id`، و`segmentation` (single / model / heuristic)، مع الحقول القديمة كملخص.
المواد: `arabic`، `english`، `math`، `physics`، `chemistry`.

## الأدوات
- `python -m scripts.try_local paper.jpg --question "..." --rubric rubric.json` تجربة بدون سيرفر (سؤال واحد).
- `python -m scripts.try_local paper.jpg --questions questions.json` تجربة لعدة أسئلة (نفس بنية `questions` أعلاه).
- `python -m scripts.eval_wer result.json teacher.txt` يقيس WER ودقة كل نوع كلمات لضبط `CONF_THRESHOLD`.
- `python scripts/load_curriculum.py book.pdf` يحوّل كتاباً منهجياً إلى نص يستخدمه التصحيح مرجعاً.
- `python scripts/evaluate_confidence.py --cache eval_cache` يبني عتبة المراجعة من قياسات فعلية (`calibration.json`).
- `python scripts/export_training_data.py --db jobs.db --out training.jsonl` يصدّر نتائج التصحيح لبيانات تدريب.

## مزوّد الذكاء (قابل للتبديل)
أي خدمة متوافقة مع OpenAI عبر `LLM_BASE_URL` و`LLM_API_KEY` و`LLM_MODEL`:
llama.cpp محلي، أو خدمة مجانية مثل Gemini (واجهته المتوافقة) أو Groq أو OpenRouter.

## تحسينات قراءة الخط
- **جولة تحقق ثانية** (`READ_VERIFY_PASS`): تعيد فحص القراءة على الصورة وتصلح الأخطاء الواضحة فقط.
- **اتساق ذاتي** (`READ_SELF_CHECK`): قراءة ثانية مستقلة عند الشك؛ الاختلاف يُعلَّم للمراجعة لا يُحسم.
- **تكبير الكلمات المشكوكة** (`READ_ZOOM`): قصّ منطقة الكلمة من الصورة وإعادة قراءتها مكبّرة.
- **تحسين الصورة** (`READ_ENHANCE`): تباين تلقائي وتكبير الخطوط الصغيرة.
- **قراءة نصفين** عند قطع المخرجات، مع إعادة ترقيم وإزالة التكرار.
- الكلمات غير المؤكدة تظهر `??كلمة??` وتُعاد في `stats.uncertain_words` مع موقعها وسبب الشك.

## التشغيل والحماية
- `RATE_LIMIT_PER_MINUTE` (افتراضي 60): حد طلبات لكل IP، و`/health` مستثنى. عند التجاوز: `429` مع `Retry-After`.
- `LLM_CACHE=true`: تخزين استجابات النموذج محلياً (نفس الطلب لا يُدفع مرتين).
- `PRICE_INPUT_PER_M` / `PRICE_OUTPUT_PER_M`: لحساب كلفة كل مهمة بالدولار داخل `usage` في النتيجة.

## قبل الإنتاج
- استبدل BackgroundTasks بطابور (Celery/RQ) والـ SQLite بـ PostgreSQL.
- ضع الخدمة خلف HTTPS، ولا تعرضها للمتصفح مباشرة: المنصة (backend) فقط تستدعيها.
