import {createApiClient} from './api.js';
import {getApiSessionGeneration,reportApiUnauthorized} from './api-session-events.js';
import {requireId} from './organizations.js';
import {checkedPage,pageQuery} from '../utils/task-data.js';
import {validateAttachmentFile,attachmentFormData,checkedAttachment} from '../utils/attachment-data.js';

const collection=(workspaceId,taskId)=>'workspaces/'+requireId(workspaceId)+'/tasks/'+requireId(taskId)+'/attachments/';
const detail=(workspaceId,taskId,attachmentId)=>collection(workspaceId,taskId)+requireId(attachmentId)+'/';
// File transfer uses the same session/CSRF client, with a bounded 120-second
// timeout rather than the standard JSON request's 30-second timeout.
const transferClient=createApiClient({timeoutMs:120_000,onUnauthorized:reportApiUnauthorized,getSessionGeneration:getApiSessionGeneration});
export function createAttachmentApi(client=transferClient){
    return Object.freeze({
        async list(workspaceId,taskId,page=1,{signal}={}){
            const query=pageQuery(page);
            return checkedPage(await client.get(collection(workspaceId,taskId),{query,signal}),page,row=>checkedAttachment(row,taskId));
        },
        async upload(workspaceId,taskId,userId,file,{signal}={}){
            requireId(userId);
            const expected=validateAttachmentFile(file);
            const raw=await client.post(collection(workspaceId,taskId),attachmentFormData(file),{signal});
            const row=checkedAttachment(raw,taskId);
            if(row.uploaded_by_id!==userId||row.original_filename!==expected.name||row.file_size!==expected.size)throw new TypeError('Upload could not be confirmed.');
            return row;
        },
        async download(workspaceId,taskId,row,{signal}={}){
            const attachment=checkedAttachment(row,taskId);
            const blob=await client.get(detail(workspaceId,taskId,attachment.id)+'download/',{signal,responseType:'blob'});
            if(!(blob instanceof Blob)||blob.size!==attachment.file_size||blob.type.toLowerCase()!=='application/octet-stream')throw new TypeError('Unexpected download response.');
            return blob;
        },
        async remove(workspaceId,taskId,attachmentId,{signal}={}){
            if(await client.delete(detail(workspaceId,taskId,attachmentId),{signal})!==null)throw new TypeError('Deletion could not be confirmed.');
        }
    });
}
export const attachmentApi=createAttachmentApi();
