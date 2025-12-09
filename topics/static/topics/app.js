(function () {
  "use strict";

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  // ----------------------------
  // Small shared utilities (UI)
  // ----------------------------
  function findQuizButtonsFor(dateISO, subjectId, topicId) {
    const container = document.getElementById('subjectsContainer');
    if (!container) return [];
    const all = Array.from(container.querySelectorAll('.pop-quiz'));
    return all.filter(btn => {
      const d = btn.getAttribute('data-date');
      const s = Number(btn.getAttribute('data-subject-id'));
      const t = Number(btn.getAttribute('data-topic-id'));
      const okDate = d === dateISO;
      const okSub  = Number.isFinite(subjectId) ? (s === Number(subjectId)) : true;
      const okTop  = Number.isFinite(topicId)   ? (t === Number(topicId))   : true;
      return okDate && okSub && okTop;
    });
  }

  function markQuizCompleted(btn) {
    if (!btn) return;
    btn.textContent = "✓ Completed";
    btn.classList.add("completed");
    btn.setAttribute("title", "You already completed this quiz.");
    btn.disabled = true;
    btn.style.pointerEvents = "none";
  }

  function markQuizPending(btn) {
    if (!btn) return;
    btn.textContent = "Pop Quiz";
    btn.classList.remove("completed");
    btn.removeAttribute("title");
    btn.disabled = false;
    btn.style.pointerEvents = "";
  }


  async function loadQuizStatus(dateISO) {
    try {
      const url = new URL('/api/popquiz/status/', window.location.origin);
      url.searchParams.set('date', dateISO);

      const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
      const data = await res.json();
      if (!res.ok) return;

      // First set all visible quiz buttons for this date to Pending
      findQuizButtonsFor(dateISO, undefined, undefined).forEach(markQuizPending);

      // Then mark attempted ones as Completed
      (data.sessions || []).forEach(s => {
        if (s.session_type === 'system' && s.attempted) {
          findQuizButtonsFor(data.date, s.subject_id, s.topic_id).forEach(markQuizCompleted);
        }
      });
    } catch (e) {
      console.warn('status error', e);
    }
  }

  // expose for the modal script to reuse
  window.__markQuizCompleted = markQuizCompleted;
  window.__markQuizPending   = markQuizPending;
  window.__loadQuizStatus    = loadQuizStatus;



  // ---- NEW: bottom “Teacher & Extra Quizzes” section renderer ----
  async function renderExtraQuizzesBottom(dateISO){
    // Create the block lazily if it isn't in HTML
    let block = document.getElementById('extraQuizzesBlock');
    let list  = document.getElementById('extraQuizzesList');

    if (!block) {
      const main = document.querySelector('main.content');
      if (!main) return;
      block = document.createElement('section');
      block.id = 'extraQuizzesBlock';
      block.className = 'extra-quizzes';
      block.style.marginTop = '22px';
      block.style.display   = 'none';

      const h2 = document.createElement('h2');
      h2.textContent = 'Teacher & Extra Quizzes';
      h2.style.fontSize = '1.1rem';
      h2.style.margin = '0 0 8px 0';
      h2.style.fontWeight = '800';
      h2.style.color = '#0f172a';

      list = document.createElement('div');
      list.id = 'extraQuizzesList';

      block.appendChild(h2);
      block.appendChild(list);
      main.appendChild(block);
    }

    list.innerHTML = '';
    block.style.display = 'none';

    try{
      const res = await fetch(`/api/popquiz/status/?date=${encodeURIComponent(dateISO)}`);
      const { sessions = [] } = await res.json();

      if(!sessions.length){ return; }

      // *** IMPORTANT: only keep teacher-created sessions ***
      const teacherSessions = sessions.filter(s => s.session_type === 'teacher');

      if (!teacherSessions.length) return;

      // group by subject
      const bySubject = new Map();
      teacherSessions.forEach(s => {
        const key = `${s.subject_id}|${s.subject_name || 'Subject'}`;
        if(!bySubject.has(key)) bySubject.set(key, []);
        bySubject.get(key).push(s);
      });

      bySubject.forEach((arr, key) => {
        const [, subjectName] = key.split('|');

        const group = document.createElement('div');
        group.style.background = '#f8fafc';
        group.style.border = '1px dashed #cbd5e1';
        group.style.borderRadius = '12px';
        group.style.padding = '10px 12px';
        group.style.margin = '8px 0';

        const title = document.createElement('div');
        title.textContent = subjectName;
        title.style.fontWeight = '800';
        title.style.marginBottom = '6px';
        title.style.color = '#0f172a';
        group.appendChild(title);

        const row = document.createElement('div');
        row.style.display = 'flex';
        row.style.gap = '8px';
        row.style.alignItems = 'center';
        row.style.flexWrap = 'wrap';

        arr.forEach(sess => {
          const b = document.createElement('button');
          b.className = 'pill quiz-pill';
          b.style.background = (sess.session_type === 'teacher') ? '#0e7490' : '#334155';
          b.style.color = '#fff';
          b.textContent = `${sess.session_type==='teacher'?'Teacher Quiz:':'Quiz:'} ${sess.title || 'Untitled'}`;
          b.addEventListener('click', ()=> {
            if (typeof window.openAnySessionInSystemModal === 'function') {
              window.openAnySessionInSystemModal(sess.id);
            }
          });
          row.appendChild(b);
        });

        group.appendChild(row);
        list.appendChild(group);
      });

      block.style.display = '';
    }catch(e){
     console.warn('extra quizzes error', e);
      // ignore
    }
  }
  window.__renderExtraQuizzesBottom = renderExtraQuizzesBottom;

  function init() {
    const grid = document.getElementById("calendarGrid");
    const prevBtn = document.getElementById("prevMonth");
    const nextBtn = document.getElementById("nextMonth");
    const monthName = document.getElementById("monthName");
    const yearNum = document.getElementById("yearNum");
    const dayCounter = document.getElementById("dayCounter");
    const dateDisplay = document.getElementById("dateDisplay");
    const subjectsContainer = document.getElementById("subjectsContainer");
    const subjectTpl = document.getElementById("subjectCardTpl");
    const topicTpl = document.getElementById("topicRowTpl");

    const today = new Date();
    let current = new Date(today.getFullYear(), today.getMonth(), 1);

    // Default selected class
    let selectedClassId = 1;  // 1 = Class 11, 2 = Class 12

    // Track currently selected date (ISO)
    let selectedDateISO = null;
    // also expose so modal controller can refresh status after submit
    window.__pqSelectedDateISO = null;

    // Class selector buttons (if you have any)
    document.querySelectorAll(".class-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        selectedClassId = btn.dataset.class;
        renderCalendar();  // refresh calendar and schedule for selected class
      });
    });

    prevBtn.addEventListener("click", () => {
      current.setMonth(current.getMonth() - 1);
      renderCalendar();
    });
    nextBtn.addEventListener("click", () => {
      current.setMonth(current.getMonth() + 1);
      renderCalendar();
    });

    renderCalendar();

    // Calendar rendering
    function renderCalendar() {
      monthName.textContent = current.toLocaleString("default", { month: "long" });
      yearNum.textContent = current.getFullYear().toString();
      dayCounter.textContent = `Day ${today.getDate()}`;

      grid.innerHTML = "";
      const firstDay = new Date(current.getFullYear(), current.getMonth(), 1);
      const startDay = firstDay.getDay();
      const daysInMonth = new Date(current.getFullYear(), current.getMonth() + 1, 0).getDate();

      // Weekday headers
      ["S","M","T","W","T","F","S"].forEach(h => {
        const el = document.createElement("div");
        el.className = "cell";
        el.style.fontWeight = "700";
        el.style.opacity = ".7";
        el.textContent = h;
        el.setAttribute("aria-hidden", "true");
        grid.appendChild(el);
      });

      // Leading blanks
      for (let i = 0; i < startDay; i++) {
        const blank = document.createElement("div");
        blank.className = "cell";
        blank.setAttribute("aria-hidden", "true");
        grid.appendChild(blank);
      }

      const cells = {};
      for (let d = 1; d <= daysInMonth; d++) {
        const dateObj = new Date(current.getFullYear(), current.getMonth(), d);
        const el = document.createElement("button");
        el.className = "cell";
        el.textContent = String(d);
        el.dataset.date = isoLocal(dateObj);

        const todayMidnight = new Date(today.getFullYear(), today.getMonth(), today.getDate());
        const isToday = dateObj.toDateString() === today.toDateString();
        const isPast = dateObj <= todayMidnight;

        el.classList.toggle("today", isToday);
        el.classList.toggle("past", isPast);
        el.classList.toggle("future", !isPast);

        el.addEventListener("click", () => selectDate(dateObj));
        grid.appendChild(el);
        cells[el.dataset.date] = el;
      }

      // mark days with topics
      fetch(`/api/calendar/?year=${current.getFullYear()}&month=${current.getMonth() + 1}`)
        .then(r => r.json())
        .then(data => {
          Object.entries(data.days || {}).forEach(([dayStr, count]) => {
            const d = parseInt(dayStr, 10);
            const key = isoLocal(new Date(current.getFullYear(), current.getMonth(), d));
            const cell = cells[key];
            if (!cell) return;
            const dot = document.createElement("span");
            dot.className = "topic-dot";
            dot.title = `${count} topic${count > 1 ? "s" : ""}`;
            cell.appendChild(dot);
          });
        });

      // auto-select
      if (current.getMonth() === today.getMonth() && current.getFullYear() === today.getFullYear()) {
        selectDate(today);
      } else {
        const firstUnlocked = new Date(current.getFullYear(), current.getMonth(), 1);
        if (firstUnlocked <= today) selectDate(firstUnlocked);
        else {
          dateDisplay.textContent = `${monthName.textContent} ${current.getFullYear()} (locked)`;
          const sc = document.getElementById("subjectsContainer");
          sc.innerHTML =
            `<div class="empty locked">This month is in the future. Subjects will unlock automatically when the day arrives.</div>`;
          // bottom area should still reflect teacher extras for the selected month/day if applicable
        }
      }
    }

    function isoLocal(d) {
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, "0");
      const da = String(d.getDate()).padStart(2, "0");
      return `${y}-${m}-${da}`;
    }

    // Load schedule for selected date & class
    async function selectDate(d) {
      const label = d.toLocaleDateString(undefined, { weekday:"long", year:"numeric", month:"long", day:"numeric" });
      dateDisplay.textContent = label;

      selectedDateISO = isoLocal(d);
      window.__pqSelectedDateISO = selectedDateISO; // expose to modal

      const sc = document.getElementById("subjectsContainer");
      sc.innerHTML = `<div class="empty">Loading...</div>`;
      try {
        const resp = await fetch(`/api/schedule/${selectedClassId}/?date=${selectedDateISO}`);
        const data = await resp.json();
        renderSchedule(data);

        // after render, update all Pop Quiz buttons to Completed/Pending
        await loadQuizStatus(selectedDateISO);

        // NEW: render bottom block (teacher & extra quizzes)
        await renderExtraQuizzesBottom(selectedDateISO);
      } catch (e) {
        sc.innerHTML = `<div class="empty">Failed to load.</div>`;
      }
    }

    // Render subjects and topics
    function renderSchedule(data) {
      const { locked, subjects } = data || {};
      const container = document.getElementById("subjectsContainer");
      container.innerHTML = "";

      (subjects || []).forEach(s => {
        const card = subjectTpl.content.cloneNode(true);
        card.querySelector(".subject-name").textContent = s.name;

        const list = card.querySelector(".topic-list");

        if (locked) {
          list.innerHTML = `<div class="empty locked">Selected date is in the future. Topics will unlock on that day.</div>`;
        } else if (!s.topics || s.topics.length === 0) {
          list.innerHTML = `<div class="empty">No topics scheduled for ${s.name}.</div>`;
        } else {
          s.topics.forEach(t => {
            const row = topicTpl.content.cloneNode(true);
            row.querySelector(".topic-chip").textContent = t.title || "";

            // Chapter info for display
            if (t.chapter_name) {
              const chapterInfo = document.createElement("span");
              chapterInfo.className = "chapter-info";
              chapterInfo.textContent = t.chapter_name;
              row.querySelector(".topic-chip").after(chapterInfo);
            }

            // Buttons
            const overviewBtn = row.querySelector(".overview");
            const deepBtn = row.querySelector(".deep-dive");
            const quizBtn = row.querySelector(".pop-quiz");

            // Overview placeholder
            overviewBtn.onclick = () => alert("Overview not available yet");

            // Deep Dive navigates to topic inside chapter
            if (t.deep_dive_url) {
              deepBtn.onclick = () => {
                window.location.href = t.deep_dive_url;
              };
              deepBtn.disabled = false;
            } else {
              deepBtn.disabled = true;
            }

            // SAFE extraction of subject/topic ids:
            const subjectId = Number.isFinite(Number(s.subject_id ?? s.id))
              ? Number(s.subject_id ?? s.id)
              : null;
            const topicId   = Number.isFinite(Number(t.topic_id ?? t.id))
              ? Number(t.topic_id ?? t.id)
              : null;

            // set data-* cleanly
            quizBtn.dataset.date = window.__pqSelectedDateISO || ""; // always set date
            if (subjectId !== null && subjectId > 0) {
              quizBtn.dataset.subjectId = String(subjectId);
            } else {
              quizBtn.removeAttribute("data-subject-id");
            }
            if (topicId !== null && topicId > 0) {
              quizBtn.dataset.topicId = String(topicId);
            } else {
              quizBtn.removeAttribute("data-topic-id");
            }

            // ensure default UI state (pending look) before status refresh flips it
            quizBtn.textContent = "Pop Quiz";
            quizBtn.disabled = false;
            quizBtn.classList.remove("completed");
            quizBtn.style.pointerEvents = "";

            // let the modal controller handle click
            quizBtn.onclick = null;

            list.appendChild(row);
          });
        }

        container.appendChild(card);
      });
    }
  }
})();

