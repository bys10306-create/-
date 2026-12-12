# منصة الملازم الذكية — Academic Platform

منصة أكاديمية متكاملة تجمع بين **نظام الملازم الذكية** (رفع الملفات وتحويلها بالذكاء الاصطناعي) و**نظام الدورات والفيديوهات** مع **مصادقة كاملة** بأدوار (طالب/معلم/مدير).

---

## الميزات الرئيسية

### 1. الملازم الذكية (Exam Papers)
- رفع ملفات (PDF / DOC / DOCX / TXT / MD) حتى 50MB
- معالجة بالذكاء الاصطناعي وتحويلها إلى:
  - ملخصات، خرائط ذهنية، شروحات، رسوم توضيحية، سيناريوهات فيديو، أسئلة، بطاقات، سرد صوتي
- عرض النتائج في تبويبات تفاعلية مع إعادة التوليد
- **التصحيح التلقائي للامتحانات**: طالب يُجيب الأسئلة (اختيار من متعدد / صح وخطأ / إجابة قصيرة) ويُرسِلها، فيُصحَّح تلقائياً (MCQ/TF مطابقة دقيقة + إجابات قصيرة يُصحّحها الذكاء الاصطناعي) مع نتيجة + تغذية راجعة لكل سؤال + سجل المحاولات
- كل سؤال يُصحَّح يحمل `graded_by`: `auto` (مطابقة دقيقة) أو `ai` (دلالي) أو `lexical` (مقارنة لفظية عند تعطّل المزوّد — تظهر للمعلم كتنبيه للمراجعة اليدوية)
- **التلخيص التلقائي بالذكاء**: تلخيص فوري للملزمة (معالجة سريعة بنوع المحتوى "ملخص" فقط)

### 2. الدورات والفيديوهات (Courses & Lessons)
- إنشاء الدورات (عنوان/وصف/فئة/مستوى/سعر)
- دروس مع فيديو يوتيوب أو رابط مباشر + محتوى نصي
- **تلخيص الدرس بالذكاء الاصطناعي**: زر "تلخيص بالذكاء" يولّل ملخصاً AI لمحتوى الدرس ويخزّنه
- مسودات ونشر (المسودة لا تظهر للعموم)
- إدارة كاملة للمالك أو المدير

### 3. المصادقة والأدوار (Auth)
- تسجيل/دخول JWT
- أدوار: `student` / `teacher` / `parent` / `admin`
- حماية المسارات: المالك أو المدير فقط يعدّل المحتوى

### 4. متابعة تقدم الطلاب وتقارير أولياء الأمور
- تسجيل الطالب في الدورة (`enroll`) وتتبع تقدم كل درس (مشاهدة/نسبة/إكمال)
- تقرير تقدم الطالب داخل الدورة على `/courses/{id}/report`
- حساب ولي أمر وربطه بالطالب بموافقة الطالب (`pending → active`)
- **تقارير ولي الأمر**: ملخص عام + تقرير تفصيلي لكل طالب + طباعة PDF + تنزيل CSV
- **لوحة تحكم المعلم** (`/teacher`): إحصائيات كل دوراته وتقدم كل طالب داخلها

### 5. تطبيق الويب (PWA)
- `manifest.webmanifest` + Service Worker للتخزين المؤقت والعمل الجزئي بدون إنترنت
- أيقونات عادية وMaskable، دعم `standalone` وRTL
- قابل للتثبيت على Android وiOS، ومهيأ للغلاف لاحقاً بـ Capacitor

### 6. مراجعة المحتوى قبل النشر (Human-in-the-loop)
- كل محتوى مولّد بالذكاء الاصطناعي يبدأ بحالة `pending`
- المعلم/المدير يعتمد أو يرفض المحتوى (سبب الرفض إجباري)
- يمكن تعديل المحتوى يدوياً مع الاحتفاظ بنسخة الذكاء الاصطناعي للمقارنة
- نقطة ملوّنة على كل تبويب في صفحة الملزمة توضح حالة المراجعة
- إعادة التوليد تعيد الحالة إلى `pending` تلقائياً

### 7. جاهزية الإنتاج (Production readiness)
- دعم **PostgreSQL** عبر نفس المخطط والـ migrations (SQLite يبقى للتطوير)
- `Dockerfile` متعدد المراحل: يبني الواجهة ثم يقدّمها مع الـ API من FastAPI واحد
- `docker-compose.yml` مع قاعدة بيانات + خدمة migrations منفصلة + volume للفيديوهات
- مجموعة اتصالات `pre_ping`، إعادة تدوير الاتصالات، مهلة اتصال، و`/health` يفحص الـ DB
- `ENVIRONMENT=production` يُخفي `/docs` ويفرض `JWT_SECRET_KEY`، مع `TrustedHost` و`CORS` من البيئة
- نموذج إعدادات جاهز: `academic_backend/.env.production.example`

