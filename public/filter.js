// 列表頁的分類切換
{
const bs=[...document.querySelectorAll('.filters button')],cs=[...document.querySelectorAll('#list .card')],out=document.getElementById('count');
function show(f){let n=0;for(const c of cs){const on=!f||c.dataset.cat===f;c.hidden=!on;if(on)n++}
for(const b of bs)b.setAttribute('aria-pressed',String(b.dataset.f===f));
out.textContent=f?'顯示 '+n+' 篇':'顯示全部 '+n+' 篇'}
for(const b of bs)b.addEventListener('click',()=>{show(b.dataset.f);history.replaceState(null,'',b.dataset.f?'#'+b.dataset.f:location.pathname)});
const h=decodeURIComponent(location.hash.slice(1));if(bs.some(b=>b.dataset.f===h))show(h);
}
