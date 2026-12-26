// The Django rich-text schema is data, never HTML. Only allowlisted elements and styles are rendered.
export const emptyRichText=()=>({type:'doc',content:[{type:'paragraph'}]});
const childTypes={doc:['paragraph','heading','bulletList','orderedList','blockquote','codeBlock','horizontalRule'],paragraph:['text','hardBreak'],heading:['text','hardBreak'],bulletList:['listItem'],orderedList:['listItem'],blockquote:['paragraph','heading','bulletList','orderedList','blockquote','codeBlock','horizontalRule'],listItem:['paragraph','heading','bulletList','orderedList','blockquote','codeBlock','horizontalRule'],codeBlock:['text']};
const marks=['bold','italic','underline','strike','code','link','textStyle','highlight'];
const alignments=['left','center','right','justify'];
const color=/^#[0-9a-f]{6}$/i;
const object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const keys=(v,allowed)=>object(v)&&Object.keys(v).every(k=>allowed.includes(k));
const invalid=()=>{throw new TypeError('Unsupported or oversized rich text. Copy your work before reloading.');};
export function safeLink(value){
    if(typeof value!=='string'||value.length>2048||/[\s\\\x00-\x1f\x7f-\x9f]/u.test(value)||!(/^(https?:\/\/|mailto:)/i.test(value)))return false;
    try{const u=new URL(value);return u.protocol==='mailto:'?!u.host&&/^[^@]+@[^@]+$/.test(u.pathname):Boolean(u.hostname&&!u.username&&!u.password);}catch{return false;}
}
export function validateRichText(root){
    let count=0,length=0;
    function walk(n,parent,depth){
        if(depth>20||++count>10000||!keys(n,['type','attrs','content','text','marks'])||(!parent?n.type!=='doc':!childTypes[parent]?.includes(n.type)))invalid();
        const a=n.attrs===undefined?{}:n.attrs,t=n.type;
        const allowed=({paragraph:['textAlign'],heading:['level','textAlign'],orderedList:['start'],codeBlock:['language']})[t]||[];
        if(!keys(a,allowed)||a.textAlign!=null&&!alignments.includes(a.textAlign)||t==='heading'&&(!Number.isInteger(a.level)||a.level<1||a.level>6)||t==='orderedList'&&a.start!==undefined&&(!Number.isInteger(a.start)||a.start<1||a.start>100000)||a.language!=null&&!/^[a-zA-Z0-9_+#.-]{1,50}$/.test(a.language))invalid();
        if(t==='text'){
            if(typeof n.text!=='string'||!n.text||n.content!==undefined||(length+=Array.from(n.text).length)>500000)invalid();
            const list=n.marks===undefined?[]:n.marks;
            if(!Array.isArray(list)||list.length>8||new Set(list.map(m=>m?.type)).size!==list.length||parent==='codeBlock'&&list.length||list.some(m=>m?.type==='code')&&list.length>1)invalid();
            for(const m of list){
                if(!keys(m,['type','attrs'])||!marks.includes(m.type))invalid();
                const ma=m.attrs===undefined?{}:m.attrs;
                if(m.type==='link'){
                    if(!keys(ma,['href','target','rel'])||!safeLink(ma.href)||ma.target!=null&&!['_self','_blank'].includes(ma.target)||ma.rel!=null&&typeof ma.rel!=='string')invalid();
                    const rel=(ma.rel||'').split(/\s+/).filter(Boolean);
                    if(rel.some(v=>!['noopener','noreferrer','nofollow'].includes(v))||ma.target==='_blank'&&!rel.includes('noopener'))invalid();
                }else if(['textStyle','highlight'].includes(m.type)){
                    if(!keys(ma,['color'])||ma.color!=null&&(typeof ma.color!=='string'||!color.test(ma.color)))invalid();
                }else if(!keys(ma,[]))invalid();
            }
            return;
        }
        if(n.text!==undefined||n.marks!==undefined)invalid();
        if(['horizontalRule','hardBreak'].includes(t)){if(n.content!==undefined)invalid();return;}
        const children=n.content===undefined?[]:n.content;
        if(!Array.isArray(children)||children.length>10000-count||['doc','blockquote','bulletList','orderedList','listItem'].includes(t)&&!children.length||t==='listItem'&&children[0]?.type!=='paragraph')invalid();
        for(const c of children)walk(c,t,depth+1);
    }
    walk(root,null,0);
    if(new TextEncoder().encode(JSON.stringify(root)).length>1024*1024)invalid();
    return root;
}
export function renderRichText(value,doc=document){
    validateRichText(value);
    function render(n){
        const a=n.attrs||{};
        if(n.type==='text'){
            let out=doc.createTextNode(n.text);
            for(const m of n.marks||[]){
                const tag=({bold:'strong',italic:'em',underline:'u',strike:'s',code:'code',link:'a',textStyle:'span',highlight:'mark'})[m.type];
                const node=doc.createElement(tag),ma=m.attrs||{};
                if(m.type==='link'){node.setAttribute('href',ma.href);node.setAttribute('data-native-link','');if(ma.target)node.target=ma.target;if(ma.rel)node.rel=ma.rel;}
                if(m.type==='textStyle'&&ma.color)node.style.color=ma.color;
                if(m.type==='highlight'&&ma.color)node.style.backgroundColor=ma.color;
                node.append(out);out=node;
            }
            return out;
        }
        const tag=({paragraph:'p',heading:'h'+a.level,bulletList:'ul',orderedList:'ol',listItem:'li',blockquote:'blockquote',codeBlock:'pre',horizontalRule:'hr',hardBreak:'br'})[n.type];
        const node=doc.createElement(tag);
        if(a.textAlign)node.style.textAlign=a.textAlign;
        if(n.type==='orderedList'&&a.start!==undefined)node.start=a.start;
        if(n.type==='codeBlock'&&a.language)node.dataset.language=a.language;
        for(const c of n.content||[])node.append(render(c));
        if(['paragraph','heading'].includes(n.type)&&!node.childNodes.length){const br=doc.createElement('br');br.dataset.placeholder='true';node.append(br);}
        return node;
    }
    return value.content.map(render);
}
const blockTags=new Set(['P','DIV','H1','H2','H3','H4','H5','H6','UL','OL','LI','BLOCKQUOTE','PRE','HR']);
function hex(value){
    if(color.test(value))return value.toLowerCase();
    const m=/^rgb\(\s*(\d+),\s*(\d+),\s*(\d+)\s*\)$/.exec(value);
    return m&&m.slice(1).every(v=>Number(v)<=255)?'#'+m.slice(1).map(v=>Number(v).toString(16).padStart(2,'0')).join(''):null;
}
function inlineMarks(node,inherited){
    const map=new Map(inherited.map(m=>[m.type,m])),s=node.style||{},tag=node.tagName;
    const set=(type,attrs)=>map.set(type,attrs?{type,attrs}:{type});
    if(['B','STRONG'].includes(tag)||s.fontWeight==='bold'||Number(s.fontWeight)>=600)set('bold');
    if(s.fontWeight==='normal'||s.fontWeight==='400')map.delete('bold');
    if(['I','EM'].includes(tag)||s.fontStyle==='italic')set('italic');
    if(s.fontStyle==='normal')map.delete('italic');
    if(tag==='U'||(s.textDecorationLine||s.textDecoration||'').includes('underline'))set('underline');
    if(['S','STRIKE','DEL'].includes(tag)||(s.textDecorationLine||s.textDecoration||'').includes('line-through'))set('strike');
    if(tag==='CODE')set('code');
    if(tag==='A'){
        const href=node.getAttribute('href'),target=node.getAttribute('target'),rel=node.getAttribute('rel');
        if(!safeLink(href))invalid();
        set('link',{href,...(target?{target}:{}),...(rel?{rel}:{})});
    }
    const fg=hex(s.color||node.getAttribute('color')||''),bg=hex(s.backgroundColor||'');
    if(fg)set('textStyle',{color:fg});
    if(bg)set('highlight',{color:bg});else if(tag==='MARK')set('highlight');
    return map.has('code')?[{type:'code'}]:[...map.values()];
}
export function readRichText(root){
    let visited=0;
    const tick=depth=>{if(depth>40||++visited>30000)invalid();};
    function inlines(nodes,inherited=[],depth=0){
        const out=[];
        for(const n of nodes){
            tick(depth);
            if(n.nodeType===3){if(n.nodeValue)out.push({type:'text',text:n.nodeValue,...(inherited.length?{marks:inherited}:{})});}
            else if(n.nodeType===1){
                if(n.tagName==='BR')out.push({type:'hardBreak'});
                else if(['SPAN','FONT','B','STRONG','I','EM','U','S','STRIKE','DEL','CODE','A','MARK'].includes(n.tagName))out.push(...inlines(n.childNodes,inlineMarks(n,inherited),depth+1));
                else invalid();
            }
        }
        // Coalesce adjacent equally formatted text to keep tree size bounded.
        const combined=[];
        for(const n of out){const last=combined.at(-1);if(n.type==='text'&&last?.type==='text'&&JSON.stringify(n.marks||[])===JSON.stringify(last.marks||[]))last.text+=n.text;else combined.push(n);}
        return combined.length===1&&combined[0].type==='hardBreak'?[]:combined;
    }
    function paragraph(nodes,owner,type='paragraph'){
        const content=inlines(nodes,owner?inlineMarks(owner,[]):[]),alignment=owner?.style?.textAlign;
        const attrs={...(type==='heading'?{level:Number(owner.tagName.slice(1))}:{}),...(alignments.includes(alignment)?{textAlign:alignment}:{})};
        return {type,...(Object.keys(attrs).length?{attrs}:{}),...(content.length?{content}:{})};
    }
    function blocks(nodes,owner=null,depth=0){
        const out=[];let inline=[];
        const flush=()=>{if(inline.length){out.push(paragraph(inline,owner));inline=[];}};
        for(const n of nodes){
            tick(depth);
            if(n.nodeType===3||n.nodeType===1&&!blockTags.has(n.tagName)){inline.push(n);continue;}
            if(n.nodeType!==1)continue;
            flush();
            const tag=n.tagName;
            if(tag==='P'||/^H[1-6]$/.test(tag))out.push(paragraph(n.childNodes,n,tag==='P'?'paragraph':'heading'));
            else if(tag==='DIV'){const children=blocks(n.childNodes,n,depth+1);out.push(...(children.length?children:[paragraph([],n)]));}
            else if(tag==='BLOCKQUOTE'){const content=blocks(n.childNodes,null,depth+1);out.push({type:'blockquote',content:content.length?content:[{type:'paragraph'}]});}
            else if(tag==='PRE'){const text=n.innerText??n.textContent;out.push({type:'codeBlock',...(n.dataset.language?{attrs:{language:n.dataset.language}}:{}),...(text?{content:[{type:'text',text}]}:{})});}
            else if(tag==='HR')out.push({type:'horizontalRule'});
            else if(tag==='UL'||tag==='OL'){
                const content=[];
                for(const li of n.children){if(li.tagName!=='LI')invalid();const c=blocks(li.childNodes,li,depth+1);if(c[0]?.type!=='paragraph')c.unshift({type:'paragraph'});content.push({type:'listItem',content:c});}
                if(content.length)out.push({type:tag==='UL'?'bulletList':'orderedList',...(tag==='OL'&&n.hasAttribute('start')?{attrs:{start:n.start}}:{}),content});
            }else invalid();
        }
        flush();return out;
    }
    const content=blocks(root.childNodes);
    return validateRichText({type:'doc',content:content.length?content:[{type:'paragraph'}]});
}
