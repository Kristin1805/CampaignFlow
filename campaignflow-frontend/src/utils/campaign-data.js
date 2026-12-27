import { isWorkspaceId } from '../services/organizations.js';

export const CAMPAIGN_PAGE_SIZE = 20;
export const CAMPAIGN_NAME_LIMIT = 255;
export const CAMPAIGN_STATUSES = Object.freeze(['draft','planning','active','paused','completed','cancelled']);
export const CAMPAIGN_ORDERINGS = Object.freeze(['-created_at','created_at','name','-name','starts_on','-starts_on','launch_at','-launch_at']);
const TRANSITIONS = Object.freeze({ draft: Object.freeze(['planning','cancelled']), planning: Object.freeze(['active','cancelled']), active: Object.freeze(['paused','completed','cancelled']), paused: Object.freeze(['active','cancelled']), completed: Object.freeze([]), cancelled: Object.freeze([]) });
const FIELDS = Object.freeze(['client_id','name','description','goal','starts_on','ends_on','launch_at','budget_total']);
const roles = new Set(['admin','manager','member','guest']);
const statusSet = new Set(CAMPAIGN_STATUSES), orderSet = new Set(CAMPAIGN_ORDERINGS);
export const campaignStatusLabel = value => statusSet.has(value) ? value[0].toUpperCase()+value.slice(1) : 'Unknown';
export const campaignStatusTone = value => ({ draft:'neutral', planning:'info', active:'success', paused:'warning', completed:'success', cancelled:'danger' }[value] || 'neutral');
export const allowedCampaignTransitions = status => TRANSITIONS[status] && Object.hasOwn(TRANSITIONS,status) ? TRANSITIONS[status] : Object.freeze([]);

