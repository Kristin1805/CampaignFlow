import {isWorkspaceId} from '../services/organizations.js';
import {validTimestamp} from './campaign-data.js';

export const ATTACHMENT_MAX_BYTES=20*1024*1024;
const types=Object.freeze({
    '.pdf':['application/pdf'],
    '.docx':['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
    '.xlsx':['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
    '.png':['image/png'],
    '.jpg':['image/jpeg'],
    '.jpeg':['image/jpeg'],
    '.txt':['text/plain'],
    '.csv':['text/csv','text/plain','application/csv','application/vnd.ms-excel']
});
for(const list of Object.values(types))Object.freeze(list);
export const ATTACHMENT_ACCEPT=Object.keys(types).join(',');
export const attachmentExtension=name=>typeof name==='string'&&name.lastIndexOf('.')>0?name.slice(name.lastIndexOf('.')).toLowerCase():'';
const allowedType=name=>Object.hasOwn(types,attachmentExtension(name))?types[attachmentExtension(name)]:null;
const validName=name=>typeof name==='string'&&name.trim().length>0&&Array.from(name).length<=255&&!/[\\/\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/u.test(name);
export function validateAttachmentFile(file){
    if(!(file instanceof Blob)||typeof file.name!=='string')throw new TypeError('Choose a file to upload.');
    if(!validName(file.name))throw new TypeError('Choose a file with a valid name (up to 255 characters).');
    const mimeTypes=allowedType(file.name);
    if(!mimeTypes)throw new TypeError('Unsupported file type. Use DOCX, XLSX, PDF, PNG, JPG, TXT or CSV.');
    if(file.size===0)throw new TypeError('The file is empty.');
    if(!Number.isSafeInteger(file.size)||file.size>ATTACHMENT_MAX_BYTES)throw new TypeError('Each file must be 20 MB or smaller.');
    const declared=file.type.toLowerCase().split(';')[0].trim();
    // Some browsers provide an empty/generic type for Office files. Supply the
    // canonical MIME only for generic metadata; never override a known mismatch.
    if(declared&&declared!=='application/octet-stream'&&!mimeTypes.includes(declared))throw new TypeError('The file type does not match its extension.');
    return {name:file.name,size:file.size,mime:!declared||declared==='application/octet-stream'?mimeTypes[0]:declared};
}
export function attachmentFormData(file){
    const checked=validateAttachmentFile(file);
    const form=new FormData();
    form.append('file',file.type===checked.mime?file:new Blob([file],{type:checked.mime}),checked.name);
    return form;
}
export function checkedAttachment(raw,taskId,attachmentId){
    if(!isWorkspaceId(taskId)||!raw||!isWorkspaceId(raw.id)||(attachmentId!==undefined&&raw.id!==attachmentId)||raw.task_id!==taskId||!isWorkspaceId(raw.uploaded_by_id)||
        !validName(raw.original_filename)||!allowedType(raw.original_filename)||typeof raw.mime_type!=='string'||raw.mime_type.length>150||!raw.mime_type.trim()||/[\u0000-\u001f\u007f-\u009f]/u.test(raw.mime_type)||
        !Number.isSafeInteger(raw.file_size)||raw.file_size<1||raw.file_size>ATTACHMENT_MAX_BYTES||!validTimestamp(raw.created_at))throw new TypeError('Invalid or out-of-scope attachment.');
    return Object.fromEntries(['id','task_id','uploaded_by_id','original_filename','mime_type','file_size','created_at'].map(key=>[key,raw[key]]));
}
export function attachmentRights(access,campaign,task){
    const view=Boolean(access&&campaign&&task&&isWorkspaceId(access.workspaceId)&&isWorkspaceId(access.userId)&&isWorkspaceId(task.id)&&isWorkspaceId(campaign.id)&&campaign.workspace_id===access.workspaceId&&task.campaign_id===campaign.id&&['admin','manager','member','guest'].includes(access.role));
    const manage=view&&['admin','manager'].includes(access.role);
    const upload=view&&campaign.is_archived===false&&(manage||access.role==='member');
    return Object.freeze({view,upload,canDelete:row=>Boolean(upload&&row?.task_id===task.id&&(manage||row.uploaded_by_id===access.userId))});
}
export function attachmentSize(bytes){
    if(!Number.isSafeInteger(bytes)||bytes<0)return '—';
    if(bytes<1024)return bytes+' B';
    if(bytes<1024*1024)return (bytes/1024).toFixed(bytes<10*1024?1:0)+' KB';
    return (bytes/(1024*1024)).toFixed(1)+' MB';
}
export const attachmentTypeLabel=name=>({'.docx':'Word document','.xlsx':'Excel workbook','.pdf':'PDF document','.jpg':'JPEG image','.jpeg':'JPEG image','.png':'PNG image','.txt':'Text file','.csv':'CSV file'})[attachmentExtension(name)]||'File';
const safeMessage=value=>(Array.isArray(value)?value:[value]).filter(v=>typeof v==='string').slice(0,3).map(v=>v.slice(0,300)).join(' ');
export function attachmentError(error,{mutation=false}={}){
    const status=error?.status;
    const uncertain=mutation&&(!status||status>=500||['timeout','network','protocol','aborted'].includes(error?.kind));
    if(uncertain)return {message:'The change could not be confirmed. Refresh the attachment list and check the result before uploading or deleting again.',requiresRefresh:true,uncertain:true};
    const message=({401:'Your session has expired. Sign in again.',403:'You do not have permission for this action.',404:'This task or attachment is unavailable.',409:'The attachment has changed. Refresh the list.',413:'The server rejected the file size. Choose a smaller file or check the upload limit.',429:'Too many requests. Wait before trying again.'})[status]||
        (status===400?(safeMessage(error.data?.file)||safeMessage(error.data?.attachment)||safeMessage(error.data?.detail)||safeMessage(error.data?.non_field_errors)||'Check the file and try again.'):'Attachments could not be loaded or updated. Try again.');
    return {message,requiresRefresh:[401,403,404,409].includes(status),uncertain:false};
}
