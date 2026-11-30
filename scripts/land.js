// Build land dot-matrix + coastline polylines from Natural Earth (world-atlas) for the globe.
const topo=require('topojson-client'),geo=require('d3-geo'),fs=require('fs');
const w=require('world-atlas/land-110m.json');
const land=topo.feature(w,w.objects.land);
const dots=[];const step=1.25;
for(let lat=-82;lat<=84;lat+=step){const k=Math.max(1,Math.round(360*Math.cos(lat*Math.PI/180)/step));
  for(let j=0;j<k;j++){const lon=-180+(j+0.5)*360/k; if(geo.geoContains(land,[lon,lat]))dots.push(+lon.toFixed(2),+lat.toFixed(2));}}
const mesh=topo.mesh(w,w.objects.land);const coast=mesh.coordinates.map(l=>l.flat().map(v=>+v.toFixed(2)));
fs.writeFileSync(process.argv[2],JSON.stringify({dots,coast}));
console.log('dots',dots.length/2,'coast lines',coast.length,'pts',coast.reduce((a,l)=>a+l.length/2,0));
