(function(){
  "use strict";

  // ------------------------
  // Config / Endpoints
  // ------------------------
  // const API_CATALOG  = "/api/teacher/catalog/";
  // const API_GEN      = "/api/teacher/quizzes/generate/";
  // const API_PUBLISH  = "/api/teacher/quizzes/publish/";
  const API_CATALOG  = "/teacher/api/catalog/";
  const API_GEN      = "/teacher/api/quizzes/generate/";
  const API_PUBLISH  = "/teacher/api/quizzes/publish/";


  // ------------------------
  // Elements
  // ------------------------
  const selClass     = document.getElementById("selClass");
  const selSubject   = document.getElementById("selSubject");
  const selMode      = document.getElementById("selMode");      // "chapter" | "topic"
  const selChapter   = document.getElementById("selChapter");
  const selTopic     = document.getElementById("selTopic");
  const chapWrap     = document.getElementById("chapWrap");
  const topicWrap    = document.getElementById("topicWrap");

  const unlockDate   = document.getElementById("unlockDate");
  const quizTitle    = document.getElementById("quizTitle");
  const numQ         = document.getElementById("numQ");
  const btnGen       = document.getElementById("btnGenerate");
  const genStatus    = document.getElementById("genStatus");

  const resultsCard  = document.getElementById("resultsCard");
  const qWrap        = document.getElementById("qWrap");
  const selCount     = document.getElementById("selCount");
  const btnSelectAll = document.getElementById("btnSelectAll");
  const btnPublish   = document.getElementById("btnPublish");
  const pubStatus    = document.getElementById("pubStatus");

  // ------------------------
  // State
  // ------------------------
  let CATALOG   = { classes:[], subjects:[], chapters:[], topics:[] }; // server-scoped to this teacher
  let GENERATED = []; // {text, options[...], correct_index, explanation, selected}

  // ------------------------
  // Utils
  // ------------------------
  function fmt2(d){ return d<10 ? ("0"+d) : d; }
  function todayStr(){
    const d = new Date();
    return d.getFullYear()+"-"+fmt2(d.getMonth()+1)+"-"+fmt2(d.getDate());
  }
  function option(value, label){
    const o = document.createElement("option");
    o.value = String(value);
    o.textContent = label;
    return o;
  }
  function getCookie(name){
    const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
    return m ? decodeURIComponent(m[2]) : null;
  }
  const CSRF = getCookie('csrftoken');

  function intOrNull(v){
    const n = parseInt(v, 10);
    return Number.isFinite(n) ? n : null;
  }

  function setStatus(el, text, kind){
    // kind: "ok" | "err" | "warn" | undefined
    el.textContent = text || "";
    el.style.color =
      kind === "ok"  ? "#22c55e" :
      kind === "err" ? "#f87171" :
      kind === "warn"? "#fbbf24" : "";
  }

  // ------------------------
  // Catalog population
  // ------------------------
  function fillCatalog(data){
    CATALOG = data || {};
    selClass.innerHTML   = "";
    selSubject.innerHTML = "";
    selChapter.innerHTML = "";
    selTopic.innerHTML   = "";

    (CATALOG.classes||[]).forEach(c => selClass.appendChild(option(c.id, c.code)));
    refreshSubjects();
    refreshChapters();
    refreshTopics();

    // Try auto title from the first available subject
    autoTitle();
  }

  function refreshSubjects(){
    const cid = intOrNull(selClass.value);
    selSubject.innerHTML = "";
    const subs = (CATALOG.subjects||[]).filter(s => s.school_class_id === cid);
    subs.forEach(s => selSubject.appendChild(option(s.id, s.name)));

    // disable if none
    selSubject.disabled = subs.length === 0;
  }

  function refreshChapters(){
    const sid = intOrNull(selSubject.value);
    selChapter.innerHTML = "";
    const ch = (CATALOG.chapters||[]).filter(c => c.subject_id === sid);
    ch.forEach(c => selChapter.appendChild(option(c.id, c.name)));
    selChapter.disabled = ch.length === 0;
  }

  function refreshTopics(){
    const sid = intOrNull(selSubject.value);
    const chaptersUnder = new Set((CATALOG.chapters||[]).filter(c => c.subject_id === sid).map(c => c.id));
    selTopic.innerHTML = "";
    const tops = (CATALOG.topics||[]).filter(t => chaptersUnder.has(t.chapter_id));
    tops.forEach(t => {
      const label = (t.scheduled_date ? `[${t.scheduled_date}] ` : "") + (t.title || ("Topic "+t.id));
      selTopic.appendChild(option(t.id, label));
    });
    selTopic.disabled = tops.length === 0;
  }

  function modeToggle(){
    const val = selMode.value;
    chapWrap.style.display  = (val === "chapter") ? "" : "none";
    topicWrap.style.display = (val === "topic")   ? "" : "none";
  }

  function currentNames(){
    const subjectName =
      (CATALOG.subjects||[]).find(s=>String(s.id)===String(selSubject.value))?.name || "";
    const chapterName =
      (CATALOG.chapters||[]).find(c=>String(c.id)===String(selChapter.value))?.name || "";
    const topicRow =
      (CATALOG.topics||[]).find(t=>String(t.id)===String(selTopic.value));
    const topicName = topicRow?.title || "";
    return { subjectName, chapterName, topicName };
  }

  function autoTitle(){
    const date = unlockDate.value || todayStr();
    const { subjectName, chapterName, topicName } = currentNames();
    const scope = selMode.value === "topic" ? (topicName || "Selected Topic")
                 : selMode.value === "chapter" ? (chapterName || "Selected Chapter")
                 : "Scope";
    quizTitle.value = quizTitle.value?.trim()
      ? quizTitle.value
      : `Quiz — ${subjectName || "Subject"} · ${scope} (${date})`;
  }

  // ------------------------
  // Generated list render
  // ------------------------
  function renderGenerated(){
    resultsCard.style.display = GENERATED.length ? "" : "none";
    qWrap.innerHTML = GENERATED.map((q, idx) => `
      <div class="q">
        <div class="row" style="justify-content:space-between">
          <div><strong>Q${idx+1}.</strong> ${q.text}</div>
          <label class="row" style="gap:6px">
            <input type="checkbox" data-idx="${idx}" ${q.selected?"checked":""}/> Select
          </label>
        </div>
        <div style="margin-top:8px">
          ${q.options.map((op,i)=>`
            <div class="opt">
              <span class="chip">${String.fromCharCode(65+i)}</span>
              <div>${op}</div>
              ${i===q.correct_index ? `<span class="chip" style="border-color:#134f3a;color:#10b981">Correct</span>`:""}
            </div>
          `).join("")}
        </div>
        ${q.explanation ? `<div class="muted" style="margin-top:6px">💡 ${q.explanation}</div>` : ""}
      </div>
    `).join("");

    // Wire checkboxes
    qWrap.querySelectorAll("input[type=checkbox][data-idx]").forEach(cb=>{
      cb.addEventListener("change", ()=>{
        const i = parseInt(cb.getAttribute("data-idx"),10);
        GENERATED[i].selected = cb.checked;
        updateSelCount();
      });
    });
    updateSelCount();
  }

  function updateSelCount(){
    const n = GENERATED.filter(q=>q.selected).length;
    selCount.textContent = `${n} selected`;
  }

  // ------------------------
  // Actions
  // ------------------------
  btnSelectAll.addEventListener("click", ()=>{
    const anyUnchecked = GENERATED.some(q => !q.selected);
    GENERATED.forEach(q => { q.selected = anyUnchecked; });
    renderGenerated();
  });

  btnPublish.addEventListener("click", async ()=>{
    setStatus(pubStatus, "", "");
    const selected = GENERATED.filter(q=>q.selected);
    if (!selected.length){
      setStatus(pubStatus, "Select at least one question.", "warn");
      return;
    }

    const school_class_id = intOrNull(selClass.value);
    const subject_id      = intOrNull(selSubject.value);
    const mode            = selMode.value;
    const chapter_id      = (mode === "chapter") ? intOrNull(selChapter.value) : null;
    const topic_id        = (mode === "topic")   ? intOrNull(selTopic.value)   : null;
    const dateStr         = unlockDate.value;

    if (!school_class_id || !subject_id){
      setStatus(pubStatus, "Pick Class and Subject.", "warn");
      return;
    }
    if (mode === "chapter" && !chapter_id){
      setStatus(pubStatus, "Pick a Chapter.", "warn");
      return;
    }
    if (mode === "topic" && !topic_id){
      setStatus(pubStatus, "Pick a Topic.", "warn");
      return;
    }
    if (!dateStr){
      setStatus(pubStatus, "Pick an unlock date.", "warn");
      return;
    }

    const payload = {
      school_class_id,
      subject_id,
      mode,
      chapter_id,
      topic_id,
      unlock_date: dateStr,
      title: (quizTitle.value || "Teacher Pop Quiz").trim(),
      selected: selected.map(q => ({
        text: q.text,
        options: q.options,
        correct_index: q.correct_index,
        explanation: q.explanation || ""
      }))
    };

    btnPublish.disabled = true;
    const orig = btnPublish.textContent;
    btnPublish.textContent = "Publishing…";

    try{
      const res = await fetch(API_PUBLISH, {
        method: "POST",
        headers: {
          "Content-Type":"application/json",
          "Accept":"application/json",
          "X-CSRFToken": CSRF
        },
        body: JSON.stringify(payload)
      });
      const data = await res.json().catch(()=> ({}));
      if (!res.ok){
        if (res.status === 403){
          setStatus(pubStatus, "Forbidden (CSRF or permissions). Please refresh and try again.", "err");
        } else {
          setStatus(pubStatus, data.detail || "Publish failed.", "err");
        }
      } else {
        setStatus(pubStatus, `Published! Session #${data.session_id}`, "ok");
      }
    }catch(e){
      setStatus(pubStatus, "Network error.", "err");
    }finally{
      btnPublish.disabled = false;
      btnPublish.textContent = orig;
    }
  });

  btnGen.addEventListener("click", async ()=>{
    setStatus(genStatus, "", "");
    GENERATED = [];

    const school_class_id = intOrNull(selClass.value);
    const subject_id      = intOrNull(selSubject.value);
    const mode            = selMode.value;
    const chapter_id      = (mode === "chapter") ? intOrNull(selChapter.value) : null;
    const topic_id        = (mode === "topic")   ? intOrNull(selTopic.value)   : null;
    const count           = intOrNull(numQ.value) || 5;

    if (!school_class_id || !subject_id){
      setStatus(genStatus, "Pick Class and Subject.", "warn");
      return;
    }
    if (mode === "chapter" && !chapter_id){
      setStatus(genStatus, "Pick a Chapter.", "warn");
      return;
    }
    if (mode === "topic" && !topic_id){
      setStatus(genStatus, "Pick a Topic.", "warn");
      return;
    }

    const payload = {
      school_class_id,
      subject_id,
      mode,
      chapter_id,
      topic_id,
      num_questions: count
    };

    btnGen.disabled = true;
    const orig = btnGen.textContent;
    btnGen.textContent = "Generating…";

    try{
      const res = await fetch(API_GEN, {
        method:"POST",
        headers: {
          "Content-Type":"application/json",
          "Accept":"application/json",
          "X-CSRFToken": CSRF
        },
        body: JSON.stringify(payload)
      });
      const data = await res.json().catch(()=> ({}));
      if (!res.ok){
        if (res.status === 403){
          setStatus(genStatus, "Forbidden (CSRF or permissions). Please refresh and try again.", "err");
        } else {
          setStatus(genStatus, data.detail || "Generation failed.", "err");
        }
        return;
      }
      GENERATED = (data.questions||[]).map(q => ({...q, selected: true}));
      renderGenerated();
      // Set a sensible default title now that we know the scope names
      autoTitle();
      setStatus(genStatus, `Generated ${GENERATED.length} question(s).`, "ok");
    }catch(e){
      setStatus(genStatus, "Network error.", "err");
    }finally{
      btnGen.disabled = false;
      btnGen.textContent = orig;
    }
  });

  // ------------------------
  // Init
  // ------------------------
  function init(){
    // lock date to today or later
    const t = todayStr();
    unlockDate.value = t;
    if ("min" in unlockDate) unlockDate.min = t;

    // Load available classes/subjects/chapters/topics scoped to the logged-in teacher
    fetch(API_CATALOG, { headers:{ "Accept":"application/json" }})
      .then(r => r.json().then(data => ({ok:r.ok, data})))
      .then(({ok, data})=>{
        if (!ok) throw new Error(data?.detail || "Failed to load catalog.");
        fillCatalog(data);
      })
      .catch(err => {
        setStatus(genStatus, err.message, "err");
      });

    selClass.addEventListener("change", ()=>{ refreshSubjects(); refreshChapters(); refreshTopics(); autoTitle(); });
    selSubject.addEventListener("change", ()=>{ refreshChapters(); refreshTopics(); autoTitle(); });
    selMode.addEventListener("change", ()=>{ modeToggle(); autoTitle(); });
    selChapter.addEventListener("change", autoTitle);
    selTopic.addEventListener("change", autoTitle);

    modeToggle();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();






















// (function(){
//   "use strict";

//   const API_CATALOG  = "/api/teacher/catalog/";
//   const API_GEN      = "/api/teacher/quizzes/generate/";
//   const API_PUBLISH  = "/api/teacher/quizzes/publish/";

//   const selClass   = document.getElementById("selClass");
//   const selSubject = document.getElementById("selSubject");
//   const selMode    = document.getElementById("selMode");
//   const selChapter = document.getElementById("selChapter");
//   const selTopic   = document.getElementById("selTopic");
//   const chapWrap   = document.getElementById("chapWrap");
//   const topicWrap  = document.getElementById("topicWrap");

//   const unlockDate = document.getElementById("unlockDate");
//   const quizTitle  = document.getElementById("quizTitle");
//   const numQ       = document.getElementById("numQ");
//   const btnGen     = document.getElementById("btnGenerate");
//   const genStatus  = document.getElementById("genStatus");

//   const resultsCard = document.getElementById("resultsCard");
//   const qWrap     = document.getElementById("qWrap");
//   const selCount  = document.getElementById("selCount");
//   const btnSelectAll = document.getElementById("btnSelectAll");
//   const btnPublish   = document.getElementById("btnPublish");
//   const pubStatus    = document.getElementById("pubStatus");

//   let CATALOG = {classes:[], subjects:[], chapters:[], topics:[]};
//   let GENERATED = []; // {text,options[4],correct_index,explanation, selected}

//   function fmt(d){ return d<10?"0"+d:d; }
//   function todayStr(){
//     const d = new Date();
//     return d.getFullYear()+"-"+fmt(d.getMonth()+1)+"-"+fmt(d.getDate());
//   }

//   function option(v, label){ const o = document.createElement("option"); o.value=String(v); o.textContent=label; return o; }

//   function fillCatalog(data){
//     CATALOG = data || {};
//     selClass.innerHTML   = "";
//     selSubject.innerHTML = "";
//     selChapter.innerHTML = "";
//     selTopic.innerHTML   = "";

//     (CATALOG.classes||[]).forEach(c => selClass.appendChild(option(c.id, c.code)));
//     // default class drives subjects
//     refreshSubjects();
//     refreshChapters();
//     refreshTopics();
//   }

//   function refreshSubjects(){
//     const cid = parseInt(selClass.value||0,10);
//     selSubject.innerHTML = "";
//     (CATALOG.subjects||[]).filter(s => s.school_class_id===cid).forEach(s => {
//       selSubject.appendChild(option(s.id, s.name));
//     });
//   }
//   function refreshChapters(){
//     const sid = parseInt(selSubject.value||0,10);
//     selChapter.innerHTML = "";
//     (CATALOG.chapters||[]).filter(c => c.subject_id===sid).forEach(c => {
//       selChapter.appendChild(option(c.id, c.name));
//     });
//   }
//   function refreshTopics(){
//     const sid = parseInt(selSubject.value||0,10);
//     // topics filtered indirectly via chapter->subject; show all topics under this subject
//     const chaptersUnder = new Set((CATALOG.chapters||[]).filter(c=>c.subject_id===sid).map(c=>c.id));
//     selTopic.innerHTML = "";
//     (CATALOG.topics||[]).filter(t => chaptersUnder.has(t.chapter_id)).forEach(t => {
//       const label = (t.scheduled_date ? `[${t.scheduled_date}] ` : "") + (t.title || ("Topic "+t.id));
//       selTopic.appendChild(option(t.id, label));
//     });
//   }

//   function modeToggle(){
//     const val = selMode.value;
//     chapWrap.style.display  = (val==="chapter") ? "" : "none";
//     topicWrap.style.display = (val==="topic")   ? "" : "none";
//   }

//   function renderGenerated(){
//     resultsCard.style.display = GENERATED.length ? "" : "none";
//     qWrap.innerHTML = GENERATED.map((q, idx) => `
//       <div class="q">
//         <div class="row" style="justify-content:space-between">
//           <div><strong>Q${idx+1}.</strong> ${q.text}</div>
//           <label class="row" style="gap:6px">
//             <input type="checkbox" data-idx="${idx}" ${q.selected?"checked":""}/> Select
//           </label>
//         </div>
//         <div style="margin-top:8px">
//           ${q.options.map((op,i)=>`
//             <div class="opt">
//               <span class="chip">${String.fromCharCode(65+i)}</span>
//               <div>${op}</div>
//               ${i===q.correct_index ? `<span class="chip" style="border-color:#134f3a;color:#10b981">Correct</span>`:""}
//             </div>
//           `).join("")}
//         </div>
//         ${q.explanation ? `<div class="muted" style="margin-top:6px">💡 ${q.explanation}</div>` : ""}
//       </div>
//     `).join("");

//     // wire checkboxes
//     qWrap.querySelectorAll("input[type=checkbox][data-idx]").forEach(cb=>{
//       cb.addEventListener("change", ()=>{
//         const i = parseInt(cb.getAttribute("data-idx"),10);
//         GENERATED[i].selected = cb.checked;
//         updateSelCount();
//       });
//     });
//     updateSelCount();
//   }

//   function updateSelCount(){
//     const n = GENERATED.filter(q=>q.selected).length;
//     selCount.textContent = `${n} selected`;
//   }

//   btnSelectAll.addEventListener("click", ()=>{
//     const anyUnchecked = GENERATED.some(q => !q.selected);
//     GENERATED.forEach(q => q.selected = anyUnchecked);
//     renderGenerated();
//   });

//   btnPublish.addEventListener("click", async ()=>{
//     pubStatus.textContent = "";
//     const selected = GENERATED.filter(q=>q.selected);
//     if (!selected.length){ pubStatus.textContent = "Select at least one question."; return; }

//     const payload = {
//       school_class_id: parseInt(selClass.value,10),
//       subject_id: parseInt(selSubject.value,10),
//       mode: selMode.value,
//       chapter_id: selMode.value==="chapter" ? parseInt(selChapter.value||0,10) : null,
//       topic_id:   selMode.value==="topic"   ? parseInt(selTopic.value||0,10)   : null,
//       unlock_date: unlockDate.value,
//       title: (quizTitle.value||"Teacher Pop Quiz").trim(),
//       selected: selected.map(q => ({
//         text: q.text,
//         options: q.options,
//         correct_index: q.correct_index,
//         explanation: q.explanation || ""
//       }))
//     };

//     btnPublish.disabled = true;
//     btnPublish.textContent = "Publishing…";
//     try{
//       const res = await fetch(API_PUBLISH, {
//         method: "POST",
//         headers: {"Content-Type":"application/json"},
//         body: JSON.stringify(payload)
//       });
//       const data = await res.json().catch(()=> ({}));
//       if (!res.ok){
//         pubStatus.textContent = data.detail || "Publish failed.";
//       } else {
//         pubStatus.textContent = `Published! Session #${data.session_id}`;
//       }
//     }catch(e){
//       pubStatus.textContent = "Network error.";
//     }finally{
//       btnPublish.disabled = false;
//       btnPublish.textContent = "Publish";
//     }
//   });

//   btnGen.addEventListener("click", async ()=>{
//     genStatus.textContent = "";
//     GENERATED = [];

//     const payload = {
//       school_class_id: parseInt(selClass.value,10),
//       subject_id: parseInt(selSubject.value,10),
//       mode: selMode.value,
//       chapter_id: selMode.value==="chapter" ? parseInt(selChapter.value||0,10) : null,
//       topic_id:   selMode.value==="topic"   ? parseInt(selTopic.value||0,10)   : null,
//       num_questions: parseInt(numQ.value||5,10)
//     };

//     btnGen.disabled = true;
//     btnGen.textContent = "Generating…";
//     try{
//       const res = await fetch(API_GEN, {
//         method:"POST",
//         headers: {"Content-Type":"application/json"},
//         body: JSON.stringify(payload)
//       });
//       const data = await res.json();
//       if (!res.ok){
//         genStatus.textContent = data.detail || "Generation failed.";
//         return;
//       }
//       GENERATED = (data.questions||[]).map(q => ({...q, selected: true}));
//       renderGenerated();
//     }catch(e){
//       genStatus.textContent = "Network error.";
//     }finally{
//       btnGen.disabled = false;
//       btnGen.textContent = "Generate";
//     }
//   });

//   // load catalog
//   function init(){
//     unlockDate.value = todayStr();
//     fetch(API_CATALOG, {headers:{Accept:"application/json"}})
//       .then(r => r.json())
//       .then(fillCatalog);

//     selClass.addEventListener("change", ()=>{ refreshSubjects(); refreshChapters(); refreshTopics(); });
//     selSubject.addEventListener("change", ()=>{ refreshChapters(); refreshTopics(); });
//     selMode.addEventListener("change", modeToggle);
//     modeToggle();
//   }

//   if (document.readyState==="loading") document.addEventListener("DOMContentLoaded", init);
//   else init();
// })();
