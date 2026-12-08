import os
import asyncio
import httpx
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import json

from app.core.config import settings

logger = logging.getLogger(__name__)

# Providers that speak the OpenAI chat-completions dialect.
OPENAI_COMPATIBLE_PROVIDERS = frozenset(
    {"llama_cpp", "llama.cpp", "openai", "openai_compatible"}
)

# Status codes worth retrying: overload, rate limiting and server-side faults.
RETRYABLE_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})


class AIServiceError(RuntimeError):
    """Raised when the configured AI provider cannot serve a request.

    `retryable` separates transient failures (connection errors, timeouts,
    429/5xx) from permanent ones (bad credentials, wrong URL, malformed
    payload) so callers know whether re-queueing the job can help.
    """

    def __init__(
        self,
        message: str,
        *,
        provider: str = "",
        status_code: Optional[int] = None,
        retryable: bool = False,
    ):
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable


class AIService:
    def __init__(self, transport: Optional[httpx.AsyncBaseTransport] = None):
        self.base_url = settings.AI_SERVICE_URL.rstrip("/")
        self.provider = settings.AI_SERVICE_PROVIDER.strip().lower()
        self.api_key = settings.AI_SERVICE_API_KEY
        self.model = settings.AI_SERVICE_MODEL
        self.client = httpx.AsyncClient(
            timeout=float(settings.AI_SERVICE_TIMEOUT_SECONDS), transport=transport
        )

    def status(self) -> Dict[str, Any]:
        """Diagnostic payload for the health endpoint (no network call)."""
        return {
            "provider": self.provider,
            "url": self.base_url,
            "model": self.model,
            "timeout_seconds": settings.AI_SERVICE_TIMEOUT_SECONDS,
            "max_retries": settings.AI_MAX_RETRIES,
            "simulation_allowed": settings.AI_SIMULATION_ALLOWED,
        }
    
    async def extract_text_from_file(self, file_path: str) -> str:
        """Extract text from uploaded file (PDF, DOCX, etc.)"""
        ext = Path(file_path).suffix.lower()
        
        if ext == ".pdf":
            return await self._extract_pdf_text(file_path)
        elif ext in [".doc", ".docx"]:
            return await self._extract_docx_text(file_path)
        elif ext in [".txt", ".md"]:
            return await self._extract_text_file(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")
    
    async def _extract_pdf_text(self, file_path: str) -> str:
        """Extract text from PDF using pdfplumber or similar"""
        try:
            import pdfplumber
            text = ""
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            return text.strip()
        except ImportError:
            logger.warning("pdfplumber not installed, using fallback")
            return await self._fallback_text_extraction(file_path)
    
    async def _extract_docx_text(self, file_path: str) -> str:
        """Extract text from DOCX"""
        try:
            from docx import Document
            doc = Document(file_path)
            text = "\n".join([para.text for para in doc.paragraphs])
            return text.strip()
        except ImportError:
            logger.warning("python-docx not installed, using fallback")
            return await self._fallback_text_extraction(file_path)
    
    async def _extract_text_file(self, file_path: str) -> str:
        """Extract text from plain text file"""
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read().strip()
    
    async def _fallback_text_extraction(self, file_path: str) -> str:
        """Fallback text extraction"""
        return f"[Text extraction not available for {file_path}. Please install required dependencies.]"
    
    async def generate_summary(self, text: str, language: str = "ar") -> Dict[str, Any]:
        """Generate summary of the text"""
        prompt = f"""
        قم بتلخيص النص التالي بلغة {language} بشكل واضح وموجز:
        
        {text[:8000]}
        
        قدم التلخيص في شكل نقاط رئيسية مع ملخص عام في البداية.
        """
        
        try:
            response = await self._call_ai(prompt, max_tokens=1000)
            return {
                "summary": response,
                "key_points": self._extract_key_points(response),
                "word_count": len(response.split()),
                "language": language
            }
        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            return {
                "summary": "",
                "key_points": [],
                "word_count": 0,
                "language": language,
                "error": str(e),
            }
    
    async def generate_mind_map(self, text: str, language: str = "ar") -> Dict[str, Any]:
        """Generate mind map structure from text"""
        prompt = f"""
        قم بإنشاء خريطة ذهنية (mind map) للنص التالي بلغة {language}:
        
        {text[:8000]}
        
        أرجع النتيجة كJSON بالهيكل التالي:
        {{
            "central_topic": "الموضوع الرئيسي",
            "branches": [
                {{
                    "name": "فرع رئيسي",
                    "children": [
                        {{"name": "فرع فرعي", "children": []}}
                    ]
                }}
            ]
        }}
        """
        
        try:
            response = await self._call_ai(prompt, max_tokens=1500)
            # Try to parse JSON from response
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return self._normalize_mind_map(json.loads(json_match.group()))
            else:
                return self._create_fallback_mind_map(text)
        except Exception as e:
            logger.error(f"Mind map generation failed: {e}")
            return self._create_fallback_mind_map(text)
    
    def _normalize_mind_map(self, data: Any) -> Dict[str, Any]:
        """Normalize AI mind-map output to the API contract."""
        if not isinstance(data, dict):
            return self._create_fallback_mind_map("")

        central_topic = str(data.get("central_topic") or data.get("name") or "الموضوع الرئيسي")
        raw_branches = data.get("branches") or data.get("children") or []
        if not isinstance(raw_branches, list):
            raw_branches = []

        def normalize_nodes(nodes: Any) -> List[Dict[str, Any]]:
            if not isinstance(nodes, list):
                return []
            normalized = []
            for node in nodes:
                if not isinstance(node, dict):
                    continue
                name = str(node.get("name") or node.get("label") or node.get("title") or "").strip()
                if not name:
                    continue
                normalized.append({
                    "name": name,
                    "children": normalize_nodes(node.get("children") or []),
                })
            return normalized

        return {
            "central_topic": central_topic,
            "branches": normalize_nodes(raw_branches),
        }

    def _create_fallback_mind_map(self, text: str) -> Dict[str, Any]:
        """Create a basic mind map structure"""
        words = text.split()[:50]
        return {
            "central_topic": "المحتوى الرئيسي",
            "branches": [
                {
                    "name": "الفكرة الرئيسية",
                    "children": [{"name": w, "children": []} for w in words[:10]]
                }
            ]
        }
    
    async def generate_explanation(self, text: str, language: str = "ar", level: str = "intermediate") -> Dict[str, Any]:
        """Generate detailed explanation of the content"""
        prompt = f"""
        قم بشرح النص التالي بلغة {language} بمستوى {level}:
        
        {text[:8000]}
        
        قدم شرحاً مفصلاً ومبسطاً مع أمثلة توضيحية.
        """
        
        try:
            response = await self._call_ai(prompt, max_tokens=2000)
            return {
                "explanation": response,
                "level": level,
                "language": language,
                "sections": self._split_into_sections(response)
            }
        except Exception as e:
            logger.error(f"Explanation generation failed: {e}")
            return {
                "explanation": "",
                "level": level,
                "language": language,
                "sections": [],
                "error": str(e),
            }
    
    async def generate_illustrations(self, text: str, language: str = "ar") -> Dict[str, Any]:
        """Generate illustration concepts/prompts for the content"""
        prompt = f"""
        اقترح أفكاراً للرسوم التوضيحية والرسوم البيانية للنص التالي بلغة {language}:
        
        {text[:6000]}
        
        أرجع قائمة بأفكار الرسوم مع وصف لكل رسم ونوعه (مخطط، رسم بياني، توضيح، إلخ).
        """
        
        try:
            response = await self._call_ai(prompt, max_tokens=1500)
            return {
                "illustrations": self._parse_illustrations(response),
                "language": language
            }
        except Exception as e:
            logger.error(f"Illustration generation failed: {e}")
            return {"illustrations": [], "error": str(e)}
    
    def _parse_illustrations(self, response: str) -> List[Dict[str, Any]]:
        """Parse illustrations from AI response"""
        lines = response.strip().split("\n")
        illustrations = []
        for line in lines:
            if line.strip() and (line.strip().startswith(("-", "•", "*", "1.", "2."))):
                illustrations.append({
                    "title": line.strip().lstrip("-•*1234567890. "),
                    "type": "diagram",
                    "description": line.strip()
                })
        return illustrations[:10]  # Limit to 10
    
    async def generate_video_script(self, text: str, language: str = "ar", duration_minutes: int = 5) -> Dict[str, Any]:
        """Generate video script from content"""
        prompt = f"""
        اكتب سيناريو فيديو تعليمي مدته {duration_minutes} دقائق للنص التالي بلغة {language}:
        
        {text[:8000]}
        
        الهيكل المطلوب:
        1. مقدمة (30 ثانية)
        2. النقاط الرئيسية (مع وقت لكل نقطة)
        3. أمثلة توضيحية
        4. ملخص وخاتمة (30 ثانية)
        
        اكتب السيناريو بشكل تفصيلي مع توجيهات بصرية.
        """
        
        try:
            response = await self._call_ai(prompt, max_tokens=2000)
            return {
                "script": response,
                "duration_minutes": duration_minutes,
                "language": language,
                "scenes": self._parse_video_scenes(response)
            }
        except Exception as e:
            logger.error(f"Video script generation failed: {e}")
            return {
                "script": "",
                "duration_minutes": duration_minutes,
                "language": language,
                "scenes": [],
                "error": str(e),
            }
    
    def _parse_video_scenes(self, script: str) -> List[Dict[str, Any]]:
        """Parse video scenes from script"""
        scenes = []
        current_scene = {"title": "مقدمة", "content": "", "duration": 30}
        
        for line in script.split("\n"):
            if any(keyword in line for keyword in ["مقدمة", "نقطة", "مثال", "ملخص", "خاتمة"]):
                if current_scene["content"]:
                    scenes.append(current_scene)
                current_scene = {"title": line.strip(), "content": "", "duration": 60}
            else:
                current_scene["content"] += line + "\n"
        
        if current_scene["content"]:
            scenes.append(current_scene)
        
        return scenes[:8]  # Limit to 8 scenes
    
    def _extract_key_points(self, summary: str) -> List[str]:
        """Extract key points from summary"""
        points = []
        for line in summary.split("\n"):
            line = line.strip()
            if line and (line.startswith(("-", "•", "*", "1.", "2.", "3.", "4.", "5."))):
                points.append(line.lstrip("-•*1234567890. "))
        return points[:10]
    
    def _split_into_sections(self, text: str) -> List[Dict[str, str]]:
        """Split explanation into sections"""
        sections = []
        current_section = {"title": "مقدمة", "content": ""}
        
        for line in text.split("\n"):
            if line.strip() and (line.strip().endswith(":") or line.strip().startswith("##")):
                if current_section["content"]:
                    sections.append(current_section)
                current_section = {"title": line.strip().rstrip(":").lstrip("# "), "content": ""}
            else:
                current_section["content"] += line + "\n"
        
        if current_section["content"]:
            sections.append(current_section)
        
        return sections if sections else [{"title": "الشرح الكامل", "content": text}]
    
    def _build_request(self, prompt: str, max_tokens: int) -> tuple:
        """Resolve the provider endpoint and request body for a prompt."""
        if self.provider in OPENAI_COMPATIBLE_PROVIDERS:
            if self.base_url.endswith("/chat/completions"):
                endpoint = self.base_url
            elif self.base_url.endswith("/v1"):
                endpoint = f"{self.base_url}/chat/completions"
            else:
                endpoint = f"{self.base_url}/v1/chat/completions"

            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": False,
            }
        else:
            endpoint = f"{self.base_url}/generate"
            payload = {
                "prompt": prompt,
                "max_tokens": max_tokens,
                "temperature": 0.7,
            }
        return endpoint, payload

    async def _post_and_extract(self, endpoint: str, payload: dict, headers: dict) -> str:
        """Perform a single provider call and return the generated text."""
        try:
            response = await self.client.post(endpoint, json=payload, headers=headers)
        except httpx.HTTPError as error:
            # Timeouts, connection resets and DNS failures are all transient.
            raise AIServiceError(
                f"AI provider is unreachable: {error or type(error).__name__}",
                provider=self.provider,
                retryable=True,
            ) from error

        if response.status_code >= 400:
            body = response.text[:200].replace("\n", " ").strip()
            raise AIServiceError(
                f"AI provider returned HTTP {response.status_code}: {body}",
                provider=self.provider,
                status_code=response.status_code,
                retryable=response.status_code in RETRYABLE_STATUS_CODES,
            )

        try:
            data = response.json()
        except ValueError as error:
            raise AIServiceError(
                f"AI provider returned a non-JSON body: {error}",
                provider=self.provider,
            ) from error

        if not isinstance(data, dict):
            raise AIServiceError(
                "AI provider returned an unexpected JSON payload", provider=self.provider
            )

        if self.provider in OPENAI_COMPATIBLE_PROVIDERS:
            choices = data.get("choices") or []
            if not choices:
                raise AIServiceError("AI response did not contain choices", provider=self.provider)
            choice = choices[0] or {}
            content = (choice.get("message") or {}).get("content")
            if content is None:
                content = choice.get("text")
            if content is None:
                raise AIServiceError(
                    "AI response did not contain message content", provider=self.provider
                )
            return str(content)

        text = data.get("text", data.get("response"))
        if text is None:
            raise AIServiceError("AI response did not contain text", provider=self.provider)
        return str(text)

    async def _call_ai(self, prompt: str, max_tokens: int = 1000) -> str:
        """Call the configured AI provider and return plain text.

        Transient failures (connection errors, timeouts, 429/5xx) are retried with
        a linear backoff. Once the attempts are exhausted an `AIServiceError` is
        raised, which marks the paper as failed instead of storing placeholder
        text. Outside production, `AI_ALLOW_SIMULATED_RESPONSE` keeps the older
        echo-the-prompt behaviour so the flow stays demoable without a model.
        """
        endpoint, payload = self._build_request(prompt, max_tokens)
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        # Retrying only makes sense when a real answer is expected. With the
        # development placeholder enabled the first failure is final, which also
        # keeps the local demo fast instead of waiting for the backoff.
        simulate = settings.AI_SIMULATION_ALLOWED
        attempts = 1 if simulate else max(1, int(settings.AI_MAX_RETRIES) + 1)
        last_error: Optional[AIServiceError] = None

        for attempt in range(1, attempts + 1):
            try:
                return await self._post_and_extract(endpoint, payload, headers)
            except AIServiceError as error:
                last_error = error
                if not error.retryable or attempt >= attempts:
                    break
                delay = max(0.0, float(settings.AI_RETRY_BACKOFF_SECONDS) * attempt)
                logger.warning(
                    "AI call failed (attempt %s/%s, provider=%s): %s — retrying in %ss",
                    attempt, attempts, self.provider, error, delay,
                )
                if delay:
                    await asyncio.sleep(delay)

        if simulate:
            logger.warning(
                "AI provider unavailable (%s); returning a simulated response",
                last_error,
            )
            return f"[AI Response Simulation] {prompt[:200]}..."

        raise last_error
    
    async def generate_quiz(self, text: str, language: str = "ar", num_questions: int = 10) -> Dict[str, Any]:
        """Generate practice quiz questions from the content"""
        prompt = f"""
        أنشئ اختبار تدريبي من {num_questions} أسئلة عن النص التالي بلغة {language}:

        {text[:6000]}

        تنوّع الأسئلة (اختيار من متعدد، صح/خطأ، أسئلة مقالية قصيرة). أرجع النتيجة كقائمة JSON:
        [
          {{"type": "mcq", "question": "السؤال", "options": ["أ","ب","ج","د"], "answer": "أ", "explanation": "تفسير"}},
          {{"type": "true_false", "question": "العبارة", "answer": true, "explanation": "تفسير"}},
          {{"type": "short", "question": "السؤال", "answer": "إجابة نموذجية", "keywords": ["كلمة1", "كلمة2"], "explanation": "تفسير"}}
        ]
        """
        try:
            response = await self._call_ai(prompt, max_tokens=2500)
            questions = self._normalize_quiz_questions(self._parse_quiz(response))
            return {
                "questions": questions,
                "num_questions": len(questions),
                "language": language
            }
        except Exception as e:
            logger.error(f"Quiz generation failed: {e}")
            return {"questions": [], "num_questions": 0, "language": language, "error": str(e)}

    def _normalize_quiz_questions(self, questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Normalize quiz data to the shared frontend/offline contract."""
        type_aliases = {
            "mcq": "mcq",
            "multiple_choice": "mcq",
            "true_false": "true_false",
            "true/false": "true_false",
            "short": "short",
            "short_answer": "short",
        }
        normalized = []
        for question in questions:
            if not isinstance(question, dict):
                continue
            qtype = type_aliases.get(str(question.get("type", "short")).lower(), "short")
            question_text = str(question.get("question") or question.get("text") or "").strip()
            if not question_text:
                continue

            answer = question.get("answer", question.get("model", ""))
            if qtype == "true_false":
                if isinstance(answer, str):
                    answer = answer.strip().lower() in {"true", "1", "صح", "صحيح"}
                else:
                    answer = bool(answer)

            options = question.get("options")
            if not isinstance(options, list):
                options = []
            keywords = question.get("keywords")
            if not isinstance(keywords, list):
                keywords = []

            normalized.append({
                "type": qtype,
                "question": question_text,
                "options": [str(option) for option in options] if qtype == "mcq" else [],
                "answer": answer,
                "keywords": [str(keyword) for keyword in keywords if str(keyword).strip()],
                "explanation": str(question.get("explanation") or ""),
            })
        return normalized

    def _parse_quiz(self, response: str) -> List[Dict[str, Any]]:
        """Parse quiz questions from AI response (JSON or line-based)"""
        import re
        json_match = re.search(r'\[.*\]', response, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                if isinstance(parsed, list):
                    return parsed[:20]
            except Exception:
                pass
        # Fallback: create simple questions from sentences
        sentences = [s.strip() for s in response.split(".") if len(s.strip()) > 15][:10]
        return [
            {"type": "short", "question": s, "answer": "", "explanation": ""}
            for s in sentences
        ]

    async def generate_flashcards(self, text: str, language: str = "ar", num_cards: int = 15) -> Dict[str, Any]:
        """Generate flashcards from the content"""
        prompt = f"""
        أنشئ {num_cards} بطاقة تعليمية (سؤال وجواب) من النص التالي بلغة {language}:

        {text[:6000]}

        أرجع النتيجة كقائمة JSON:
        [{{"front": "السؤال/المصطلح", "back": "الإجابة/التعريف"}}]
        """
        try:
            response = await self._call_ai(prompt, max_tokens=2000)
            cards = self._parse_flashcards(response)
            return {"cards": cards, "num_cards": len(cards), "language": language}
        except Exception as e:
            logger.error(f"Flashcards generation failed: {e}")
            return {"cards": [], "num_cards": 0, "error": str(e)}

    def _parse_flashcards(self, response: str) -> List[Dict[str, str]]:
        """Parse flashcards from AI response (JSON or line-based)"""
        import re
        json_match = re.search(r'\[.*\]', response, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                if isinstance(parsed, list):
                    return [c for c in parsed[:30] if isinstance(c, dict) and "front" in c and "back" in c]
            except Exception:
                pass
        # Fallback: split text into Q/A pairs by lines
        lines = [l.strip() for l in response.split("\n") if l.strip()]
        cards = []
        for i in range(0, len(lines) - 1, 2):
            cards.append({"front": lines[i], "back": lines[i + 1]})
        return cards[:30]

    async def generate_narration(self, text: str, language: str = "ar") -> Dict[str, Any]:
        """Generate a narration script (text for audio/TTS) from the content"""
        prompt = f"""
        اكتب نصاً صوتياً/سردياً مبسطاً وجذاباً لتسجيل مقطع صوتي تعليمي من النص التالي بلغة {language}:

        {text[:6000]}

        اجعله سرداً طبيعياً واضحاً مناسباً للقراءة بصوت، بدون رموز أو عناوين، بفقرات قصيرة.
        """
        try:
            response = await self._call_ai(prompt, max_tokens=1500)
            paragraphs = [p.strip() for p in response.split("\n\n") if p.strip()][:15]
            return {
                "script": response,
                "paragraphs": paragraphs,
                "language": language,
                "estimated_seconds": max(30, int(len(response.split()) / 2.5))
            }
        except Exception as e:
            logger.error(f"Narration generation failed: {e}")
            return {"script": "", "paragraphs": [], "error": str(e)}

    async def grade_short_answer(self, question: str, model_answer: str, student_answer: str, language: str = "ar") -> Dict[str, Any]:
        """Grade a short/open answer using AI semantic comparison.

        Grading must never fail a student's submission, so an unreachable
        provider falls back to lexical overlap. `graded_by` reports which path
        produced the score: "ai" or "lexical".

        Returns: {"score": float (0-1), "correct": bool, "feedback": str, "graded_by": str}
        """
        prompt = f"""
        أنت مصحح امتحانات. قيّم إجابة الطالب على السؤال التالي وقارنها بالإجابة النموذجية.

        السؤال: {question}

        الإجابة النموذجية: {model_answer}

        إجابة الطالب: {student_answer}

        قيّم الإجابة من حيث:
        - صحة المعلومة مقارنة بالإجابة النموذجية.
        - اكتمال الإجابة.
        - اللغة بلغة {language}.

        أرجع النتيجة كJSON بالشكل التالي فقط:
        {{
            "score": 0.0,
            "correct": false,
            "feedback": "تعليق مختصر بالعربية يشرح نقاط القوة والضعف"
        }}
        حيث score رقم بين 0 و1، وcorrect صحيح إذا كان score >= 0.5.
        """
        try:
            response = await self._call_ai(prompt, max_tokens=400)
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                score = max(0.0, min(1.0, float(parsed.get("score", 0.5))))
                feedback = str(parsed.get("feedback", "")).strip()
                return {
                    "score": round(score, 2),
                    "correct": bool(parsed.get("correct", score >= 0.5)),
                    "feedback": feedback or "تم التصحيح آلياً.",
                    "graded_by": "ai",
                }
        except Exception as e:
            logger.error(f"Short answer grading failed: {e}")

        # Fallback: lexical overlap between model and student answers
        model_words = set(model_answer.lower().split())
        student_words = set(student_answer.lower().split())
        if not model_words or not student_words:
            return {
                "score": 0.0,
                "correct": False,
                "feedback": "الإجابة فارغة أو لا يمكن مقارنتها.",
                "graded_by": "lexical",
            }
        overlap = len(model_words & student_words) / len(model_words)
        return {
            "score": round(overlap, 2),
            "correct": overlap >= 0.5,
            "feedback": f"تشابه لفظي مع الإجابة النموذجية بنسبة {int(overlap * 100)}%.",
            "graded_by": "lexical",
        }

    async def grade_quiz(self, questions: List[Dict[str, Any]], answers: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Grade a full quiz submission.

        `questions`: list of question dicts from stored quiz content.
        `answers`: list of {"index": int, "answer": str|bool} submitted by the student.

        Returns: {"score": int, "total": int, "passed": bool, "results": [...]}
        """
        questions = self._normalize_quiz_questions(questions)
        answer_map = {}
        for a in answers:
            try:
                answer_map[int(a.get("index"))] = a.get("answer")
            except (ValueError, TypeError):
                continue

        results = []
        score = 0
        total = len(questions)
        grading_tasks = []

        for i, q in enumerate(questions):
            qtype = q.get("type", "short")
            model_answer = q.get("answer")
            student_answer = answer_map.get(i, "")
            question_text = q.get("question", "")

            if qtype == "mcq":
                correct = self._normalize_answer(student_answer) == self._normalize_answer(model_answer)
                results.append({
                    "index": i,
                    "question": question_text,
                    "type": qtype,
                    "model_answer": model_answer,
                    "student_answer": student_answer,
                    "score": 1.0 if correct else 0.0,
                    "correct": correct,
                    "feedback": "إجابة صحيحة" if correct else "إجابة غير صحيحة",
                    "graded_by": "auto",
                    "explanation": q.get("explanation"),
                })
                if correct:
                    score += 1
            elif qtype == "true_false":
                correct = self._normalize_answer(student_answer) == self._normalize_answer(model_answer)
                results.append({
                    "index": i,
                    "question": question_text,
                    "type": qtype,
                    "model_answer": model_answer,
                    "student_answer": student_answer,
                    "score": 1.0 if correct else 0.0,
                    "correct": correct,
                    "feedback": "إجابة صحيحة" if correct else "إجابة غير صحيحة",
                    "graded_by": "auto",
                    "explanation": q.get("explanation"),
                })
                if correct:
                    score += 1
            else:
                # short/open answer -> grade via AI
                grading_tasks.append((i, q, student_answer))

        # Grade short answers concurrently
        if grading_tasks:
            coros = [
                self.grade_short_answer(
                    t[1].get("question", ""),
                    self._normalize_answer(t[1].get("answer", "")),
                    self._normalize_answer(t[2]),
                )
                for t in grading_tasks
            ]
            outcomes = await asyncio.gather(*coros, return_exceptions=True)
            for idx, (i, q, student_answer) in enumerate(grading_tasks):
                outcome = outcomes[idx]
                if isinstance(outcome, Exception):
                    outcome = {
                        "score": 0.0,
                        "correct": False,
                        "feedback": "تعذر التصحيح الآلي.",
                        "graded_by": "none",
                    }
                results.append({
                    "index": i,
                    "question": q.get("question", ""),
                    "type": "short",
                    "model_answer": q.get("answer"),
                    "student_answer": student_answer,
                    "score": outcome.get("score", 0.0),
                    "correct": outcome.get("correct", False),
                    "feedback": outcome.get("feedback", ""),
                    "graded_by": outcome.get("graded_by", "none"),
                    "explanation": q.get("explanation"),
                })
                if outcome.get("correct"):
                    score += 1

        results.sort(key=lambda r: r["index"])
        total = max(total, 1)
        return {
            "score": score,
            "total": len(results),
            "passed": score >= max(1, int(total * 0.5)),
            "results": results,
        }

    def _normalize_answer(self, value: Any) -> str:
        """Normalize an answer for comparison."""
        if value is None:
            return ""
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value).strip().lower().strip(".,;:")

    async def process_paper_content(self, text: str, content_types: List[str], language: str = "ar") -> Dict[str, Any]:
        """Process paper and generate all requested content types.

        Every generator reports its own failure through an `error` key instead of
        raising, which keeps `asyncio.gather` from cancelling the other
        requests. This method turns those failures back into an exception so the
        paper is marked failed instead of being stored with empty content.
        """
        results = {}

        tasks = []
        if "summary" in content_types:
            tasks.append(("summary", self.generate_summary(text, language)))
        if "mind_map" in content_types:
            tasks.append(("mind_map", self.generate_mind_map(text, language)))
        if "explanation" in content_types:
            tasks.append(("explanation", self.generate_explanation(text, language)))
        if "illustration" in content_types:
            tasks.append(("illustration", self.generate_illustrations(text, language)))
        if "video_script" in content_types:
            tasks.append(("video_script", self.generate_video_script(text, language)))
        if "quiz" in content_types:
            tasks.append(("quiz", self.generate_quiz(text, language)))
        if "flashcards" in content_types:
            tasks.append(("flashcards", self.generate_flashcards(text, language)))
        if "narration" in content_types:
            tasks.append(("narration", self.generate_narration(text, language)))

        if tasks:
            outputs = await asyncio.gather(*[t[1] for t in tasks])
            for i, (content_type, _) in enumerate(tasks):
                results[content_type] = outputs[i]

        failed = {
            content_type: str(results[content_type].get("error") or "").strip()
            for content_type in results
            if isinstance(results[content_type], dict)
            and str(results[content_type].get("error") or "").strip()
        }
        if failed:
            details = " | ".join(f"{name}: {message}" for name, message in sorted(failed.items()))
            raise AIServiceError(
                f"فشل توليد المحتوى عبر مزوّد «{self.provider}» "
                f"للأنواع: {', '.join(sorted(failed))} — {details}",
                provider=self.provider,
                # A provider outage is the usual cause; the job-level retry in
                # `paper_tasks` decides whether the work is re-queued.
                retryable=True,
            )

        return results
    
    async def close(self):
        await self.client.aclose()


# Singleton instance
ai_service = AIService()