/* =======================
   Pop Quiz Modal Controller
   ======================= */
(function(){
  const subjectsContainer = document.getElementById('subjectsContainer');

  // API endpoints (no Django tags in JS)
  const API_POPQUIZ = "/api/popquiz/";
  const API_POPQUIZ_SUBMIT = "/api/popquiz/submit/";
  const API_STATUS = "/api/popquiz/status/";
  // NEW: specific-session endpoints
  const API_SESSION = (id) => `/api/quiz/session/${id}/`;
  const API_SESSION_SUBMIT = (id) => `/api/quiz/session/${id}/submit/`;

  // Modal elements
  const modal     = document.getElementById('popQuizModal');
  const closeBtn  = document.getElementById('pqCloseBtn');
  const closeBtn2 = document.getElementById('pqCloseAfterResult');

  const loader    = document.getElementById('pqLoader');
  const errorBox  = document.getElementById('pqError');
  const headerBox = document.getElementById('pqHeader');
  const titleEl   = document.getElementById('pqTitle');
  const dateEl    = document.getElementById('pqDate');
  const form      = document.getElementById('pqForm');
  const qWrap     = document.getElementById('pqQuestions');
  const resultBox = document.getElementById('pqResult');
  const scoreEl   = document.getElementById('pqScore');
  const reviewEl  = document.getElementById('pqReview');

  let currentSessionId = null;
  // NEW: flag to switch submit endpoint
  let __QUIZ_IS_SESSION = false;

  function getCookie(name){
    const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
    return m ? decodeURIComponent(m[2]) : null;
  }
  function showModal(){ modal.classList.add('show'); modal.setAttribute('aria-hidden','false'); document.body.style.overflow='hidden'; }
  function hideModal(){ modal.classList.remove('show'); modal.setAttribute('aria-hidden','true'); document.body.style.overflow='auto'; }
  function resetView(){
    loader.style.display = 'none';
    errorBox.style.display = 'none';
    headerBox.style.display = 'none';
    form.style.display = 'none';
    resultBox.style.display = 'none';
    qWrap.innerHTML = '';
    titleEl.textContent = '';
    dateEl.textContent = '';
    currentSessionId = null;
    __QUIZ_IS_SESSION = false;
  }

  async function fetchQuiz(dateStr, subjectId){
    resetView();
    loader.style.display = 'block';
    try{
      const url = new URL(API_POPQUIZ, window.location.origin);
      if (dateStr) url.searchParams.set('date', dateStr);

      // Only send subject_id if it’s a positive integer
      const sidNum = Number(subjectId);
      if (Number.isFinite(sidNum) && sidNum > 0) {
        url.searchParams.set('subject_id', String(sidNum));
      }

      const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
      const data = await res.json();
      if(!res.ok) throw new Error(data.detail || 'Failed to load quiz.');

      // Header
      currentSessionId  = data.session.id;
      titleEl.textContent = data.session.title;
      dateEl.textContent  = data.session.date;
      headerBox.style.display = 'block';

      // Questions
      qWrap.innerHTML = data.questions.map(q => {
        const opts = q.options.map(o => `
          <label class="pq-option">
            <input type="radio" name="q_${q.id}" value="${o.id}" style="margin-right:.5rem;">
            ${o.text}
          </label>
        `).join('');
        return `
          <div class="pq-question" data-qid="${q.id}">
            <div style="font-weight:600; margin-bottom:.35rem;">Q${q.sort_order}. ${q.text}</div>
            ${opts}
          </div>
        `;
      }).join('');

      form.style.display = 'block';
      loader.style.display = 'none';
      __QUIZ_IS_SESSION = false; // system flow (default)
    }catch(err){
      loader.style.display = 'none';
      errorBox.textContent = err.message;
      errorBox.style.display = 'block';
    }
  }

  // NEW: open any specific session (teacher/system) by ID in the SAME modal
  async function fetchSessionById(sessionId){
    resetView();
    loader.style.display = 'block';
    try{
      const res = await fetch(API_SESSION(sessionId));
      const data = await res.json();
      if(!res.ok) throw new Error(data.detail || 'Failed to load session.');

      currentSessionId = data.session.id;
      titleEl.textContent = data.session.title || 'Quiz';
      dateEl.textContent  = data.session.date || '';
      headerBox.style.display = 'block';

      qWrap.innerHTML = data.questions.map(q => `
        <div class="pq-question" data-qid="${q.id}">
          <div style="font-weight:600; margin-bottom:.35rem;">Q${q.sort_order}. ${q.text}</div>
          ${q.options.map(o => `
            <label class="pq-option">
              <input type="radio" name="q_${q.id}" value="${o.id}" style="margin-right:.5rem;">
              ${o.text}
            </label>
          `).join('')}
        </div>
      `).join('');

      form.style.display = 'block';
      loader.style.display = 'none';
      __QUIZ_IS_SESSION = true;
    }catch(err){
      loader.style.display = 'none';
      errorBox.textContent = err.message;
      errorBox.style.display = 'block';
    }
  }

  // Expose for bottom pills
  window.openAnySessionInSystemModal = async function(sessionId){
    showModal();
    await fetchSessionById(sessionId);
  };

  // Open on click of any .pop-quiz button inside subjects container
  subjectsContainer.addEventListener('click', async (e) => {
    const btn = e.target.closest('.pop-quiz');
    if (!btn) return;

    const dateStr   = btn.getAttribute('data-date');        // e.g. "2025-10-04"
    const subjectId = btn.getAttribute('data-subject-id');  // e.g. "2"

    showModal();
    await fetchQuiz(dateStr, subjectId);
  });

  // Close handlers
  if (closeBtn)  closeBtn.addEventListener('click', hideModal);
  if (closeBtn2) closeBtn2.addEventListener('click', hideModal);
  if (modal) {
    modal.addEventListener('click', (e)=>{ if(e.target === modal){ hideModal(); }});
  }

  // Submit answers
  if (form) {
    form.addEventListener('submit', async (e)=>{
      e.preventDefault();

      const answers = [];
      document.querySelectorAll('#pqQuestions .pq-question').forEach(q => {
        const qid = parseInt(q.getAttribute('data-qid'), 10);
        const checked = q.querySelector('input[type=radio]:checked');
        if(checked){
          answers.push({ question_id: qid, option_id: parseInt(checked.value, 10) });
        }
      });

      if(!answers.length){
        alert('Please select at least one answer.');
        return;
      }

      loader.style.display = 'block';
      form.style.display   = 'none';
      errorBox.style.display = 'none';

      try{
        // NEW: choose correct submit endpoint (system vs specific session)
        const submitUrl = __QUIZ_IS_SESSION
          ? API_SESSION_SUBMIT(currentSessionId)
          : API_POPQUIZ_SUBMIT;

        const payload = __QUIZ_IS_SESSION
          ? { answers }                               // /api/quiz/session/<id>/submit/
          : { session_id: currentSessionId, answers } // /api/popquiz/submit/ (your existing body)

        const res = await fetch(submitUrl, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'), // cookie only (works from static JS)
          },
          body: JSON.stringify(payload)
        });
        const data = await res.json();

        // Conflict = already attempted: show, lock, refresh status, stop
        if (res.status === 409) {
          loader.style.display = 'none';
          errorBox.textContent = data.detail || 'You have already submitted this quiz.';
          errorBox.style.display = 'block';

          // Disable the submit button in the modal
          const submitBtn = document.querySelector('#pqForm button[type=submit]');
          if (submitBtn) submitBtn.setAttribute('disabled','true');

          // Flip visible buttons to completed & refresh bottom section
          if (window.__pqSelectedDateISO) {
            await window.__loadQuizStatus(window.__pqSelectedDateISO);
            await window.__renderExtraQuizzesBottom(window.__pqSelectedDateISO);
          }
          return;
        }

        if(!res.ok) throw new Error(data.detail || 'Submit failed.');

        loader.style.display = 'none';
        resultBox.style.display = 'block';

        // Support both shapes {correct,total,score_percent,results}
        // and {attempt:{correct,total,score_percent,results}}
        const correct = data.correct ?? data.attempt?.correct;
        const total   = data.total   ?? data.attempt?.total;
        const pct     = data.score_percent ?? data.attempt?.score_percent;
        const rows    = (data.results || data.attempt?.results || []);

        scoreEl.innerHTML = `Score: <strong>${correct}/${total}</strong> (${pct}%)`;

        reviewEl.innerHTML = rows.map(r => `
          <div style="border:1px solid #1f2937; border-radius:8px; padding:.75rem; margin:.5rem 0;">
            <div style="font-weight:600; margin-bottom:.3rem;">Q${r.sort_order}. ${r.question}</div>
            <div style="margin:.25rem 0;">
              <span class="${r.is_correct ? 'tag-ok' : 'tag-bad'}">
                ${r.is_correct ? '✔ Correct' : '✖ Incorrect'}
              </span>
            </div>
            <div class="pq-meta">Your answer: ${r.chosen_text || '<em>not answered</em>'}</div>
            <div class="pq-meta">Right answer: <strong>${r.correct_text}</strong></div>
            ${r.explanation ? `<div style="opacity:.85; margin-top:.35rem;">💡 ${r.explanation}</div>` : ''}
          </div>
        `).join('');

        // Lock the submit button now
        const submitBtn = document.querySelector('#pqForm button[type=submit]');
        if (submitBtn) submitBtn.setAttribute('disabled','true');

        // Also show a small lock note
        const lockedNote = document.createElement('div');
        lockedNote.className = 'pq-meta';
        lockedNote.style.marginTop = '8px';
        lockedNote.textContent = 'This quiz is locked. You cannot resubmit.';
        document.getElementById('pqResult').prepend(lockedNote);

        // Refresh buttons + bottom section
        if (window.__pqSelectedDateISO) {
          await window.__loadQuizStatus(window.__pqSelectedDateISO);
          await window.__renderExtraQuizzesBottom(window.__pqSelectedDateISO);
        }

      }catch(err){
        loader.style.display = 'none';
        form.style.display   = 'block';
        errorBox.textContent = err.message;
        errorBox.style.display = 'block';
      }
    });
  }
})();




























