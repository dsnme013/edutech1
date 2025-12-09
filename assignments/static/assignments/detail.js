(function(){
  "use strict";

  // ---------- Helpers ----------
  function getCookie(name){
    const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
    return m ? decodeURIComponent(m[2]) : null;
  }
  const CSRF = getCookie('csrftoken');

  function fmtDate(d){
    if (!d) return "—";
    try {
      const dt = new Date(d + "T00:00:00");
      return dt.toLocaleDateString(undefined, { year:"numeric", month:"short", day:"numeric" });
    } catch { return d; }
  }

  function chipHTML(kind, text){
    const cls = kind === "ok" ? "ok" : kind === "warn" ? "warn" : kind === "err" ? "err" : "info";
    return `<span class="chip ${cls}">${text}</span>`;
  }

  function set(el, html){ if (el) el.innerHTML = html; }

  // ---------- Elements ----------
  const root = document.getElementById("assignmentRoot");
  const assignmentId = Number(root?.dataset?.assignmentId || 0);

  const qWrap     = document.getElementById("qWrap");
  const aTitle    = document.getElementById("aTitle");
  const aMeta     = document.getElementById("aMeta");
  const aChips    = document.getElementById("aChips");
  const aWindow   = document.getElementById("aWindow");
  const aNotice   = document.getElementById("aNotice");
  const btnFinalize = document.getElementById("btnFinalize");

  if (!assignmentId){
    set(aNotice, `<span class="error">Invalid assignment id.</span>`);
    if (btnFinalize) btnFinalize.disabled = true;
    return;
  }

  // ---------- API URLs ----------
  const API_DETAIL = `/assignments/api/${assignmentId}/`;
  const API_UPLOAD = (qid) => `/assignments/api/${assignmentId}/answers/${qid}/upload/`;
  const API_FINAL  = `/assignments/api/${assignmentId}/finalize/`;

  // ---------- State ----------
  let ASSIGNMENT = null;   // metadata
  let QUESTIONS = [];      // array with any existing answers merged

  // All questions must have an uploaded answer
  function allQuestionsHaveAnswers(){
    if (!QUESTIONS || !QUESTIONS.length) return false;
    return QUESTIONS.every(q => q.answer && (q.answer.file_path || q.answer.id));
  }

  // ---------- Render ----------
  function renderHeader(){
    const a = ASSIGNMENT;

    if (aTitle) aTitle.textContent = a.title || "Assignment";
    set(aMeta, `Class ${a.school_class_code || ""} · ${a.subject_name || ""} · ${a.chapter_name || ""}`);

    const chips = [];
    if (a.is_submitted) chips.push(chipHTML("ok", "✔ Submitted"));
    else if (a.is_open) chips.push(chipHTML("warn", "Pending"));
    else if (a.is_unlocked) chips.push(chipHTML("info", "Unlocked"));
    else chips.push(chipHTML("", "Locked"));

    chips.push(chipHTML("", `Unlock: ${fmtDate(a.effective_unlock_date)}`));
    chips.push(chipHTML("", `Due: ${fmtDate(a.effective_due_date)}`));
    set(aChips, chips.join(" "));

    if (aWindow) {
      aWindow.textContent = a.effective_unlock_date
        ? `Window: ${fmtDate(a.effective_unlock_date)} → ${fmtDate(a.effective_due_date)}`
        : "Window: not set";
    }

    // ✅ Finalize button logic: only block if already submitted
    if (btnFinalize){
      if (a.is_submitted){
        btnFinalize.disabled = true;
        btnFinalize.textContent = "Submitted";
        btnFinalize.classList.add("btn-plain");
      } else {
        // Allow submit even if is_open === false (late submission)
        btnFinalize.disabled = false;
        btnFinalize.classList.remove("btn-plain");
        btnFinalize.textContent = "Submit Assignment";
      }
    }
  }

  function questionCard(q, disabled){
    return `
      <section class="panel" data-qid="${q.id}">
        <div class="q-head">
          <span class="q-chip">Question ${q.sort_order}</span>
          <div class="q-text"><strong>${q.question_text}</strong></div>
        </div>

        <div class="rowline"></div>

        <div class="u-wrap">
          <div class="drop" data-role="drop">
            <div>
              <div style="font-weight:700; margin-bottom:6px;">Drag & drop your PDF/PNG/JPG</div>
              <div class="hint">or click the button to choose a file</div>
            </div>
          </div>

          <div class="controls">
            <input type="file" name="answer_file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp"
                  style="display:none"/>
            <button class="btn" data-role="pick" ${disabled ? "disabled":""}>Choose File</button>
            <!-- 🔹 New text here -->
            <button class="btn" data-role="upload" ${disabled ? "disabled":""}>Upload Answer</button>
            <span class="hint" data-role="filename">No file selected</span>
          </div>
        </div>

        <div class="rowline"></div>

        <div class="columns">
          <div class="subpanel">
            <h3>Status</h3>
            <div class="hint" data-role="status">Not uploaded yet</div>
            <div class="error" data-role="error"></div>
          </div>
        </div>
      </section>
    `;
  }


  function renderQuestions(){
    const disabled = ASSIGNMENT.is_submitted === true;

    if (aNotice){
      if (ASSIGNMENT.is_submitted){
        aNotice.innerHTML = `<span class="okline">
          You submitted this assignment on ${
            ASSIGNMENT.submitted_at ? new Date(ASSIGNMENT.submitted_at).toLocaleString() : "—"
          }.
        </span>`;
      } else {
        aNotice.innerHTML = `Upload answers for <strong>all questions</strong> and then click “Submit Assignment”.`;
      }
    }

    if (qWrap) {
      qWrap.innerHTML = QUESTIONS.map(q => questionCard(q, disabled)).join("");

      // Wire up each section
      qWrap.querySelectorAll("section.panel").forEach(section => {
        const qid = Number(section.getAttribute("data-qid"));
        const fileInput = section.querySelector('input[type=file]');
        const pickBtn = section.querySelector('[data-role=pick]');
        const uploadBtn = section.querySelector('[data-role=upload]');
        const drop = section.querySelector('[data-role=drop]');
        const fileNameEl = section.querySelector('[data-role=filename]');
        const statusEl = section.querySelector('[data-role=status]');
        const errorEl = section.querySelector('[data-role=error]');

        // mark existing uploads from API (if any)
        const q = QUESTIONS.find(x => x.id === qid);
        if (q && q.answer) {
          section.dataset.hasUpload = "1";
          statusEl.textContent = "Uploaded";
          if (fileNameEl && q.answer.file_name){
            fileNameEl.textContent = q.answer.file_name;
          }
        }

        let currentFile = null;

        function setStatus(t){ if (statusEl) statusEl.textContent = t; }
        function setError(t){ if (errorEl) errorEl.textContent = t || ""; }

        // pick file
        if (pickBtn){
          pickBtn.addEventListener('click', () => fileInput.click());
        }
        fileInput.addEventListener('change', () => {
          currentFile = fileInput.files[0] || null;
          fileNameEl.textContent = currentFile ? currentFile.name : "No file selected";
        });

        // drag/drop
        ['dragenter','dragover'].forEach(ev => {
          drop.addEventListener(ev, e => {
            e.preventDefault(); e.stopPropagation();
            drop.classList.add('dragover');
          });
        });
        ['dragleave','drop'].forEach(ev => {
          drop.addEventListener(ev, e => {
            e.preventDefault(); e.stopPropagation();
            drop.classList.remove('dragover');
          });
        });
        drop.addEventListener('drop', e => {
          const f = e.dataTransfer.files && e.dataTransfer.files[0];
          if (f){
            currentFile = f;
            fileInput.files = e.dataTransfer.files;
            fileNameEl.textContent = f.name;
          }
        });

        // upload
        if (uploadBtn){
          uploadBtn.addEventListener('click', async () => {
            setError("");
            if (!currentFile){
              setError("Please choose a file first.");
              return;
            }
            const allowed = ['.pdf', '.png', '.jpg', '.jpeg', '.webp'];
            const name = currentFile.name.toLowerCase();
            if (!allowed.some(ext => name.endsWith(ext))){
              setError("Unsupported file type. Use PDF/PNG/JPG/WEBP.");
              return;
            }

            uploadBtn.disabled = true;
            const original = uploadBtn.textContent;
            uploadBtn.innerHTML =
              '<span class="spinner" style="width:16px;height:16px;border-radius:50%;border:2px solid #27405b;border-top-color:#22d3ee;display:inline-block;vertical-align:-2px;animation:spin 1s linear infinite"></span> Uploading…';
            setStatus("Uploading…");

            try {
              const fd = new FormData();
              // 🔑 must match backend: we use 'file'
              fd.append('file', currentFile);

              const res = await fetch(API_UPLOAD(qid), {
                method: 'POST',
                headers: { 'X-CSRFToken': CSRF },
                body: fd
              });
              const data = await res.json();

              if (!res.ok){
                setError(data.detail || data.error || "Upload failed.");
                setStatus("Failed");
              } else {
                section.dataset.hasUpload = "1";
                setStatus("Uploaded");
                fileNameEl.textContent = currentFile.name;
              }
            } catch (e){
              setError("Network error: " + (e?.message || e));
              setStatus("Failed");
            } finally {
              uploadBtn.disabled = false;
              uploadBtn.textContent = original;
            }
          });
        }
      });

    }
  }

  // ---------- Load ----------
  async function load(){
    try{
      const res = await fetch(API_DETAIL, { headers: { "Accept":"application/json" }});
      const data = await res.json();
      if (!res.ok) {
        set(aNotice, `<span class="error">Failed to load: ${data?.detail || res.status}</span>`);
        if (btnFinalize) btnFinalize.disabled = true;
        return;
      }

      // expected shape from your API:
      // { assignment: {..., effective_unlock_date, effective_due_date, is_open, is_unlocked, is_submitted, submitted_at?},
      //   questions: [{ id, sort_order, question_text, max_points, answer? }] }
      ASSIGNMENT = data.assignment || data;
      QUESTIONS  = data.questions || [];

      renderHeader();
      renderQuestions();

    } catch (e){
      set(aNotice, `<span class="error">Network error loading assignment.</span>`);
      if (btnFinalize) btnFinalize.disabled = true;
    }
  }

  // ---------- Finalize ----------
  async function finalize(){
    // Don’t allow double-submit
    if (ASSIGNMENT?.is_submitted) return;

    // Require all questions to have answers
    if (!allQuestionsHaveAnswers()){
      alert("Please upload answers for all questions before submitting.");
      return;
    }

    // 🔒 Enforce: all questions must have an uploaded file
    const sections = qWrap.querySelectorAll("section.panel");
    const missing = [];
    sections.forEach(sec => {
      if (sec.dataset.hasUpload !== "1") {
        const qLabel = sec.querySelector(".q-chip")?.textContent || "One question";
        missing.push(qLabel);
      }
    });
    if (missing.length) {
      alert(
        "Please upload answers for all questions before submitting.\nMissing:\n" +
        missing.join("\n")
      );
      return;
    }

    if (!confirm("Submit assignment? You won’t be able to upload more files after submitting.")) return;

    btnFinalize.disabled = true;
    const original = btnFinalize.textContent;
    btnFinalize.textContent = "Submitting…";

    try{
      const res = await fetch(API_FINAL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF },
        body: JSON.stringify({})
      });
      const data = await res.json();

      if (!res.ok){
        alert(data?.detail || "Submit failed.");
        btnFinalize.disabled = false;
        btnFinalize.textContent = original;
        return;
      }

      // Reload state to reflect submitted
      await load();
      btnFinalize.textContent = "Submitted";
      btnFinalize.classList.add("btn-plain");
    } catch (e){
      alert("Network error submitting assignment.");
      btnFinalize.disabled = false;
      btnFinalize.textContent = original;
    }
  }

  // ---------- Go ----------
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", load);
  } else {
    load();
  }
  if (btnFinalize) btnFinalize.addEventListener("click", finalize);
})();