### 8. الإشعارات والبحث
- **إشعارات داخل المنصة** (`notifications`) تظهر في جرس.header مع عدّاد غير مقروء يُحدَّث كل دقيقة
- الأحداث التي تولّد إشعاراً: تسجيل طالب في دورة ← المعلم · رفع فيديو درس ← كل الطلاب المسجّلين · إكمال الطالب دورة ← أولياء الأمور · قبول/طلب ارتباط ولي أمر ← الطرف الآخر · تفعيل الاشتراك ← صاحب الفاتورة · رفض محتوى بالذكاء الاصطناعي ← صاحب الملزمة
- كل إشعار خاص بمستخدمه تماماً: القراءة أو الحذف لإشعار غيرك يعيد 404
- **بحث موحّد** `GET /api/v1/search?q=…&scope=all|courses|papers`: الدورات المنشورة + ملازم المستخدم، مرتّبة (مطابقة العنوان > الوصف > المحتوى المولّد)، مع تهريب رموز `%` و`_` ورفض أقل من حرفين
- المطابقة داخل المحتوى المولّد تتم في بايثون بعد تضييق الصفوف في قاعدة البيانات، لأن أعمدة JSON تُخزَّن بترميز `\uXXXX` الذي يمنع `LIKE` من مطابقة العربية
- الواجهة: `<GlobalSearch />` في الهيدر مع تصفية حسب النوع، و`<NotificationBell />`

### 9. الاشتراكات والفوترة
- **خطط جاهزة** تُزرع تلقائياً عند الإقلاع: طالب (مجاني/‏`student_pro`)، معلم (مجاني/‏`teacher_pro`)، مدرسة B2B، وولي أمر
- حدود لكل خطة: عدد الدورات، الدورات المسجَّل بها، عدد الطلاب، مساحة التخزين، وتوليدات الذكاء الاصطناعي شهرياً (`-1` = غير محدود)
- **فرض الحدود**: إنشاء دورة / تسجيل في دورة / معالجة ملزمة بالذكاء الاصطناعي يعيد **402** مع رسالة توضيحية، وعدّاد التخزين يزيد مع كل فيديو مرفوع
- **فواتير واشتراكات**: إنشاء الفاتورة → `pending` → تأكيد الدفع (يدوي من الإدارة أو عبر webhook) → تفعيل `active` مع تاريخ انتهاء
- **بوابة دفع قابلة للتبديل**: `manual` (تحويل يدوي) أو `hmac_json` (callback موقّع بـ HMAC-SHA256 + حماية من إعادة الإرسال)
- **تدقيق**: جدول `payment_events` يسجّل كل callback (مقبول أو مرفوض) وأسباب الرفض
- **لوحة إدارة**: ملخص الإيرادات، الفواتير المعلقة مع زر تأكيد، وتمديد الاشتراكات (B2B/عروض)
- صفحة `/billing` في الواجهة: الخطة الحالية، أشرطة الاستهلاك، بطاقات الخطط، سجل الفواتير، وأدوات الإدارة للمدير

### 10. سوق الدورات وأرباح المعلمين (Marketplace)
- **بيع الدورات**: الدورة ذات `price > 0` لا تُفتح بالتسجيل إلا بعد شراء مدفوع — `POST /courses/{id}/purchase` ينشئ فاتورة `pending`، و`POST /courses/{id}/enroll` يعيد **402** قبل الدفع
- **تحصيل موحّد**: تأكيد الإدارة للفاتورة أو webhook البوابة يفعّل الشراء تلقائياً: تسجيل الطالب + فتح الدورة (عملية idempotent لا تتكرر عند إعادة التأكيد)
- **تقسيم الأرباح**: كل عملية شراء تُسجَّل في دفتر `teacher_earnings` مع لقطة من النسبة (`PLATFORM_COMMISSION_PERCENT`، افتراضياً 20%) والمبلغ الصافي للمعلم
- **فترة حجز** (`EARNINGS_HOLD_DAYS`) قبل أن يصبح الربح قابلاً للسحب، حمايةً لفترة الاسترداد
- **السحب**: المعلم يطلب سحب رصيده (`POST /teacher/payouts`) والإدارة تعتمد/ترفض/تحوّل — والرصيد محسوب من الدفتر لا مخزَّن في عمود
- **الاسترداد**: `POST /billing/admin/invoices/{id}/refund` يعكس الربح ويغلق وصول الطالب
- الواجهة: زر الشراء وإتمام الدفع في صفحة الدورة، وقسم «أرباحي» في لوحة المعلم، وإدارة السحب في صفحة الفوترة للمدير

