const facilities = [
  { name:"Tribhuvan University Teaching Hospital", type:"Teaching hospital", area:"Maharajgunj", lat:27.7357, lng:85.3306, open24:true },
  { name:"Bir Hospital", type:"Government hospital", area:"Mahabouddha", lat:27.7058, lng:85.3135, open24:true },
  { name:"Norvic International Hospital", type:"Private hospital", area:"Thapathali", lat:27.6937, lng:85.3188, open24:true },
  { name:"Kathmandu Medical College", type:"Teaching hospital", area:"Sinamangal", lat:27.6965, lng:85.3495, open24:true },
  { name:"Patan Hospital", type:"Government hospital", area:"Lagankhel", lat:27.6684, lng:85.3202, open24:true },
  { name:"Grande International Hospital", type:"Private hospital", area:"Dhapasi", lat:27.7545, lng:85.3319, open24:true },
  { name:"B&B Hospital", type:"Private hospital", area:"Gwarko", lat:27.6566, lng:85.3358, open24:false },
  { name:"Nepal Mediciti Hospital", type:"Private hospital", area:"Bhainsepati", lat:27.6544, lng:85.3025, open24:true }
];
let origin = { lat:27.7172, lng:85.3240 };
const $ = id => document.getElementById(id);
const toggle = $("proxToggle"), range = $("range"), sort = $("sort");
function distanceKm(a,b) {
  const rad = x => x*Math.PI/180;
  const dLat=rad(b.lat-a.lat), dLng=rad(b.lng-a.lng);
  const h=Math.sin(dLat/2)**2+Math.cos(rad(a.lat))*Math.cos(rad(b.lat))*Math.sin(dLng/2)**2;
  return 6371*2*Math.asin(Math.sqrt(h));
}
function render() {
  const on=toggle.checked, max=Number(range.value);
  let list=facilities.map(f=>({...f,d:distanceKm(origin,f)}));
  if(on) list=list.filter(f=>f.d<=max);
  if(sort.value==="near") list.sort((a,b)=>a.d-b.d);
  if(sort.value==="far") list.sort((a,b)=>b.d-a.d);
  if(sort.value==="name") list.sort((a,b)=>a.name.localeCompare(b.name));
  const word=list.length===1?"facility":"facilities";
  $("count").textContent=on?`${list.length} ${word} within ${max} km`:`${list.length} ${word} (turn on the proximity filter to limit by distance)`;
  const results=$("results");
  results.replaceChildren();
  if(!list.length) {
    const p=document.createElement("p"); p.className="empty";
    p.textContent=`No facilities within ${max} km. Try a larger distance.`; results.append(p); return;
  }
  list.forEach(f=>{
    const article=document.createElement("article"); article.className="card";
    const h=document.createElement("h2"); h.textContent=f.name;
    const meta=document.createElement("p"); meta.className="meta"; meta.textContent=`${f.type} · ${f.area}`;
    const dist=document.createElement("span"); dist.className="dist"; dist.textContent=`${f.d.toFixed(1)} km away`;
    article.append(h,meta,dist);
    if(f.open24){ const tag=document.createElement("span"); tag.className="tag"; tag.textContent="24h emergency"; article.append(tag); }
    results.append(article);
  });
}
toggle.onchange=()=>{
  const on=toggle.checked; range.disabled=!on; $("locBtn").disabled=!on;
  $("proxOptions").classList.toggle("off",!on); render();
};
range.oninput=()=>{$("rangeVal").textContent=`${range.value} km`;render();};
sort.onchange=render;
$("locBtn").onclick=()=>{
  if(!navigator.geolocation){$("locStatus").textContent="location is not supported; using demo location";return;}
  $("locStatus").textContent="finding your location...";
  navigator.geolocation.getCurrentPosition(
    p=>{origin={lat:p.coords.latitude,lng:p.coords.longitude};$("locStatus").textContent="your current location";render();},
    e=>{$("locStatus").textContent=e.code===1?"permission denied; using demo location":"location unavailable; using demo location";},
    {enableHighAccuracy:true,timeout:10000,maximumAge:60000}
  );
};
render();