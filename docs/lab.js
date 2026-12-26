"use strict";
const $ = id => document.getElementById(id);
const names = {fixed:"Fixed light", varied:"Varied light", color:"Color rule", truth:"True position"};
const keys = {studio:"Studio", side:"Side light", ice:"Cool light", glare:"Glare"};
let mode = "fixed", key = "side", index = 10;
const trials = new Map();
const one = n => Number(n).toFixed(1).replace(/^-0\.0$/, "0.0");
const mm = n => one(n) + " mm";
const marker = x => "translate(" + (192 + Number(x) * 96 / Math.tan(Math.PI/8) / 397) + " 0)";
const pressed = (e, v) => e.setAttribute("aria-pressed", String(v));

function select(light, pose, method) {
  key = light; index = Number(pose); mode = method;
  const row = trials.get([key,index,mode].join(","));
  $("input").src = "frames/"+key+"-"+String(index).padStart(2,"0")+".png";
  $("input").alt = keys[key]+" at a true handle position of "+mm(row.x_mm);
  $("truth").setAttribute("transform",marker(row.x_mm));
  $("aim").setAttribute("transform",marker(row.estimate_mm));
  $("position").value = index;
  $("index").textContent = String(index+1).padStart(2,"0")+" / 32";
  $("realX").textContent = mm(row.x_mm);
  $("estX").textContent = mm(row.estimate_mm);
  $("estName").textContent = mode==="truth"?"Control":names[mode];
  for(const e of document.querySelectorAll("[data-light]")) pressed(e,e.dataset.light===key);
  for(const e of document.querySelectorAll("[data-example]")) pressed(e,e.dataset.example===key+","+index);
  for(const e of $("methods").children){
    const r = trials.get([key,index,e.dataset.method].join(","));
    e.children[1].textContent = mm(r.error_mm);
    e.children[2].textContent = +r.ok?"Pass":"Miss";
    e.children[2].className = +r.ok?"pass":"miss";
    pressed(e,e.dataset.method===mode);
  }
  $("measurement").textContent = mm(row.open_mm)+" opened · "+row.contact_ms+" ms on both pads";
  const direction = +row.estimate_mm > +row.x_mm ? "right" : "left";
  const note = mode==="truth"?"The controller receives the true position. This checks whether it can complete the motion.":(
    +row.ok?"The gripper met both requirements. "+(+row.error_mm<0.05?"The target was centered.":"It aimed "+mm(row.error_mm)+" "+direction+" of center."):
    +row.open_mm>=80?"The drawer opened far enough, but the pads did not maintain two-sided contact. Travel alone would have counted a success.":
    "The target was "+mm(row.error_mm)+" "+direction+" of center. Select True position to check the controller on the same input.");
  $("explain").textContent=note;
}
function makePlot(sum){
  const plot = $("plot");
  plot.innerHTML='<div class="row head"><span>Passes</span><span>Fixed light</span><span>Varied light</span><span>Color rule</span><span>True pos.</span></div>';
  for(const light of [...Object.keys(keys),"all"]){
    const row=document.createElement(light==="all"?"div":"button");
    row.className="row";
    row.innerHTML="<span>"+(keys[light]||"Total")+"</span>";
    for(const name of Object.keys(names)){
      const value=sum[light][name],count=value.passes+"/"+value.n;
      const color=name==="fixed"?"#cd6035":"#19726a";
      row.innerHTML+=name==="fixed"||name==="varied"?
        '<span class="bar"><i style="--c:'+color+';--w:'+value.passes/value.n*100+'%"></i><b>'+count+'</b></span>':
        "<span>"+count+"</span>";
    }
    if(light!=="all") row.onclick=()=>{select(light,index,mode);$("trials").scrollIntoView()};
    plot.append(row);
  }
}
async function start(){
  const [csv,summary] = await Promise.all(["trials.csv","summary.json"].map(u=>fetch(u)));
  if(!csv.ok||!summary.ok) throw Error("Data unavailable");
  const [head,...lines] = (await csv.text()).trim().split(/\r?\n/);
  const fields = head.split(",");
  // All columns are numeric or from the closed sets above. No quoted CSV fields.
  for(const line of lines){
    const cells = line.split(",");
    const item = Object.fromEntries(fields.map((field,i)=>[field,cells[i]]));
    trials.set([item.light,item.id,item.method].join(","),item);
  }
  if(trials.size!==512) throw Error("Incomplete trial data");
  for(const [method,title] of Object.entries(names)){
    const button = document.createElement("button");
    button.className = "cols"; button.dataset.method = method;
    button.innerHTML = "<span>"+title+"</span><span></span><span></span>";
    button.onclick = ()=>select(key,index,method);
    $("methods").append(button);
  }
  $("position").oninput = e=>select(key,e.target.value,mode);
  $("prev").onclick=()=>select(key,(index+31)%32,mode);
  $("next").onclick=()=>select(key,(index+1)%32,mode);
  for(const b of document.querySelectorAll("[data-light]")) b.onclick=()=>select(b.dataset.light,index,mode);
  for(const b of document.querySelectorAll("[data-example]")) b.onclick=()=>{
    const [l,i]=b.dataset.example.split(",");
    select(l,i,l==="side"?"fixed":"varied");
  };
  makePlot(await summary.json());
  select(key,index,mode);
  $("notice").hidden = true;
  $("lab").hidden = false;
}
$("watch").onclick=e=>{
  if(typeof $("film").showModal!=="function") return;
  e.preventDefault();
  $("film").showModal();
  $("player").play().catch(()=>{});
};
$("close").onclick=()=>$("film").close();
$("film").onclose=()=>$("player").pause();
$("film").onclick=e=>{if(e.target===$("film"))$("film").close()};
start().catch(()=>{$("notice").innerHTML='Open the hosted page or <a href="trials.csv">download the trial data</a>.'});
