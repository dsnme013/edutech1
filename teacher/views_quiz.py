from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST
from django.db import connection, transaction
import json
import os
import requests
from datetime import date
from django.views.decorators.csrf import ensure_csrf_cookie


OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434")
OLLAMA_MODEL   = os.getenv("OLLAMA_MODEL",   "llama3:8b")

def dictfetchall(cur):
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]

@login_required
@require_GET
@ensure_csrf_cookie
def quiz_create_page(request):
    """Teacher UI page."""
    return render(request, "teacher/quiz_create.html")

@login_required
@require_GET
def api_teacher_catalog(request):
    """
    Return classes/subjects/chapters/topics filtered to the logged-in teacher.
    {
      classes: [{id, code}],
      subjects: [{id, name, school_class_id}],
      chapters: [{id, name, subject_id}],
      topics:   [{id, title, chapter_id, scheduled_date}]
    }
    """
    tid = _get_teacher_id(request.user.id)
    if not tid:
        return JsonResponse({"detail": "Not a teacher."}, status=403)

    with connection.cursor() as cur:
        # Classes taught
        cur.execute("""
          SELECT DISTINCT sc.id, sc.code
          FROM teaching_assignments ta
          JOIN school_classes sc ON sc.id = ta.school_class_id
          WHERE ta.teacher_id = %s
          ORDER BY sc.code
        """, [tid])
        classes = dictfetchall(cur)

        # Subjects taught by this teacher (in their classes)
        cur.execute("""
          SELECT DISTINCT s.id, s.name, s.school_class_id
          FROM teaching_assignments ta
          JOIN subjects s ON s.id = ta.subject_id
          WHERE ta.teacher_id = %s
          ORDER BY s.school_class_id, s.name
        """, [tid])
        subjects = dictfetchall(cur)

        # Chapters for those subjects
        cur.execute("""
          SELECT c.id, c.name, c.subject_id
          FROM chapters c
          WHERE c.subject_id IN (
            SELECT s.id
            FROM teaching_assignments ta
            JOIN subjects s ON s.id = ta.subject_id
            WHERE ta.teacher_id = %s
          )
          ORDER BY c.subject_id, c.id
        """, [tid])
        chapters = dictfetchall(cur)

        # Topics for those chapters (include scheduled_date)
        cur.execute("""
          SELECT t.id, t.chapter_id, t.title, t.scheduled_date
          FROM topics t
          WHERE t.chapter_id IN (
            SELECT c.id FROM chapters c
            WHERE c.subject_id IN (
              SELECT s.id
              FROM teaching_assignments ta
              JOIN subjects s ON s.id = ta.subject_id
              WHERE ta.teacher_id = %s
            )
          )
          ORDER BY t.scheduled_date NULLS LAST, t.id
        """, [tid])
        topics = dictfetchall(cur)

    return JsonResponse({
        "classes": classes,
        "subjects": subjects,
        "chapters": chapters,
        "topics": topics,
    })

# @login_required
# @require_POST
# def api_teacher_quiz_generate(request):
#     """
#     Input (JSON):
#       {
#         "school_class_id": 11,
#         "subject_id": 5,
#         "mode": "chapter" | "topic",
#         "chapter_id": <opt if mode=chapter>,
#         "topic_id": <opt if mode=topic>,
#         "num_questions": 5
#       }
#     Output:
#       { "questions": [
#         {
#           "text": "...",
#           "options": ["A", "B", "C", "D"],
#           "correct_index": 2,
#           "explanation": "why"
#         }, ...
#       ]}
#     Uses Ollama /v1/completions with a strict JSON prompt.
#     """
#     tid = _get_teacher_id(request.user.id)
#     if not tid:
#         return JsonResponse({"detail": "Not a teacher."}, status=403)

#     try:
#         payload = json.loads(request.body.decode("utf-8"))
#     except Exception:
#         return JsonResponse({"detail": "Invalid JSON"}, status=400)