// (function(){
//   "use strict";

//   // ---------- Helpers ----------
//   function getCookie(name){
//     const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
//     return m ? decodeURIComponent(m[2]) : null;
//   }
//   const CSRF = getCookie('csrftoken');

//   function fmtDate(d){
//     if (!d) return "—";
//     try {
//       const dt = new Date(d + "T00:00:00");
//       return dt.toLocaleDateString(undefined, { year:"numeric", month:"short", day:"numeric" });
//     } catch { return d; }
//   }

//   function chipHTML(kind, text){
//     const cls = kind === "ok" ? "ok" : kind === "warn" ? "warn" : kind === "err" ? "err" : "info";
//     return `<span class="chip ${cls}">${text}</span>`;
//   }

//   function set(el, html){ if (el) el.innerHTML = html; }

//   // ---------- Elements ----------
//   const root = document.getElementById("assignmentRoot");
//   const assignmentId = Number(root?.dataset?.assignmentId || 0);

//   const qWrap     = document.getElementById("qWrap");
//   const aTitle    = document.getElementById("aTitle");
//   const aMeta     = document.getElementById("aMeta");
//   const aChips    = document.getElementById("aChips");
//   const aWindow   = document.getElementById("aWindow");
//   const aNotice   = document.getElementById("aNotice");
//   const btnFinalize = document.getElementById("btnFinalize");

