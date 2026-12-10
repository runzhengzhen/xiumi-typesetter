'use strict';
let article, token, digest, fragment = '', timer, requestId = 0, generation = 0, savedGeneration = 0;
let previousSnapshot = '', undoStack = [], redoStack = [];
const $ = id => document.getElementById(id);
const types = {paragraph:'正文', heading:'小标题', quote:'引用', image:'图片', divider:'分隔', list:'列表'};
function toast(text) {
  $('toast').textContent = text; $('toast').style.display = 'block';
  clearTimeout(toast.timer); toast.timer = setTimeout(() => $('toast').style.display = 'none', 5500);
}
async function api(route, body) {
  const r = await fetch('/api/' + route, {method: body ? 'POST' : 'GET',
    headers: body ? {'Content-Type':'application/json','X-Xiumi-Token':token} : {},
    body: body ? JSON.stringify(body) : undefined});
  const data = await r.json(); if (!r.ok) throw new Error(data.error || '请求失败'); return data;
}
function dirty(record = true) {
  if (record && previousSnapshot) {undoStack.push(previousSnapshot); if (undoStack.length > 100) undoStack.shift(); redoStack = [];}
  if (article.workflow) for (const k of ['saved','reopened','full_mobile_preview']) article.workflow[k] = false;
  previousSnapshot = JSON.stringify(article); generation++;
  $('state').textContent = '有未保存修改'; fragment = ''; requestId++;
  clearTimeout(timer); timer = setTimeout(preview, 250);
}
async function preview() {
  const id = ++requestId;
  try {
    const data = await api('render', article); if (id !== requestId) return;
    document.querySelector('iframe').srcdoc = data.html; fragment = data.fragment;
    $('warnings').textContent = data.report.warnings.join(' '); $('count').textContent = article.blocks.length + ' 块';
  } catch (e) {if (id === requestId) {fragment = ''; $('warnings').textContent = e.message;}}
}
function element(tag, attrs = {}, text) {
  const e = document.createElement(tag);
  for (const [k,v] of Object.entries(attrs)) {if (k === 'class') e.className = v; else e.setAttribute(k,v);}
  if (text !== undefined) e.textContent = text; return e;
}
function field(card, label, value, change, multiline = false) {
  const wrap = element('label', {}, label), input = element(multiline ? 'textarea' : 'input'); input.value = value;
  input.addEventListener('input', () => {change(input.value); dirty();}); wrap.append(input); card.append(wrap);
}
function drawBlocks() {
  const root = $('blocks'); root.replaceChildren();
  article.blocks.forEach((b,i) => {
    const card = element('article',{class:'block'}), top = element('div',{class:'block-top'}), kind = element('select',{'aria-label':'区块类型'});
    for (const [k,v] of Object.entries(types)) kind.append(element('option',{value:k},v)); kind.value = b.type;
    kind.onchange = () => {
      const text = b.text || (b.items || []).join('\n') || b.caption || '';
      if ((text || b.type === 'image') && ['image','divider'].includes(kind.value) &&
          !confirm('切换类型会替换这个区块的内容，可用“撤销”恢复。继续吗？')) {kind.value = b.type; return;}
      article.blocks[i] = kind.value === 'image' ? {type:'image',src:'assets/your-photo.jpg',caption:'',alt:''} :
        kind.value === 'list' ? {type:'list',items:text.split('\n')} : {type:kind.value,text};
      drawBlocks(); dirty();
    };
    top.append(kind); const tools = element('div',{class:'block-tools'});
    for (const [label,fn] of [
      ['↑', () => {if (i > 0) [article.blocks[i-1],article.blocks[i]] = [b,article.blocks[i-1]];}],
      ['↓', () => {if (i < article.blocks.length-1) [article.blocks[i+1],article.blocks[i]] = [b,article.blocks[i+1]];}],
      ['删除', () => article.blocks.splice(i,1)]]) {
      const button = element('button',{'aria-label':label+'第'+(i+1)+'块'},label);
      button.onclick = () => {fn(); drawBlocks(); dirty();}; tools.append(button);
    }
    top.append(tools); card.append(top);
    if (b.type === 'image') {
      const upload = element('input',{type:'file',accept:'image/png,image/jpeg,image/gif,image/webp','aria-label':'选择本地图片'});
      upload.onchange = async () => {
        try {
          const file = upload.files[0]; if (!file) return;
          if (file.size > 16*1024*1024) throw new Error('请选择16MB以内的图片');
          const data = await new Promise((resolve,reject) => {
            const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(',')[1]);
            reader.onerror = () => reject(new Error('读取图片失败')); reader.readAsDataURL(file);
          });
          const result = await api('upload',{name:file.name,data});
          if (!article.blocks.includes(b)) return toast('原图片区块已被替换；导入图片保留在assets目录。');
          b.src = result.src; drawBlocks(); dirty(); toast('图片已复制到本地稿件素材目录。');
        } catch (e) {toast(e.message);}
      };
      card.append(upload); field(card,'图片路径 / HTTPS URL',b.src || '',v => b.src = v);
      field(card,'图注',b.caption || '',v => b.caption = v); field(card,'替代文字',b.alt || '',v => b.alt = v);
    } else if (b.type === 'list') field(card,'每行一个列表项',b.items.join('\n'),v => b.items = v.split('\n'),true);
    else if (b.type !== 'divider') {
      const input = element('textarea',{'aria-label':'第'+(i+1)+'块文字'}); input.value = b.text || '';
      input.oninput = () => {b.text = input.value; dirty();}; card.append(input);
    } else card.append(element('p',{},'· · ·'));
    root.append(card);
  });
}
function draw() {for (const id of ['title','subtitle','byline','source','theme']) $(id).value = article[id] || ''; drawBlocks(); preview();}
for (const id of ['title','subtitle','byline','source','theme']) $(id).addEventListener(id === 'theme' ? 'change' : 'input', () => {article[id] = $(id).value; dirty();});
$('add').onclick = () => {article.blocks.push({type:'paragraph',text:''}); drawBlocks(); dirty();};
$('undo').onclick = () => {
  if (!undoStack.length) return;
  redoStack.push(JSON.stringify(article)); article = JSON.parse(undoStack.pop()); dirty(false); draw();
};
$('redo').onclick = () => {
  if (!redoStack.length) return;
  undoStack.push(JSON.stringify(article)); article = JSON.parse(redoStack.pop()); dirty(false); draw();
};
$('save').onclick = async () => {
  const version = generation; $('save').disabled = true;
  try {
    const result = await api('save',{article,expected_digest:digest}); digest = result.digest;
    savedGeneration = version;
    if (generation === version) $('state').textContent = '已保存到本地';
    toast(generation === version ? '稿件已保存，旧版本留存在 revisions 目录。' : '刚才的版本已保存；你随后输入的内容尚未保存。');
  } catch (e) {toast(e.message);} finally {$('save').disabled = false;}
};
$('export').onclick = async () => {
  try {const data = await api('export',article); toast('已导出完整图文到 '+data.export_directory+'。本地图片仍需上传到秀米。');} catch (e) {toast(e.message);}
};
$('copy').onclick = async () => {
  try {
    if (!fragment) throw new Error('请等待预览更新，并补齐缺图或修复提示的问题。');
    const frame = document.querySelector('iframe');
    if (navigator.clipboard && window.ClipboardItem) {
      await navigator.clipboard.write([new ClipboardItem({'text/html':new Blob([fragment],{type:'text/html'}),
        'text/plain':new Blob([frame.contentDocument.body.innerText],{type:'text/plain'})})]);
      toast('已复制富文本。粘贴到秀米后，请上传替换本地图片并预览。');
    } else {
      const doc = frame.contentDocument, selection = frame.contentWindow.getSelection(), range = doc.createRange();
      range.selectNodeContents(doc.body); selection.removeAllRanges(); selection.addRange(range); frame.focus();
      if (!doc.execCommand('copy')) throw new Error('浏览器限制复制：请手动选中预览内容复制。');
      toast('已复制预览内容，请在秀米粘贴并检查。');
    }
  } catch (e) {toast(e.message);}
};
function mayReplace() {return generation === savedGeneration || confirm('编辑区有未保存内容。载入会替换它，可用“撤销”找回。继续吗？');}
$('import').onclick = async () => {
  if (!mayReplace()) return; const version = generation;
  try {
    const result = await api('import-markdown',{text:$('markdown').value,theme:article.theme});
    if (generation !== version) return toast('等待期间已有新编辑，未替换内容，请重新导入。');
    article = result; dirty(); draw(); toast('已导入编辑区。保存后旧稿会保留。');
  } catch (e) {toast(e.message);}
};
$('history-refresh').onclick = async () => {
  try {
    const rows = await api('revisions'); $('history').replaceChildren();
    for (const row of rows) $('history').append(element('option',{value:row.name},row.name+' · '+row.title));
    if (!rows.length) toast('暂时没有旧稿。首次修改并保存后会自动留存。');
  } catch (e) {toast(e.message);}
};
$('restore').onclick = async () => {
  if (!$('history').value || !mayReplace()) return; const version = generation;
  try {
    const result = await api('revision',{name:$('history').value});
    if (generation !== version) return toast('等待期间已有新编辑，未替换内容。');
    article = result; dirty(); draw(); toast('旧稿已载入编辑区；点击保存才替换当前磁盘稿件。');
  } catch (e) {toast(e.message);}
};
window.addEventListener('beforeunload',e => {if (generation !== savedGeneration) {e.preventDefault(); e.returnValue = '';}});
for (const button of document.querySelectorAll('button')) button.disabled = true;
(async () => {
  try {
    const session = await api('session'); token = session.token;
    for (const [key,value] of Object.entries(session.themes)) $('theme').append(element('option',{value:key},value.name));
    const loaded = await api('article'); article = loaded.article; digest = loaded.digest;
    previousSnapshot = JSON.stringify(article); draw(); $('state').textContent = '本地稿件已载入';
    for (const button of document.querySelectorAll('button')) button.disabled = false;
  } catch (e) {toast(e.message); $('state').textContent = '载入失败';}
})();