### 11. كروت التفعيل (أكواد الاشتراك)
- **توليد دفعات** من الإدارة: كروت لتفعيل خطة (مع مدة اختيارية) أو لفتح دورة واحدة، مع قيمة الكرت وحد استخدام وتاريخ انتهاء
- **تخزين آمن**: يُخزَّن هاش الكود (SHA-256) وآخر 4 خانات فقط؛ النص الكامل يظهر مرة واحدة عند التوليد
- **`POST /billing/redeem`**: يفعّل الاشتراك أو الدورة ويوزّع حصة الأستاذ تلقائياً (لأن المبلغ قُبض نقداً من المكتب)، مع منع الاستخدام المكرر والمنتهي والمعطّل والمحدود المحاولات
- إدارة الكروت: عرض بالدفعة والحالة، تعطيل كرت، وتصدير النص عند التوليد

### 12. التقييمات والمراجعات
- تقييم الدورات (1-5 نجوم + تعليق) **للطلاب المسجّلين فقط**، ومراجعة واحدة لكل طالب قابلة للتعديل
- تقييم الأساتذة لمن درس عندهم فعلاً، مع ملف عام لكل أستاذ ومتوسط تقييمه
- متوسط التقييم وعدده يُخزَّنان على الدورة لفرز القوائم، ويُحدَّثان تلقائياً
- إدارة المحتوى: إخفاء/إظهار أي مراجعة بسبب موثّق دون حذفها

---

## بنية المشروع (المدمجة)

```
منصه/
├── docker-compose.yml          # PostgreSQL + Redis + Backend + Celery worker
├── Dockerfile                  # بناء الواجهة ثم صورة FastAPI واحدة
├── .dockerignore / .gitignore
├── academic_backend/            # FastAPI + SQLAlchemy (SQLite محلياً / PostgreSQL إنتاجاً)
│   ├── app/
│   │   ├── main.py             # نقطة الدخول + تسجيل الرواتر + /health
│   │   ├── api/routers/
│   │   │   ├── auth.py         # تسجيل/دخول/ملفي
│   │   │   ├── courses.py      # الدورات والدروس
│   │   │   ├── parents.py      # روابط أولياء الأمور + التقارير
│   │   │   ├── billing.py      # الخطط والاشتراكات والفواتير + webhook
│   │   │   ├── notifications.py # إشعارات المستخدم + العدّاد
│   │   │   ├── search.py       # البحث الموحّد
│   │   │   └── exam_papers.py  # الملازم الذكية + مراجعة المحتوى
│   │   ├── core/               # config + database + security + celery_app
│   │   ├── models/             # user / course / exam_paper / billing / notification
│   │   ├── schemas/            # Pydantic
│   │   ├── services/           # ai_service + course_service + auth_service + exam_paper_service
│   │   │                       #   + parent_service + subscription_service + payment_gateway
│   │   │                       #   + notification_service + search_service
│   │   │                       #   + processing_tasks (موجّه Celery/asyncio)
│   │   └── tasks/              # مهام Celery (paper_tasks)
│   ├── migrations/versions/    # 0001 → 0007
│   ├── academic.db             # قاعدة بيانات SQLite (تطوير)
│   ├── requirements.txt / requirements-prod.txt
│   ├── .env.example / .env.production.example
│   ├── test_courses.py
│   └── test_e2e.py
│
└── academic_frontend/           # React + Vite + TypeScript + Tailwind
    ├── public/                 # manifest + Service Worker + أيقونات PWA
    ├── src/
    │   ├── App.tsx             # التوجيه (/courses, /courses/:id, /papers, /papers/:id, /parent, /teacher, /billing)
    │   ├── context/AuthContext.tsx   # المصادقة + تخزين الدور
    │   ├── components/         # Button, Card, Modal, Quiz, Summary, Flashcards...
    │   ├── pages/
    │   │   ├── Dashboard.tsx
    │   │   ├── Courses.tsx / CourseDetail.tsx
    │   │   ├── ExamPapersList.tsx / PaperDetail.tsx
    │   │   ├── ParentDashboard.tsx / ChildReport.tsx
    │   │   ├── TeacherDashboard.tsx
    │   │   ├── Billing.tsx
    │   │   └── Login.tsx / Register.tsx
    │   ├── components/NotificationBell.tsx  # جرس الإشعارات
    │   ├── components/GlobalSearch.tsx      # البحث في الهيدر
    │   ├── hooks/ services/ types/
    │   └── package.json
```

---

## التشغيل

الأسهل: تشغيل `start_academic.bat`. يقوم السكربت دائمًا بتثبيت dependencies الواجهة وبناء `academic_frontend/dist` من آخر مصدر قبل تشغيل الخادم، لذلك لا يتم تشغيل نسخة قديمة من الواجهة.

### يدوياً

**Backend:**
```bash
cd academic_backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
التوثيق: `http://localhost:8000/docs`

**إعداد الذكاء الاصطناعي المحلي:** شغّل `ai_offline/تشغيل_الذكاء_المحلي.bat` أولًا، ثم استخدم القيم التالية في `academic_backend/.env`:

```env
AI_SERVICE_PROVIDER="llama_cpp"
AI_SERVICE_URL="http://127.0.0.1:8080"
AI_SERVICE_MODEL="qwen2.5"
```