#     school_class_id = payload.get("school_class_id")
#     subject_id      = payload.get("subject_id")
#     mode            = payload.get("mode")  # "chapter" | "topic"
#     chapter_id      = payload.get("chapter_id")
#     topic_id        = payload.get("topic_id")
#     num_questions   = int(payload.get("num_questions") or 5)
#     num_questions   = max(1, min(20, num_questions))

#     if mode not in ("chapter", "topic"):
#         return JsonResponse({"detail":"mode must be 'chapter' or 'topic'."}, status=400)

#     # Resolve human labels for better prompts
#     with connection.cursor() as cur:
#         cur.execute("SELECT code FROM school_classes WHERE id=%s", [school_class_id])
#         row = cur.fetchone()
#         if not row: return JsonResponse({"detail":"Invalid class"}, status=400)
#         class_code = row[0]

#         cur.execute("SELECT name FROM subjects WHERE id=%s", [subject_id])
#         row = cur.fetchone()
#         if not row: return JsonResponse({"detail":"Invalid subject"}, status=400)
#         subject_name = row[0]

#         chapter_name = None
#         topic_title  = None

#         if mode == "chapter":
#             if not chapter_id:
#                 return JsonResponse({"detail":"chapter_id required for mode=chapter"}, status=400)
#             cur.execute("SELECT name FROM chapters WHERE id=%s", [chapter_id])
#             r = cur.fetchone()
#             if not r: return JsonResponse({"detail":"Invalid chapter_id"}, status=400)
#             chapter_name = r[0]
#         else:
#             if not topic_id:
#                 return JsonResponse({"detail":"topic_id required for mode=topic"}, status=400)
#             cur.execute("SELECT title FROM topics WHERE id=%s", [topic_id])
#             r = cur.fetchone()
#             if not r: return JsonResponse({"detail":"Invalid topic_id"}, status=400)
#             topic_title = r[0]

#     # Build prompt
#     scope_line = f"Class {class_code} {subject_name} – " + (f"Chapter: {chapter_name}" if chapter_name else f"Topic: {topic_title}")
#     sys_prompt = f"""
# You are an expert teacher. Generate strictly JSON with a list of {num_questions} MCQ questions for:
# {scope_line}

# Rules:
# - Each item must have: "text" (string), "options" (array of 4 short choices), "correct_index" (0..3), "explanation" (1–2 lines).
# - Options must be concise, non-ambiguous, and only one is correct.
# - Do not include markdown or commentary—return JSON only.
# Return:
# {{"questions":[{{"text":"...","options":["A","B","C","D"],"correct_index":0,"explanation":"..."}}, ...]}}
# """.strip()

#     try:
#         r = requests.post(
#             f"{OLLAMA_API_URL}/v1/completions",
#             json={
#                 "model": OLLAMA_MODEL,
#                 "prompt": sys_prompt,
#                 "temperature": 0.2,
#                 "max_tokens": 1500,
#             },
#             timeout=300
#         )
#         r.raise_for_status()
#         data = r.json()
#         raw_text = (data.get("choices") or [{}])[0].get("text","").strip()

#         # Try parse JSON directly; if model returns surrounding text, try to locate {...}
#         parsed = None
#         try:
#             parsed = json.loads(raw_text)
#         except Exception:
#             start = raw_text.find("{")
#             end   = raw_text.rfind("}")
#             if start != -1 and end != -1 and end > start:
#                 parsed = json.loads(raw_text[start:end+1])
#         if not parsed or "questions" not in parsed:
#             return JsonResponse({"detail":"LLM returned invalid JSON.", "raw": raw_text}, status=502)

#         # sanitize structure
#         out = []
#         for q in parsed.get("questions", []):
#             text = str(q.get("text","")).strip()
#             options = q.get("options") or []
#             if not (text and isinstance(options, list) and len(options)==4):
#                 continue
#             correct_index = q.get("correct_index")
#             if not isinstance(correct_index, int) or not (0 <= correct_index <= 3):
#                 continue
#             explanation = str(q.get("explanation","")).strip()
#             out.append({
#                 "text": text,
#                 "options": [str(o) for o in options],
#                 "correct_index": correct_index,
#                 "explanation": explanation,
#             })

