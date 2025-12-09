(function(){
  "use strict";

  const root = document.getElementById("pairsRoot");
  const grid = document.getElementById("pairsGrid");
  const base = root?.dataset?.nextUrlBase || "/teacher/grade-assignments/class";
  const API = "/assignments/api/teacher/grade/pairs/";

  async function loadPairs(){
    try{
      const res = await fetch(API,{headers:{Accept:"application/json"}});
      const data = await res.json();
      if(!res.ok){
        grid.innerHTML = `<div class="hint">Failed to load: ${data.detail || res.status}</div>`;
        return;
      }
      const pairs = data.pairs || [];
      if(!pairs.length){
        grid.innerHTML = `<div class="hint">No teaching assignments found.</div>`;
        return;
      }
      grid.innerHTML = "";
      pairs.forEach(p=>{
        const btn = document.createElement("button");
        btn.className = "chip";
        btn.textContent = `${p.subject_name} – Class ${p.school_class_code}`;
        btn.addEventListener("click", ()=>{
          const url = `${base}/${p.school_class_id}/subject/${p.subject_id}/`;
          window.location.href = url;
        });
        grid.appendChild(btn);
      });
    }catch(e){
      grid.innerHTML = `<div class="hint">Network error loading classes.</div>`;
    }
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", loadPairs);
  }else{
    loadPairs();
  }
})();