// (function () {
//   "use strict";

//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", init);
//   } else {
//     init();
//   }

//   // ----------------------------
//   // Small shared utilities (UI)
//   // ----------------------------
//   function findQuizButtonsFor(dateISO, subjectId, topicId) {
//     const container = document.getElementById('subjectsContainer');
//     if (!container) return [];
//     const all = Array.from(container.querySelectorAll('.pop-quiz'));
//     return all.filter(btn => {
//       const d = btn.getAttribute('data-date');
//       const s = Number(btn.getAttribute('data-subject-id'));
//       const t = Number(btn.getAttribute('data-topic-id'));
//       const okDate = d === dateISO;
//       const okSub  = Number.isFinite(subjectId) ? (s === Number(subjectId)) : true;
//       const okTop  = Number.isFinite(topicId)   ? (t === Number(topicId))   : true;
//       return okDate && okSub && okTop;
//     });
//   }

//   function markQuizCompleted(btn) {
//     if (!btn) return;
//     btn.textContent = "✓ Completed";
//     btn.classList.add("completed");
//     btn.setAttribute("title", "You already completed this quiz.");
//     btn.disabled = true;
//     btn.style.pointerEvents = "none";
//   }

//   function markQuizPending(btn) {
//     if (!btn) return;
//     btn.textContent = "Pop Quiz";
//     btn.classList.remove("completed");
//     btn.removeAttribute("title");
//     btn.disabled = false;
//     btn.style.pointerEvents = "";
//   }


//   async function loadQuizStatus(dateISO) {
//     try {
//       const url = new URL('/api/popquiz/status/', window.location.origin);
//       url.searchParams.set('date', dateISO);

//       const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
//       const data = await res.json();
//       if (!res.ok) return;

//       // First set all visible quiz buttons for this date to Pending
//       findQuizButtonsFor(dateISO, undefined, undefined).forEach(markQuizPending);

//       // Then mark attempted ones as Completed
//       (data.sessions || []).forEach(s => {
//         if (s.attempted) {
//           findQuizButtonsFor(data.date, s.subject_id, s.topic_id).forEach(markQuizCompleted);
//         }
//       });
//     } catch (e) {
//       console.warn('status error', e);
//     }
//   }

//   // expose for the modal script to reuse
//   window.__markQuizCompleted = markQuizCompleted;
//   window.__markQuizPending   = markQuizPending;
//   window.__loadQuizStatus    = loadQuizStatus;



//   // ---- NEW: bottom “Teacher & Extra Quizzes” section renderer ----
//   async function renderExtraQuizzesBottom(dateISO){
//     // Create the block lazily if it isn't in HTML
//     let block = document.getElementById('extraQuizzesBlock');
//     let list  = document.getElementById('extraQuizzesList');

//     if (!block) {
//       const main = document.querySelector('main.content');
//       if (!main) return;
//       block = document.createElement('section');
//       block.id = 'extraQuizzesBlock';
//       block.className = 'extra-quizzes';
//       block.style.marginTop = '22px';
//       block.style.display   = 'none';

//       const h2 = document.createElement('h2');
//       h2.textContent = 'Teacher & Extra Quizzes';
//       h2.style.fontSize = '1.1rem';
//       h2.style.margin = '0 0 8px 0';
//       h2.style.fontWeight = '800';
//       h2.style.color = '#0f172a';

//       list = document.createElement('div');
//       list.id = 'extraQuizzesList';

//       block.appendChild(h2);
//       block.appendChild(list);
//       main.appendChild(block);
//     }

//     list.innerHTML = '';
//     block.style.display = 'none';

//     try{
//       const res = await fetch(`/api/popquiz/status/?date=${encodeURIComponent(dateISO)}`);
//       const { sessions = [] } = await res.json();

//       if(!sessions.length){ return; }

//       // group by subject
//       const bySubject = new Map();
//       sessions.forEach(s => {
//         const key = `${s.subject_id}|${s.subject_name || 'Subject'}`;
//         if(!bySubject.has(key)) bySubject.set(key, []);
//         bySubject.get(key).push(s);
//       });

//       bySubject.forEach((arr, key) => {
//         const [, subjectName] = key.split('|');

//         const group = document.createElement('div');
//         group.style.background = '#f8fafc';
//         group.style.border = '1px dashed #cbd5e1';
//         group.style.borderRadius = '12px';
//         group.style.padding = '10px 12px';
//         group.style.margin = '8px 0';

//         const title = document.createElement('div');
//         title.textContent = subjectName;
//         title.style.fontWeight = '800';
//         title.style.marginBottom = '6px';
//         title.style.color = '#0f172a';
//         group.appendChild(title);

//         const row = document.createElement('div');
//         row.style.display = 'flex';
//         row.style.gap = '8px';
//         row.style.alignItems = 'center';
//         row.style.flexWrap = 'wrap';

//         arr.forEach(sess => {
//           const b = document.createElement('button');
//           b.className = 'pill quiz-pill';
//           b.style.background = (sess.session_type === 'teacher') ? '#0e7490' : '#334155';
//           b.style.color = '#fff';
//           b.textContent = `${sess.session_type==='teacher'?'Teacher Quiz:':'Quiz:'} ${sess.title || 'Untitled'}`;
//           b.addEventListener('click', ()=> {
//             if (typeof window.openAnySessionInSystemModal === 'function') {
//               window.openAnySessionInSystemModal(sess.id);
//             }
//           });
//           row.appendChild(b);
//         });

//         group.appendChild(row);
//         list.appendChild(group);
//       });

//       block.style.display = '';
//     }catch(e){
//       // ignore
//     }
//   }
//   window.__renderExtraQuizzesBottom = renderExtraQuizzesBottom;

//   function init() {
//     const grid = document.getElementById("calendarGrid");
//     const prevBtn = document.getElementById("prevMonth");
//     const nextBtn = document.getElementById("nextMonth");
//     const monthName = document.getElementById("monthName");
//     const yearNum = document.getElementById("yearNum");
//     const dayCounter = document.getElementById("dayCounter");
//     const dateDisplay = document.getElementById("dateDisplay");
//     const subjectsContainer = document.getElementById("subjectsContainer");
//     const subjectTpl = document.getElementById("subjectCardTpl");
//     const topicTpl = document.getElementById("topicRowTpl");

//     const today = new Date();
//     let current = new Date(today.getFullYear(), today.getMonth(), 1);

//     // Default selected class
//     let selectedClassId = 1;  // 1 = Class 11, 2 = Class 12

//     // Track currently selected date (ISO)
//     let selectedDateISO = null;
//     // also expose so modal controller can refresh status after submit
//     window.__pqSelectedDateISO = null;

//     // Class selector buttons (if you have any)
//     document.querySelectorAll(".class-btn").forEach(btn => {
//       btn.addEventListener("click", () => {
//         selectedClassId = btn.dataset.class;
//         renderCalendar();  // refresh calendar and schedule for selected class
//       });
//     });

//     prevBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() - 1);
//       renderCalendar();
//     });
//     nextBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() + 1);
//       renderCalendar();
//     });

//     renderCalendar();

//     // Calendar rendering
//     function renderCalendar() {
//       monthName.textContent = current.toLocaleString("default", { month: "long" });
//       yearNum.textContent = current.getFullYear().toString();
//       dayCounter.textContent = `Day ${today.getDate()}`;

//       grid.innerHTML = "";
//       const firstDay = new Date(current.getFullYear(), current.getMonth(), 1);
//       const startDay = firstDay.getDay();
//       const daysInMonth = new Date(current.getFullYear(), current.getMonth() + 1, 0).getDate();

//       // Weekday headers
//       ["S","M","T","W","T","F","S"].forEach(h => {
//         const el = document.createElement("div");
//         el.className = "cell";
//         el.style.fontWeight = "700";
//         el.style.opacity = ".7";
//         el.textContent = h;
//         el.setAttribute("aria-hidden", "true");
//         grid.appendChild(el);
//       });

//       // Leading blanks
//       for (let i = 0; i < startDay; i++) {
//         const blank = document.createElement("div");
//         blank.className = "cell";
//         blank.setAttribute("aria-hidden", "true");
//         grid.appendChild(blank);
//       }

//       const cells = {};
//       for (let d = 1; d <= daysInMonth; d++) {
//         const dateObj = new Date(current.getFullYear(), current.getMonth(), d);
//         const el = document.createElement("button");
//         el.className = "cell";
//         el.textContent = String(d);
//         el.dataset.date = isoLocal(dateObj);

//         const todayMidnight = new Date(today.getFullYear(), today.getMonth(), today.getDate());
//         const isToday = dateObj.toDateString() === today.toDateString();
//         const isPast = dateObj <= todayMidnight;

//         el.classList.toggle("today", isToday);
//         el.classList.toggle("past", isPast);
//         el.classList.toggle("future", !isPast);

//         el.addEventListener("click", () => selectDate(dateObj));
//         grid.appendChild(el);
//         cells[el.dataset.date] = el;
//       }

//       // mark days with topics
//       fetch(`/api/calendar/?year=${current.getFullYear()}&month=${current.getMonth() + 1}`)
//         .then(r => r.json())
//         .then(data => {
//           Object.entries(data.days || {}).forEach(([dayStr, count]) => {
//             const d = parseInt(dayStr, 10);
//             const key = isoLocal(new Date(current.getFullYear(), current.getMonth(), d));
//             const cell = cells[key];
//             if (!cell) return;
//             const dot = document.createElement("span");
//             dot.className = "topic-dot";
//             dot.title = `${count} topic${count > 1 ? "s" : ""}`;
//             cell.appendChild(dot);
//           });
//         });

//       // auto-select
//       if (current.getMonth() === today.getMonth() && current.getFullYear() === today.getFullYear()) {
//         selectDate(today);
//       } else {
//         const firstUnlocked = new Date(current.getFullYear(), current.getMonth(), 1);
//         if (firstUnlocked <= today) selectDate(firstUnlocked);
//         else {
//           dateDisplay.textContent = `${monthName.textContent} ${current.getFullYear()} (locked)`;
//           const sc = document.getElementById("subjectsContainer");
//           sc.innerHTML =
//             `<div class="empty locked">This month is in the future. Subjects will unlock automatically when the day arrives.</div>`;
//           // bottom area should still reflect teacher extras for the selected month/day if applicable
//         }
//       }
//     }