//   if (!assignmentId){
//     set(aNotice, `<span class="error">Invalid assignment id.</span>`);
//     if (btnFinalize) btnFinalize.disabled = true;
//     return;
//   }

//   // ---------- API URLs ----------
//   const API_DETAIL = `/assignments/api/${assignmentId}/`;
//   const API_UPLOAD = (qid) => `/assignments/api/${assignmentId}/answers/${qid}/upload/`;
//   const API_FINAL  = `/assignments/api/${assignmentId}/finalize/`;

//   // ---------- State ----------
//   let ASSIGNMENT = null;   // metadata
//   let QUESTIONS = [];      // array with any existing answers merged

//   // ---------- Render ----------
//   function renderHeader(){
//     const a = ASSIGNMENT;

//     if (aTitle) aTitle.textContent = a.title || "Assignment";
//     set(aMeta, `Class ${a.school_class_code || ""} · ${a.subject_name || ""} · ${a.chapter_name || ""}`);

//     const chips = [];
//     if (a.is_submitted) chips.push(chipHTML("ok", "✔ Submitted"));
//     else if (a.is_open) chips.push(chipHTML("warn", "Pending"));
//     else if (a.is_unlocked) chips.push(chipHTML("info", "Unlocked"));
//     else chips.push(chipHTML("", "Locked"));