**Frontend:**
```bash
cd academic_frontend
npm install
npm run build      # أو npm run dev للتطوير
```

---

## النشر الإنتاجي (PostgreSQL + Docker)

الهدف: تشغيل المنصة على خادم واحد عبر Docker — PostgreSQL للبيانات، وFastAPI يقدّم الـ API والواجهة المبنية معاً.

### المتطلبات
- Docker Desktop / Docker Engine + Compose v2
- توليد مفتاح JWT:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```

### الخطوات

```bash
# 1) تجهيز الإعدادات
copy academic_backend\.env.production.example academic_backend\.env
#    ثم عدّل داخل .env:
#      JWT_SECRET_KEY=<المفتاح المولّد>
#      POSTGRES_PASSWORD / DATABASE_URL (كلمة مرور قوية)
#      CORS_ORIGINS=<نطاقك>  ALLOWED_HOSTS=<نطاقك>

# 2) تشغيل قاعدة البيانات
docker compose up -d db

# 3) تطبيق الـ migrations (مرة واحدة لكل تحديث)
docker compose --profile tools run --rm migrate

# 4) تشغيل المنصة
docker compose up -d backend
```

المنصة على `http://localhost:8000` — الـ API على `/api/v1` والملفات المرفوعة على `/uploads`.

### تحديث نسخة جديدة
```bash
docker compose --profile tools run --rm migrate   # migrations جديدة
docker compose up -d --build backend             # إعادة بناء الصورة
```

### كيف يعمل البناء
`Dockerfile` متعدد المراحل: المرحلة الأولى تبني واجهة React بـ `npm ci && npm run build`، والثانية صورة Python تثبّت `requirements-prod.txt` (اعتماديات التشغيل فقط، بدون أدوات التطوير والاختبار) وتنسخ الواجهة إلى `/app/frontend_dist`، ويعمل التطبيق باسم مستخدم غير جذر (`appuser`).

### متغيرات الإنتاج المهمة

| المتغير | الوصف | الافتراضي |
|---------|-------|-----------|
| `ENVIRONMENT` | `development` / `staging` / `production` | `development` |
| `DEBUG` | عند `False` يختفي `/docs` ويُشترط `JWT_SECRET_KEY` | `True` |
| `DATABASE_URL` | `postgresql://user:pass@host:5432/db` (السائق يُضاف تلقائياً) | SQLite محلي |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | حجم مجموعة الاتصالات | `5` / `10` |
| `DB_POOL_RECYCLE` | إعادة تدوير الاتصالات القديمة (بالثواني) | `1800` |
| `RUN_MIGRATIONS_ON_STARTUP` | `False` مع أكثر من عامل (worker) | `True` |
| `CORS_ORIGINS` | نطاقات مسموحة (قائمة JSON أو مفصولة بفواصل) | نطاقات التطوير |
| `ALLOWED_HOSTS` | ترويسات `Host` المسموحة (TrustedHost) | فارغ = الكل |
| `UPLOAD_DIR` | مجلد الفيديوهات والملفات (يستخدم volume) | `academic_backend/uploads` |
| `FRONTEND_DIST_DIR` | مجلد الواجهة المبنية | `academic_frontend/dist` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | مدة صلاحية التوكن | `1440` |

### التبديل بين SQLite و PostgreSQL
- **تطوير:** اترك `DATABASE_URL` فارغاً (SQLite في `academic_backend/academic.db`).
- **إنتاج:** `DATABASE_URL="postgresql://platform:...@db:5432/academic_platform"`.
- المخطط نفسه؛ الـ migrations تكيف نفسها مع قاعدة البيانات (`render_as_batch` لـ SQLite، وقيود `NOT NULL` على PostgreSQL).

### نقطة فحص الصحة
`GET /health` يفحص الاتصال بقاعدة البيانات فعلياً ويعيد `503` عند تعطلها:
```json
{"status": "healthy", "environment": "production", "database": "ok",
 "queue": {"queue": "celery", "durable": true},
 "ai": {"provider": "llama_cpp", "url": "http://ai:8080", "model": "qwen2.5",
        "timeout_seconds": 120, "max_retries": 2, "simulation_allowed": false}}
```
المناسبة لـ Readiness Probe في Kubernetes أو `systemd`.

### تعطّل مزوّد الذكاء الاصطناعي (سلوك إنتاجي)
`AIService._call_ai` لم يعد يعيد نصاً وهمياً عند فشل الاتصال:

| الحالة | السلوك |
|---|---|
| خطأ اتصال / مهلة / `429` / `5xx` | إعادة محاولة حتى `AI_MAX_RETRIES` بمهلة تزايدية (`AI_RETRY_BACKOFF_SECONDS` × رقم المحاولة) |
| `401` / `404` / جسم غير JSON / استجابة بلا `choices` | فشل فوري بلا إعادة محاولة (خطأ في الإعداد لا في المزوّد) |
| نفدت المحاولات، و`ENVIRONMENT=production` | يُرمى `AIServiceError` ← الملزمة تصبح `failed` **ولا يُخزَّن أي محتوى**، ويُسجَّل السبب في سجل المعالجة |
| نفدت المحاولات، خارج الإنتاج | نص محاكاة (للتطوير فقط) ما لم `AI_ALLOW_SIMULATED_RESPONSE=false` |