//     function isoLocal(d) {
//       const y = d.getFullYear();
//       const m = String(d.getMonth() + 1).padStart(2, "0");
//       const da = String(d.getDate()).padStart(2, "0");
//       return `${y}-${m}-${da}`;
//     }

//     // Load schedule for selected date & class
//     async function selectDate(d) {
//       const label = d.toLocaleDateString(undefined, { weekday:"long", year:"numeric", month:"long", day:"numeric" });
//       dateDisplay.textContent = label;

//       selectedDateISO = isoLocal(d);
//       window.__pqSelectedDateISO = selectedDateISO; // expose to modal

//       const sc = document.getElementById("subjectsContainer");
//       sc.innerHTML = `<div class="empty">Loading...</div>`;
//       try {
//         const resp = await fetch(`/api/schedule/${selectedClassId}/?date=${selectedDateISO}`);
//         const data = await resp.json();
//         renderSchedule(data);

//         // after render, update all Pop Quiz buttons to Completed/Pending
//         await loadQuizStatus(selectedDateISO);

//         // NEW: render bottom block (teacher & extra quizzes)
//         await renderExtraQuizzesBottom(selectedDateISO);
//       } catch (e) {
//         sc.innerHTML = `<div class="empty">Failed to load.</div>`;
//       }
//     }

//     // Render subjects and topics
//     function renderSchedule(data) {
//       const { locked, subjects } = data || {};
//       const container = document.getElementById("subjectsContainer");
//       container.innerHTML = "";

//       (subjects || []).forEach(s => {
//         const card = subjectTpl.content.cloneNode(true);
//         card.querySelector(".subject-name").textContent = s.name;

//         const list = card.querySelector(".topic-list");

//         if (locked) {
//           list.innerHTML = `<div class="empty locked">Selected date is in the future. Topics will unlock on that day.</div>`;
//         } else if (!s.topics || s.topics.length === 0) {
//           list.innerHTML = `<div class="empty">No topics scheduled for ${s.name}.</div>`;
//         } else {
//           s.topics.forEach(t => {
//             const row = topicTpl.content.cloneNode(true);
//             row.querySelector(".topic-chip").textContent = t.title || "";

//             // Chapter info for display
//             if (t.chapter_name) {
//               const chapterInfo = document.createElement("span");
//               chapterInfo.className = "chapter-info";
//               chapterInfo.textContent = t.chapter_name;
//               row.querySelector(".topic-chip").after(chapterInfo);
//             }

//             // Buttons
//             const overviewBtn = row.querySelector(".overview");
//             const deepBtn = row.querySelector(".deep-dive");
//             const quizBtn = row.querySelector(".pop-quiz");

//             // Overview placeholder
//             overviewBtn.onclick = () => alert("Overview not available yet");

//             // Deep Dive navigates to topic inside chapter
//             if (t.deep_dive_url) {
//               deepBtn.onclick = () => {
//                 window.location.href = t.deep_dive_url;
//               };
//               deepBtn.disabled = false;
//             } else {
//               deepBtn.disabled = true;
//             }

//             // SAFE extraction of subject/topic ids:
//             const subjectId = Number.isFinite(Number(s.subject_id ?? s.id))
//               ? Number(s.subject_id ?? s.id)
//               : null;
//             const topicId   = Number.isFinite(Number(t.topic_id ?? t.id))
//               ? Number(t.topic_id ?? t.id)
//               : null;

//             // set data-* cleanly
//             quizBtn.dataset.date = window.__pqSelectedDateISO || ""; // always set date
//             if (subjectId !== null && subjectId > 0) {
//               quizBtn.dataset.subjectId = String(subjectId);
//             } else {
//               quizBtn.removeAttribute("data-subject-id");
//             }
//             if (topicId !== null && topicId > 0) {
//               quizBtn.dataset.topicId = String(topicId);
//             } else {
//               quizBtn.removeAttribute("data-topic-id");
//             }

//             // ensure default UI state (pending look) before status refresh flips it
//             quizBtn.textContent = "Pop Quiz";
//             quizBtn.disabled = false;
//             quizBtn.classList.remove("completed");
//             quizBtn.style.pointerEvents = "";

//             // let the modal controller handle click
//             quizBtn.onclick = null;

//             list.appendChild(row);
//           });
//         }

//         container.appendChild(card);
//       });
//     }
//   }
// })();

// /* =======================
//    Pop Quiz Modal Controller
//    ======================= */
// (function(){
//   const subjectsContainer = document.getElementById('subjectsContainer');

//   // API endpoints (no Django tags in JS)
//   const API_POPQUIZ = "/api/popquiz/";
//   const API_POPQUIZ_SUBMIT = "/api/popquiz/submit/";
//   const API_STATUS = "/api/popquiz/status/";
//   // NEW: specific-session endpoints
//   const API_SESSION = (id) => `/api/quiz/session/${id}/`;
//   const API_SESSION_SUBMIT = (id) => `/api/quiz/session/${id}/submit/`;

//   // Modal elements
//   const modal     = document.getElementById('popQuizModal');
//   const closeBtn  = document.getElementById('pqCloseBtn');
//   const closeBtn2 = document.getElementById('pqCloseAfterResult');

//   const loader    = document.getElementById('pqLoader');
//   const errorBox  = document.getElementById('pqError');
//   const headerBox = document.getElementById('pqHeader');
//   const titleEl   = document.getElementById('pqTitle');
//   const dateEl    = document.getElementById('pqDate');
//   const form      = document.getElementById('pqForm');
//   const qWrap     = document.getElementById('pqQuestions');
//   const resultBox = document.getElementById('pqResult');
//   const scoreEl   = document.getElementById('pqScore');
//   const reviewEl  = document.getElementById('pqReview');

//   let currentSessionId = null;
//   // NEW: flag to switch submit endpoint
//   let __QUIZ_IS_SESSION = false;

//   function getCookie(name){
//     const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
//     return m ? decodeURIComponent(m[2]) : null;
//   }
//   function showModal(){ modal.classList.add('show'); modal.setAttribute('aria-hidden','false'); document.body.style.overflow='hidden'; }
//   function hideModal(){ modal.classList.remove('show'); modal.setAttribute('aria-hidden','true'); document.body.style.overflow='auto'; }
//   function resetView(){
//     loader.style.display = 'none';
//     errorBox.style.display = 'none';
//     headerBox.style.display = 'none';
//     form.style.display = 'none';
//     resultBox.style.display = 'none';
//     qWrap.innerHTML = '';
//     titleEl.textContent = '';
//     dateEl.textContent = '';
//     currentSessionId = null;
//     __QUIZ_IS_SESSION = false;
//   }

//   async function fetchQuiz(dateStr, subjectId){
//     resetView();
//     loader.style.display = 'block';
//     try{
//       const url = new URL(API_POPQUIZ, window.location.origin);
//       if (dateStr) url.searchParams.set('date', dateStr);

//       // Only send subject_id if it’s a positive integer
//       const sidNum = Number(subjectId);
//       if (Number.isFinite(sidNum) && sidNum > 0) {
//         url.searchParams.set('subject_id', String(sidNum));
//       }

//       const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
//       const data = await res.json();
//       if(!res.ok) throw new Error(data.detail || 'Failed to load quiz.');

//       // Header
//       currentSessionId  = data.session.id;
//       titleEl.textContent = data.session.title;
//       dateEl.textContent  = data.session.date;
//       headerBox.style.display = 'block';

//       // Questions
//       qWrap.innerHTML = data.questions.map(q => {
//         const opts = q.options.map(o => `
//           <label class="pq-option">
//             <input type="radio" name="q_${q.id}" value="${o.id}" style="margin-right:.5rem;">
//             ${o.text}
//           </label>
//         `).join('');
//         return `
//           <div class="pq-question" data-qid="${q.id}">
//             <div style="font-weight:600; margin-bottom:.35rem;">Q${q.sort_order}. ${q.text}</div>
//             ${opts}
//           </div>
//         `;
//       }).join('');

//       form.style.display = 'block';
//       loader.style.display = 'none';
//       __QUIZ_IS_SESSION = false; // system flow (default)
//     }catch(err){
//       loader.style.display = 'none';
//       errorBox.textContent = err.message;
//       errorBox.style.display = 'block';
//     }
//   }

//   // NEW: open any specific session (teacher/system) by ID in the SAME modal
//   async function fetchSessionById(sessionId){
//     resetView();
//     loader.style.display = 'block';
//     try{
//       const res = await fetch(API_SESSION(sessionId));
//       const data = await res.json();
//       if(!res.ok) throw new Error(data.detail || 'Failed to load session.');

//       currentSessionId = data.session.id;
//       titleEl.textContent = data.session.title || 'Quiz';
//       dateEl.textContent  = data.session.date || '';
//       headerBox.style.display = 'block';

//       qWrap.innerHTML = data.questions.map(q => `
//         <div class="pq-question" data-qid="${q.id}">
//           <div style="font-weight:600; margin-bottom:.35rem;">Q${q.sort_order}. ${q.text}</div>
//           ${q.options.map(o => `
//             <label class="pq-option">
//               <input type="radio" name="q_${q.id}" value="${o.id}" style="margin-right:.5rem;">
//               ${o.text}
//             </label>
//           `).join('')}
//         </div>
//       `).join('');

//       form.style.display = 'block';
//       loader.style.display = 'none';
//       __QUIZ_IS_SESSION = true;
//     }catch(err){
//       loader.style.display = 'none';
//       errorBox.textContent = err.message;
//       errorBox.style.display = 'block';
//     }
//   }

//   // Expose for bottom pills
//   window.openAnySessionInSystemModal = async function(sessionId){
//     showModal();
//     await fetchSessionById(sessionId);
//   };

//   // Open on click of any .pop-quiz button inside subjects container
//   subjectsContainer.addEventListener('click', async (e) => {
//     const btn = e.target.closest('.pop-quiz');
//     if (!btn) return;

//     const dateStr   = btn.getAttribute('data-date');        // e.g. "2025-10-04"
//     const subjectId = btn.getAttribute('data-subject-id');  // e.g. "2"

//     showModal();
//     await fetchQuiz(dateStr, subjectId);
//   });

//   // Close handlers
//   if (closeBtn)  closeBtn.addEventListener('click', hideModal);
//   if (closeBtn2) closeBtn2.addEventListener('click', hideModal);
//   if (modal) {
//     modal.addEventListener('click', (e)=>{ if(e.target === modal){ hideModal(); }});
//   }

//   // Submit answers
//   if (form) {
//     form.addEventListener('submit', async (e)=>{
//       e.preventDefault();

//       const answers = [];
//       document.querySelectorAll('#pqQuestions .pq-question').forEach(q => {
//         const qid = parseInt(q.getAttribute('data-qid'), 10);
//         const checked = q.querySelector('input[type=radio]:checked');
//         if(checked){
//           answers.push({ question_id: qid, option_id: parseInt(checked.value, 10) });
//         }
//       });

//       if(!answers.length){
//         alert('Please select at least one answer.');
//         return;
//       }

//       loader.style.display = 'block';
//       form.style.display   = 'none';
//       errorBox.style.display = 'none';

//       try{
//         // NEW: choose correct submit endpoint (system vs specific session)
//         const submitUrl = __QUIZ_IS_SESSION
//           ? API_SESSION_SUBMIT(currentSessionId)
//           : API_POPQUIZ_SUBMIT;