//     chips.push(chipHTML("", `Unlock: ${fmtDate(a.effective_unlock_date)}`));
//     chips.push(chipHTML("", `Due: ${fmtDate(a.effective_due_date)}`));
//     set(aChips, chips.join(" "));

//     if (aWindow) {
//       aWindow.textContent = a.effective_unlock_date
//         ? `Window: ${fmtDate(a.effective_unlock_date)} → ${fmtDate(a.effective_due_date)}`
//         : "Window: not set";
//     }

//     // finalize button
//     if (btnFinalize){
//       if (!a.is_open || a.is_submitted){
//         btnFinalize.disabled = true;
//         btnFinalize.textContent = a.is_submitted ? "Submitted" : "Submit Assignment";
//         btnFinalize.classList.add("btn-plain");
//       } else {
//         btnFinalize.disabled = false;
//         btnFinalize.classList.remove("btn-plain");
//         btnFinalize.textContent = "Submit Assignment";
//       }
//     }
//   }

//   function questionCard(q, disabled){
//     const uploaded = q.answer && (q.answer.extracted_text || q.answer.feedback);
//     const feedbackText = q.answer?.feedback || (uploaded ? "No feedback" : "Awaiting upload…");
//     const extractedText = q.answer?.extracted_text || "";
//     const statusText = q.answer
//       ? (q.answer.score != null ? `Graded (${q.answer.score})` : "Uploaded")
//       : "Idle";

//     return `
//       <section class="panel" data-qid="${q.id}">
//         <div class="q-head">
//           <span class="q-chip">Question ${q.sort_order}</span>
//           <div class="q-text"><strong>${q.question_text}</strong></div>
//         </div>

//         <div class="rowline"></div>

//         <div class="u-wrap">
//           <div class="drop" data-role="drop">
//             <div>
//               <div style="font-weight:700; margin-bottom:6px;">Drag & drop your PDF/PNG/JPG</div>
//               <div class="hint">or click the button to choose a file</div>
//             </div>
//           </div>

//           <div class="controls">
//             <input type="file" name="answer_file" accept=".pdf,.png,.jpg,.jpeg,.webp" style="display:none"/>
//             <button class="btn" data-role="pick" ${disabled ? "disabled":""}>Choose File</button>
//             <button class="btn" data-role="upload" ${disabled ? "disabled":""}>Upload & Get Feedback</button>
//             <span class="hint" data-role="filename">${uploaded ? "(uploaded)" : "No file selected"}</span>
//           </div>
//         </div>

//         <div class="rowline"></div>

//         <div class="columns">
//           <div class="subpanel">
//             <h3>Feedback</h3>
//             <div class="mono" data-role="feedback">${feedbackText}</div>
//           </div>
//           <div class="subpanel">
//             <h3>
//               Extracted Text
//               <span class="btn-plain btn" style="padding:4px 8px; font-size:12px;" data-role="toggle-extracted">Toggle</span>
//             </h3>
//             <div class="mono ${extractedText ? "" : "hidden"}" data-role="extracted">${extractedText}</div>
//           </div>
//           <div class="subpanel">
//             <h3>Status</h3>
//             <div class="hint" data-role="status">${statusText}</div>
//             <div class="error" data-role="error"></div>
//           </div>
//         </div>
//       </section>
//     `;
//   }

//   function renderQuestions(){
//     const disabled = (!ASSIGNMENT.is_open) || ASSIGNMENT.is_submitted;

//     if (aNotice){
//       aNotice.innerHTML = ASSIGNMENT.is_submitted
//         ? `<span class="okline">You submitted this assignment on ${ASSIGNMENT.submitted_at ? new Date(ASSIGNMENT.submitted_at).toLocaleString() : "—"}.</span>`
//         : (ASSIGNMENT.is_open
//             ? `You can upload answers until <strong>${fmtDate(ASSIGNMENT.effective_due_date)}</strong>.`
//             : `This assignment is locked until <strong>${fmtDate(ASSIGNMENT.effective_unlock_date)}</strong>.`);
//     }

//     if (qWrap) {
//       qWrap.innerHTML = QUESTIONS.map(q => questionCard(q, disabled)).join("");

