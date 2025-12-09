(function(){
  "use strict";

  function getCookie(name){
    const m = document.cookie.match(new RegExp("(^|;)\\s*"+name+"=([^;]+)"));
    return m ? decodeURIComponent(m[2]) : null;
  }
  const CSRF = getCookie("csrftoken");

  const root = document.getElementById("submissionRoot");
  const submissionId = root?.dataset?.submissionId;
  const MEDIA_URL = root?.dataset?.mediaUrl || "/media/";
  const headerEl = document.getElementById("submissionHeader");
  const answersWrap = document.getElementById("answersWrap");
  const btnFinalize = document.getElementById("btnFinalizeGrade");

  const API_DETAIL = (sid) => `/assignments/api/teacher/grade/submission/${sid}/`;
  const API_ANSWER = (aid) => `/assignments/api/teacher/grade/answer/${aid}/`;
  const API_FINAL  = (sid) => `/assignments/api/teacher/grade/submission/${sid}/finalize/`;

  let CURRENT = null;  // submission payload

  function isImage(path){
    if(!path) return false;
    const lower = path.toLowerCase();
    return lower.endsWith(".png") || lower.endsWith(".jpg") ||
           lower.endsWith(".jpeg") || lower.endsWith(".webp");
  }

  function renderSubmission(payload){
    CURRENT = payload;
    const s = payload.submission;
    const answers = payload.answers || [];

    if(!s){
      headerEl.textContent = "Not found or not authorized.";
      return;
    }

    headerEl.innerHTML = `
      <div><strong>${s.student_name}</strong></div>
      <div class="hint">${s.subject_name || ""} · Class ${s.school_class_code || ""}</div>
      <div class="hint">Status: ${s.status || ""} · Total score: ${s.total_score != null ? s.total_score : "—"}</div>
    `;

    if(!answers.length){
      answersWrap.innerHTML = `<div class="hint">No answers uploaded yet.</div>`;
      return;
    }

    answersWrap.innerHTML = "";
    answers.forEach((a, idx)=>{
      const card = document.createElement("div");
      card.className = "q-card";
      card.dataset.answerId = a.answer_id;

      const imgHTML = a.file_path && isImage(a.file_path)
        ? `<img class="thumb" src="${MEDIA_URL}${a.file_path}" alt="Answer image">`
        : a.file_path
          ? `<a class="btn" href="${MEDIA_URL}${a.file_path}" target="_blank">Open file</a>`
          : `<span class="hint">No file uploaded.</span>`;

      card.innerHTML = `
        <div class="q-head">Q${a.sort_order || idx+1}. ${a.question_text || ""}</div>
        <div class="row">${imgHTML}</div>
        <div class="row"><label>Feedback</label></div>
        <textarea class="feedback" data-role="feedback">${a.feedback || ""}</textarea>
        <div class="row">
          <label>Score</label>
          <input type="number" min="0" data-role="score" value="${a.score != null ? a.score : ""}">
          <button class="btn btn-primary" data-role="save">Save</button>
          <span class="hint" data-role="status"></span>
        </div>
        <div class="hint" style="margin-top:4px;">
          Extracted text:<br>
          <span style="white-space:pre-wrap;font-size:12px;">${a.extracted_text || ""}</span>
        </div>
        <div class="error" data-role="error"></div>
      `;
      answersWrap.appendChild(card);
      wireAnswerCard(card);
    });
  }

  function wireAnswerCard(card){
    const answerId = Number(card.dataset.answerId);
    const feedbackEl = card.querySelector('[data-role="feedback"]');
    const scoreEl = card.querySelector('[data-role="score"]');
    const saveBtn = card.querySelector('[data-role="save"]');
    const statusEl = card.querySelector('[data-role="status"]');
    const errEl = card.querySelector('[data-role="error"]');

    function setStatus(t){ if(statusEl) statusEl.textContent = t || ""; }
    function setError(t){ if(errEl) errEl.textContent = t || ""; }

    saveBtn.addEventListener("click", async ()=>{
      setError("");
      setStatus("Saving…");
      const payload = {
        feedback: feedbackEl.value || "",
        score: scoreEl.value === "" ? null : Number(scoreEl.value)
      };
      try{
        const res = await fetch(API_ANSWER(answerId), {
          method: "POST",
          headers: {"Content-Type":"application/json","X-CSRFToken":CSRF},
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if(!res.ok){
          setError(data.detail || "Save failed.");
          setStatus("");
          return;
        }
        setStatus("Saved.");
      }catch(e){
        setError("Network error.");
        setStatus("");
      }
    });
  }

  async function load(){
    if(!submissionId){
      headerEl.textContent = "Missing submission id.";
      return;
    }
    try{
      const res = await fetch(API_DETAIL(submissionId), {headers:{Accept:"application/json"}});
      const data = await res.json();
      if(!res.ok){
        headerEl.textContent = `Failed to load: ${data.detail || res.status}`;
        return;
      }
      renderSubmission(data);
    }catch(e){
      headerEl.textContent = "Network error loading submission.";
    }
  }

  async function finalize(){
    if(!CURRENT) return;
    if(!confirm("Mark this submission as graded and send final feedback to the student?")) return;

    btnFinalize.disabled = true;
    const original = btnFinalize.textContent;
    btnFinalize.textContent = "Finalizing…";

    try{
      const res = await fetch(API_FINAL(submissionId), {
        method:"POST",
        headers:{"Content-Type":"application/json","X-CSRFToken":CSRF},
        body: JSON.stringify({})
      });
      const data = await res.json();
      if(!res.ok){
        alert(data.detail || "Failed to finalize.");
      }else{
        alert("Submission marked as graded.");
        // Optionally reload
        load();
      }
    }catch(e){
      alert("Network error finalizing submission.");
    }finally{
      btnFinalize.disabled = false;
      btnFinalize.textContent = original;
    }
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", load);
  }else{
    load();
  }
  if(btnFinalize) btnFinalize.addEventListener("click", finalize);
})();