//         const payload = __QUIZ_IS_SESSION
//           ? { answers }                               // /api/quiz/session/<id>/submit/
//           : { session_id: currentSessionId, answers } // /api/popquiz/submit/ (your existing body)

//         const res = await fetch(submitUrl, {
//           method: 'POST',
//           headers: {
//             'Content-Type': 'application/json',
//             'X-CSRFToken': getCookie('csrftoken'), // cookie only (works from static JS)
//           },
//           body: JSON.stringify(payload)
//         });
//         const data = await res.json();

//         // Conflict = already attempted: show, lock, refresh status, stop
//         if (res.status === 409) {
//           loader.style.display = 'none';
//           errorBox.textContent = data.detail || 'You have already submitted this quiz.';
//           errorBox.style.display = 'block';

//           // Disable the submit button in the modal
//           const submitBtn = document.querySelector('#pqForm button[type=submit]');
//           if (submitBtn) submitBtn.setAttribute('disabled','true');

//           // Flip visible buttons to completed & refresh bottom section
//           if (window.__pqSelectedDateISO) {
//             await window.__loadQuizStatus(window.__pqSelectedDateISO);
//             await window.__renderExtraQuizzesBottom(window.__pqSelectedDateISO);
//           }
//           return;
//         }

//         if(!res.ok) throw new Error(data.detail || 'Submit failed.');

//         loader.style.display = 'none';
//         resultBox.style.display = 'block';

//         // Support both shapes {correct,total,score_percent,results}
//         // and {attempt:{correct,total,score_percent,results}}
//         const correct = data.correct ?? data.attempt?.correct;
//         const total   = data.total   ?? data.attempt?.total;
//         const pct     = data.score_percent ?? data.attempt?.score_percent;
//         const rows    = (data.results || data.attempt?.results || []);

//         scoreEl.innerHTML = `Score: <strong>${correct}/${total}</strong> (${pct}%)`;

//         reviewEl.innerHTML = rows.map(r => `
//           <div style="border:1px solid #1f2937; border-radius:8px; padding:.75rem; margin:.5rem 0;">
//             <div style="font-weight:600; margin-bottom:.3rem;">Q${r.sort_order}. ${r.question}</div>
//             <div style="margin:.25rem 0;">
//               <span class="${r.is_correct ? 'tag-ok' : 'tag-bad'}">
//                 ${r.is_correct ? '✔ Correct' : '✖ Incorrect'}
//               </span>
//             </div>
//             <div class="pq-meta">Your answer: ${r.chosen_text || '<em>not answered</em>'}</div>
//             <div class="pq-meta">Right answer: <strong>${r.correct_text}</strong></div>
//             ${r.explanation ? `<div style="opacity:.85; margin-top:.35rem;">💡 ${r.explanation}</div>` : ''}
//           </div>
//         `).join('');

//         // Lock the submit button now
//         const submitBtn = document.querySelector('#pqForm button[type=submit]');
//         if (submitBtn) submitBtn.setAttribute('disabled','true');

//         // Also show a small lock note
//         const lockedNote = document.createElement('div');
//         lockedNote.className = 'pq-meta';
//         lockedNote.style.marginTop = '8px';
//         lockedNote.textContent = 'This quiz is locked. You cannot resubmit.';
//         document.getElementById('pqResult').prepend(lockedNote);

//         // Refresh buttons + bottom section
//         if (window.__pqSelectedDateISO) {
//           await window.__loadQuizStatus(window.__pqSelectedDateISO);
//           await window.__renderExtraQuizzesBottom(window.__pqSelectedDateISO);
//         }

//       }catch(err){
//         loader.style.display = 'none';
//         form.style.display   = 'block';
//         errorBox.textContent = err.message;
//         errorBox.style.display = 'block';
//       }
//     });
//   }
// })();





















// (function () {
//   "use strict";

//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", init);
//   } else {
//     init();
//   }

//   // ----------------------------
//   // Small shared utilities (UI)
//   // ----------------------------
//   function findQuizButtonsFor(dateISO, subjectId, topicId) {
//     const container = document.getElementById('subjectsContainer');
//     if (!container) return [];
//     const all = Array.from(container.querySelectorAll('.pop-quiz'));
//     return all.filter(btn => {
//       const d = btn.getAttribute('data-date');
//       const s = Number(btn.getAttribute('data-subject-id'));
//       const t = Number(btn.getAttribute('data-topic-id'));
//       const okDate = d === dateISO;
//       const okSub  = Number.isFinite(subjectId) ? (s === Number(subjectId)) : true;
//       const okTop  = Number.isFinite(topicId)   ? (t === Number(topicId))   : true;
//       return okDate && okSub && okTop;
//     });
//   }

//   function markQuizCompleted(btn) {
//     if (!btn) return;
//     btn.textContent = "✓ Completed";
//     btn.classList.add("completed");
//     btn.setAttribute("title", "You already completed this quiz.");
//     btn.disabled = true;
//     btn.style.pointerEvents = "none";
//   }

//   function markQuizPending(btn) {
//     if (!btn) return;
//     btn.textContent = "Pop Quiz";
//     btn.classList.remove("completed");
//     btn.removeAttribute("title");
//     btn.disabled = false;
//     btn.style.pointerEvents = "";
//   }

//   async function loadQuizStatus(dateISO) {
//     try {
//       const url = new URL('/api/popquiz/status/', window.location.origin);
//       url.searchParams.set('date', dateISO);

//       const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
//       const data = await res.json();
//       if (!res.ok) return;

//       // First set all visible quiz buttons for this date to Pending
//       findQuizButtonsFor(dateISO, undefined, undefined).forEach(markQuizPending);

//       // Then mark attempted ones as Completed
//       (data.sessions || []).forEach(s => {
//         if (s.attempted) {
//           findQuizButtonsFor(data.date, s.subject_id, s.topic_id).forEach(markQuizCompleted);
//         }
//       });
//     } catch (e) {
//       console.warn('status error', e);
//     }
//   }

//   // expose for the modal script to reuse
//   window.__markQuizCompleted = markQuizCompleted;
//   window.__markQuizPending   = markQuizPending;
//   window.__loadQuizStatus    = loadQuizStatus;

//   function init() {
//     const grid = document.getElementById("calendarGrid");
//     const prevBtn = document.getElementById("prevMonth");
//     const nextBtn = document.getElementById("nextMonth");
//     const monthName = document.getElementById("monthName");
//     const yearNum = document.getElementById("yearNum");
//     const dayCounter = document.getElementById("dayCounter");
//     const dateDisplay = document.getElementById("dateDisplay");
//     const subjectsContainer = document.getElementById("subjectsContainer");
//     const subjectTpl = document.getElementById("subjectCardTpl");
//     const topicTpl = document.getElementById("topicRowTpl");

//     const today = new Date();
//     let current = new Date(today.getFullYear(), today.getMonth(), 1);

//     // Default selected class
//     let selectedClassId = 1;  // 1 = Class 11, 2 = Class 12

//     // Track currently selected date (ISO)
//     let selectedDateISO = null;
//     // also expose so modal controller can refresh status after submit
//     window.__pqSelectedDateISO = null;

//     // Class selector buttons (if you have any)
//     document.querySelectorAll(".class-btn").forEach(btn => {
//       btn.addEventListener("click", () => {
//         selectedClassId = btn.dataset.class;
//         renderCalendar();  // refresh calendar and schedule for selected class
//       });
//     });

//     prevBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() - 1);
//       renderCalendar();
//     });
//     nextBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() + 1);
//       renderCalendar();
//     });

//     renderCalendar();

//     // Calendar rendering
//     function renderCalendar() {
//       monthName.textContent = current.toLocaleString("default", { month: "long" });
//       yearNum.textContent = current.getFullYear().toString();
//       dayCounter.textContent = `Day ${today.getDate()}`;

//       grid.innerHTML = "";
//       const firstDay = new Date(current.getFullYear(), current.getMonth(), 1);
//       const startDay = firstDay.getDay();
//       const daysInMonth = new Date(current.getFullYear(), current.getMonth() + 1, 0).getDate();

//       // Weekday headers
//       ["S","M","T","W","T","F","S"].forEach(h => {
//         const el = document.createElement("div");
//         el.className = "cell";
//         el.style.fontWeight = "700";
//         el.style.opacity = ".7";
//         el.textContent = h;
//         el.setAttribute("aria-hidden", "true");
//         grid.appendChild(el);
//       });

//       // Leading blanks
//       for (let i = 0; i < startDay; i++) {
//         const blank = document.createElement("div");
//         blank.className = "cell";
//         blank.setAttribute("aria-hidden", "true");
//         grid.appendChild(blank);
//       }

//       const cells = {};
//       for (let d = 1; d <= daysInMonth; d++) {
//         const dateObj = new Date(current.getFullYear(), current.getMonth(), d);
//         const el = document.createElement("button");
//         el.className = "cell";
//         el.textContent = String(d);
//         el.dataset.date = isoLocal(dateObj);

//         const todayMidnight = new Date(today.getFullYear(), today.getMonth(), today.getDate());
//         const isToday = dateObj.toDateString() === today.toDateString();
//         const isPast = dateObj <= todayMidnight;

//         el.classList.toggle("today", isToday);
//         el.classList.toggle("past", isPast);
//         el.classList.toggle("future", !isPast);

//         el.addEventListener("click", () => selectDate(dateObj));
//         grid.appendChild(el);
//         cells[el.dataset.date] = el;
//       }

//       // mark days with topics
//       fetch(`/api/calendar/?year=${current.getFullYear()}&month=${current.getMonth() + 1}`)
//         .then(r => r.json())
//         .then(data => {
//           Object.entries(data.days || {}).forEach(([dayStr, count]) => {
//             const d = parseInt(dayStr, 10);
//             const key = isoLocal(new Date(current.getFullYear(), current.getMonth(), d));
//             const cell = cells[key];
//             if (!cell) return;
//             const dot = document.createElement("span");
//             dot.className = "topic-dot";
//             dot.title = `${count} topic${count > 1 ? "s" : ""}`;
//             cell.appendChild(dot);
//           });
//         });

//       // auto-select
//       if (current.getMonth() === today.getMonth() && current.getFullYear() === today.getFullYear()) {
//         selectDate(today);
//       } else {
//         const firstUnlocked = new Date(current.getFullYear(), current.getMonth(), 1);
//         if (firstUnlocked <= today) selectDate(firstUnlocked);
//         else {
//           dateDisplay.textContent = `${monthName.textContent} ${current.getFullYear()} (locked)`;
//           subjectsContainer.innerHTML =
//             `<div class="empty locked">This month is in the future. Subjects will unlock automatically when the day arrives.</div>`;
//         }
//       }
//     }

//     function isoLocal(d) {
//       const y = d.getFullYear();
//       const m = String(d.getMonth() + 1).padStart(2, "0");
//       const da = String(d.getDate()).padStart(2, "0");
//       return `${y}-${m}-${da}`;
//     }

//     // Load schedule for selected date & class
//     async function selectDate(d) {
//       const label = d.toLocaleDateString(undefined, { weekday:"long", year:"numeric", month:"long", day:"numeric" });
//       dateDisplay.textContent = label;

//       selectedDateISO = isoLocal(d);
//       window.__pqSelectedDateISO = selectedDateISO; // expose to modal