//       // Wire up each section
//       qWrap.querySelectorAll("section.panel").forEach(section => {
//         const qid = Number(section.getAttribute("data-qid"));
//         const fileInput = section.querySelector('input[type=file]');
//         const pickBtn = section.querySelector('[data-role=pick]');
//         const uploadBtn = section.querySelector('[data-role=upload]');
//         const drop = section.querySelector('[data-role=drop]');
//         const fileNameEl = section.querySelector('[data-role=filename]');
//         const feedbackEl = section.querySelector('[data-role=feedback]');
//         const extractedEl = section.querySelector('[data-role=extracted]');
//         const toggleExtracted = section.querySelector('[data-role=toggle-extracted]');
//         const statusEl = section.querySelector('[data-role=status]');
//         const errorEl = section.querySelector('[data-role=error]');

//         let currentFile = null;

//         function setStatus(t){ statusEl.textContent = t; }
//         function setError(t){ errorEl.textContent = t || ""; }
//         function setFeedback(t){ feedbackEl.textContent = t || "No feedback returned."; }
//         function setExtracted(t){ extractedEl.textContent = t || ""; if (t) extractedEl.classList.remove('hidden'); }

//         // toggle extracted
//         if (toggleExtracted){
//           toggleExtracted.addEventListener('click', () => {
//             extractedEl.classList.toggle('hidden');
//           });
//         }

//         // pick file
//         if (pickBtn){
//           pickBtn.addEventListener('click', () => fileInput.click());
//         }
//         fileInput.addEventListener('change', () => {
//           currentFile = fileInput.files[0] || null;
//           fileNameEl.textContent = currentFile ? currentFile.name : "No file selected";
//         });

//         // drag/drop
//         ['dragenter','dragover'].forEach(ev => {
//           drop.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); drop.classList.add('dragover'); });
//         });
//         ['dragleave','drop'].forEach(ev => {
//           drop.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); drop.classList.remove('dragover'); });
//         });
//         drop.addEventListener('drop', e => {
//           const f = e.dataTransfer.files && e.dataTransfer.files[0];
//           if (f){
//             currentFile = f;
//             fileInput.files = e.dataTransfer.files;
//             fileNameEl.textContent = f.name;
//           }
//         });

//         // upload
//         if (uploadBtn){
//           uploadBtn.addEventListener('click', async () => {
//             setError("");
//             if (!currentFile){
//               setError("Please choose a file first.");
//               return;
//             }
//             const allowed = ['.pdf', '.png', '.jpg', '.jpeg', '.webp'];
//             const name = currentFile.name.toLowerCase();
//             if (!allowed.some(ext => name.endsWith(ext))){
//               setError("Unsupported file type. Use PDF/PNG/JPG/WEBP.");
//               return;
//             }

//             uploadBtn.disabled = true;
//             const original = uploadBtn.textContent;
//             uploadBtn.innerHTML = '<span class="spinner" style="width:16px;height:16px;border-radius:50%;border:2px solid #27405b;border-top-color:#22d3ee;display:inline-block;vertical-align:-2px;animation:spin 1s linear infinite"></span> Processing…';
//             setStatus("Uploading & running OCR…");
//             setFeedback(""); setExtracted("");

//             try {
//               const fd = new FormData();
//               fd.append('answer_file', currentFile);

//               const res = await fetch(API_UPLOAD(qid), {
//                 method: 'POST',
//                 headers: { 'X-CSRFToken': CSRF },
//                 body: fd
//               });
//               const data = await res.json();

//               if (!res.ok){
//                 setError(data.error || "Upload failed.");
//                 setStatus("Failed");
//               } else {
//                 setFeedback(data.feedback || "No feedback");
//                 setExtracted(data.extracted_text || "");
//                 setStatus("Uploaded");
//               }
//             } catch (e){
//               setError("Network error: " + (e?.message || e));
//               setStatus("Failed");
//             } finally {
//               uploadBtn.disabled = false;
//               uploadBtn.textContent = original;
//             }
//           });
//         }
//       });
//     }
//   }

//   // ---------- Load ----------
//   async function load(){
//     try{
//       const res = await fetch(API_DETAIL, { headers: { "Accept":"application/json" }});
//       const data = await res.json();
//       if (!res.ok) {
//         set(aNotice, `<span class="error">Failed to load: ${data?.detail || res.status}</span>`);
//         if (btnFinalize) btnFinalize.disabled = true;
//         return;
//       }

//       // expected shape from your API:
//       // { assignment: {..., effective_unlock_date, effective_due_date, is_open, is_unlocked, is_submitted, submitted_at?},
//       //   questions: [{ id, sort_order, question_text, max_points, answer? }] }
//       ASSIGNMENT = data.assignment || data;
//       QUESTIONS  = data.questions || [];