export function campaignPermissions(role) {
    return { view: roles.has(role), manage: role==='admin'||role==='manager', archive:role==='admin', viewClients:['admin','manager','member'].includes(role) };
}
export function captureCampaignContext(state) {
    const {auth,workspace}=state||{};
    const current=workspace?.current, permissions=campaignPermissions(current?.role);
    if(auth?.status!=='authenticated'||typeof auth.user?.id!=='string'||!auth.user.id||workspace?.status!=='ready'||!isWorkspaceId(workspace.id)||current?.id!==workspace.id||!permissions.view)return null;
    return Object.freeze({userId:auth.user.id,workspaceId:workspace.id,role:current.role,timezone:typeof current.timezone==='string'?current.timezone:null,canManage:permissions.manage,canArchive:permissions.archive,canViewClients:permissions.viewClients});
}
export function matchesCampaignContext(snapshot,state){
    const current=captureCampaignContext(state);
    return Boolean(snapshot&&current&&snapshot.userId===current.userId&&snapshot.workspaceId===current.workspaceId&&snapshot.role===current.role&&snapshot.timezone===current.timezone);
}
export function validCalendarDate(value){
    if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(value)||value.startsWith('0000'))return false;
    const date=new Date(value+'T00:00:00Z');
    return Number.isFinite(date.getTime())&&date.toISOString().slice(0,10)===value;
}
export function validTimestamp(value){
    if(typeof value!=='string'||value.length>64||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/.test(value)||!validCalendarDate(value.slice(0,10)))return false;
    const [,time]=value.split('T');
    if(Number(time.slice(0,2))>23||Number(time.slice(3,5))>59||Number(time.slice(6,8))>59)return false;
    const stamp=Date.parse(value);return Number.isFinite(stamp)&&new Date(stamp).getUTCFullYear()>=1&&new Date(stamp).getUTCFullYear()<=9999;
}
export function utcInputValue(value){return validTimestamp(value)?new Date(value).toISOString().slice(0,19):'';}
export function launchFromUtcInput(value){
    if(value==='')return null;
    if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?$/.test(value))throw new TypeError('Invalid launch date and time');
    const instant=value.length===16?value+':00Z':value+'Z';
    if(!validTimestamp(instant))throw new TypeError('Invalid launch date and time');
    return new Date(instant).toISOString();
}
export function agencyCalendarDate(timestamp,timezone){
    if(!validTimestamp(timestamp)||typeof timezone!=='string'||!timezone)return null;
    try{
        const parts=new Intl.DateTimeFormat('en-CA',{timeZone:timezone,year:'numeric',month:'2-digit',day:'2-digit',calendar:'gregory',numberingSystem:'latn'}).formatToParts(new Date(timestamp));
        const get=type=>parts.find(p=>p.type===type)?.value;
        return `${get('year').padStart(4,'0')}-${get('month')}-${get('day')}`;
    }catch{return null;}
}
export function normalizeBudget(value){
    if(value===null||value==='')return null;
    if(typeof value!=='string'||!/^\d+(?:\.\d{1,2})?$/.test(value)||value.length>32)throw new TypeError('Invalid campaign budget');
    const [integer,fraction='']=value.split('.');const units=integer.replace(/^0+(?=\d)/,'');
    if(units.length>10)throw new TypeError('Invalid campaign budget');
    return units+'.'+fraction.padEnd(2,'0');
}
function validMoney(value){try{return typeof value==='string'&&value===normalizeBudget(value);}catch{return false;}}
export function campaignBudgetLabel(value){
    if(value===null)return '—';
    if(!validMoney(value))return '—';
    const [units,fraction]=value.split('.');return units.replace(/\B(?=(\d{3})+(?!\d))/g,',')+'.'+fraction;
}
export function campaignTimestampLabel(value,timezone='UTC'){
    if(!validTimestamp(value))return '—';
    try{return new Intl.DateTimeFormat(undefined,{timeZone:timezone||'UTC',dateStyle:'medium',timeStyle:'short'}).format(new Date(value))+' ('+(timezone||'UTC')+')';}
    catch{return new Date(value).toISOString();}
}
export function campaignPayload(values,{partial=false}={}){
    if(!values||typeof values!=='object'||Array.isArray(values)||Object.keys(values).some(key=>!FIELDS.includes(key)))throw new TypeError('Invalid campaign fields');
    if(!partial&&!Object.hasOwn(values,'name'))throw new TypeError('Campaign name is required');
    const result={};
    for(const key of FIELDS){
        if(!Object.hasOwn(values,key))continue;const value=values[key];
        if(key==='name'){
            if(typeof value!=='string'||!value.trim()||[...value.trim()].length>CAMPAIGN_NAME_LIMIT)throw new TypeError('Invalid campaign name');result[key]=value.trim();
        }else if(key==='description'||key==='goal'){
            if(typeof value!=='string')throw new TypeError('Invalid campaign text');result[key]=value.trim();
        }else if(key==='client_id'){
            if(value!==null&&!isWorkspaceId(value))throw new TypeError('Invalid client ID');result[key]=value;
        }else if(key==='starts_on'||key==='ends_on'){
            if(value!==null&&!validCalendarDate(value))throw new TypeError('Invalid campaign date');result[key]=value;
        }else if(key==='launch_at'){
            if(value!==null&&!validTimestamp(value))throw new TypeError('Launch date requires an explicit timezone');result[key]=value;
        }else if(key==='budget_total')result[key]=normalizeBudget(value);
    }
    if(result.starts_on&&result.ends_on&&result.starts_on>result.ends_on)throw new TypeError('Invalid campaign date range');
    return result;
}
export function validateCampaignForm(raw,{timezone=null}={}){
    const fields={}, values={};
    const name=typeof raw.name==='string'?raw.name.trim():'';
    if(!name||[...name].length>CAMPAIGN_NAME_LIMIT)fields.name='Enter a campaign name of 1–255 characters.';values.name=name;
    for(const key of ['description','goal'])values[key]=typeof raw[key]==='string'?raw[key].trim():'';
    values.client_id=raw.client_id||null;if(values.client_id!==null&&!isWorkspaceId(values.client_id))fields.client_id='Select a valid client.';
    for(const key of ['starts_on','ends_on']){values[key]=raw[key]||null;if(values[key]&&!validCalendarDate(values[key]))fields[key]='Enter a valid calendar date.';}
    if(!fields.starts_on&&!fields.ends_on&&values.starts_on&&values.ends_on&&values.starts_on>values.ends_on)fields.ends_on='End date must be on or after start date.';
    try{values.launch_at=launchFromUtcInput(raw.launch_at||'');}catch{fields.launch_at='Enter a valid UTC launch date and time.';}
    const localDate=values.launch_at&&agencyCalendarDate(values.launch_at,timezone);
    if(localDate&&!fields.starts_on&&!fields.ends_on&&((values.starts_on&&localDate<values.starts_on)||(values.ends_on&&localDate>values.ends_on)))fields.launch_at='Launch date must fall within the campaign dates in the agency time zone.';
    try{values.budget_total=normalizeBudget(typeof raw.budget_total==='string'?raw.budget_total.trim():raw.budget_total??null);}catch{fields.budget_total='Enter a non-negative amount with up to 10 whole digits and 2 decimal places.';}
    return {values,fields};
}
export function campaignPatch(initial,values){
    const next=campaignPayload(values,{partial:true});const patch={};
    for(const [key,value] of Object.entries(next)){
        const before=initial[key];
        // UTC UI displays seconds; do not silently rewrite an unchanged timestamp or create a new revision.
        if(key==='launch_at'&&utcInputValue(before)===utcInputValue(value))continue;
        if(key==='budget_total'&&normalizeBudget(before)===value)continue;
        if(['name','description','goal'].includes(key)&&typeof before==='string'&&before.trim()===value)continue;
        if(before!==value)patch[key]=value;
    }
    return patch;
}
export function checkedCampaign(raw,workspaceId,campaignId){
    if(!isWorkspaceId(workspaceId)||!raw||raw.workspace_id!==workspaceId||!isWorkspaceId(raw.id)||(campaignId!==undefined&&raw.id!==campaignId)||
        (raw.client_id!==null&&!isWorkspaceId(raw.client_id))||typeof raw.name!=='string'||!raw.name.trim()||[...raw.name].length>CAMPAIGN_NAME_LIMIT||typeof raw.description!=='string'||typeof raw.goal!=='string'||!statusSet.has(raw.status)||
        (raw.starts_on!==null&&!validCalendarDate(raw.starts_on))||(raw.ends_on!==null&&!validCalendarDate(raw.ends_on))||(raw.starts_on&&raw.ends_on&&raw.starts_on>raw.ends_on)||
        (raw.launch_at!==null&&!validTimestamp(raw.launch_at))||(raw.budget_total!==null&&!validMoney(raw.budget_total))||!Number.isSafeInteger(raw.revision)||raw.revision<0||!isWorkspaceId(raw.created_by_id)||
        raw.is_archived!==false||raw.archived_at!==null||!validTimestamp(raw.created_at)||!validTimestamp(raw.updated_at))throw new TypeError('Invalid or out-of-scope campaign response');
    return Object.fromEntries([...FIELDS,'id','workspace_id','status','revision','created_by_id','is_archived','archived_at','created_at','updated_at'].map(key=>[key,raw[key]]));
}
const normalizeSearch=value=>Array.from(typeof value==='string'?value.trim():'').slice(0,CAMPAIGN_NAME_LIMIT).join('');
export function readCampaignFilters(query=new URLSearchParams()){
    const p=query.get('page'),page=p&&/^[1-9]\d*$/.test(p)?Number(p):1;
    const status=query.get('status'),ordering=query.get('ordering'),clientId=query.get('client_id');
    return {search:normalizeSearch(query.get('search')),status:statusSet.has(status)?status:'',clientId:isWorkspaceId(clientId)?clientId:null,ordering:orderSet.has(ordering)?ordering:'-created_at',page:Number.isSafeInteger(page)&&page>=1?page:1};
}
export function campaignFilterQuery({search='',status='',clientId=null,ordering='-created_at',page=1}={}){
    const query={};if(normalizeSearch(search))query.search=normalizeSearch(search);if(statusSet.has(status))query.status=status;if(isWorkspaceId(clientId))query.client_id=clientId;if(orderSet.has(ordering)&&ordering!=='-created_at')query.ordering=ordering;if(Number.isSafeInteger(page)&&page>1)query.page=String(page);return query;
}
export function campaignApiQuery({page=1,search='',status='',clientId=null,ordering='-created_at'}={}){
    if(!Number.isSafeInteger(page)||page<1||typeof search!=='string'||[...search].length>CAMPAIGN_NAME_LIMIT||(status!==''&&!statusSet.has(status))||(clientId!==null&&!isWorkspaceId(clientId))||!orderSet.has(ordering))throw new TypeError('Invalid campaign filters');
    return {page,page_size:CAMPAIGN_PAGE_SIZE,search:search.trim()||undefined,status:status||undefined,client_id:clientId||undefined,ordering};
}
export function checkedCampaignPage(raw,workspaceId,{page=1,status='',clientId=null}={}){
    if(!isWorkspaceId(workspaceId)||!Number.isSafeInteger(page)||page<1||!raw||!Number.isSafeInteger(raw.count)||raw.count<0||!Array.isArray(raw.results)||raw.results.length>CAMPAIGN_PAGE_SIZE||raw.results.length>raw.count||
        (raw.next!==null&&typeof raw.next!=='string')||(raw.previous!==null&&typeof raw.previous!=='string'))throw new TypeError('Invalid campaign page');
    const rows=raw.results.map(item=>checkedCampaign(item,workspaceId));
    if(new Set(rows.map(item=>item.id)).size!==rows.length||rows.some(item=>(status&&item.status!==status)||(clientId&&item.client_id!==clientId)))throw new TypeError('Unexpected campaign page contents');
    return {rows,count:raw.count,page,hasNext:raw.next!==null&&page<Number.MAX_SAFE_INTEGER,hasPrevious:raw.previous!==null&&page>1};
}
const messages=value=>(Array.isArray(value)?value:[value]).filter(item=>typeof item==='string').slice(0,3).map(item=>item.slice(0,350)).join(' ');
export function campaignError(error,{mutation=false,list=false}={}){
    const status=error?.status;
    if(mutation&&(!status||status>=500||['aborted','network','timeout','protocol'].includes(error?.kind)))return {message:'The change could not be confirmed. Check current campaign data before retrying.',fields:{},uncertain:true};
    let message=status===401?'Your session has expired. Sign in again.':status===403?'You do not have permission to perform this action, or the request could not be verified.':status===404?(list?'This page or agency is unavailable. Return to the first page.':'This campaign is unavailable or you no longer have access.'):status===429?'Too many requests. Wait before trying again.':status===400?'Check the submitted information.':'Campaign data could not be loaded or updated. Try again.';
    const fields={};if(status===400){for(const key of [...FIELDS,'status']){const text=messages(error.data?.[key]);if(text)fields[key]=text;}
        const global=messages(error.data?.campaign)||messages(error.data?.non_field_errors);if(global)message=global;
        if(fields.status)message=fields.status;
    }
    return {message,fields,uncertain:false};
}