//       subjectsContainer.innerHTML = `<div class="empty">Loading...</div>`;
//       try {
//         const resp = await fetch(`/api/schedule/${selectedClassId}/?date=${selectedDateISO}`);
//         const data = await resp.json();
//         renderSchedule(data);

//         // after render, update all Pop Quiz buttons to Completed/Pending
//         await loadQuizStatus(selectedDateISO);
//       } catch (e) {
//         subjectsContainer.innerHTML = `<div class="empty">Failed to load.</div>`;
//       }
//     }

//     // Render subjects and topics
//     function renderSchedule(data) {
//       const { locked, subjects } = data || {};
//       const container = document.getElementById("subjectsContainer");
//       container.innerHTML = "";

//       (subjects || []).forEach(s => {
//         const card = subjectTpl.content.cloneNode(true);
//         card.querySelector(".subject-name").textContent = s.name;

//         const list = card.querySelector(".topic-list");

//         if (locked) {
//           list.innerHTML = `<div class="empty locked">Selected date is in the future. Topics will unlock on that day.</div>`;
//         } else if (!s.topics || s.topics.length === 0) {
//           list.innerHTML = `<div class="empty">No topics scheduled for ${s.name}.</div>`;
//         } else {
//           s.topics.forEach(t => {
//             const row = topicTpl.content.cloneNode(true);
//             row.querySelector(".topic-chip").textContent = t.title || "";

//             // Chapter info for display
//             if (t.chapter_name) {
//               const chapterInfo = document.createElement("span");
//               chapterInfo.className = "chapter-info";
//               chapterInfo.textContent = t.chapter_name;
//               row.querySelector(".topic-chip").after(chapterInfo);
//             }

//             // Buttons
//             const overviewBtn = row.querySelector(".overview");
//             const deepBtn = row.querySelector(".deep-dive");
//             const quizBtn = row.querySelector(".pop-quiz");

//             // Overview placeholder
//             overviewBtn.onclick = () => alert("Overview not available yet");

//             // Deep Dive navigates to topic inside chapter
//             if (t.deep_dive_url) {
//               deepBtn.onclick = () => {
//                 window.location.href = t.deep_dive_url;
//               };
//               deepBtn.disabled = false;
//             } else {
//               deepBtn.disabled = true;
//             }

//             // SAFE extraction of subject/topic ids:
//             const subjectId = Number.isFinite(Number(s.subject_id ?? s.id))
//               ? Number(s.subject_id ?? s.id)
//               : null;
//             const topicId   = Number.isFinite(Number(t.topic_id ?? t.id))
//               ? Number(t.topic_id ?? t.id)
//               : null;

//             // set data-* cleanly
//             quizBtn.dataset.date = window.__pqSelectedDateISO || ""; // always set date
//             if (subjectId !== null && subjectId > 0) {
//               quizBtn.dataset.subjectId = String(subjectId);
//             } else {
//               quizBtn.removeAttribute("data-subject-id");
//             }
//             if (topicId !== null && topicId > 0) {
//               quizBtn.dataset.topicId = String(topicId);
//             } else {
//               quizBtn.removeAttribute("data-topic-id");
//             }

//             // ensure default UI state (pending look) before status refresh flips it
//             quizBtn.textContent = "Pop Quiz";
//             quizBtn.disabled = false;
//             quizBtn.classList.remove("completed");
//             quizBtn.style.pointerEvents = "";

//             // let the modal controller handle click
//             quizBtn.onclick = null;

//             list.appendChild(row);
//           });
//         }

//         container.appendChild(card);
//       });
//     }
//   }
// })();

// /* =======================
//    Pop Quiz Modal Controller
//    ======================= */
// (function(){
//   const subjectsContainer = document.getElementById('subjectsContainer');

//   // API endpoints (no Django tags in JS)
//   const API_POPQUIZ = "/api/popquiz/";
//   const API_POPQUIZ_SUBMIT = "/api/popquiz/submit/";
//   const API_STATUS = "/api/popquiz/status/";

//   // Modal elements
//   const modal     = document.getElementById('popQuizModal');
//   const closeBtn  = document.getElementById('pqCloseBtn');
//   const closeBtn2 = document.getElementById('pqCloseAfterResult');

//   const loader    = document.getElementById('pqLoader');
//   const errorBox  = document.getElementById('pqError');
//   const headerBox = document.getElementById('pqHeader');
//   const titleEl   = document.getElementById('pqTitle');
//   const dateEl    = document.getElementById('pqDate');
//   const form      = document.getElementById('pqForm');
//   const qWrap     = document.getElementById('pqQuestions');
//   const resultBox = document.getElementById('pqResult');
//   const scoreEl   = document.getElementById('pqScore');
//   const reviewEl  = document.getElementById('pqReview');

//   let currentSessionId = null;

//   function getCookie(name){
//     const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
//     return m ? decodeURIComponent(m[2]) : null;
//   }
//   function showModal(){ modal.classList.add('show'); modal.setAttribute('aria-hidden','false'); document.body.style.overflow='hidden'; }
//   function hideModal(){ modal.classList.remove('show'); modal.setAttribute('aria-hidden','true'); document.body.style.overflow='auto'; }
//   function resetView(){
//     loader.style.display = 'none';
//     errorBox.style.display = 'none';
//     headerBox.style.display = 'none';
//     form.style.display = 'none';
//     resultBox.style.display = 'none';
//     qWrap.innerHTML = '';
//     titleEl.textContent = '';
//     dateEl.textContent = '';
//   }

//   async function fetchQuiz(dateStr, subjectId){
//     resetView();
//     loader.style.display = 'block';
//     try{
//       const url = new URL(API_POPQUIZ, window.location.origin);
//       if (dateStr) url.searchParams.set('date', dateStr);

//       // Only send subject_id if it’s a positive integer
//       const sidNum = Number(subjectId);
//       if (Number.isFinite(sidNum) && sidNum > 0) {
//         url.searchParams.set('subject_id', String(sidNum));
//       }

//       const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
//       const data = await res.json();
//       if(!res.ok) throw new Error(data.detail || 'Failed to load quiz.');

//       // Header
//       currentSessionId  = data.session.id;
//       titleEl.textContent = data.session.title;
//       dateEl.textContent  = data.session.date;
//       headerBox.style.display = 'block';

//       // Questions
//       qWrap.innerHTML = data.questions.map(q => {
//         const opts = q.options.map(o => `
//           <label class="pq-option">
//             <input type="radio" name="q_${q.id}" value="${o.id}" style="margin-right:.5rem;">
//             ${o.text}
//           </label>
//         `).join('');
//         return `
//           <div class="pq-question" data-qid="${q.id}">
//             <div style="font-weight:600; margin-bottom:.35rem;">Q${q.sort_order}. ${q.text}</div>
//             ${opts}
//           </div>
//         `;
//       }).join('');

//       form.style.display = 'block';
//       loader.style.display = 'none';
//     }catch(err){
//       loader.style.display = 'none';
//       errorBox.textContent = err.message;
//       errorBox.style.display = 'block';
//     }
//   }

//   // Open on click of any .pop-quiz button inside subjects container
//   subjectsContainer.addEventListener('click', async (e) => {
//     const btn = e.target.closest('.pop-quiz');
//     if (!btn) return;

//     const dateStr   = btn.getAttribute('data-date');        // e.g. "2025-10-04"
//     const subjectId = btn.getAttribute('data-subject-id');  // e.g. "2"

//     showModal();
//     await fetchQuiz(dateStr, subjectId);
//   });

//   // Close handlers
//   if (closeBtn)  closeBtn.addEventListener('click', hideModal);
//   if (closeBtn2) closeBtn2.addEventListener('click', hideModal);
//   if (modal) {
//     modal.addEventListener('click', (e)=>{ if(e.target === modal){ hideModal(); }});
//   }

//   // Submit answers
//   if (form) {
//     form.addEventListener('submit', async (e)=>{
//       e.preventDefault();

//       const answers = [];
//       document.querySelectorAll('#pqQuestions .pq-question').forEach(q => {
//         const qid = parseInt(q.getAttribute('data-qid'), 10);
//         const checked = q.querySelector('input[type=radio]:checked');
//         if(checked){
//           answers.push({ question_id: qid, option_id: parseInt(checked.value, 10) });
//         }
//       });

//       if(!answers.length){
//         alert('Please select at least one answer.');
//         return;
//       }

//       loader.style.display = 'block';
//       form.style.display   = 'none';
//       errorBox.style.display = 'none';

//       try{
//         const res = await fetch(API_POPQUIZ_SUBMIT, {
//           method: 'POST',
//           headers: {
//             'Content-Type': 'application/json',
//             'X-CSRFToken': getCookie('csrftoken'), // cookie only (works from static JS)
//           },
//           body: JSON.stringify({ session_id: currentSessionId, answers })
//         });
//         const data = await res.json();

//         // Conflict = already attempted: show, lock, refresh status, stop
//         if (res.status === 409) {
//           loader.style.display = 'none';
//           errorBox.textContent = data.detail || 'You have already submitted this quiz.';
//           errorBox.style.display = 'block';

//           // Disable the submit button in the modal
//           const submitBtn = document.querySelector('#pqForm button[type=submit]');
//           if (submitBtn) submitBtn.setAttribute('disabled','true');

//           // Flip visible buttons to completed
//           if (window.__pqSelectedDateISO) {
//             await window.__loadQuizStatus(window.__pqSelectedDateISO);
//           }
//           return;
//         }

//         if(!res.ok) throw new Error(data.detail || 'Submit failed.');

//         loader.style.display = 'none';
//         resultBox.style.display = 'block';

//         scoreEl.innerHTML = `Score: <strong>${data.correct}/${data.total}</strong> (${data.score_percent}%)`;

//         reviewEl.innerHTML = (data.results || []).map(r => `
//           <div style="border:1px solid #1f2937; border-radius:8px; padding:.75rem; margin:.5rem 0;">
//             <div style="font-weight:600; margin-bottom:.3rem;">Q${r.sort_order}. ${r.question}</div>
//             <div style="margin:.25rem 0;">
//               <span class="${r.is_correct ? 'tag-ok' : 'tag-bad'}">
//                 ${r.is_correct ? '✔ Correct' : '✖ Incorrect'}
//               </span>
//             </div>
//             <div class="pq-meta">Your answer: ${r.chosen_text || '<em>not answered</em>'}</div>
//             <div class="pq-meta">Right answer: <strong>${r.correct_text}</strong></div>
//             ${r.explanation ? `<div style="opacity:.85; margin-top:.35rem;">💡 ${r.explanation}</div>` : ''}
//           </div>
//         `).join('');

//         // Lock the submit button now
//         const submitBtn = document.querySelector('#pqForm button[type=submit]');
//         if (submitBtn) submitBtn.setAttribute('disabled','true');

//         // Also show a small lock note
//         const lockedNote = document.createElement('div');
//         lockedNote.className = 'pq-meta';
//         lockedNote.style.marginTop = '8px';
//         lockedNote.textContent = 'This quiz is locked. You cannot resubmit.';
//         document.getElementById('pqResult').prepend(lockedNote);

//         // Refresh the list’s buttons so they turn into ✓ Completed
//         if (window.__pqSelectedDateISO) {
//           await window.__loadQuizStatus(window.__pqSelectedDateISO);
//         }

//       }catch(err){
//         loader.style.display = 'none';
//         form.style.display   = 'block';
//         errorBox.textContent = err.message;
//         errorBox.style.display = 'block';
//       }
//     });
//   }
// })();
























// (function () {
//   "use strict";