- `process_paper_content` يحوّل فشل أي نوع محتوى إلى `AIServiceError` بعد جمع كل النتائج، فتبقى الورقة `failed` بدل تخزين محتوى فارغ.
- مهمة Celery تقرأ `retryable` من الخطأ (عبر سلسلة `__cause__`) فتعيد محاولة انقطاع المزوّد ولا تعيد محاولة خطأ إعداد.
- التصحيح لا يفشل أبداً: الأسئلة المقالية ترجع إلى مقارنة لفظية مع `graded_by: "lexical"` (تظهر للمعلم كتنبيه)، والموضوعية `graded_by: "auto"`، والذكاء الاصطناعي `graded_by: "ai"`.
- الإعداد في الإنتاج مُلزم: `AI_SIMULATION_ALLOWED` يُشتق من `ENVIRONMENT` ويكون `false` دائماً في الإنتاج حتى لو ضُبط يدوياً.

### تنبيهات قبل الإنتاج
- الفيديوهات المرفوعة تُقدَّم من `/uploads` كمجلد عام: استخدم volume مستقلاً وخطط لروابط موقّعة لاحقاً.
- مهام الذكاء الاصطناعي تعمل داخل العملية (`asyncio`): مع أكثر من عامل استخدم Celery/Redis أو فعّل عاملاً واحداً للـ background jobs.
- `max_students` معروض فقط ولا يُفرض على الطالب حتى لا يُمنع من دورة بسبب خطة معلمه.

---

### المهام الخلفية: Celery + Redis

معالجة الملازم كانت تعمل داخل عملية الـ API عبر `asyncio`، أي أن أي مهمة قيد التنفيذ تضيع عند إعادة التشغيل أو عند تعدد عمال uvicorn. الآن يوجّه `schedule_paper_processing` المهمة تلقائياً:

| الشرط | الطابور | السلوك |
|---|---|---|
| `CELERY_BROKER_URL` مضبوط + celery مثبّت | `celery` | المهمة تبقى محفوظة في Redis، مع إعادة محاولة عند الفشل (`CELERY_TASK_MAX_RETRIES`)، ويمكن تشغيل عدة عمّال |
| غير مضبوط | `asyncio` | مهمة داخل العملية (تطوير فقط) — يُفقد العمل عند إعادة التشغيل |

- استجابة `POST /exam-papers/{id}/process` صارت تُرجع `queue` و`job_id` ليعرف العميل أين وُضعت المهمة.
- `GET /health` يعرض `queue.queue` و`queue.durable` وسبب تعطيل Celery.
- عند فشل الإرسال إلى Celery (broker متوقف) يعود التطبيق للمسار المحلي بدل أن يفشل الطلب.
- المسار المحلي لا يستخدم حلقة الطلب: المهمة تُسلَّم إلى حلقة `asyncio` مشتركة في خيط واحد دائم، لأن حلقة الطلب تُغلق فور إرسال الاستجابة فتفقد المهمة بصمت. `queue.fallback_loop` في `/health` يوضح أيهما يعمل.

```bash
docker compose up -d db redis
docker compose --profile tools run --rm migrate
docker compose up -d backend worker        # أو: --scale worker=3
```

عامل Celery يعمل بالصورة نفسها: `celery -A app.core.celery_app worker` مع نفس `uploads` volume حتى يقرأ الملفات المرفوعة.

---

## الاشتراكات والفوترة

### كيف تسير العملية
```
مستخدم                    المنصة                        الإدارة
   |                        |                              |
   |-- GET /billing/plans ->|                              |
   |<- الخطط والأسعار -----|                              |
   |-- POST /billing/subscribe ->|  (إنشاء invoice: pending) |
   |<-- رقم الفاتورة + تعليمات الدفع                         |
   |                        |<-- POST /admin/invoices/{id}/confirm
   |                        |    (أو callback موقّع من البوابة)
   |-- GET /billing/subscription ->| subscription: active + expires_at
```

### الحدود المطبَّقة (تعيد 402 عند تجاوزها)
| الميزة | نقطة الفحص | ما يُحتسب |
|---|---|---|
| إنشاء دورة | `POST /courses` | عدد دورات المعلم |
| التسجيل في دورة | `POST /courses/{id}/enroll` | عدد الدورات المسجَّل بها للطالب |
| معالجة ملزمة بالذكاء | `POST /exam-papers/{id}/process` | عدد أنواع المحتوى المطلوبة |
| رفع فيديو | `POST /courses/{id}/lessons/{lesson_id}/video` | حجم الملف بالميغابايت |

