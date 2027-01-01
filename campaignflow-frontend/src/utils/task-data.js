import { isWorkspaceId } from '../services/organizations.js';
import { captureCampaignContext, validTimestamp, utcInputValue, launchFromUtcInput } from './campaign-data.js';

export const TASK_PAGE_SIZE = 20;
export const TASK_STATUSES = Object.freeze(['backlog','todo','in_progress','in_review','changes_requested','approved','completed','cancelled']);
export const TASK_PRIORITIES = Object.freeze(['low','medium','high','urgent']);
export const TASK_FIELDS = Object.freeze(['title','description','priority','estimated_hours','actual_hours','due_at','assignee_id','required_skill_id']);
const choices = Object.freeze({backlog:['todo','cancelled'],todo:['backlog','in_progress','cancelled'],in_progress:['todo','cancelled'],in_review:[],changes_requested:['in_progress','cancelled'],approved:['completed','cancelled'],completed:[],cancelled:[]});
for (const transitions of Object.values(choices)) Object.freeze(transitions);
export const allowedTaskTransitions = status => Object.hasOwn(choices,status)?choices[status]:[];
export const taskStatusLabel = value => ({backlog:'Backlog',todo:'To do',in_progress:'In progress',in_review:'In review',changes_requested:'Changes requested',approved:'Approved',completed:'Completed',cancelled:'Cancelled'}[value]||'Unknown');
export const taskStatusTone = value => ({backlog:'neutral',todo:'neutral',in_progress:'info',in_review:'warning',changes_requested:'warning',approved:'success',completed:'success',cancelled:'danger'}[value]||'neutral');
export const priorityLabel = value => TASK_PRIORITIES.includes(value)?value[0].toUpperCase()+value.slice(1):'Unknown';
export const priorityTone = value => ({low:'neutral',medium:'info',high:'warning',urgent:'danger'}[value]||'neutral');
export function taskPermissions(role){
    const manage=role==='admin'||role==='manager';
    return {view:['admin','manager','member','guest'].includes(role),manage,contribute:manage||role==='member'};
}
export function captureTaskContext(state){
    const agency=captureCampaignContext(state);if(!agency)return null;
    const permissions=taskPermissions(agency.role);
    return Object.freeze({...agency,canManage:permissions.manage,canContribute:permissions.contribute});
}
export function matchesTaskContext(snapshot,state){
    const now=captureTaskContext(state);
    return Boolean(snapshot&&now&&['userId','workspaceId','role','timezone'].every(key=>now[key]===snapshot[key]));
}
export function normalizeHours(value,{signed=false}={}){
    if(typeof value!=='string'||value.length>32||!/^[-]?\d+(?:\.\d{1,2})?$/.test(value))throw new TypeError('Invalid hours');
    const negative=value.startsWith('-');if(negative&&!signed)throw new TypeError('Invalid hours');
    const [digits,fraction='']=value.replace(/^-/,'').split('.'),whole=digits.replace(/^0+(?=\d)/,'');
    if(whole.length>8)throw new TypeError('Invalid hours');
    return (negative?'-':'')+whole+'.'+fraction.padEnd(2,'0');
}
function validHours(value,signed=false){try{return normalizeHours(value,{signed})===value;}catch{return false;}}
const nullableId=value=>value===null||isWorkspaceId(value);
const nullableStamp=value=>value===null||validTimestamp(value);
const textField=(value,max=Infinity)=>typeof value==='string'&&[...value].length<=max;
export function taskPayload(values,{partial=false}={}){
    if(!values||typeof values!=='object'||Array.isArray(values)||Object.keys(values).some(key=>!TASK_FIELDS.includes(key)))throw new TypeError('Invalid task fields');
    if(!partial&&!Object.hasOwn(values,'title'))throw new TypeError('Title is required');
    const result={};
    for(const key of TASK_FIELDS){
        if(!Object.hasOwn(values,key))continue;const value=values[key];
        if(key==='title'){if(!textField(value)||!value.trim()||[...value.trim()].length>255)throw new TypeError('Invalid title');result[key]=value.trim();}
        else if(key==='description'){if(typeof value!=='string')throw new TypeError('Invalid description');result[key]=value.trim();}
        else if(key==='priority'){if(!TASK_PRIORITIES.includes(value))throw new TypeError('Invalid priority');result[key]=value;}
        else if(key==='estimated_hours'||key==='actual_hours')result[key]=normalizeHours(value);
        else if(key==='due_at'){if(!nullableStamp(value))throw new TypeError('Invalid due timestamp');result[key]=value;}
        else {if(!nullableId(value))throw new TypeError('Invalid reference UUID');result[key]=value;}
    }
    return result;
}
export function validateTaskForm(raw){
    const fields={},values={};
    for(const key of TASK_FIELDS){
        let value=raw[key];
        if(key==='due_at'){try{value=launchFromUtcInput(value||'');}catch{fields[key]='Enter a valid UTC deadline.';continue;}}
        if(key==='assignee_id'||key==='required_skill_id')value=value||null;
        if(key==='estimated_hours'||key==='actual_hours')value=typeof value==='string'?value.trim():value;
        try{Object.assign(values,taskPayload({[key]:value},{partial:true}));}
        catch{fields[key]=({title:'Enter a task title of 1–255 characters.',estimated_hours:'Enter non-negative hours with up to 8 whole digits and 2 decimals.',actual_hours:'Enter non-negative hours with up to 8 whole digits and 2 decimals.',priority:'Select a priority.',description:'Enter valid text.',assignee_id:'Select a valid member.',required_skill_id:'Select a valid skill.',due_at:'Enter a valid UTC deadline.'})[key];}
    }
    return {values,fields};
}
export function taskPatch(initial,values){
    const patch={};
    for(const [key,value] of Object.entries(taskPayload(values,{partial:true}))){
        if(key==='due_at'&&utcInputValue(initial[key])===utcInputValue(value))continue;
        if(['title','description'].includes(key)&&initial[key].trim()===value)continue;
        if(initial[key]!==value)patch[key]=value;
    }
    return patch;
}
export function checkedTask(raw,campaignId,taskId){
    if(!isWorkspaceId(campaignId)||!raw||!isWorkspaceId(raw.id)||(taskId!==undefined&&raw.id!==taskId)||raw.campaign_id!==campaignId||
        !nullableId(raw.assignee_id)||!nullableId(raw.required_skill_id)||(raw.required_skill_id===null?raw.required_skill_code!==null:(!textField(raw.required_skill_code,100)||!raw.required_skill_code))||
        !textField(raw.title,255)||!raw.title.trim()||typeof raw.description!=='string'||!TASK_STATUSES.includes(raw.status)||!TASK_PRIORITIES.includes(raw.priority)||
        !validHours(raw.estimated_hours)||!validHours(raw.actual_hours)||!nullableStamp(raw.due_at)||!nullableStamp(raw.planned_start)||!nullableStamp(raw.planned_end)||!nullableStamp(raw.latest_start_at)||
        typeof raw.is_critical!=='boolean'||(raw.slack_hours!==null&&!validHours(raw.slack_hours,true))||!validTimestamp(raw.created_at)||!validTimestamp(raw.updated_at))throw new TypeError('Invalid or out-of-scope task');
    return Object.fromEntries([...TASK_FIELDS,'id','campaign_id','required_skill_code','status','planned_start','planned_end','latest_start_at','is_critical','slack_hours','created_at','updated_at'].map(key=>[key,raw[key]]));
}
export function checkedPage(raw,page,parse){
    if(!Number.isSafeInteger(page)||page<1||!raw||!Number.isSafeInteger(raw.count)||raw.count<0||!Array.isArray(raw.results)||raw.results.length>TASK_PAGE_SIZE||raw.results.length>raw.count||
        (raw.next!==null&&typeof raw.next!=='string')||(raw.previous!==null&&typeof raw.previous!=='string'))throw new TypeError('Invalid paginated response');
    const rows=raw.results.map(parse);if(new Set(rows.map(row=>row.id)).size!==rows.length)throw new TypeError('Duplicate IDs');
    return {rows,count:raw.count,page,hasNext:raw.next!==null&&page<Number.MAX_SAFE_INTEGER,hasPrevious:page>1&&raw.previous!==null};
}
export function pageQuery(page=1){if(!Number.isSafeInteger(page)||page<1)throw new TypeError('Invalid page number');return {page,page_size:TASK_PAGE_SIZE};}
export function readTaskQuery(query=new URLSearchParams()){
    const raw=query.get('page'),page=/^[1-9]\d*$/.test(raw||'')?Number(raw):1;
    return {page:Number.isSafeInteger(page)?page:1,skill:Array.from((query.get('skill')||'').trim()).slice(0,100).join('')};
}
export function taskListQuery({page=1,skill=''}={}){
    if(!textField(skill,100))throw new TypeError('Invalid skill code');return {...pageQuery(page),skill:skill.trim()||undefined};
}
export function checkedSkill(row){
    if(!row||!isWorkspaceId(row.id)||!textField(row.code,100)||!row.code||typeof row.name!=='string'||!row.name.trim())throw new TypeError('Invalid skill');
    return {id:row.id,code:row.code,name:row.name};
}
export function memberLabel(member,userId){return member.user_id===userId?'You ('+member.role+')':member.role[0].toUpperCase()+member.role.slice(1)+' · '+member.id;}
export function checkedStatusResult(row,id,status){
    if(!row||row.id!==id||row.status!==status||!TASK_STATUSES.includes(status)||!validTimestamp(row.updated_at))throw new TypeError('Unconfirmed task status');
    return {id,status,updated_at:row.updated_at};
}
function checkedTaskChild(row,id){
    if(!row||!isWorkspaceId(row.id)||row.task_id!==id||!validTimestamp(row.created_at))throw new TypeError('Invalid task child');
}
export function checkedComment(row,id){
    checkedTaskChild(row,id);if(!isWorkspaceId(row.author_id)||!textField(row.content,5000)||!row.content.trim()||!validTimestamp(row.updated_at))throw new TypeError('Invalid comment');
    return {id:row.id,task_id:id,author_id:row.author_id,content:row.content,created_at:row.created_at,updated_at:row.updated_at};
}
export function commentPayload(content){if(typeof content!=='string'||!content.trim()||[...content.trim()].length>5000)throw new TypeError('Invalid comment');return {content:content.trim()};}
export const canModifyComment=(access,row)=>access.canContribute&&(access.canManage||row.author_id===access.userId);
export function checkedHistory(raw,id){
    if(!raw||raw.task_id!==id||!Array.isArray(raw.history))throw new TypeError('Invalid status history');
    return unique(raw.history.map(row=>{checkedTaskChild(row,id);if(!TASK_STATUSES.includes(row.previous_status)||!TASK_STATUSES.includes(row.new_status)||!isWorkspaceId(row.changed_by_id))throw new TypeError('Invalid history item');return {id:row.id,previous_status:row.previous_status,new_status:row.new_status,changed_by_id:row.changed_by_id,created_at:row.created_at};}));
}
export function checkedActivity(row,id){
    checkedTaskChild(row,id);if(!isWorkspaceId(row.actor_id)||!textField(row.action,100)||!row.action)throw new TypeError('Invalid activity');
    // Metadata can contain opaque internal fields. Only render the verified action and actor.
    return {id:row.id,actor_id:row.actor_id,action:row.action,created_at:row.created_at};
}
function unique(rows){if(new Set(rows.map(row=>row.id)).size!==rows.length)throw new TypeError('Duplicate IDs');return rows;}
export function checkedDependency(row,id,{incoming=false}={}){
    if(!row||!isWorkspaceId(row.id)||!isWorkspaceId(row.task_id)||!isWorkspaceId(row.depends_on_task_id)||row.task_id===row.depends_on_task_id||(incoming?row.depends_on_task_id!==id:row.task_id!==id)||!validHours(row.lag_hours)||!validTimestamp(row.created_at))throw new TypeError('Invalid dependency');
    return {id:row.id,task_id:row.task_id,depends_on_task_id:row.depends_on_task_id,lag_hours:row.lag_hours,created_at:row.created_at};
}
export function checkedDependencies(raw,id){
    if(!raw||raw.task_id!==id||!Array.isArray(raw.dependencies)||!Array.isArray(raw.dependents))throw new TypeError('Invalid dependencies');
    return {dependencies:unique(raw.dependencies.map(row=>checkedDependency(row,id))),dependents:unique(raw.dependents.map(row=>checkedDependency(row,id,{incoming:true})))};
}
export function dependencyPayload(id,target,lag){
    if(!isWorkspaceId(id)||!isWorkspaceId(target)||id===target)throw new TypeError('Invalid prerequisite task');
    return {depends_on_task_id:target,lag_hours:normalizeHours(lag)};
}
const messages=value=>(Array.isArray(value)?value:[value]).filter(item=>typeof item==='string').slice(0,3).map(item=>item.slice(0,350)).join(' ');
export function taskError(error,{mutation=false}={}){
    const status=error?.status;
    const uncertain=mutation&&(!status||status>=500||['network','timeout','aborted','protocol'].includes(error?.kind));
    if(uncertain)return {message:'The change could not be confirmed. Check current task data before retrying.',fields:{},uncertain};
    const fallback=status===401?'Your session has expired. Sign in again.':status===403?'You do not have permission to perform this action, or the request could not be verified.':status===404?'This resource or page is unavailable.':status===429?'Too many requests. Wait before trying again.':status===400?'Check the submitted information.':'Task data could not be loaded or updated. Try again.';
    const data=status===400?error.data||{}:{},fields={};
    for(const key of [...TASK_FIELDS,'status','content','depends_on_task_id','lag_hours']){const message=messages(data[key]);if(message)fields[key]=message;}
    if(!fields.assignee_id&&messages(data.assignee))fields.assignee_id=messages(data.assignee);
    const blockers=Array.isArray(data.blocking_tasks)?data.blocking_tasks.slice(0,5).map(row=>typeof row?.title==='string'?row.title.slice(0,120):null).filter(Boolean):[];
    const message=messages(data.dependencies)?messages(data.dependencies)+(blockers.length?' '+blockers.join(', '):''):messages(data.approval)||messages(data.non_field_errors)||messages(data.fields)||messages(data.status)||messages(data.depends_on_task_id)||messages(data.content)||messages(data.lag_hours)||fallback;
    return {message,fields,uncertain:false};
}
