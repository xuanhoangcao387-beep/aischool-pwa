const QUESTIONS = [
  {id:"VL10-01", topic:"Động học", text:"Một xe đi được 150 m trong 10 s. Tốc độ trung bình là bao nhiêu m/s?", answer:15, hint:"Dùng công thức v = s / t."},
  {id:"VL10-02", topic:"Động học", text:"Xe bắt đầu chuyển động từ trạng thái nghỉ, gia tốc 2 m/s². Sau 5 s vận tốc là bao nhiêu m/s?", answer:10, hint:"Dùng công thức v = v₀ + a.t."},
  {id:"VL10-03", topic:"Động lực học", text:"Vật khối lượng 4 kg có gia tốc 3 m/s². Hợp lực tác dụng là bao nhiêu N?", answer:12, hint:"Dùng định luật II Newton: F = m.a."}
];
const DB_NAME = "aischool-pwa", STORE = "events";
let db, installPrompt;
const $ = s => document.querySelector(s);
function say(message){$("#feedback").textContent=message;}
function openDB(){return new Promise((resolve,reject)=>{const req=indexedDB.open(DB_NAME,1);req.onupgradeneeded=()=>{const d=req.result;if(!d.objectStoreNames.contains(STORE))d.createObjectStore(STORE,{keyPath:"id"});};req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});}
function tx(mode){return db.transaction(STORE,mode).objectStore(STORE);}
function allEvents(){return new Promise((resolve,reject)=>{const r=tx("readonly").getAll();r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});}
async function refreshCount(){const rows=await allEvents();$("#pending").textContent=rows.length;}
async function render(){
  const root=$("#questions");
  root.innerHTML="";
  const student=$("#student").value.trim().toUpperCase();
  const saved=student ? await allEvents() : [];
  const latest=new Map();

  // Khôi phục đáp án mới nhất của đúng mã học sinh.
  for(const event of saved){
    if(String(event.student || "").trim().toUpperCase()!==student || !event.question_id) continue;
    const previous=latest.get(event.question_id);
    if(!previous || Date.parse(event.created_at || 0)>=Date.parse(previous.created_at || 0)){
      latest.set(event.question_id,event);
    }
  }

  for(const q of QUESTIONS){
    const card=document.createElement("article");
    card.className="question";
    const h=document.createElement("h3");
    h.textContent=`${q.id} · ${q.topic}`;
    const p=document.createElement("p");
    p.textContent=q.text;
    const line=document.createElement("div");
    line.className="answer";
    const input=document.createElement("input");
    input.inputMode="decimal";
    input.placeholder="Nhập đáp án số";
    input.setAttribute("aria-label",`Đáp án ${q.id}`);

    const previous=latest.get(q.id);
    if(previous) input.value=previous.answer ?? "";

    const btn=document.createElement("button");
    btn.className="primary";
    btn.textContent="Lưu bài làm";
    const result=document.createElement("p");
    result.className="result";

    if(previous){
      const when=previous.created_at ? new Date(previous.created_at).toLocaleString("vi-VN") : "trước đó";
      result.textContent=`Đã khôi phục bài làm lưu trên thiết bị (${when}). Bài này chưa chắc đã được đồng bộ lên máy giáo viên.`;
    }

    btn.addEventListener("click",async()=>{
      const currentStudent=$("#student").value.trim().toUpperCase();
      const raw=input.value.trim().replace(",",".");
      if(!currentStudent){
        result.textContent="Hãy nhập mã học sinh trước.";
        $("#student").focus();
        return;
      }
      if(!raw || !Number.isFinite(Number(raw))){
        result.textContent="Hãy nhập một đáp án dạng số.";
        return;
      }

      const correct=Math.abs(Number(raw)-q.answer)<0.01;
      const event={
        id:crypto.randomUUID(),
        type:"bai_lam_moi",
        student:currentStudent,
        question_id:q.id,
        answer:input.value.trim(),
        correct,
        created_at:new Date().toISOString(),
        sync_status:"local_only"
      };

      try{
        await new Promise((resolve,reject)=>{
          const request=tx("readwrite").put(event);
          request.onsuccess=resolve;
          request.onerror=()=>reject(request.error);
        });
        result.textContent=correct
          ?"Đã lưu trên thiết bị · Đáp án đúng."
          :`Đã lưu trên thiết bị · Chưa đúng. Gợi ý: ${q.hint}`;
        await refreshCount();
      }catch(error){
        result.textContent="Chưa lưu được bài làm: "+error.message;
      }
    });

    line.append(input,btn);
    card.append(h,p,line,result);
    root.append(card);
  }
}
function updateNetwork(){const online=navigator.onLine;$("#network").textContent=online?"Có kết nối mạng":"Đang ngoại tuyến";$("#network").style.background=online?"#ffffff22":"#7f1d1d66";}
$("#export").addEventListener("click",async()=>{const data=await allEvents();const blob=new Blob([JSON.stringify({format:"aischool-pwa-events-v1",exported_at:new Date().toISOString(),events:data},null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="aischool-bai-lam-ngoai-tuyen.json";a.click();URL.revokeObjectURL(url);say(`Đã xuất ${data.length} bản ghi. File này chưa tự nhập vào hệ thống Streamlit.`);});
$("#clear").addEventListener("click",async()=>{if(!confirm("Xóa toàn bộ bài làm đang lưu trên thiết bị này?"))return;await new Promise((resolve,reject)=>{const r=tx("readwrite").clear();r.onsuccess=resolve;r.onerror=()=>reject(r.error);});await refreshCount();say("Đã xóa dữ liệu trên thiết bị này.");});
$("#student").value=localStorage.getItem("aischool-student-code")||"";$("#student").addEventListener("change",async e=>{
  e.target.value=e.target.value.trim().toUpperCase();
  localStorage.setItem("aischool-student-code",e.target.value);
  if(db) await render();
});
window.addEventListener("online",updateNetwork);window.addEventListener("offline",updateNetwork);
window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();installPrompt=e;$("#install").hidden=false;});$("#install").addEventListener("click",async()=>{if(!installPrompt)return;installPrompt.prompt();await installPrompt.userChoice;installPrompt=null;$("#install").hidden=true;});
(async()=>{try{db=await openDB();await render();await refreshCount();updateNetwork();if("serviceWorker" in navigator)await navigator.serviceWorker.register("./sw.js");}catch(e){say("Không khởi tạo được bộ nhớ ngoại tuyến: "+e.message);}})();
