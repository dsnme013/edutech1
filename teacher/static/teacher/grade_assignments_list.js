(function(){
  "use strict";

  const root = document.getElementById("assignmentsRoot");
  const list = document.getElementById("assignmentsList");
  const classId = root?.dataset?.classId;
  const subjectId = root?.dataset?.subjectId;

  const API = "/assignments/api/teacher/grade/assignments/";
  const NEXT_BASE = "/teacher/grade-assignments/assignment";

  async function loadAssignments(){
    if(!classId || !subjectId){
      list.innerHTML = `<div class="hint">Missing class or subject.</div>`;
      return;
    }
    try{
      const url = `${API}?class_id=${encodeURIComponent(classId)}&subject_id=${encodeURIComponent(subjectId)}`;
      const res = await fetch(url,{headers:{Accept:"application/json"}});
      const data = await res.json();
      if(!res.ok){
        list.innerHTML = `<div class="hint">Failed to load: ${data.detail || res.status}</div>`;
        return;
      }
      const items = data || [];
      if(!items.length){
        list.innerHTML = `<div class="hint">No assignments for this class & subject.</div>`;
        return;
      }
      list.innerHTML = "";
      items.forEach(a=>{
        const div = document.createElement("div");
        div.className = "item";
        div.innerHTML = `
          <div>
            <div class="title">${a.title}</div>
            <div class="meta">Submitted: ${a.submitted_count} · Graded: ${a.graded_count}</div>
          </div>
          <button class="btn">Open</button>
        `;
        const btn = div.querySelector("button");
        btn.addEventListener("click", ()=>{
          const url = `${NEXT_BASE}/${a.id}/students/`;
          window.location.href = url;
        });
        list.appendChild(div);
      });
    }catch(e){
      list.innerHTML = `<div class="hint">Network error loading assignments.</div>`;
    }
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", loadAssignments);
  }else{
    loadAssignments();
  }
})();