//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", init);
//   } else {
//     init();
//   }

//   function init() {
//     const grid = document.getElementById("calendarGrid");
//     const prevBtn = document.getElementById("prevMonth");
//     const nextBtn = document.getElementById("nextMonth");
//     const monthName = document.getElementById("monthName");
//     const yearNum = document.getElementById("yearNum");
//     const dayCounter = document.getElementById("dayCounter");
//     const dateDisplay = document.getElementById("dateDisplay");
//     const subjectsContainer = document.getElementById("subjectsContainer");
//     const subjectTpl = document.getElementById("subjectCardTpl");
//     const topicTpl = document.getElementById("topicRowTpl");

//     const today = new Date();
//     let current = new Date(today.getFullYear(), today.getMonth(), 1);

//     // Default selected class
//     let selectedClassId = 1;  // 1 = Class 11, 2 = Class 12

//     // Track currently selected date (ISO)
//     let selectedDateISO = null;

//     // Class selector buttons
//     document.querySelectorAll(".class-btn").forEach(btn => {
//       btn.addEventListener("click", () => {
//         selectedClassId = btn.dataset.class;
//         renderCalendar();  // refresh calendar and schedule for selected class
//       });
//     });

//     prevBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() - 1);
//       renderCalendar();
//     });
//     nextBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() + 1);
//       renderCalendar();
//     });

//     renderCalendar();

//     // Calendar rendering
//     function renderCalendar() {
//       monthName.textContent = current.toLocaleString("default", { month: "long" });
//       yearNum.textContent = current.getFullYear().toString();
//       dayCounter.textContent = `Day ${today.getDate()}`;

//       grid.innerHTML = "";
//       const firstDay = new Date(current.getFullYear(), current.getMonth(), 1);
//       const startDay = firstDay.getDay();
//       const daysInMonth = new Date(current.getFullYear(), current.getMonth() + 1, 0).getDate();

//       // Weekday headers
//       ["S","M","T","W","T","F","S"].forEach(h => {
//         const el = document.createElement("div");
//         el.className = "cell";
//         el.style.fontWeight = "700";
//         el.style.opacity = ".7";
//         el.textContent = h;
//         el.setAttribute("aria-hidden", "true");
//         grid.appendChild(el);
//       });

//       // Leading blanks
//       for (let i = 0; i < startDay; i++) {
//         const blank = document.createElement("div");
//         blank.className = "cell";
//         blank.setAttribute("aria-hidden", "true");
//         grid.appendChild(blank);
//       }

//       const cells = {};
//       for (let d = 1; d <= daysInMonth; d++) {
//         const dateObj = new Date(current.getFullYear(), current.getMonth(), d);
//         const el = document.createElement("button");
//         el.className = "cell";
//         el.textContent = String(d);
//         el.dataset.date = isoLocal(dateObj);

//         const todayMidnight = new Date(today.getFullYear(), today.getMonth(), today.getDate());
//         const isToday = dateObj.toDateString() === today.toDateString();
//         const isPast = dateObj <= todayMidnight;

//         el.classList.toggle("today", isToday);
//         el.classList.toggle("past", isPast);
//         el.classList.toggle("future", !isPast);

//         el.addEventListener("click", () => selectDate(dateObj));
//         grid.appendChild(el);
//         cells[el.dataset.date] = el;
//       }

//       // mark days with topics
//       fetch(`/api/calendar/?year=${current.getFullYear()}&month=${current.getMonth() + 1}`)
//         .then(r => r.json())
//         .then(data => {
//           Object.entries(data.days || {}).forEach(([dayStr, count]) => {
//             const d = parseInt(dayStr, 10);
//             const key = isoLocal(new Date(current.getFullYear(), current.getMonth(), d));
//             const cell = cells[key];
//             if (!cell) return;
//             const dot = document.createElement("span");
//             dot.className = "topic-dot";
//             dot.title = `${count} topic${count > 1 ? "s" : ""}`;
//             cell.appendChild(dot);
//           });
//         });

//       // auto-select
//       if (current.getMonth() === today.getMonth() && current.getFullYear() === today.getFullYear()) {
//         selectDate(today);
//       } else {
//         const firstUnlocked = new Date(current.getFullYear(), current.getMonth(), 1);
//         if (firstUnlocked <= today) selectDate(firstUnlocked);
//         else {
//           dateDisplay.textContent = `${monthName.textContent} ${current.getFullYear()} (locked)`;
//           subjectsContainer.innerHTML =
//             `<div class="empty locked">This month is in the future. Subjects will unlock automatically when the day arrives.</div>`;
//         }
//       }
//     }

//     function isoLocal(d) {
//       const y = d.getFullYear();
//       const m = String(d.getMonth() + 1).padStart(2, "0");
//       const da = String(d.getDate()).padStart(2, "0");
//       return `${y}-${m}-${da}`;
//     }

//     // Load schedule for selected date & class
//     async function selectDate(d) {
//       const label = d.toLocaleDateString(undefined, { weekday:"long", year:"numeric", month:"long", day:"numeric" });
//       dateDisplay.textContent = label;

//       selectedDateISO = isoLocal(d);

//       subjectsContainer.innerHTML = `<div class="empty">Loading...</div>`;
//       try {
//         const resp = await fetch(`/api/schedule/${selectedClassId}/?date=${selectedDateISO}`);
//         const data = await resp.json();
//         renderSchedule(data);
//       } catch (e) {
//         subjectsContainer.innerHTML = `<div class="empty">Failed to load.</div>`;
//       }
//     }

//     // Render subjects and topics
//     function renderSchedule(data) {
//       const { locked, subjects } = data || {};
//       subjectsContainer.innerHTML = "";

//       (subjects || []).forEach(s => {
//         const card = subjectTpl.content.cloneNode(true);
//         card.querySelector(".subject-name").textContent = s.name;

//         const list = card.querySelector(".topic-list");

//         if (locked) {
//           list.innerHTML = `<div class="empty locked">Selected date is in the future. Topics will unlock on that day.</div>`;
//         } else if (!s.topics || s.topics.length === 0) {
//           list.innerHTML = `<div class="empty">No topics scheduled for ${s.name}.</div>`;
//         } else {
//           s.topics.forEach(t => {
//             const row = topicTpl.content.cloneNode(true);
//             row.querySelector(".topic-chip").textContent = t.title || "";

//             // Chapter info for display
//             if (t.chapter_name) {
//               const chapterInfo = document.createElement("span");
//               chapterInfo.className = "chapter-info";
//               chapterInfo.textContent = t.chapter_name;
//               row.querySelector(".topic-chip").after(chapterInfo);
//             }

//             // Buttons
//             const overviewBtn = row.querySelector(".overview");
//             const deepBtn = row.querySelector(".deep-dive");
//             const quizBtn = row.querySelector(".pop-quiz");

//             // Overview placeholder
//             overviewBtn.onclick = () => alert("Overview not available yet");

//             // Deep Dive navigates to topic inside chapter
//             if (t.deep_dive_url) {
//               deepBtn.onclick = () => {
//                 window.location.href = t.deep_dive_url;
//               };
//               deepBtn.disabled = false;
//             } else {
//               deepBtn.disabled = true;
//             }

//             // ───────────────────────────────────────────────
//             // SAFE extraction of subject/topic ids:
//             const subjectId = Number.isFinite(Number(s.subject_id ?? s.id))
//               ? Number(s.subject_id ?? s.id)
//               : null;
//             const topicId   = Number.isFinite(Number(t.topic_id ?? t.id))
//               ? Number(t.topic_id ?? t.id)
//               : null;

//             // set data-* cleanly
//             quizBtn.dataset.date = selectedDateISO || ""; // always set date

//             if (subjectId !== null && subjectId > 0) {
//               quizBtn.dataset.subjectId = String(subjectId);
//             } else {
//               quizBtn.removeAttribute("data-subject-id");
//             }
//             if (topicId !== null && topicId > 0) {
//               quizBtn.dataset.topicId = String(topicId);
//             } else {
//               quizBtn.removeAttribute("data-topic-id");
//             }

//             // optional debug so you can see what’s on the button
//             console.debug("PopQuiz dataset →", {
//               date: quizBtn.dataset.date,
//               subjectId: quizBtn.dataset.subjectId,
//               topicId: quizBtn.dataset.topicId
//             });

//             // don’t overwrite with placeholder; modal controller will handle click
//             quizBtn.onclick = null;
//             // ───────────────────────────────────────────────

//             list.appendChild(row);
//           });
//         }

//         subjectsContainer.appendChild(card);
//       });
//     }
//   }
// })();

// /* =======================
//    Pop Quiz Modal Controller
//    ======================= */
// (function(){
//   const subjectsContainer = document.getElementById('subjectsContainer');

//   // API endpoints (no Django tags in JS)
//   const API_POPQUIZ = "/api/popquiz/";
//   const API_POPQUIZ_SUBMIT = "/api/popquiz/submit/";

//   // Modal elements
//   const modal     = document.getElementById('popQuizModal');
//   const closeBtn  = document.getElementById('pqCloseBtn');
//   const closeBtn2 = document.getElementById('pqCloseAfterResult');

//   const loader    = document.getElementById('pqLoader');
//   const errorBox  = document.getElementById('pqError');
//   const headerBox = document.getElementById('pqHeader');
//   const titleEl   = document.getElementById('pqTitle');
//   const dateEl    = document.getElementById('pqDate');
//   const form      = document.getElementById('pqForm');
//   const qWrap     = document.getElementById('pqQuestions');
//   const resultBox = document.getElementById('pqResult');
//   const scoreEl   = document.getElementById('pqScore');
//   const reviewEl  = document.getElementById('pqReview');

//   let currentSessionId = null;

//   function getCookie(name){
//     const m = document.cookie.match(new RegExp('(^|;)\\s*'+name+'=([^;]+)'));
//     return m ? decodeURIComponent(m[2]) : null;
//   }
//   function showModal(){ modal.classList.add('show'); modal.setAttribute('aria-hidden','false'); document.body.style.overflow='hidden'; }
//   function hideModal(){ modal.classList.remove('show'); modal.setAttribute('aria-hidden','true'); document.body.style.overflow='auto'; }
//   function resetView(){
//     loader.style.display = 'none';
//     errorBox.style.display = 'none';
//     headerBox.style.display = 'none';
//     form.style.display = 'none';
//     resultBox.style.display = 'none';
//     qWrap.innerHTML = '';
//     titleEl.textContent = '';
//     dateEl.textContent = '';
//   }

//   async function fetchQuiz(dateStr, subjectId){
//     resetView();
//     loader.style.display = 'block';
//     try{
//       const url = new URL(API_POPQUIZ, window.location.origin);
//       if (dateStr) url.searchParams.set('date', dateStr);

//       // Only send subject_id if it’s a positive integer
//       const sidNum = Number(subjectId);
//       if (Number.isFinite(sidNum) && sidNum > 0) {
//         url.searchParams.set('subject_id', String(sidNum));
//       }

//       const res = await fetch(url.toString(), { headers: { 'Accept': 'application/json' }});
//       const data = await res.json();
//       if(!res.ok) throw new Error(data.detail || 'Failed to load quiz.');

//       // Header
//       currentSessionId  = data.session.id;
//       titleEl.textContent = data.session.title;
//       dateEl.textContent  = data.session.date;
//       headerBox.style.display = 'block';