//       renderHeader();
//       renderQuestions();

//     } catch (e){
//       set(aNotice, `<span class="error">Network error loading assignment.</span>`);
//       if (btnFinalize) btnFinalize.disabled = true;
//     }
//   }

//   // ---------- Finalize ----------
//   async function finalize(){
//     if (!ASSIGNMENT?.is_open || ASSIGNMENT?.is_submitted) return;
//     if (!confirm("Submit assignment? You won’t be able to upload more files after submitting.")) return;

//     btnFinalize.disabled = true;
//     const original = btnFinalize.textContent;
//     btnFinalize.textContent = "Submitting…";

//     try{
//       const res = await fetch(API_FINAL, {
//         method: 'POST',
//         headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF },
//         body: JSON.stringify({})
//       });
//       const data = await res.json();

//       if (!res.ok){
//         alert(data?.detail || "Submit failed.");
//         btnFinalize.disabled = false;
//         btnFinalize.textContent = original;
//         return;
//       }

//       // Reload state to reflect submitted
//       await load();
//       btnFinalize.textContent = "Submitted";
//       btnFinalize.classList.add("btn-plain");
//     } catch (e){
//       alert("Network error submitting assignment.");
//       btnFinalize.disabled = false;
//       btnFinalize.textContent = original;
//     }
//   }

//   // ---------- Go ----------
//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", load);
//   } else {
//     load();
//   }
//   if (btnFinalize) btnFinalize.addEventListener("click", finalize);
// })();
























// (function(){
//   "use strict";

//   // ---------- Helpers ----------
//   function getCookie(name){
//     const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
//     return m ? decodeURIComponent(m[2]) : null;
//   }
//   const CSRF = getCookie('csrftoken');

//   function fmtDate(d){
//     if (!d) return "—";
//     try {
//       const dt = new Date(d + "T00:00:00");
//       return dt.toLocaleDateString(undefined, { year:"numeric", month:"short", day:"numeric" });
//     } catch { return d; }
//   }

//   function chipHTML(kind, text){
//     const cls = kind === "ok" ? "ok" : kind === "warn" ? "warn" : kind === "err" ? "err" : "info";
//     return `<span class="chip ${cls}">${text}</span>`;
//   }

//   function set(el, html){ el.innerHTML = html; }

//   // ---------- Elements ----------
//   const root = document.getElementById("assignmentRoot");
//   const assignmentId = Number(root?.dataset?.assignmentId || 0);

//   const qWrap = document.getElementById("qWrap");
//   const aTitle = document.getElementById("aTitle");
//   const aMeta  = document.getElementById("aMeta");
//   const aChips = document.getElementById("aChips");
//   const aWindow = document.getElementById("aWindow");
//   const aNotice = document.getElementById("aNotice");
//   const btnFinalize = document.getElementById("btnFinalize");

//   if (!assignmentId){
//     set(aNotice, `<span class="error">Invalid assignment id.</span>`);
//     if (btnFinalize) btnFinalize.disabled = true;
//     return;
//   }

//   // ---------- API URLs ----------
//   const API_DETAIL = `/api/assignments/${assignmentId}/`;
//   const API_UPLOAD = (qid) => `/api/assignments/${assignmentId}/answers/${qid}/upload/`;
//   const API_FINAL  = `/api/assignments/${assignmentId}/finalize/`;

//   // ---------- State ----------
//   let ASSIGNMENT = null;   // metadata
//   let QUESTIONS = [];      // array with any existing answers merged

//   // ---------- Render ----------
//   function renderHeader(){
//     const a = ASSIGNMENT;

//     aTitle.textContent = a.title || "Assignment";
//     set(aMeta, `Class ${a.school_class_code || ""} · ${a.subject_name || ""} · ${a.chapter_name || ""}`);

//     const chips = [];
//     if (a.is_submitted) chips.push(chipHTML("ok", "✔ Submitted"));
//     else if (a.is_open) chips.push(chipHTML("warn", "Pending"));
//     else if (a.is_unlocked) chips.push(chipHTML("info", "Unlocked"));
//     else chips.push(chipHTML("", "Locked"));

//     chips.push(chipHTML("", `Unlock: ${fmtDate(a.effective_unlock_date)}`));
//     chips.push(chipHTML("", `Due: ${fmtDate(a.effective_due_date)}`));
//     set(aChips, chips.join(" "));

//     aWindow.textContent = a.effective_unlock_date
//       ? `Window: ${fmtDate(a.effective_unlock_date)} → ${fmtDate(a.effective_due_date)}`
//       : "Window: not set";

