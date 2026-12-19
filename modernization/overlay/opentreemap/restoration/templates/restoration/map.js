function startMap(){
 const el=document.querySelector('#map');
 if(!el)return;
 const data=id=>JSON.parse(document.getElementById(id).textContent||'null');
 const G=google.maps, bounds=new G.LatLngBounds(), map=new G.Map(el,{
  center:{lat:-1.29,lng:36.82},zoom:12,mapTypeId:'hybrid',streetViewControl:false,
  mapTypeControlOptions:{style:G.MapTypeControlStyle.DROPDOWN_MENU},gestureHandling:'greedy'
 });
 const colors={Available:'#dce3dc',Adopted:'#f15c2b',Planted:'#24bf6a',Monitored:'#328dde'};
 const popup=new G.InfoWindow();
 const fit=()=>{if(!bounds.isEmpty())map.fitBounds(bounds,34)};
 function polygon(geo,color,opacity,extra={}){
  const parts=geo.type==='Polygon'?[geo.coordinates]:geo.coordinates;
  return parts.map(part=>new G.Polygon({map,paths:part.map(ring=>ring.slice(0,-1).map(([lng,lat])=>{
   bounds.extend({lng,lat});return {lng,lat}
  })),strokeColor:color,strokeWeight:2,fillColor:color,fillOpacity:opacity,clickable:false,...extra}));
 }
 for(const site of data('outlines')||[])polygon(site,'#fff',.04);
 const rows=data('features')||[];
 const entries=rows.map((r,i)=>{
  const p=r.properties, article=document.querySelector('[data-index="'+i+'"]');
  const forest=p.status==='Monitored'||p.status==='Planted';
  const polys=polygon(r.geometry,colors[p.status],forest ? .19 : .44,{
   clickable:!!article,strokeWeight:forest?3:2,fillColor:forest?'#008746':colors[p.status]});
  const show=pos=>{
   if(!article)return;
   const card=article.cloneNode(true);
   card.querySelector('button').replaceWith(document.createTextNode(p.code+' · '+p.status));
   if(p.partner_url){
    const a=document.createElement('a');a.href=p.partner_url;a.textContent='Partner impact ↗';
    card.append(' · ',a);
   }
   popup.setContent(card);popup.setPosition(pos);popup.open({map});
  };
  polys.forEach(poly=>poly.addListener('click',e=>show(e.latLng)));
  if(article)article.querySelector('button').onclick=()=>{
   const b=new G.LatLngBounds();
   polys.forEach(poly=>poly.getPath().forEach(pt=>b.extend(pt)));
   map.fitBounds(b,50);show(b.getCenter());el.scrollIntoView({block:'nearest'});
  };
  return {article,polys,p,forest};
 });
 {% include "restoration/canopy.js" %}
 const search=document.querySelector('#search'), status=document.querySelector('#status');
 if(search)search.oninput=status.onchange=()=>{
  popup.close();let count=0;
  for(const {article,polys,p} of entries){
   const yes=(!status.value||status.value===p.status)&&[p.code,p.project,p.partner].join(' ').toLowerCase().includes(search.value.trim().toLowerCase());
   article.hidden=!yes;polys.forEach(poly=>poly.setVisible(yes));if(yes)count++;
  }
  document.querySelector('#none').hidden=count>0||!entries.length;
 };
 fit();
 const input=document.querySelector('#id_geometry');
 if(!input)return;
 const output=document.querySelector('#area');
 if(data('outline'))polygon(data('outline'),'#fff',.06);
 for(const g of data('others')||[])polygon(g,'#f15c2b',.3);
 let editable=[];
 function sync(){
  let size=0;
  const coords=editable.map(poly=>poly.getPaths().getArray().map((path,j)=>{
   size+=G.geometry.spherical.computeArea(path)*(j?-1:1);
   const ring=path.getArray().map(pt=>[pt.lng(),pt.lat()]);
   if(ring.length)ring.push(ring[0]);return ring;
  }));
  input.value=JSON.stringify({type:'MultiPolygon',coordinates:coords});
  output.textContent='Approx. '+(size/10000).toFixed(4)+' ha · '+Math.floor(size/5000)+' full clusters';
 }
 function draw(g){
  editable.forEach(poly=>poly.setMap(null));
  editable=polygon(g,'#52ff98',.32,{editable:true,clickable:true,zIndex:5});
  editable.forEach(poly=>poly.getPaths().forEach(path=>['insert_at','remove_at','set_at'].forEach(ev=>path.addListener(ev,sync))));
  sync();fit();
 }
 const empty=()=>draw({type:'Polygon',coordinates:[[]]});
 function load(g){
  if(g.type==='FeatureCollection'&&g.features.length===1)g=g.features[0];
  if(g.type==='Feature')g=g.geometry;
  if(!['Polygon','MultiPolygon'].includes(g.type))throw Error();
  draw(g);
 }
 try{input.value?load(JSON.parse(input.value)):empty()}catch{empty()}
 map.addListener('click',e=>editable[0].getPath().push(e.latLng));
 document.querySelector('#undo').onclick=()=>{const path=editable[0].getPath();if(path.getLength())path.pop()};
 document.querySelector('#clear').onclick=empty;
 document.querySelector('#gps').onclick=()=>navigator.geolocation.getCurrentPosition(pos=>{
  map.setCenter({lat:pos.coords.latitude,lng:pos.coords.longitude});map.setZoom(18)
 },()=>output.textContent='Location unavailable. Allow GPS access or draw manually.',{enableHighAccuracy:true});
 document.querySelector('#file').onchange=async e=>{
  try{const f=e.target.files[0];if(f.size>500000)throw Error();load(JSON.parse(await f.text()))}
  catch{output.textContent='Choose a single Polygon or MultiPolygon GeoJSON under 500 KB.'}
 };
}
