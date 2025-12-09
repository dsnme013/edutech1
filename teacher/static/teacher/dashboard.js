(function(){
  "use strict";

  // const API = "/api/teacher/dashboard/";
  const API = "/teacher/api/dashboard/";

  // function openClassSubjectModal() {
  //     document.getElementById('classSubjectModal').style.display = 'block';
  //     fetchClassesAndSubjects();  // Load classes and subjects
  // }

  function fmtTime(hhmm){
    if (!hhmm) return "";
    // hh:mm:ss -> localized short time
    try{
      const d = new Date();
      const [h,m,s] = String(hhmm).split(":").map(Number);
      d.setHours(h||0, m||0, s||0, 0);
      return d.toLocaleTimeString([], {hour:"numeric", minute:"2-digit"});
    }catch(e){ return hhmm; }
  }

  function metricCard(value, label){
    return `
      <div class="metric">
        <div class="big">${value}</div>
        <div class="cap">${label}</div>
      </div>
    `;
  }

  function scheduleRow(row){
    const statusPill =
      row.status === "completed" ? `<span class="pill good">Completed</span>` :
      row.status === "ongoing"   ? `<span class="pill warn">Ongoing</span>` :
                                   `<span class="pill">Upcoming</span>`;
    return `
      <div class="row">
        <div>
          <div style="color:#93c5fd; font-weight:800;">${fmtTime(row.start_time)}</div>
        </div>
        <div>
          <div style="font-weight:800">${row.class_code} ${row.subject_name}</div>
          <div class="muted">${row.room || ""} · ${row.topic_title || "—"}</div>
          <div style="margin-top:6px">${statusPill}</div>
        </div>
      </div>
    `;
  }

  function init(){
    const metricsWrap = document.getElementById("metrics");
    const scheduleWrap = document.getElementById("schedule");
    const spotlightWrap = document.getElementById("spotlight");
    const streakLine = document.getElementById("streakLine");

    fetch(API, {headers:{Accept:"application/json"}})
      .then(r => r.json().then(data => ({ok:r.ok, data})))
      .then(({ok, data}) => {
        if (!ok) throw new Error(data?.detail || "Failed to load");

        const m = data.metrics || {};
        streakLine.textContent = (m.streak_days ? `${m.streak_days} consecutive days of excellence!` : "");

        metricsWrap.innerHTML =
          metricCard(m.active_students ?? 0, "Active Students") +
          metricCard(m.classes_today ?? 0, "Classes Today") +
          metricCard(m.assignments_to_review ?? 0, "Assignments to Review") +
          metricCard(
            (m.class_average_percent != null ? Math.round(m.class_average_percent) + "%" : "—"),
            "Class Average"
          );

        const items = data.today_schedule || [];
        scheduleWrap.innerHTML = items.length
          ? items.map(scheduleRow).join("")
          : `<div class="muted">No classes scheduled for today.</div>`;

        const s = data.spotlight || [];
        spotlightWrap.innerHTML = s.length
          ? s.map(x => `
              <div class="student">
                <div style="display:flex; align-items:center; gap:10px">
                  <div class="initial">${(x.student_name||"S").slice(0,2).toUpperCase()}</div>
                  <div>
                    <div style="font-weight:700">${x.student_name || "Student"}</div>
                    <div class="muted">Needs support</div>
                  </div>
                </div>
                <div class="pill">${x.avg_score != null ? Math.round(x.avg_score) + "%" : "—"}</div>
              </div>
            `).join("")
          : `<div class="muted">No insights yet.</div>`;
      })
      .catch(err => {
        metricsWrap.innerHTML = `<div class="muted">Failed to load dashboard.</div>`;
        scheduleWrap.innerHTML = "";
        spotlightWrap.innerHTML = "";
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
