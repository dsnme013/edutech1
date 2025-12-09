(function(){
  "use strict";

  const root = document.getElementById("studentsRoot");
  const list = document.getElementById("studentsList");
  const assignmentId = root?.dataset?.assignmentId;
  const API = (aid) => `/assignments/api/teacher/grade/assignment/${aid}/submissions/`;
  const NEXT_BASE = "/teacher/grade-assignments/submission";

  async function loadStudents(){
    if(!assignmentId){
      list.innerHTML = `<div class="hint">Missing assignment id.</div>`;
      return;
    }
    try{
      const res = await fetch(API(assignmentId), {headers:{Accept:"application/json"}});
      const data = await res.json();
      if(!res.ok){
        list.innerHTML = `<div class="hint">Failed to load: ${data.detail || res.status}</div>`;
        return;
      }
      const items = data || [];
      if(!items.length){
        list.innerHTML = `<div class="hint">No submissions yet.</div>`;
        return;
      }
      list.innerHTML = "";
      items.forEach(s=>{
        const div = document.createElement("div");
        div.className = "item";
        const badgeClass = s.status === "graded" ? "ok" : "warn";
        const badgeText = s.status === "graded" ? "Graded" : "Submitted";
        div.innerHTML = `
          <div>
            <div class="title">
              ${s.student_name}
              <span class="badge ${badgeClass}">${badgeText}</span>
            </div>
            <div class="meta">
              Total score: ${s.total_score != null ? s.total_score : "—"}
            </div>
          </div>
          <button class="btn">Open</button>
        `;
        div.querySelector("button").addEventListener("click", ()=>{
          const url = `${NEXT_BASE}/${s.submission_id}/`;
          window.location.href = url;
        });
        list.appendChild(div);
      });
    }catch(e){
      list.innerHTML = `<div class="hint">Network error loading submissions.</div>`;
    }
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", loadStudents);
  }else{
    loadStudents();
  }
})();
