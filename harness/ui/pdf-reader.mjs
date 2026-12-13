// Used only when the browser cannot reliably embed PDFs. Render one page
// at a time to keep large maps and manuals practical on a smaller computer.
import { getDocument, GlobalWorkerOptions } from './assets/pdf/pdf.min.mjs';

const local = path => new URL('./assets/pdf/'+path,import.meta.url).href;
GlobalWorkerOptions.workerSrc = local('pdf.worker.min.mjs');

export async function openPDF(parent,href,signal) {
  if (signal.aborted) return;
  const url=new URL(href);
  const startPage=parseInt(new URLSearchParams(url.hash.slice(1)).get('page'),10) || 1;
  url.hash='';
  if (url.hostname==='127.0.0.1' && location.hostname==='localhost') url.hostname='localhost';
  if (url.origin!==location.origin) throw new Error('This document is unavailable.');
  const loading=getDocument({
    url:url.href, cMapUrl:local('cmaps/'), standardFontDataUrl:local('standard_fonts/'),
    wasmUrl:local('wasm/'), isEvalSupported:false, disableAutoFetch:true, disableStream:true,
    enableXfa:false, rangeChunkSize:262144,
  });
  let serial=0, task=null, resizeTimer;
  let current=1,zoom=1;
  const observer=new ResizeObserver(()=>{
    clearTimeout(resizeTimer);
    resizeTimer=setTimeout(()=>display(current),140);
  });
  signal.addEventListener('abort',()=>{
    observer.disconnect(); clearTimeout(resizeTimer);
    task?.cancel(); loading.destroy().catch(()=>{});
  },{once:true});
  const pdf=await loading.promise;
  if (signal.aborted) return;
  parent.innerHTML='<div class="pdf-bar"><button type="button" aria-label="Previous page">‹</button><label>Page <input type="number" min="1" aria-label="Page number"></label><span></span><button type="button" aria-label="Next page">›</button><button type="button" aria-label="Zoom out">−</button><button type="button" aria-label="Zoom in">+</button></div><div class="pdf-pages" tabindex="0" aria-label="PDF page"></div>';
  const area=parent.lastElementChild;
  const input=parent.querySelector('input');
  input.max=pdf.numPages;
  parent.querySelector('span').textContent='of '+pdf.numPages;
  const [prev,next,outBtn,inBtn]=parent.querySelectorAll('button');
  async function display(number) {
    if (signal.aborted) return;
    task?.cancel();
    const id=++serial;
    current=Math.min(pdf.numPages,Math.max(1, Math.round(number)||1));
    input.value=current;
    prev.disabled=current===1;next.disabled=current===pdf.numPages;
    inBtn.disabled=zoom>=4;outBtn.disabled=zoom<=.5;
    area.setAttribute('aria-busy','true');
    try {
      const page=await pdf.getPage(current);
      if (id!==serial || signal.aborted) return;
      const base=page.getViewport({scale:1});
      const width=zoom*Math.min(930,Math.max(area.clientWidth-24,260));
      const ratio=Math.min(2.3,Math.max(1.35,devicePixelRatio),
        Math.sqrt(12e6/(width*width*base.height/base.width)));
      const viewport=page.getViewport({scale:width*ratio/base.width});
      const canvas=document.createElement('canvas');
      canvas.width=Math.ceil(viewport.width);
      canvas.height=Math.ceil(viewport.height);
      canvas.style.width=width+'px';
      canvas.setAttribute('aria-label','Page '+current+' of '+pdf.numPages);
      task=page.render({canvas,viewport});
      await task.promise;
      if (id!==serial || signal.aborted) return;
      area.replaceChildren(canvas);
      area.scrollTop=0;
      area.scrollLeft=0;
      page.cleanup();
    } catch {
      if (id===serial && !signal.aborted) area.textContent='This page could not be displayed. Open the PDF in a new tab.';
    } finally {
      if (id===serial) area.removeAttribute('aria-busy');
    }
  }
  prev.onclick=()=>display(current-1);
  next.onclick=()=>display(current+1);
  inBtn.onclick=()=>{zoom=Math.min(4,zoom*1.3);display(current);};
  outBtn.onclick=()=>{zoom=Math.max(.5,zoom/1.3);display(current);};
  input.onchange=()=>display(input.valueAsNumber);
  input.onkeydown=e=>{if (e.key==='Enter') {e.preventDefault();input.blur();}};
  area.onkeydown=e=>{
    if (e.key==='ArrowRight' && area.scrollWidth<=area.clientWidth) next.click();
    if (e.key==='ArrowLeft' && area.scrollWidth<=area.clientWidth) prev.click();
  };
  await display(startPage);
  if (!signal.aborted) observer.observe(area);
}
