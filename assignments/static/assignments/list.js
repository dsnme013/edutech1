(function(){
  "use strict";

  const wrap = document.getElementById("assignmentsWrap");
  const API = "/assignments/api/"; // GET list for current student

  function fmtDate(d){
    if (!d) return "—";
    try {
      const dt = new Date(d + "T00:00:00");
      return dt.toLocaleDateString(undefined, { year:"numeric", month:"short", day:"numeric" });
    } catch { return d; }
  }

  function statusChips(a){
    // a has fields from your API: is_unlocked, is_open, is_submitted, effective_unlock_date, effective_due_date
    const chips = [];

    if (a.is_submitted) {
      chips.push(`<span class="chip ok">✔ Completed</span>`);
    } else if (a.is_open) {
      chips.push(`<span class="chip warn">Pending</span>`);
    } else if (a.is_unlocked && !a.is_open) {
      chips.push(`<span class="chip err">Closed</span>`);
    } else {
      chips.push(`<span class="chip">Locked</span>`);
    }

    chips.push(`<span class="chip">Unlock: ${fmtDate(a.effective_unlock_date)}</span>`);
    chips.push(`<span class="chip">Due: ${fmtDate(a.effective_due_date)}</span>`);
    return chips.join(" ");
  }

  function actionButtons(a){
    // Link to detail page; disable if not unlocked
    const url = `/assignments/${a.assignment_id || a.id}/`;
    const openDisabled = (!a.is_unlocked) ? 'disabled' : '';
    const label = a.is_submitted ? "View" : "Open";
    return `
      <div class="actions">
        <a class="btn" href="${url}" ${openDisabled}>${label}</a>
      </div>
    `;
  }

  async function load(){
    try {
      const res = await fetch(API, { headers: { "Accept":"application/json" }});
      const data = await res.json();

      if (!res.ok) {
        wrap.innerHTML = `<div class="empty">Failed to load assignments: ${data?.detail || res.status}</div>`;
        return;
      }

      const items = Array.isArray(data) ? data : (data.assignments || []);
      if (!items.length) {
        wrap.innerHTML = `<div class="empty">No assignments found for your class yet.</div>`;
        return;
      }

      // Sort by unlock date desc (latest first)
      items.sort((a,b) => {
        const da = a.effective_unlock_date || "";
        const db = b.effective_unlock_date || "";
        return (db > da) ? 1 : (db < da ? -1 : 0);
      });

      wrap.innerHTML = items.map(a => `
        <section class="card">
          <div class="row">
            <div>
              <div class="title">${a.title}</div>
              <div class="meta">
                Class ${a.school_class_code || ""} · ${a.subject_name || ""} · ${a.chapter_name || ""}
              </div>
              <div class="chips" style="margin-top:6px;">
                ${statusChips(a)}
              </div>
            </div>
            ${actionButtons(a)}
          </div>
        </section>
      `).join("");

    } catch (e) {
      wrap.innerHTML = `<div class="empty">Network error while loading assignments.</div>`;
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", load);
  } else {
    load();
  }
})();
























// (function(){
//   "use strict";

//   const wrap = document.getElementById("assignmentsWrap");
//   const API = "/api/assignments/"; // GET list for current student

//   function fmtDate(d){
//     if (!d) return "—";
//     try {
//       const dt = new Date(d + "T00:00:00");
//       return dt.toLocaleDateString(undefined, { year:"numeric", month:"short", day:"numeric" });
//     } catch { return d; }
//   }

//   function statusChips(a){
//     // a.has fields from student_assignments_status view result returned by API
//     // expected: is_unlocked, is_open, is_submitted, effective_unlock_date, effective_due_date
//     const chips = [];

//     if (a.is_submitted) {
//       chips.push(`<span class="chip ok">✔ Completed</span>`);
//     } else if (a.is_open) {
//       chips.push(`<span class="chip warn">Pending</span>`);
//     } else if (a.is_unlocked && !a.is_open) {
//       // unlocked but past due
//       chips.push(`<span class="chip err">Closed</span>`);
//     } else {
//       chips.push(`<span class="chip">Locked</span>`);
//     }

//     chips.push(`<span class="chip">Unlock: ${fmtDate(a.effective_unlock_date)}</span>`);
//     chips.push(`<span class="chip">Due: ${fmtDate(a.effective_due_date)}</span>`);
//     return chips.join(" ");
//   }

//   function actionButtons(a){
//     // Link to detail page always available; but we can disable if locked
//     const url = `/assignments/${a.assignment_id || a.id}/`;
//     const openDisabled = (!a.is_unlocked) ? 'disabled' : '';
//     const label = a.is_submitted ? "View" : (a.is_open ? "Open" : "Open");
//     return `
//       <div class="actions">
//         <a class="btn" href="${url}" ${openDisabled}>${label}</a>
//       </div>
//     `;
//   }

//   async function load(){
//     try {
//       const res = await fetch(API, { headers: { "Accept":"application/json" }});
//       const data = await res.json();

//       if (!res.ok) {
//         wrap.innerHTML = `<div class="empty">Failed to load assignments: ${data?.detail || res.status}</div>`;
//         return;
//       }

//       const items = Array.isArray(data) ? data : (data.assignments || []);
//       if (!items.length) {
//         wrap.innerHTML = `<div class="empty">No assignments found for your class yet.</div>`;
//         return;
//       }

//       // Sort by unlock date desc (latest first)
//       items.sort((a,b) => {
//         const da = a.effective_unlock_date || "";
//         const db = b.effective_unlock_date || "";
//         return (db > da) ? 1 : (db < da ? -1 : 0);
//       });

//       wrap.innerHTML = items.map(a => `
//         <section class="card">
//           <div class="row">
//             <div>
//               <div class="title">${a.title}</div>
//               <div class="meta">
//                 Class ${a.school_class_code || ""} · ${a.subject_name || ""} · ${a.chapter_name || ""}
//               </div>
//               <div class="chips" style="margin-top:6px;">
//                 ${statusChips(a)}
//               </div>
//             </div>
//             ${actionButtons(a)}
//           </div>
//         </section>
//       `).join("");

//     } catch (e) {
//       wrap.innerHTML = `<div class="empty">Network error while loading assignments.</div>`;
//     } 
//   }

//   if (document.readyState === "loading") {
//     document.addEventListener("DOMContentLoaded", load);
//   } else {
//     load();
//   }
// })();