حد **عدد الطلاب** (`max_students`) يظهر في صفحة الاشتراك والتقارير فقط ولا يمنع الطالب من التسجيل — وإلا لأُغلقت دورة على طالب بسبب خطة معلمه.

### الخطط الافتراضية
| الخطة | الجمهور | السعر/شهر | دورات | تسجيل | طلاب | تخزين | توليد AI |
|---|---|---|---|---|---|---|---|
| `free_student` | طالب | مجاني | 0 | 1 | — | 100MB | 5 |
| `student_pro` | طالب | 5,000 د.ع | 0 | غير محدود | — | 500MB | 100 |
| `free_teacher` | معلم | مجاني | 2 | 0 | 50 | 1GB | 30 |
| `teacher_pro` | معلم | 25,000 د.ع | غير محدود | 0 | 500 | 20GB | 1000 |
| `school` | مدرسة | 150,000 د.ع | غير محدود | غير محدود | غير محدود | 200GB | غير محدود |
| `parent_free` | ولي أمر | مجاني | 0 | غير محدود | غير محدود | 0 | 0 |

عدّل الأسعار داخل `DEFAULT_PLANS` في `academic_backend/app/services/subscription_service.py` أو من قاعدة البيانات مباشرة (السجلات الحالية لا تُكتب فوقها عند إعادة الزرع).

### تفعيل بوابة دفع حقيقية
1. نفّذ واجهة `PaymentGateway` في `app/services/payment_gateway.py` (نموذج جاهز: `HmacJsonGateway`).
2. سجّلها في `GATEWAYS` وحدّد `PAYMENT_PROVIDER` في `.env`.
3. اضبط `BILLING_WEBHOOK_SECRET` (مفتاح عشوائي طويل) — **بدونه تُرفض كل callbacks**.
4. اجعل البوابة ترسل `X-Timestamp` و`X-Signature` = `HMAC_SHA256(secret, "timestamp.body")` بصيغة hex.

كل محاولة callback (مقبولة أو مرفوضة) تُسجَّل في `payment_events` مع السبب، ما يجعل التنازع في الدفع قابلاً للتتبع.

---

## نقاط نهاية API الرئيسية

