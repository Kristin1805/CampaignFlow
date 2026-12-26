import { isWorkspaceId } from '../services/organizations.js';
import { captureCampaignContext,validCalendarDate,validTimestamp } from './campaign-data.js';

export const DOCUMENT_PAGE_SIZE=20;
export const DOCUMENT_CATEGORIES=Object.freeze(['strategy','brief','content','social_media','influencer','advertising','finance','analytics','feedback','pr','events','operations','custom']);
export const DOCUMENT_STATUSES=Object.freeze(['draft','in_progress','completed']);
const transitions={draft:['in_progress'],in_progress:['draft','completed'],completed:['in_progress']};
export const documentTransitions=status=>Object.hasOwn(transitions,status)?[...transitions[status]]:[];
const specialLabels={pr:'Public relations',influencer:'Influencer marketing',social_media:'Social media'};
export const documentLabel=value=>typeof value==='string'?(Object.hasOwn(specialLabels,value)?specialLabels[value]:value.replaceAll('_',' ').replace(/^./,s=>s.toUpperCase())):'—';
export const documentTone=status=>({draft:'neutral',in_progress:'info',completed:'success'}[status]||'neutral');
export function captureDocumentContext(state){
    const agency=captureCampaignContext(state);
    return agency&&agency.role!=='guest'?agency:null;
}
export function matchesDocumentContext(identity,state){
    const now=captureDocumentContext(state);
    return Boolean(now&&identity&&['userId','workspaceId','role','timezone'].every(key=>now[key]===identity[key]));
}
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
const text=(value,max=Infinity)=>typeof value==='string'&&[...value].length<=max;
const positive=value=>Number.isSafeInteger(value)&&value>=1;
const nonnegative=value=>Number.isSafeInteger(value)&&value>=0;
const dateOrNull=value=>value===null||validCalendarDate(value);
const stampOrNull=value=>value===null||validTimestamp(value);
const requiredText=(value,max)=>text(value,max)&&Boolean(value.trim());
const keys=(value,allowed)=>object(value)&&Object.keys(value).every(key=>allowed.includes(key));
const trim=value=>typeof value==='string'?value.trim():value;
const querySearch=value=>Array.from(typeof value==='string'?value.trim():'').slice(0,255).join('');
export const sectionId=value=>typeof value==='string'&&/^[a-z][a-z0-9_-]{0,99}$/.test(value);
export const docPageQuery=page=>{if(!positive(page))throw new TypeError('Invalid page');return {page,page_size:DOCUMENT_PAGE_SIZE};};
export function readDocumentFilters(query,manage){
    const status=query.get('status'),category=query.get('category'),campaignId=query.get('campaign_id'),p=query.get('page'),page=/^[1-9]\d*$/.test(p||'')?Number(p):1;
    return {search:querySearch(query.get('search')),status:DOCUMENT_STATUSES.includes(status)?status:'',category:DOCUMENT_CATEGORIES.includes(category)?category:'',campaignId:isWorkspaceId(campaignId)?campaignId:null,archived:Boolean(manage&&query.get('is_archived')==='true'),page:positive(page)?page:1};
}
export function documentQuery(filters={}){
    const {page=1,search='',status='',category='',campaignId=null,archived=false}=filters;
    if(!text(search,255)||status&&!DOCUMENT_STATUSES.includes(status)||category&&!DOCUMENT_CATEGORIES.includes(category)||campaignId!==null&&!isWorkspaceId(campaignId)||typeof archived!=='boolean')throw new TypeError('Invalid filters');
    return {...docPageQuery(page),search:search.trim()||undefined,status:status||undefined,category:category||undefined,campaign_id:campaignId||undefined,is_archived:archived};
}
export function documentRouteQuery(filters){
    const {page,search,status,category,campaign_id,is_archived}=documentQuery(filters);
    return {...(page>1?{page:String(page)}:{}),...(search?{search}:{}),...(status?{status}:{}),...(category?{category}:{}),...(campaign_id?{campaign_id}:{}),...(is_archived?{is_archived:'true'}:{})};
}
export function checkedDocumentPage(raw,page,parse){
    if(!positive(page)||!object(raw)||!nonnegative(raw.count)||!Array.isArray(raw.results)||raw.results.length>DOCUMENT_PAGE_SIZE||raw.results.length>raw.count||![raw.next,raw.previous].every(v=>v===null||typeof v==='string'))throw new TypeError('Invalid document page');
    const rows=raw.results.map(parse);if(new Set(rows.map(r=>r.id)).size!==rows.length)throw new TypeError('Duplicate document identifiers');
    return {rows,count:raw.count,page,hasNext:raw.next!==null&&page<Number.MAX_SAFE_INTEGER,hasPrevious:raw.previous!==null&&page>1};
}
function checkPeriod(start,end){return dateOrNull(start)&&dateOrNull(end)&&(start===null)===(end===null)&&(!end||end!=='9999-12-31'&&start<=end);}
export function checkedDocumentContent(structure,content){
    if(!object(structure)||!positive(structure.schema_version)||!Array.isArray(structure.sections)||structure.sections.length>100||!object(content)||content.schema_version!==structure.schema_version||!object(content.sections))throw new TypeError('Invalid document content');
    const ids=new Set();
    for(const s of structure.sections){
        if(!object(s)||!sectionId(s.id)||ids.has(s.id)||!requiredText(s.title,255)||!text(s.type,30)||!Object.hasOwn(content.sections,s.id))throw new TypeError('Invalid document section');
        ids.add(s.id);
    }
    if(Object.keys(content.sections).some(id=>!ids.has(id)))throw new TypeError('Unexpected document section');
    return {structure_snapshot:structure,content};
}
const actionKeys=['can_view','can_edit','can_edit_content','can_edit_structure','can_change_status','can_change_owner','can_duplicate','can_archive','can_restore','can_view_versions'];
function actions(value){if(!object(value)||actionKeys.some(key=>typeof value[key]!=='boolean')||value.can_view!==true)throw new TypeError('Invalid document actions');return Object.fromEntries(actionKeys.map(key=>[key,value[key]]));}
export function checkedDocument(raw,workspaceId,{id,campaignId,detail=false}={}){
    if(!object(raw)||!isWorkspaceId(workspaceId)||raw.workspace_id!==workspaceId||!isWorkspaceId(raw.id)||(id&&raw.id!==id)||!isWorkspaceId(raw.campaign_id)||(campaignId&&raw.campaign_id!==campaignId)||!requiredText(raw.campaign_name,255)||!requiredText(raw.title,255)||!text(raw.description,20000)||!DOCUMENT_CATEGORIES.includes(raw.category)||!DOCUMENT_STATUSES.includes(raw.status)||!checkPeriod(raw.period_start,raw.period_end)||typeof raw.is_archived!=='boolean'||!stampOrNull(raw.archived_at)||raw.is_archived!==(raw.archived_at!==null)||!validTimestamp(raw.created_at)||!validTimestamp(raw.updated_at)||!positive(raw.revision)||!nonnegative(raw.latest_version))throw new TypeError('Invalid or out-of-scope document');
    const o=raw.owner,t=raw.template_version;
    if(!object(o)||!isWorkspaceId(o.id)||!['admin','manager','member','guest'].includes(o.role)||!object(o.user)||!isWorkspaceId(o.user.id)||!text(o.user.email,254))throw new TypeError('Invalid document owner');
    if(t!==null&&(!object(t)||!isWorkspaceId(t.id)||!isWorkspaceId(t.template_id)||!positive(t.version)||!requiredText(t.name,255)))throw new TypeError('Invalid template reference');
    return {...Object.fromEntries(['id','workspace_id','campaign_id','campaign_name','title','description','category','status','period_start','period_end','is_archived','archived_at','created_at','updated_at','revision','latest_version'].map(k=>[k,raw[k]])),owner:{id:o.id,role:o.role,user:{id:o.user.id,email:o.user.email}},template_version:t===null?null:{id:t.id,template_id:t.template_id,version:t.version,name:t.name},actions:actions(raw.actions),...(detail?checkedDocumentContent(raw.structure_snapshot,raw.content):{})};
}
export function documentActions(access,doc){
    const view=access&&access.role!=='guest'&&access.workspaceId===doc.workspace_id&&(access.canManage||!doc.is_archived);
    const manage=Boolean(view&&access.canManage),edit=Boolean(view&&!doc.is_archived&&(manage||doc.owner.user.id===access.userId));
    return {edit:edit&&doc.actions.can_edit,content:edit&&doc.actions.can_edit_content&&doc.status!=='completed',structure:edit&&doc.actions.can_edit_structure&&doc.status!=='completed',status:edit&&doc.actions.can_change_status,owner:manage&&edit&&doc.actions.can_change_owner,duplicate:Boolean(view&&!doc.is_archived&&doc.actions.can_duplicate),archive:manage&&!doc.is_archived&&doc.actions.can_archive,restore:manage&&doc.is_archived&&doc.actions.can_restore,versions:Boolean(view&&doc.actions.can_view_versions)};
}
export function checkedTemplate(raw,workspaceId){
    if(!object(raw)||raw.workspace_id!==workspaceId||!isWorkspaceId(raw.id)||!requiredText(raw.name,255)||!text(raw.description)||!DOCUMENT_CATEGORIES.includes(raw.category)||raw.status!=='published'||raw.is_archived!==false||!positive(raw.latest_version)||raw.actions?.can_view!==true)throw new TypeError('Invalid or out-of-scope published template');
    return {id:raw.id,name:raw.name,category:raw.category,latest_version:raw.latest_version,description:raw.description};
}
const common=['title','description','period_start','period_end','owner_id'];
function values(input,allowed,{titleRequired=false}={}){
    if(!keys(input,allowed))throw new TypeError('Invalid document fields');
    const result={...input};
    for(const key of ['title','description'])if(Object.hasOwn(result,key))result[key]=trim(result[key]);
    if((titleRequired||Object.hasOwn(result,'title'))&&!requiredText(result.title,255)||Object.hasOwn(result,'description')&&!text(result.description,20000)||Object.hasOwn(result,'category')&&!DOCUMENT_CATEGORIES.includes(result.category)||Object.hasOwn(result,'owner_id')&&!isWorkspaceId(result.owner_id))throw new TypeError('Invalid document metadata');
    if(Object.hasOwn(result,'period_start')||Object.hasOwn(result,'period_end')){
        if(!checkPeriod(result.period_start,result.period_end))throw new TypeError('Enter both period dates in chronological order, or leave both empty.');
    }
    return result;
}
export function createDocumentPayload(mode,input){
    if(!['blank','generate'].includes(mode))throw new TypeError('Invalid creation mode');
    const result=values(input,[...common,'campaign_id',...(mode==='blank'?['category']:['template_id','template_version_id','populate_placeholders'])],{titleRequired:true});
    if(!isWorkspaceId(result.campaign_id))throw new TypeError('Choose a campaign.');
    if(mode==='generate'&&(!isWorkspaceId(result.template_id)||(Object.hasOwn(result,'template_version_id')&&!isWorkspaceId(result.template_version_id))||typeof result.populate_placeholders!=='boolean'))throw new TypeError('Choose a published template.');
    return result;
}
export function metadataPatch(doc,input){
    if(!positive(doc.revision))throw new TypeError('Invalid document revision');
    const data=values(input,[...common,'category'],{titleRequired:true}),patch={};
    for(const key of Object.keys(data))if(key==='owner_id'?data[key]!==doc.owner.id:data[key]!==doc[key])patch[key]=data[key];
    // Both dates must be sent together to support clearing a reporting period.
    if(Object.hasOwn(patch,'period_start')||Object.hasOwn(patch,'period_end')){patch.period_start=data.period_start;patch.period_end=data.period_end;}
    return Object.keys(patch).length?{...patch,expected_revision:doc.revision}:null;
}
export function checkedPreview(raw,workspaceId,payload){
    if(!object(raw)||raw.workspace_id!==workspaceId||raw.campaign_id!==payload.campaign_id||raw.template_id!==payload.template_id||!isWorkspaceId(raw.template_version_id)||!positive(raw.template_version)||raw.status!=='draft'||raw.title!==payload.title||!DOCUMENT_CATEGORIES.includes(raw.category)||!Array.isArray(raw.warnings)||!Array.isArray(raw.unresolved_placeholders)||!Array.isArray(raw.empty_fields)||!object(raw.tables))throw new TypeError('Invalid generation preview');
    const content=checkedDocumentContent(raw.structure_snapshot,raw.content);
    return {template_version_id:raw.template_version_id,template_version:raw.template_version,title:raw.title,category:raw.category,...content,tableCounts:Object.fromEntries(Object.entries(raw.tables).map(([id,t])=>[id,Array.isArray(t?.rows)?t.rows.length:0])),warnings:raw.warnings.length,unresolved:raw.unresolved_placeholders.length,missing:raw.empty_fields.filter(f=>f?.required===true).length};
}
export function checkedVersion(raw,docId){
    if(!object(raw)||!isWorkspaceId(raw.id)||raw.document_id!==docId||!positive(raw.version_number)||!positive(raw.document_revision)||!text(raw.operation_type,80)||!['snapshot','delta'].includes(raw.storage_type)||!text(raw.summary)||!nonnegative(raw.change_count)||!validTimestamp(raw.created_at))throw new TypeError('Invalid document version');
    return Object.fromEntries(['id','document_id','version_number','document_revision','operation_type','storage_type','summary','change_count','created_at'].map(k=>[k,raw[k]]));
}
export function sectionMutation(doc,kind,{id,value,title}){
    if(!sectionId(id)||!positive(doc.revision)||!validTimestamp(doc.updated_at))throw new TypeError('Invalid section or revision');
    const base={expected_revision:doc.revision,expected_updated_at:doc.updated_at};
    const existing=doc.structure_snapshot.sections.find(s=>s.id===id);
    if(kind==='add'){
        if(existing||doc.structure_snapshot.sections.length>=100||!requiredText(title,255))throw new TypeError('Enter a unique section title (up to 255 characters).');
        return {...base,definition:{id,title:title.trim(),type:'plain_text',required:false}};
    }
    if(kind!=='text'||existing?.type!=='plain_text'||!text(value,10000))throw new TypeError('Invalid text section.');
    return doc.content.sections[id]===value?null:{...base,value};
}
export function checkedEditing(raw,doc,kind,id,value){
    if(!object(raw)||raw.document_id!==doc.id||!positive(raw.revision)||raw.revision<=doc.revision||!validTimestamp(raw.updated_at)||raw.changed!==true)throw new TypeError('Unconfirmed section update');
    const data=checkedDocumentContent(raw.structure_snapshot,raw.content);
    const s=data.structure_snapshot.sections.find(s=>s.id===id);
    if(s?.type!=='plain_text'||kind==='text'&&data.content.sections[id]!==value)throw new TypeError('Unconfirmed section update');
    return raw;
}
export function documentError(error,{mutation=false}={}){
    const status=error?.status,uncertain=mutation&&(!status||status>=500||['timeout','network','protocol','aborted'].includes(error?.kind));
    const refresh=uncertain||[401,403,404,409].includes(status);
    if(uncertain)return {message:'The result could not be confirmed. Check current documents before retrying.',refresh:true};
    const data=error?.data;
    const messageOf=value=>(Array.isArray(value)?value:[value]).filter(v=>typeof v==='string').slice(0,3).map(v=>v.slice(0,300)).join(' ');
    let message=({400:'Check the submitted values.',401:'Sign in again.',403:'You do not have permission for this action.',404:'Document, template or page is unavailable.',409:'The document has changed. Reload before editing.',429:'Too many requests. Please wait.'})[status]||'Documents could not be loaded or updated.';
    if(status===400){
        const messages=['message','non_field_errors','title','description','period_end','period_start','owner_id','status','expected_revision','expected_updated_at','definition','value','content','detail'].map(k=>messageOf(data?.[k])).filter(Boolean);
        if(messages.length)message=messages.slice(0,3).join(' ');
        if(data?.code==='document_incomplete'||Array.isArray(data?.code)&&data.code.includes('document_incomplete'))message='Complete all required document fields before marking it completed.';
    }
    return {message,refresh:refresh||Boolean(status===400&&(data?.expected_revision||data?.expected_updated_at))};
}