//     // finalize button
//     if (!a.is_open || a.is_submitted){
//       btnFinalize.disabled = true;
//       btnFinalize.textContent = a.is_submitted ? "Submitted" : "Submit Assignment";
//       btnFinalize.classList.add("btn-plain");
//     } else {
//       btnFinalize.disabled = false;
//       btnFinalize.classList.remove("btn-plain");
//       btnFinalize.textContent = "Submit Assignment";
//     }
//   }

//   function questionCard(q, disabled){
//     const uploaded = q.answer && (q.answer.extracted_text || q.answer.feedback);
//     const feedbackText = q.answer?.feedback || (uploaded ? "No feedback" : "Awaiting upload…");
//     const extractedText = q.answer?.extracted_text || "";
//     const statusText = q.answer
//       ? (q.answer.score != null ? `Graded (${q.answer.score})` : "Uploaded")
//       : "Idle";

//     return `
//       <section class="panel" data-qid="${q.id}">
//         <div class="q-head">
//           <span class="q-chip">Question ${q.sort_order}</span>
//           <div class="q-text"><strong>${q.question_text}</strong></div>
//         </div>

//         <div class="rowline"></div>

//         <div class="u-wrap">
//           <div class="drop" data-role="drop">
//             <div>
//               <div style="font-weight:700; margin-bottom:6px;">Drag & drop your PDF/PNG/JPG</div>
//               <div class="hint">or click the button to choose a file</div>
//             </div>
//           </div>

//           <div class="controls">
//             <input type="file" name="answer_file" accept=".pdf,.png,.jpg,.jpeg,.webp" style="display:none"/>
//             <button class="btn" data-role="pick" ${disabled ? "disabled":""}>Choose File</button>
//             <button class="btn" data-role="upload" ${disabled ? "disabled":""}>Upload & Get Feedback</button>
//             <span class="hint" data-role="filename">${uploaded ? "(uploaded)" : "No file selected"}</span>
//           </div>
//         </div>

//         <div class="rowline"></div>

//         <div class="columns">
//           <div class="subpanel">
//             <h3>Feedback</h3>
//             <div class="mono" data-role="feedback">${feedbackText}</div>
//           </div>
//           <div class="subpanel">
//             <h3>
//               Extracted Text
//               <span class="btn-plain btn" style="padding:4px 8px; font-size:12px;" data-role="toggle-extracted">Toggle</span>
//             </h3>
//             <div class="mono ${extractedText ? "" : "hidden"}" data-role="extracted">${extractedText}</div>
//           </div>
//           <div class="subpanel">
//             <h3>Status</h3>
//             <div class="hint" data-role="status">${statusText}</div>
//             <div class="error" data-role="error"></div>
//           </div>
//         </div>
//       </section>
//     `;
//   }

//   function renderQuestions(){
//     const disabled = (!ASSIGNMENT.is_open) || ASSIGNMENT.is_submitted;
//     set(aNotice, ASSIGNMENT.is_submitted
//       ? `<span class="okline">You submitted this assignment on ${ASSIGNMENT.submitted_at ? new Date(ASSIGNMENT.submitted_at).toLocaleString() : "—"}.</span>`
//       : (ASSIGNMENT.is_open ? `You can upload answers until <strong>${fmtDate(ASSIGNMENT.effective_due_date)}</strong>.`
//                              : `This assignment is locked until <strong>${fmtDate(ASSIGNMENT.effective_unlock_date)}</strong>.`));

//     qWrap.innerHTML = QUESTIONS.map(q => questionCard(q, disabled)).join("");

//     // Wire up each section
//     qWrap.querySelectorAll("section.panel").forEach(section => {
//       const qid = Number(section.getAttribute("data-qid"));
//       const fileInput = section.querySelector('input[type=file]');
//       const pickBtn = section.querySelector('[data-role=pick]');
//       const uploadBtn = section.querySelector('[data-role=upload]');
//       const drop = section.querySelector('[data-role=drop]');
//       const fileNameEl = section.querySelector('[data-role=filename]');
//       const feedbackEl = section.querySelector('[data-role=feedback]');
//       const extractedEl = section.querySelector('[data-role=extracted]');
//       const toggleExtracted = section.querySelector('[data-role=toggle-extracted]');
//       const statusEl = section.querySelector('[data-role=status]');
//       const errorEl = section.querySelector('[data-role=error]');

//       let currentFile = null;

//       function setStatus(t){ statusEl.textContent = t; }
//       function setError(t){ errorEl.textContent = t || ""; }
//       function setFeedback(t){ feedbackEl.textContent = t || "No feedback returned."; }
//       function setExtracted(t){ extractedEl.textContent = t || ""; if (t) extractedEl.classList.remove('hidden'); }

//       // toggle extracted
//       toggleExtracted.addEventListener('click', () => {
//         extractedEl.classList.toggle('hidden');
//       });

