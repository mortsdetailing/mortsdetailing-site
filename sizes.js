(function(){
var P={'Sedan':0,'Small SUV (2-row)':20,'Large SUV (3-row)':40,'Truck':55,'Van':60};
var sel=document.getElementById('szsel');if(!sel)return;
var saved='Sedan';try{saved=localStorage.getItem('morts_size')||'Sedan'}catch(e){}
if(!(saved in P))saved='Sedan';sel.value=saved;
var els=[].slice.call(document.querySelectorAll('.price'));
els.forEach(function(e){var m=e.lastChild&&e.lastChild.nodeType===3?e.lastChild.nodeValue.match(/^\$([\d,]+)$/):null;if(m){e._base=parseInt(m[1].replace(/,/g,''),10);e._node=e.lastChild}});
function go(){var pct=P[sel.value];els.forEach(function(e){if(e._base!=null)e._node.nodeValue='$'+Math.round(e._base*(1+pct/100)).toLocaleString('en-US')});try{localStorage.setItem('morts_size',sel.value)}catch(e){}}
sel.addEventListener('change',go);go();
})();
