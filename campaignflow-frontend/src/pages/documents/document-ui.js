import {el} from '../../utils/ui-dom.js';
import {createAlert,createButton,createBadge,createConfirmDialog,createEmptyState,createSpinner} from '../../components/ui.js';
import {pageHeading} from '../../components/layouts/page-layout.js';
import {documentError,documentLabel,documentTone} from '../../utils/document-data.js';

export const docLink=(context,name,id,query={})=>context.link(name,{params:id?{documentId:id}:{},query});
export const action=(label,href,variant='outline')=>el('a',{className:'cf-button cf-button--'+variant,attrs:{href},text:label});
export const link=(label,href)=>el('a',{className:'cf-page-link',attrs:{href},text:label});
export const card=(...children)=>el('section',{className:'cf-page-card cf-doc-card'},children);
export const docPage=(...children)=>el('div',{className:'cf-page cf-doc-page'},children);
export const heading=(title,description,actions)=>pageHeading({title,description,actions});
export const badge=status=>createBadge({label:documentLabel(status),tone:documentTone(status)});
export const options=(values,all)=>[...(all?[{value:'',label:all}]:[]),...values.map(value=>({value,label:documentLabel(value)}))];
export const loading=(host,label='Loading…')=>host.replaceChildren(createSpinner({label}));
export const failure=(host,error,retry,extra)=>host.replaceChildren(createAlert({tone:'danger',message:documentError(error).message}),el('div',{className:'cf-page-actions'},createButton({label:'Try again',variant:'outline',onClick:()=>void retry()}),extra));
export function pager(data,go,label='Document pages'){
    return el('nav',{className:'cf-doc-pager',attrs:{'aria-label':label}},el('span',{className:'cf-muted',text:data.count+(data.count===1?' record':' records')+' · Page '+data.page}),el('div',{className:'cf-page-actions'},createButton({label:'Previous',variant:'outline',disabled:!data.hasPrevious,onClick:()=>void go(data.page-1)}),createButton({label:'Next',variant:'outline',disabled:!data.hasNext,onClick:()=>void go(data.page+1)})));
}
export async function confirm(access,settings){
    const dialog=createConfirmDialog(settings);document.body.append(dialog.element);const untrack=access.scope.onCleanup(()=>dialog.destroy());
    try{return await dialog.open()&&access.active();}finally{untrack();dialog.destroy();}
}
export const period=doc=>doc.period_start?doc.period_start+' – '+doc.period_end:'—';
export function dataGrid(items){return el('dl',{className:'cf-doc-metadata'},items.map(([label,value])=>el('div',{},el('dt',{text:label}),el('dd',{},value))));}

// Safe, bounded previews. Never interpret stored HTML or user-provided URLs.
function richText(node){
    const parts=[];let visited=0,length=0;
    function walk(n,depth=0){
        if(!n||typeof n!=='object'||depth>20||++visited>10000||length>=8000)return;
        if(typeof n.text==='string'){const text=n.text.slice(0,8000-length);parts.push(text);length+=text.length;}
        if(Array.isArray(n.content))for(const child of n.content.slice(0,10000)){if(length>=8000||visited>=10000)break;walk(child,depth+1);}
        if(['paragraph','heading','listItem','hardBreak','codeBlock'].includes(n.type)){parts.push('\n');length++;}
    }
    walk(node);return parts.join('').trim()+(length>=8000?'…':'');
}
export function displayValue(value,depth=0){
    if(value===null||value===undefined||value==='')return '—';
    if(typeof value==='boolean')return value?'Yes':'No';
    if(typeof value==='string')return value.length>8000?value.slice(0,8000)+'…':value;
    if(typeof value==='number')return String(value);
    if(depth>3)return 'Structured value';
    if(value?.type==='doc')return richText(value)||'—';
    if(Array.isArray(value))return value.slice(0,100).map(v=>displayValue(v,depth+1)).join(', ')||'—';
    if(typeof value==='object')return 'Structured value';
    return '—';
}
export function sectionPreview(section,value,tableCounts){
    if(section.type==='table')return el('p',{className:'cf-muted',text:tableCounts&&Object.hasOwn(tableCounts,section.id)?tableCounts[section.id]+' generated rows · '+(section.columns?.length||0)+' columns':'Dynamic table · '+(section.columns?.length||0)+' columns. Table editor is not included in this module.'});
    if(section.type==='heading')return null;
    if(section.type==='key_value'&&value&&typeof value==='object'&&Array.isArray(section.fields))return dataGrid(section.fields.slice(0,100).map(f=>[f.title||f.label||f.id,displayValue(Object.hasOwn(value,f.id)?value[f.id]:null)]));
    if(section.type==='checklist'&&value&&typeof value==='object'&&Array.isArray(section.items))return el('ul',{className:'cf-doc-checklist'},section.items.slice(0,100).map(item=>el('li',{text:(Object.hasOwn(value,item)&&value[item]===true?'✓ ':'○ ')+String(item)})));
    return el('p',{className:'cf-doc-content',text:displayValue(value)});
}
export function previewSections(doc){
    return doc.structure_snapshot.sections.length?el('div',{className:'cf-doc-sections'},doc.structure_snapshot.sections.map(s=>el('section',{className:'cf-doc-section'},el('h3',{text:s.title}),sectionPreview(s,doc.content.sections[s.id],doc.tableCounts)))):createEmptyState({title:'No sections yet',message:'Add a text section to start writing.'});
}