//       // Questions
//       qWrap.innerHTML = data.questions.map(q => {
//         const opts = q.options.map(o => `
//           <label class="pq-option">
//             <input type="radio" name="q_${q.id}" value="${o.id}" style="margin-right:.5rem;">
//             ${o.text}
//           </label>
//         `).join('');
//         return `
//           <div class="pq-question" data-qid="${q.id}">
//             <div style="font-weight:600; margin-bottom:.35rem;">Q${q.sort_order}. ${q.text}</div>
//             ${opts}
//           </div>
//         `;
//       }).join('');

//       form.style.display = 'block';
//       loader.style.display = 'none';
//     }catch(err){
//       loader.style.display = 'none';
//       errorBox.textContent = err.message;
//       errorBox.style.display = 'block';
//     }
//   }

//   // Open on click of any .pop-quiz button inside subjects container
//   subjectsContainer.addEventListener('click', (e) => {
//     const btn = e.target.closest('.pop-quiz');
//     if (!btn) return;

//     const dateStr   = btn.getAttribute('data-date');        // e.g. "2025-10-04"
//     const subjectId = btn.getAttribute('data-subject-id');  // e.g. "2"

//     showModal();
//     fetchQuiz(dateStr, subjectId);
//   });

//   // Close handlers
//   if (closeBtn)  closeBtn.addEventListener('click', hideModal);
//   if (closeBtn2) closeBtn2.addEventListener('click', hideModal);
//   if (modal) {
//     modal.addEventListener('click', (e)=>{ if(e.target === modal){ hideModal(); }});
//   }

//   // Submit answers
//   if (form) {
//     form.addEventListener('submit', async (e)=>{
//       e.preventDefault();

//       const answers = [];
//       document.querySelectorAll('#pqQuestions .pq-question').forEach(q => {
//         const qid = parseInt(q.getAttribute('data-qid'), 10);
//         const checked = q.querySelector('input[type=radio]:checked');
//         if(checked){
//           answers.push({ question_id: qid, option_id: parseInt(checked.value, 10) });
//         }
//       });

//       if(!answers.length){
//         alert('Please select at least one answer.');
//         return;
//       }

//       loader.style.display = 'block';
//       form.style.display   = 'none';
//       errorBox.style.display = 'none';

//       try{
//         const res = await fetch(API_POPQUIZ_SUBMIT, {
//           method: 'POST',
//           headers: {
//             'Content-Type': 'application/json',
//             'X-CSRFToken': getCookie('csrftoken'), // cookie only (works from static JS)
//           },
//           body: JSON.stringify({ session_id: currentSessionId, answers })
//         });
//         const data = await res.json();

//         if(!res.ok) throw new Error(data.detail || 'Submit failed.');

//         loader.style.display = 'none';
//         resultBox.style.display = 'block';

//         scoreEl.innerHTML = `Score: <strong>${data.correct}/${data.total}</strong> (${data.score_percent}%)`;

//         reviewEl.innerHTML = data.results.map(r => `
//           <div style="border:1px solid #1f2937; border-radius:8px; padding:.75rem; margin:.5rem 0;">
//             <div style="font-weight:600; margin-bottom:.3rem;">Q${r.sort_order}. ${r.question}</div>
//             <div style="margin:.25rem 0;">
//               <span class="${r.is_correct ? 'tag-ok' : 'tag-bad'}">
//                 ${r.is_correct ? '✔ Correct' : '✖ Incorrect'}
//               </span>
//             </div>
//             <div class="pq-meta">Your answer: ${r.chosen_text || '<em>not answered</em>'}</div>
//             <div class="pq-meta">Right answer: <strong>${r.correct_text}</strong></div>
//             ${r.explanation ? `<div style="opacity:.85; margin-top:.35rem;">💡 ${r.explanation}</div>` : ''}
//           </div>
//         `).join('');

//       }catch(err){
//         loader.style.display = 'none';
//         form.style.display   = 'block';
//         errorBox.textContent = err.message;
//         errorBox.style.display = 'block';
//       }
//     });
//   }
// })();


















































// (function () {
//   "use strict";

//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", init);
//   } else {
//     init();
//   }

//   function init() {
//     const grid = document.getElementById("calendarGrid");
//     const prevBtn = document.getElementById("prevMonth");
//     const nextBtn = document.getElementById("nextMonth");
//     const monthName = document.getElementById("monthName");
//     const yearNum = document.getElementById("yearNum");
//     const dayCounter = document.getElementById("dayCounter");
//     const dateDisplay = document.getElementById("dateDisplay");
//     const subjectsContainer = document.getElementById("subjectsContainer");
//     const subjectTpl = document.getElementById("subjectCardTpl");
//     const topicTpl = document.getElementById("topicRowTpl");

//     const today = new Date();
//     let current = new Date(today.getFullYear(), today.getMonth(), 1);

//     // Default selected class
//     let selectedClassId = 1;  // 1 = Class 11, 2 = Class 12

//     // -----------------------
//     // Class selector buttons
//     // -----------------------
//     document.querySelectorAll(".class-btn").forEach(btn => {
//       btn.addEventListener("click", () => {
//         selectedClassId = btn.dataset.class;
//         renderCalendar();  // refresh calendar and schedule for selected class
//       });
//     });

//     prevBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() - 1);
//       renderCalendar();
//     });
//     nextBtn.addEventListener("click", () => {
//       current.setMonth(current.getMonth() + 1);
//       renderCalendar();
//     });

//     renderCalendar();

//     // -----------------------
//     // Calendar rendering
//     // -----------------------
//     function renderCalendar() {
//       monthName.textContent = current.toLocaleString("default", { month: "long" });
//       yearNum.textContent = current.getFullYear().toString();
//       dayCounter.textContent = `Day ${today.getDate()}`;

//       grid.innerHTML = "";
//       const firstDay = new Date(current.getFullYear(), current.getMonth(), 1);
//       const startDay = firstDay.getDay();
//       const daysInMonth = new Date(current.getFullYear(), current.getMonth() + 1, 0).getDate();

//       // Weekday headers
//       ["S","M","T","W","T","F","S"].forEach(h => {
//         const el = document.createElement("div");
//         el.className = "cell";
//         el.style.fontWeight = "700";
//         el.style.opacity = ".7";
//         el.textContent = h;
//         el.setAttribute("aria-hidden", "true");
//         grid.appendChild(el);
//       });

//       // Leading blanks
//       for (let i = 0; i < startDay; i++) {
//         const blank = document.createElement("div");
//         blank.className = "cell";
//         blank.setAttribute("aria-hidden", "true");
//         grid.appendChild(blank);
//       }

//       const cells = {};
//       for (let d = 1; d <= daysInMonth; d++) {
//         const dateObj = new Date(current.getFullYear(), current.getMonth(), d);
//         const el = document.createElement("button");
//         el.className = "cell";
//         el.textContent = String(d);
//         el.dataset.date = isoLocal(dateObj);

//         const todayMidnight = new Date(today.getFullYear(), today.getMonth(), today.getDate());
//         const isToday = dateObj.toDateString() === today.toDateString();
//         const isPast = dateObj <= todayMidnight;

//         el.classList.toggle("today", isToday);
//         el.classList.toggle("past", isPast);
//         el.classList.toggle("future", !isPast);

//         el.addEventListener("click", () => selectDate(dateObj));
//         grid.appendChild(el);
//         cells[el.dataset.date] = el;
//       }

//       // mark days with topics
//       fetch(`/api/calendar/?year=${current.getFullYear()}&month=${current.getMonth() + 1}`)
//         .then(r => r.json())
//         .then(data => {
//           Object.entries(data.days || {}).forEach(([dayStr, count]) => {
//             const d = parseInt(dayStr, 10);
//             const key = isoLocal(new Date(current.getFullYear(), current.getMonth(), d));
//             const cell = cells[key];
//             if (!cell) return;
//             const dot = document.createElement("span");
//             dot.className = "topic-dot";
//             dot.title = `${count} topic${count > 1 ? "s" : ""}`;
//             cell.appendChild(dot);
//           });
//         });

//       // auto-select
//       if (current.getMonth() === today.getMonth() && current.getFullYear() === today.getFullYear()) {
//         selectDate(today);
//       } else {
//         const firstUnlocked = new Date(current.getFullYear(), current.getMonth(), 1);
//         if (firstUnlocked <= today) selectDate(firstUnlocked);
//         else {
//           dateDisplay.textContent = `${monthName.textContent} ${current.getFullYear()} (locked)`;
//           subjectsContainer.innerHTML =
//             `<div class="empty locked">This month is in the future. Subjects will unlock automatically when the day arrives.</div>`;
//         }
//       }
//     }

//     function isoLocal(d) {
//       const y = d.getFullYear();
//       const m = String(d.getMonth() + 1).padStart(2, "0");
//       const da = String(d.getDate()).padStart(2, "0");
//       return `${y}-${m}-${da}`;
//     }

//     // -----------------------
//     // Load schedule for selected date & class
//     // -----------------------
//     async function selectDate(d) {
//       const label = d.toLocaleDateString(undefined, { weekday:"long", year:"numeric", month:"long", day:"numeric" });
//       dateDisplay.textContent = label;

//       subjectsContainer.innerHTML = `<div class="empty">Loading...</div>`;
//       try {
//         const resp = await fetch(`/api/schedule/${selectedClassId}/?date=${isoLocal(d)}`);
//         const data = await resp.json();
//         renderSchedule(data);
//       } catch (e) {
//         subjectsContainer.innerHTML = `<div class="empty">Failed to load.</div>`;
//       }
//     }

//     // -----------------------
//     // Render subjects and topics
//     // -----------------------
//     function renderSchedule(data) {
//       const { locked, subjects } = data || {};
//       subjectsContainer.innerHTML = "";

//       (subjects || []).forEach(s => {
//         const card = subjectTpl.content.cloneNode(true);
//         card.querySelector(".subject-name").textContent = s.name;

//         const list = card.querySelector(".topic-list");

//         if (locked) {
//           list.innerHTML = `<div class="empty locked">Selected date is in the future. Topics will unlock on that day.</div>`;
//         } else if (!s.topics || s.topics.length === 0) {
//           list.innerHTML = `<div class="empty">No topics scheduled for ${s.name}.</div>`;
//         } else {
//           s.topics.forEach(t => {
//             const row = topicTpl.content.cloneNode(true);
//             row.querySelector(".topic-chip").textContent = t.title || "";

//             // Chapter info for display
//             if (t.chapter_name) {
//               const chapterInfo = document.createElement("span");
//               chapterInfo.className = "chapter-info";
//               chapterInfo.textContent = t.chapter_name;
//               row.querySelector(".topic-chip").after(chapterInfo);
//             }

//             // Buttons
//             const overviewBtn = row.querySelector(".overview");
//             const deepBtn = row.querySelector(".deep-dive");
//             const quizBtn = row.querySelector(".pop-quiz");

//             // Overview placeholder
//             overviewBtn.onclick = () => alert("Overview not available yet");

//             // ✅ Deep Dive navigates to topic inside chapter
//             if (t.deep_dive_url) {
//               deepBtn.onclick = () => {
//                 window.location.href = t.deep_dive_url;
//               };
//               deepBtn.disabled = false;
//             } else {
//               deepBtn.disabled = true;
//             }

//             // Pop Quiz placeholder
//             quizBtn.onclick = () => alert("Pop Quiz not available yet");

//             list.appendChild(row);
//           });
//         }

//         subjectsContainer.appendChild(card);
//       });
//     }
//   }
// })();





































