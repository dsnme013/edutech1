import requests
import os

OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")

def get_feedback_for_question(question_text: str, student_answer_text: str) -> str:
    """
    Sends the question + student's extracted text to Ollama and returns per-question feedback.
    Uses /v1/completions and extracts choices[0].text safely.
    """
    # Trim very long answers to keep latency reasonable
    MAX_CHARS = 4000
    student_answer_text = student_answer_text[:MAX_CHARS]

    prompt = f"""
Role:
You are a strict but supportive teacher. Evaluate the student's answer for the specific question below.

Question:
{question_text}

Student's extracted answer (OCR):
{student_answer_text}

Instructions:
1) Judge correctness and completeness of the student's answer in relation to the full question.
2) If the question asks for multiple parts (e.g., define A and B, explain X and Y), mark the answer incomplete if any part is missing.
3) If multiple valid approaches exist, accept any correct one.
4) Identify and explain mistakes precisely (conceptual, mathematical, factual, reasoning, or clarity-related grammar only if it affects understanding).
5) Do not rewrite the entire answer; focus only on feedback.
6) Be concise but fair.
7) Use very short sentences (max 1 line per point).
8) Avoid complex words or long explanations.
9) Keep the total feedback under 5 lines unless something major is wrong.

Return in this format only:
Mistakes Found:
- ...
Suggestions for Improvement:
- ...
Positive Notes:
- ...
"""

    try:
        r = requests.post(
            f"{OLLAMA_API_URL}/v1/completions",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "temperature": 0.2,
                "max_tokens": 500
            },
            timeout=300
        )
        # Debug lines (uncomment if needed)
        # print("Status:", r.status_code)
        # print("Raw:", r.text)

        r.raise_for_status()
        data = r.json()
        text = (data.get("choices") or [{}])[0].get("text", "").strip()
        return text or "LLM returned no feedback."
    except requests.exceptions.Timeout:
        return "LLM Error: Request timed out. (Is the model too large or busy?)"
    except requests.exceptions.ConnectionError:
        return "LLM Error: Could not connect to Ollama at /v1/completions. Is `ollama serve` running?"
    except requests.exceptions.HTTPError as e:
        return f"LLM HTTP Error: {e.response.status_code} {e.response.text}"
    except Exception as e:
        return f"LLM Unexpected Error: {e}"