#         if not out:
#             return JsonResponse({"detail":"No valid questions produced by LLM."}, status=502)

#         return JsonResponse({"questions": out}, status=200)

#     except requests.exceptions.Timeout:
#         return JsonResponse({"detail":"LLM timeout."}, status=504)
#     except requests.exceptions.ConnectionError:
#         return JsonResponse({"detail":"Cannot reach Ollama. Is it running?"}, status=502)
#     except Exception as e:
#         return JsonResponse({"detail": f"LLM error: {e}"}, status=500)



@login_required
@require_POST
def api_teacher_quiz_generate(request):
    """
    Input (JSON):
      {
        "school_class_id": 11,
        "subject_id": 5,
        "mode": "chapter" | "topic",
        "chapter_id": <opt if mode=chapter>,
        "topic_id": <opt if mode=topic>,
        "num_questions": 5
      }
    Output:
      { "questions": [
        {
          "text": "...",
          "options": ["A","B","C","D"],
          "correct_index": 2,
          "explanation": "why",
          "topic_title": "Kinematics"         # === NEW: topic tag (chapter mode only)
        }, ...
      ]}

    Ensures per-topic coverage in chapter mode (best-effort + fallback second pass).
    """
    tid = _get_teacher_id(request.user.id)
    if not tid:
        return JsonResponse({"detail": "Not a teacher."}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"detail": "Invalid JSON"}, status=400)

    school_class_id = payload.get("school_class_id")
    subject_id      = payload.get("subject_id")
    mode            = payload.get("mode")  # "chapter" | "topic"
    chapter_id      = payload.get("chapter_id")
    topic_id        = payload.get("topic_id")
    num_questions   = int(payload.get("num_questions") or 5)
    num_questions   = max(1, min(20, num_questions))

    if mode not in ("chapter", "topic"):
        return JsonResponse({"detail":"mode must be 'chapter' or 'topic'."}, status=400)

    # Resolve human labels for better prompts + gather topics for chapter coverage
    chapter_name = None
    topic_title  = None

    # === NEW: we will collect chapter topics here when mode="chapter"
    chapter_topics = []         # list of {"id":..., "title":...}
    topic_titles   = []         # plain titles for prompt
    per_topic_plan = {}         # title -> required count

    with connection.cursor() as cur:
        # Class label
        cur.execute("SELECT code FROM school_classes WHERE id=%s", [school_class_id])
        row = cur.fetchone()
        if not row: return JsonResponse({"detail":"Invalid class"}, status=400)
        class_code = row[0]

        # Subject label
        cur.execute("SELECT name FROM subjects WHERE id=%s", [subject_id])
        row = cur.fetchone()
        if not row: return JsonResponse({"detail":"Invalid subject"}, status=400)
        subject_name = row[0]

        if mode == "chapter":
            if not chapter_id:
                return JsonResponse({"detail":"chapter_id required for mode=chapter"}, status=400)
            cur.execute("SELECT name FROM chapters WHERE id=%s", [chapter_id])
            r = cur.fetchone()
            if not r: return JsonResponse({"detail":"Invalid chapter_id"}, status=400)
            chapter_name = r[0]

            # === NEW: pull all topics in this chapter
            cur.execute("""
              SELECT id, title
              FROM topics
              WHERE chapter_id=%s
              ORDER BY COALESCE(scheduled_date, '1900-01-01') ASC, id ASC
            """, [chapter_id])
            chapter_topics = [{"id": t_id, "title": t_title or ""} for (t_id, t_title) in cur.fetchall()]

            # If no topics exist, keep normal behavior (treat as one lump chapter topic)
            if chapter_topics:
                topic_titles = [t["title"] or f"Topic {t['id']}" for t in chapter_topics]

                # === NEW: build a quota so we hit every topic if possible
                T = len(topic_titles)
                # at least one each, then distribute remainder
                base = 1 if num_questions >= T else 0
                remaining = max(0, num_questions - base * T)
                for title in topic_titles:
                    per_topic_plan[title] = base
                # distribute remainder across topics round-robin
                i = 0
                while remaining > 0 and T > 0:
                    per_topic_plan[topic_titles[i % T]] += 1
                    remaining -= 1
                    i += 1

        else:
            # topic mode: resolve topic title
            if not topic_id:
                return JsonResponse({"detail":"topic_id required for mode=topic"}, status=400)
            cur.execute("SELECT title FROM topics WHERE id=%s", [topic_id])
            r = cur.fetchone()
            if not r: return JsonResponse({"detail":"Invalid topic_id"}, status=400)
            topic_title = r[0]

    # === NEW: Build a stricter prompt w/ per-topic plan (chapter mode)
    scope_line = f"Class {class_code} {subject_name} – " + (f"Chapter: {chapter_name}" if chapter_name else f"Topic: {topic_title}")

    if mode == "chapter" and topic_titles:
        plan_lines = "\n".join([f'- "{t}": {per_topic_plan[t]} question(s)' for t in topic_titles if per_topic_plan[t] > 0])
        topics_line = "\n".join([f"- {t}" for t in topic_titles])

        sys_prompt = f"""
You are an expert teacher. Generate strictly JSON with a list of {num_questions} MCQ questions for:
{scope_line}

Cover ALL of the following topics with the EXACT per-topic counts given (do not skip any topic, do not exceed totals):
Per-topic counts:
{plan_lines}

Allowed topics (must choose from these exactly, match spelling):
{topics_line}

Rules:
- Each item must include:
  "text" (string),
  "options" (array of 4 short choices),
  "correct_index" (0..3),
  "explanation" (1–2 lines),
  "topic_title" (string, EXACTLY one of the allowed topics above).
- Options must be concise, non-ambiguous, and only one is correct.
- JSON only, no commentary/markdown.

Return:
{{"questions":[{{"text":"...","options":["A","B","C","D"],"correct_index":0,"explanation":"...","topic_title":"<one of allowed topics>"}}, ...]}}
""".strip()
    else:
        # topic-only (unchanged behavior, no per-topic tag required)
        sys_prompt = f"""
You are an expert teacher. Generate strictly JSON with a list of {num_questions} MCQ questions for:
{scope_line}

Rules:
- Each item must have: "text" (string), "options" (array of 4 short choices), "correct_index" (0..3), "explanation" (1–2 lines).
- Options must be concise, non-ambiguous, and only one is correct.
- Do not include markdown or commentary—return JSON only.
Return:
{{"questions":[{{"text":"...","options":["A","B","C","D"],"correct_index":0,"explanation":"..."}}, ...]}}
""".strip()

    def _call_ollama(prompt, n_tokens=1500):
        r = requests.post(
            f"{OLLAMA_API_URL}/v1/completions",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "temperature": 0.2,
                "max_tokens": n_tokens,
            },
            timeout=300
        )
        r.raise_for_status()
        data = r.json()
        return (data.get("choices") or [{}])[0].get("text","").strip()

    try:
        raw_text = _call_ollama(sys_prompt)

        # Parse JSON block
        parsed = None
        try:
            parsed = json.loads(raw_text)
        except Exception:
            start = raw_text.find("{"); end = raw_text.rfind("}")
            if start != -1 and end != -1 and end > start:
                parsed = json.loads(raw_text[start:end+1])

        if not parsed or "questions" not in parsed:
            return JsonResponse({"detail":"LLM returned invalid JSON.", "raw": raw_text}, status=502)

        # sanitize + collect chapter coverage
        out = []
        coverage = {t: 0 for t in topic_titles} if (mode=="chapter" and topic_titles) else None

        def _clean_one(q):
            text = str(q.get("text","")).strip()
            options = q.get("options") or []
            if not (text and isinstance(options, list) and len(options)==4):
                return None
            correct_index = q.get("correct_index")
            if not isinstance(correct_index, int) or not (0 <= correct_index <= 3):
                return None
            explanation = str(q.get("explanation","")).strip()

            item = {
                "text": text,
                "options": [str(o) for o in options],
                "correct_index": correct_index,
                "explanation": explanation,
            }
            if mode == "chapter" and topic_titles:
                topic_title_q = str(q.get("topic_title","")).strip()
                if topic_title_q in coverage:
                    item["topic_title"] = topic_title_q
                    coverage[topic_title_q] += 1
                else:
                    # drop questions that don't tag a valid topic
                    return None
            return item

        for q in parsed.get("questions", []):
            cleaned = _clean_one(q)
            if cleaned: out.append(cleaned)

        # === NEW: if chapter mode and some topics underfilled, try a small second pass
        if mode == "chapter" and topic_titles:
            missing = {t: per_topic_plan[t] - coverage.get(t, 0)
                       for t in topic_titles
                       if per_topic_plan.get(t, 0) > coverage.get(t, 0)}
            total_missing = sum(max(0, m) for m in missing.values())

            if total_missing > 0:
                # Ask for only the missing counts
                ask_lines = "\n".join([f'- "{t}": {missing[t]} question(s)' for t in missing if missing[t] > 0])
                patch_prompt = f"""
Continue and generate ONLY the remaining questions to meet the per-topic counts below for:
{scope_line}

Remaining per-topic counts (strict):
{ask_lines}

Return JSON only in the SAME schema:
{{"questions":[{{"text":"...","options":["A","B","C","D"],"correct_index":0,"explanation":"...","topic_title":"<exact topic>"}}, ...]}}
""".strip()
                raw2 = _call_ollama(patch_prompt, n_tokens=800)
                try:
                    parsed2 = json.loads(raw2)
                except Exception:
                    s2 = raw2.find("{"); e2 = raw2.rfind("}")
                    parsed2 = json.loads(raw2[s2:e2+1]) if (s2!=-1 and e2!=-1 and e2>s2) else None

                if parsed2 and "questions" in parsed2:
                    for q in parsed2["questions"]:
                        cleaned = _clean_one(q)
                        if cleaned: out.append(cleaned)

        # Truncate to num_questions if we got extra
        if len(out) > num_questions:
            out = out[:num_questions]

        if not out:
            return JsonResponse({"detail":"No valid questions produced by LLM."}, status=502)

        return JsonResponse({"questions": out}, status=200)

    except requests.exceptions.Timeout:
        return JsonResponse({"detail":"LLM timeout."}, status=504)
    except requests.exceptions.ConnectionError:
        return JsonResponse({"detail":"Cannot reach Ollama. Is it running?"}, status=502)
    except Exception as e:
        return JsonResponse({"detail": f"LLM error: {e}"}, status=500)