//       // pick file
//       if (pickBtn){
//         pickBtn.addEventListener('click', () => fileInput.click());
//       }
//       fileInput.addEventListener('change', () => {
//         currentFile = fileInput.files[0] || null;
//         fileNameEl.textContent = currentFile ? currentFile.name : "No file selected";
//       });

//       // drag/drop
//       ['dragenter','dragover'].forEach(ev => {
//         drop.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); drop.classList.add('dragover'); });
//       });
//       ['dragleave','drop'].forEach(ev => {
//         drop.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); drop.classList.remove('dragover'); });
//       });
//       drop.addEventListener('drop', e => {
//         const f = e.dataTransfer.files && e.dataTransfer.files[0];
//         if (f){
//           currentFile = f;
//           fileInput.files = e.dataTransfer.files;
//           fileNameEl.textContent = f.name;
//         }
//       });

//       // upload
//       if (uploadBtn){
//         uploadBtn.addEventListener('click', async () => {
//           setError("");
//           if (!currentFile){
//             setError("Please choose a file first.");
//             return;
//           }
//           const allowed = ['.pdf', '.png', '.jpg', '.jpeg', '.webp'];
//           const name = currentFile.name.toLowerCase();
//           if (!allowed.some(ext => name.endsWith(ext))){
//             setError("Unsupported file type. Use PDF/PNG/JPG/WEBP.");
//             return;
//           }

//           uploadBtn.disabled = true;
//           const original = uploadBtn.textContent;
//           uploadBtn.innerHTML = '<span class="spinner" style="width:16px;height:16px;border-radius:50%;border:2px solid #27405b;border-top-color:#22d3ee;display:inline-block;vertical-align:-2px;animation:spin 1s linear infinite"></span> Processing…';
//           setStatus("Uploading & running OCR…");
//           setFeedback(""); setExtracted("");

//           try {
//             const fd = new FormData();
//             fd.append('answer_file', currentFile);

//             const res = await fetch(API_UPLOAD(qid), {
//               method: 'POST',
//               headers: { 'X-CSRFToken': CSRF },
//               body: fd
//             });
//             const data = await res.json();

//             if (!res.ok){
//               setError(data.error || "Upload failed.");
//               setStatus("Failed");
//             } else {
//               setFeedback(data.feedback || "No feedback");
//               setExtracted(data.extracted_text || "");
//               setStatus("Uploaded");
//             }
//           } catch (e){
//             setError("Network error: " + (e?.message || e));
//             setStatus("Failed");
//           } finally {
//             uploadBtn.disabled = false;
//             uploadBtn.textContent = original;
//           }
//         });
//       }
//     });
//   }

//   // ---------- Load ----------
//   async function load(){
//     try{
//       const res = await fetch(API_DETAIL, { headers: { "Accept":"application/json" }});
//       const data = await res.json();
//       if (!res.ok) {
//         set(aNotice, `<span class="error">Failed to load: ${data?.detail || res.status}</span>`);
//         btnFinalize.disabled = true;
//         return;
//       }

//       // expected shape:
//       // {
//       //   assignment: {...flags..., effective_unlock_date, effective_due_date, submitted_at?},
//       //   questions: [{ id, sort_order, question_text, max_points, answer? }]
//       // }
//       ASSIGNMENT = data.assignment || data; // be tolerant
//       QUESTIONS  = data.questions || [];

//       renderHeader();
//       renderQuestions();

//     } catch (e){
//       set(aNotice, `<span class="error">Network error loading assignment.</span>`);
//       btnFinalize.disabled = true;
//     }
//   }

//   // ---------- Finalize ----------
//   async function finalize(){
//     if (!ASSIGNMENT?.is_open || ASSIGNMENT?.is_submitted) return;
//     if (!confirm("Submit assignment? You won’t be able to upload more files after submitting.")) return;

//     btnFinalize.disabled = true;
//     const original = btnFinalize.textContent;
//     btnFinalize.textContent = "Submitting…";

//     try{
//       const res = await fetch(API_FINAL, {
//         method: 'POST',
//         headers: { 'Content-Type': 'application/json', 'X-CSRFToken': CSRF },
//         body: JSON.stringify({})
//       });
//       const data = await res.json();

//       if (!res.ok){
//         alert(data?.detail || "Submit failed.");
//         btnFinalize.disabled = false;
//         btnFinalize.textContent = original;
//         return;
//       }

//       // Reload state to reflect submitted
//       await load();
//       btnFinalize.textContent = "Submitted";
//       btnFinalize.classList.add("btn-plain");
//     } catch (e){
//       alert("Network error submitting assignment.");
//       btnFinalize.disabled = false;
//       btnFinalize.textContent = original;
//     }
//   }

//   // ---------- Go ----------
//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", load);
//   } else {
//     load();
//   }
//   btnFinalize.addEventListener("click", finalize);
// })();