| الطريقة | المسار | الوصف |
|---------|--------|--------|
| `POST` | `/api/v1/auth/register` | إنشاء حساب |
| `POST` | `/api/v1/auth/login` | تسجيل دخول (يعيد token + user_id + role) |
| `GET` | `/api/v1/auth/me` | بيانات المستخدم الحالي |
| `GET` | `/health` | فحص صحة الخدمة + الاتصال بقاعدة البيانات (503 عند التعطل) |
| `GET` | `/api/v1/billing/plans` | الخطط المتاحة (عام) |
| `GET` | `/api/v1/billing/subscription` | خطة المستخدم الحالية + الحدود + الاستهلاك |
| `GET` | `/api/v1/billing/usage` | استهلاك الشهر الحالي (دورات/طلاب/تخزين/توليدات) |
| `POST` | `/api/v1/billing/subscribe` | إنشاء اشتراك + فاتورة (بانتظار الدفع) |
| `GET` | `/api/v1/billing/invoices` | سجل فواتير المستخدم |
| `POST` | `/api/v1/billing/subscription/cancel` | إيقاف التجديد التلقائي |
| `POST` | `/api/v1/billing/webhook` | callback بوابة الدفع (موقّع HMAC-SHA256) |
| `GET` | `/api/v1/billing/admin/summary` | ملخص الإيرادات (مدير) |
| `GET` | `/api/v1/billing/admin/subscriptions` | كل الاشتراكات (مدير) |
| `GET` | `/api/v1/billing/admin/invoices` | كل الفواتير (مدير) |
| `POST` | `/api/v1/billing/admin/invoices/{id}/confirm` | تأكيد الدفع وتفعيل الاشتراك (مدير) |
| `POST` | `/api/v1/billing/admin/subscriptions/{id}/extend` | تمديد اشتراك بعدد أيام (مدير) |
| `POST` | `/api/v1/billing/admin/invoices/{id}/refund` | استرداد شراء دورة وعكس أرباح المعلم (مدير) |
| `GET` | `/api/v1/billing/admin/payouts` | طلبات سحب الأرباح (مدير) |
| `POST` | `/api/v1/billing/admin/payouts/{id}/approve` | اعتماد طلب سحب (مدير) |
| `POST` | `/api/v1/billing/admin/payouts/{id}/reject` | رفض طلب سحب (مدير) |
| `POST` | `/api/v1/billing/admin/payouts/{id}/mark-paid` | تأكيد تحويل مبلغ السحب (مدير) |
| `GET` | `/api/v1/teacher/earnings` | دفتر أرباح المعلم |
| `GET` | `/api/v1/teacher/earnings/summary` | ملخص الأرباح والرصيد المتاح |
| `GET/POST` | `/api/v1/teacher/payouts` | سجل طلبات السحب / طلب سحب جديد |
| `POST` | `/api/v1/billing/redeem` | تفعيل كود اشتراك أو دورة |
| `POST` | `/api/v1/billing/admin/codes/batch` | توليد دفعة أكواد (مدير) |
| `GET` | `/api/v1/billing/admin/codes` | عرض الأكواد المولّدة (مدير) |
| `POST` | `/api/v1/billing/admin/codes/{id}/disable` | تعطيل كود (مدير) |
| `GET/POST` | `/api/v1/courses/{id}/reviews` | عرض تقييمات الدورة / إضافة تقييم (المسجّلون) |
| `PATCH/DELETE` | `/api/v1/reviews/{id}` | تعديل/حذف تقييمي |
| `GET/POST` | `/api/v1/teachers/{id}/reviews` | مراجعات الأستاذ / إضافة مراجعة |
| `GET` | `/api/v1/teachers/{id}` | ملف الأستاذ العام ومتوسط تقييمه |
| `GET` | `/api/v1/admin/reviews` | كل المراجعات (مدير) |
| `POST` | `/api/v1/admin/reviews/{target}/{id}/hide` | إخفاء مراجعة بسبب (مدير) |
| `GET` | `/api/v1/notifications` | إشعارات المستخدم + عدد غير المقروء |
| `GET` | `/api/v1/notifications/unread-count` | عدّاد الجرس |
| `POST` | `/api/v1/notifications/{id}/read` | تعليم إشعار كمقروء |
| `POST` | `/api/v1/notifications/read-all` | تعليم كل الإشعارات كمقروءة |
| `DELETE` | `/api/v1/notifications/{id}` | حذف إشعار |
| `GET` | `/api/v1/search` | بحث موحّد في الدورات والملازم (`q`, `scope`, `limit`) |
| `POST` | `/api/v1/parents/links` | إرسال طلب ربط ولي أمر بالطالب |
| `GET` | `/api/v1/parents/children` | قائمة أبناء ولي الأمر |
| `GET` | `/api/v1/parents/requests` | طلبات الربط الخاصة بالطالب |
| `POST` | `/api/v1/parents/links/{link_id}/accept` | قبول طلب ولي الأمر |
| `POST` | `/api/v1/parents/links/{link_id}/reject` | رفض طلب ولي الأمر |
| `GET` | `/api/v1/parents/overview` | ملخص تقارير الأبناء لولي الأمر |
| `GET` | `/api/v1/parents/children/{student_id}/report` | تقرير تقدم الطالب للولي الأمر |
| `GET` | `/api/v1/parents/children/{student_id}/report.csv` | تحميل تقرير الطالب بصيغة CSV |
| `GET` | `/api/v1/parents/children/{student_id}/report/print` | صفحة طباعة تقرير الطالب (PDF) |
| `POST` | `/api/v1/courses` | إنشاء دورة (مصادقة) |
| `GET` | `/api/v1/courses` | قائمة الدورات (mine_only للخاصة) |
| `GET` | `/api/v1/courses/{id}` | تفاصيل دورة |
| `PATCH/DELETE` | `/api/v1/courses/{id}` | تعديل/حذف (مالك أو مدير) |
| `POST` | `/api/v1/courses/{id}/lessons/{lesson_id}/video` | رفع فيديو مسجل للدرس (مالك الدورة أو مدير) |
| `GET` | `/api/v1/courses/{id}/lessons` | دروس الدورة |
| `POST` | `/api/v1/courses/{id}/enroll` | التسجيل في الدورة (المدفوعة تتطلب شراءً) |
| `POST` | `/api/v1/courses/{id}/purchase` | بدء/استئناف دفع ثمن الدورة |
| `GET` | `/api/v1/courses/{id}/purchase` | حالة شراء الدورة الحالية |
| `GET` | `/api/v1/courses/{id}/progress` | تقدم المستخدم الحالي |
| `GET` | `/api/v1/courses/{id}/report` | تقرير تقدم الطالب في الدورة |
| `GET` | `/api/v1/courses/{id}/enrollments` | تقدم طلاب الدورة (المالك أو المدير) |
| `GET` | `/api/v1/courses/{id}/analytics` | إحصائيات مالك الدورة وتقدم كل طالب (لوحة المعلم) |
| `GET` | `/api/v1/courses/analytics/overview` | ملخص إحصائيات جميع دورات المعلم |
| `POST` | `/api/v1/courses/{id}/lessons/{lesson_id}/progress` | تحديث تقدم المستخدم في الدرس |
| `GET` | `/api/v1/courses/{id}/lessons/{lesson_id}/progress` | تقدم المستخدم في درس محدد |
| `POST` | `/api/v1/exam-papers/upload` | رفع ملزمة |
| `GET` | `/api/v1/exam-papers` | قائمة الملازم |
| `GET` | `/api/v1/exam-papers/{id}` | تفاصيل ملزمة |
| `POST` | `/api/v1/exam-papers/{id}/process` | وضع المعالجة في Background Job والعودة فورًا |
| `POST` | `/api/v1/exam-papers/{id}/grade` | تصحيح امتحان (إرسال الإجابات + نتيجة + تغذية راجعة) |
| `GET` | `/api/v1/exam-papers/{id}/attempts` | سجل المحاولات |
| `GET` | `/api/v1/exam-papers/{id}/reviews/pending` | المحتوى الذي بانتظار المراجعة البشرية |
| `POST` | `/api/v1/exam-papers/contents/{content_id}/approve` | اعتماد محتوى مولّد بالذكاء الاصطناعي |
| `POST` | `/api/v1/exam-papers/contents/{content_id}/reject` | رفض محتوى مع ذكر السبب (إلزامي) |
| `PUT` | `/api/v1/exam-papers/contents/{content_id}` | تعديل محتوى يدوياً (تُحفظ نسخة الذكاء الاصطناعي) |
| `POST` | `/api/v1/courses/{id}/lessons/{lesson_id}/summarize` | تلخيص درس بالذكاء الاصطناعي |