@login_required
@require_POST
def api_teacher_quiz_publish(request):
    """
    Input (JSON):
      {
        "school_class_id": 11,
        "subject_id": 5,
        "mode": "chapter"|"topic",
        "chapter_id": <opt>,
        "topic_id": <opt>,
        "unlock_date": "YYYY-MM-DD",  // this is quiz date for students
        "title": "Teacher Pop Quiz – ...",
        "selected": [
          { "text":"..", "options":["A","B","C","D"], "correct_index":1, "explanation":".." },
          ...
        ]
      }
    Creates quiz_session (session_type='teacher'), questions, options.
    Ensures schedule row exists for (class, topic, date) if topic supplied;
    If mode=chapter, uses the latest scheduled topic of that chapter (or creates a placeholder topic).
    """
    tid = _get_teacher_id(request.user.id)
    if not tid:
        return JsonResponse({"detail": "Not a teacher."}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"detail":"Invalid JSON"}, status=400)

    school_class_id = payload.get("school_class_id")
    subject_id      = payload.get("subject_id")
    mode            = payload.get("mode")
    chapter_id      = payload.get("chapter_id")
    topic_id        = payload.get("topic_id")
    unlock_date     = payload.get("unlock_date")   # quiz date
    title           = (payload.get("title") or "").strip() or "Teacher Quiz"
    selected        = payload.get("selected") or []

    if not (school_class_id and subject_id and mode and unlock_date and selected):
        return JsonResponse({"detail":"Missing required fields."}, status=400)

    # Resolve a topic_id if mode=chapter (we’ll bind the quiz to the last topic of chapter)
    with connection.cursor() as cur, transaction.atomic():
        if mode == "chapter":
            if not chapter_id:
                return JsonResponse({"detail":"chapter_id required for mode=chapter"}, status=400)
            # pick the latest scheduled topic in this chapter; if none, create a placeholder topic
            cur.execute("""
              SELECT id FROM topics
              WHERE chapter_id=%s
              ORDER BY scheduled_date DESC NULLS LAST, id DESC
              LIMIT 1
            """, [chapter_id])
            r = cur.fetchone()
            if r:
                topic_id = r[0]
            else:
                # create a placeholder topic
                cur.execute("""
                  INSERT INTO topics (school_class_id, subject_id, chapter_id, title, scheduled_date)
                  VALUES (%s,%s,%s,%s,%s)
                  RETURNING id
                """, [school_class_id, subject_id, chapter_id, title, unlock_date])
                topic_id = cur.fetchone()[0]
        else:
            if not topic_id:
                return JsonResponse({"detail":"topic_id required for mode=topic"}, status=400)

        # Ensure schedule row exists
        cur.execute("""
          INSERT INTO schedule (school_class_id, topic_id, date)
          VALUES (%s,%s,%s)
          ON CONFLICT (school_class_id, topic_id, date) DO NOTHING
          RETURNING id
        """, [school_class_id, topic_id, unlock_date])
        if cur.rowcount:
            schedule_id = cur.fetchone()[0]
        else:
            cur.execute("""
              SELECT id FROM schedule WHERE school_class_id=%s AND topic_id=%s AND date=%s
            """, [school_class_id, topic_id, unlock_date])
            r = cur.fetchone()
            schedule_id = r[0] if r else None
        if not schedule_id:
            return JsonResponse({"detail":"Could not ensure schedule row."}, status=500)

        # Create the quiz session (session_type='teacher'); allow multiple via composite unique
        cur.execute("""
          INSERT INTO quiz_sessions (schedule_id, school_class_id, subject_id, topic_id, date, title, status, session_type)
          VALUES (%s,%s,%s,%s,%s,%s,'published','teacher')
          ON CONFLICT (school_class_id, subject_id, topic_id, date, session_type, title)
          DO UPDATE SET status='published'
          RETURNING id
        """, [schedule_id, school_class_id, subject_id, topic_id, unlock_date, title])
        session_id = cur.fetchone()[0]

        # Clear any questions if you want to re-publish the same titled quiz
        cur.execute("DELETE FROM quiz_questions WHERE session_id=%s", [session_id])

        # Insert selected questions
        sort = 1
        for q in selected:
            qtext   = str(q.get("text","")).strip()
            opts    = q.get("options") or []
            cidx    = q.get("correct_index")
            expl    = str(q.get("explanation","")).strip()

            if not (qtext and isinstance(opts, list) and len(opts)==4 and isinstance(cidx,int) and 0<=cidx<=3):
                continue

            cur.execute("""
              INSERT INTO quiz_questions (session_id, text, explanation, sort_order)
              VALUES (%s,%s,%s,%s)
              RETURNING id
            """, [session_id, qtext, expl, sort])
            qid = cur.fetchone()[0]

            for i, choice in enumerate(opts):
                cur.execute("""
                  INSERT INTO quiz_options (question_id, text, is_correct)
                  VALUES (%s,%s,%s)
                """, [qid, str(choice), (i==cidx)])
            sort += 1

    return JsonResponse({"ok": True, "session_id": session_id}, status=200)

# -------------- helpers --------------

def _get_teacher_id(user_id: int):
    with connection.cursor() as cur:
        cur.execute("SELECT id FROM teachers WHERE user_id=%s AND is_active=TRUE", [user_id])
        r = cur.fetchone()
        return r[0] if r else None
