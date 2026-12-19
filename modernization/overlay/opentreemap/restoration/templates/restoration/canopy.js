// A single, non-interactive SVG over the native Google polygons.
const forests=entries.filter(entry=>entry.forest);
if(forests.length){
 const ns='http://www.w3.org/2000/svg';
 const svgNode=(parent,tag,attrs)=>{
  const node=document.createElementNS(ns,tag);
  for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
  parent.appendChild(node);
  return node;
 };
 class Canopy extends G.OverlayView {
  onAdd(){
   this.layer=svgNode(this.getPanes().overlayLayer,'svg',{
    'aria-hidden':'true',class:'canopy',width:1,height:1,
    style:'position:absolute;left:0;top:0;overflow:visible;pointer-events:none;opacity:.45'
   });
   const defs=svgNode(this.layer,'defs',{});
   const tree=svgNode(defs,'g',{id:'crown'});
   svgNode(tree,'path',{d:'M-14 -3Q-16 -10 -8 -11Q-5 -17 2 -14Q8 -16 11 -9Q17 -6 14 1Q17 8 10 10Q7 16 1 14Q-6 18 -10 11Q-17 9 -14 3Q-17 0 -14 -3Z',
    fill:'currentColor',stroke:'#003c29','stroke-width':1.4});
   svgNode(tree,'path',{d:'M-13 2Q-13 -3 -9 -4Q-11 -10 -5 -10Q-1 -15 5 -11Q10 -11 10 -6Q3 -8 2 -3Q-4 -5 -6 2Q-9 0 -13 2',
    fill:'#d9fa88','fill-opacity':.72});
   svgNode(tree,'path',{d:'M-10 9Q-3 12 0 7Q7 10 13 1Q12 11 5 11Q-2 16 -10 9',fill:'#003c29','fill-opacity':.75});
   svgNode(tree,'path',{d:'M-8 -4L0 1L5 -8M-5 8L0 1L9 4M0 1L-2 -9',fill:'none',stroke:'#164f27','stroke-width':1.2,'stroke-linecap':'round'});
   this.pattern=svgNode(defs,'pattern',{id:'forest-tile',patternUnits:'userSpaceOnUse',width:128,height:120});
   // Repeat edge crowns across the tile seam.
   const trees=[[8,9,.94],[41,15,1.08],[72,6,.83],[105,13,1.03],
    [23,40,1.1],[59,43,.98],[89,35,.86],[119,46,1.07],
    [5,68,.86],[39,74,1.05],[73,68,1.13],[102,72,.82],
    [23,99,1.02],[55,106,.88],[89,98,1.12],[121,102,.93]];
   trees.forEach(([x,y,s],i)=>{
    for(const dx of [-128,0,128])for(const dy of [-120,0,120]){
     if(x+dx < -20||x+dx >148||y+dy < -20||y+dy>140)continue;
     svgNode(this.pattern,'use',{href:'#crown',color:['#43be53','#008d46','#84ca43','#189447','#4dba38'][i%5],
      transform:'translate('+(x+dx)+' '+(y+dy)+') scale('+s+') rotate('+(i%3*18-18)+')'});
    }
   });
   this.parts=forests.flatMap(({polys,p})=>polys.map(poly=>{
    const path=svgNode(this.layer,'path',{'fill-rule':'evenodd',fill:'url(#forest-tile)','data-code':p.code});
    const update=()=>path.style.display=poly.getVisible()?'':'none';
    update();
    return {poly,path,listener:poly.addListener('visible_changed',update)};
   }));
  }
  draw(){
   const z=map.getZoom(), projection=this.getProjection();
   this.layer.style.display=z<16?'none':'';
   if(z<16)return;
   this.pattern.setAttribute('patternTransform','scale('+Math.min(1.6,.47*Math.pow(1.32,z-16))+')');
   for(const {poly,path} of this.parts){
    const d=poly.getPaths().getArray().map(ring=>'M'+ring.getArray().map(point=>{
     const pixel=projection.fromLatLngToDivPixel(point);
     return pixel.x+' '+pixel.y;
    }).join('L')+'Z').join('');
    path.setAttribute('d',d);
   }
  }
  onRemove(){
   this.parts.forEach(part=>part.listener.remove());
   this.layer.remove();
  }
 }
 new Canopy().setMap(map);
}