---

## مسارات البيانات

المسارات الافتراضية ثابتة ومستقلة عن مجلد تشغيل Python:

- قاعدة البيانات: `academic_backend/academic.db`
- الملفات المرفوعة: `academic_backend/uploads/`

إذا تم تحديد `DATABASE_URL` أو `UPLOAD_DIR` كمسار نسبي، يقوم Backend بح将它 إلى المسار بالنسبة إلى مجلد `academic_backend`.

---

## قاعدة البيانات/migrations

يتم إنشاء قاعدة البيانات وتحديثها عبر Alembic عند تشغيل Backend. ولتشغيل migrations يدويًا:

```bash
cd academic_backend
alembic upgrade head
```

 لعرض جميع التغييرات:
```bash
alembic current
```

وإنشاء migration جديدة عند تعديل النماذج:
```bash
alembic revision --autogenerate -m "describe change"
```

> خذ نسخة احتياطية من `academic.db` قبل migrations على قواعد البيانات الموجودة.

سلسلة الـ migrations الحالية:

| Revision | الوصف |
|---|---|
| `0001_initial_schema` | الجداول الأساسية (يتخطى القواعد الموجودة مسبقاً) |
| `0002_harden_schema` | أعمدة ناقصة + فهارس + قيد `uq_paper_contents_paper_type` |
| `0003_enrollment_progress` | جداول `enrollments` و `lesson_progress` |
| `0004_parent_links` | جدول `parent_student_links` |
| `0005_content_review` | حالة مراجعة المحتوى: `review_status`, `reviewed_by`, `reviewed_at`, `review_note`, `ai_content_data` |
| `0006_billing` | جداول `plans`, `subscriptions`, `invoices`, `usage_counters`, `payment_events` |
| `0007_notifications` | جدول `notifications` + فهرس العدّاد غير المقروء |
| `0008_handwritten_grading` | جداول التصحيح اليدوي للملازم المكتوبة بخط اليد |
| `0009_student_chat` | رسائل المحادثة، اعتراضات الطالب، وحقول المصدر على التسليمات |
| `0010_course_marketplace` | `course_purchases`, `teacher_earnings`, `payouts` (بيع الدورات وحصة المنصة) |
| `0011_activation_codes` | `activation_codes`, `code_redemptions` (كروت التفعيل) |
| `0012_reviews` | `course_reviews`, `instructor_reviews` + متوسط التقييم على الدورات |

---

## الاختبارات

```bash
cd academic_backend
python -m pip install -r requirements.txt   # مرة واحدة
python -m pytest test_e2e.py test_courses.py test_ai_and_permissions.py test_billing.py test_background_jobs.py test_notifications_and_search.py test_ai_resilience.py -q
```

- 75 اختباراً تغطي: رحلة المستخدم الكاملة، صلاحيات الملازم والدورات، عقود الواجهة (mind-map/quiz/grade)، الاشتراكات والفوترة، الطابور الخلفي، الإشعارات والبحث، ومسار فشل مزوّد الذكاء الاصطناعي.
- كل ملف ينشئ قاعدة SQLite مؤقتة خاصة به، لذا يمكن تشغيل ملف واحد أو الكل.
- `test_ai_resilience.py` يستخدم `httpx.MockTransport` لمحاكاة مزوّد (503 ثم نجاح، 401، مهلة، جسم غير JSON) والتحقق من إعادة المحاولة والتصنيف والإخفاق الصحيح للورقة.

---

## تطبيق منفصل: المنصة الدينية

النسخة الدينية (الحديث/الدعاء/الفتاوى/كتب العلماء + تقويم هجري) موجودة كتطبيق مستقل في مجلد `المنصة_الدينية` على سطح المكتب وتشغَّل بـ `start_religious.bat` (backend على 8100 + واجهة على 3100).
