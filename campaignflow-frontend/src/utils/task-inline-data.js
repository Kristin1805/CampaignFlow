import { allowedTaskTransitions,checkedStatusResult,checkedTask,taskPatch } from './task-data.js';
import { launchFromUtcInput } from './campaign-data.js';

export const INLINE_MANAGEMENT_FIELDS=Object.freeze(['priority','assignee_id','due_at','estimated_hours','actual_hours']);
export const TERMINAL_INLINE_STATUSES=Object.freeze(['completed','cancelled']);

export function inlineTaskFields(access,row){
    return {status:Boolean(access.canContribute&&allowedTaskTransitions(row.status).length),...Object.fromEntries(INLINE_MANAGEMENT_FIELDS.map(field=>[field,Boolean(access.canManage)]))};
}

// All values are normalized/validated using the same contract as the full edit page.
// Never send more than a single changed field.
export function inlineTaskChange(access,row,field,raw){
    if(field==='status'){
        if(!access.canContribute)throw new TypeError('Status change is not permitted');
        if(raw===row.status)return null;
        if(!allowedTaskTransitions(row.status).includes(raw))throw new TypeError('Invalid status transition');
        return {kind:'status',value:raw,confirm:TERMINAL_INLINE_STATUSES.includes(raw)};
    }
    if(!access.canManage||!INLINE_MANAGEMENT_FIELDS.includes(field))throw new TypeError('Inline update is not permitted');
    const value=field==='due_at'?launchFromUtcInput(raw):field==='assignee_id'?(raw===''||raw===null?null:raw):['estimated_hours','actual_hours'].includes(field)&&typeof raw==='string'?raw.trim():raw;
    const patch=taskPatch(row,{[field]:value});
    return Object.keys(patch).length?{kind:'update',patch,confirm:false}:null;
}

export async function persistInlineTaskChange(api,workspaceId,campaignId,row,change,options){
    checkedTask(row,campaignId,row.id);
    if(change.kind==='status'){
        if(!allowedTaskTransitions(row.status).includes(change.value))throw new TypeError('Invalid status transition');
        const result=checkedStatusResult(await api.changeStatus(workspaceId,row.id,change.value,options),row.id,change.value);
        // Status API deliberately returns only id/status/updated_at, not a full task.
        return checkedTask({...row,status:result.status,updated_at:result.updated_at},campaignId,row.id);
    }
    if(change.kind!=='update'||Object.keys(change.patch||{}).length!==1||!INLINE_MANAGEMENT_FIELDS.includes(Object.keys(change.patch)[0]))throw new TypeError('Invalid inline patch');
    const field=Object.keys(change.patch)[0];
    const updated=checkedTask(await api.update(workspaceId,campaignId,row.id,change.patch,options),campaignId,row.id);
    if(field==='due_at'){
        // Django may return a different timezone offset for the same instant.
        const requested=change.patch[field];
        if(requested===null?updated[field]!==null:(!updated[field]||Date.parse(updated[field])!==Date.parse(requested)))throw new TypeError('Deadline update not confirmed');
    }else if(updated[field]!==change.patch[field])throw new TypeError('Inline update not confirmed');
    return updated;
}

export function needsInlineRefresh(error,info){
    return Boolean(info.uncertain||[401,403,404,409].includes(error?.status)||(error?.status===400&&info.fields.status));
}
