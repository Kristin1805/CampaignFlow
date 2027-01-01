import {el,uiId} from '../../utils/ui-dom.js';
import {createAlert,createButton,createEmptyState,createSpinner} from '../../components/ui.js';
import {campaignTimestampLabel} from '../../utils/campaign-data.js';
import {TASK_PAGE_SIZE} from '../../utils/task-data.js';
import {attachmentApi} from '../../services/attachments.js';
import {ATTACHMENT_ACCEPT,attachmentRights,attachmentSize,attachmentTypeLabel,attachmentExtension,validateAttachmentFile,attachmentError} from '../../utils/attachment-data.js';
import {saveAttachmentBlob} from '../../utils/file-download.js';
import {taskCard,taskPager} from './task-ui.js';

export function buildAttachments(access,campaign,task,mutate,{api=attachmentApi,saveBlob=saveAttachmentBlob}={}){
    const {scope,workspaceId,userId}=access,rights=attachmentRights(access,campaign,task);
    const feedback=el('div',{attrs:{'aria-live':'polite'}}),files=el('div',{className:'cf-attachment-files'}),count=el('span',{className:'cf-muted'});
    const refresh=createButton({label:'Refresh attachments',variant:'outline',onClick:()=>void load(1)});
    const panel=taskCard(el('div',{className:'cf-task-header'},el('h2',{text:'Attachments'}),el('div',{className:'cf-page-actions'},count,refresh)),feedback);
    if(!rights.view){panel.replaceChildren(el('h2',{text:'Attachments'}),createAlert({tone:'warning',message:'Attachments are unavailable.'}));return panel;}
    const fieldId=uiId('attachment-file'),selectedLabel=el('span',{className:'cf-attachment-selected',attrs:{'aria-live':'polite'}}),input=el('input',{className:'cf-attachment-input',attrs:{id:fieldId,type:'file',accept:ATTACHMENT_ACCEPT,'aria-describedby':fieldId+'-hint'}});
    const clear=createButton({label:'Clear file',variant:'ghost',onClick:()=>choose(null)}),upload=createButton({label:'Upload file',onClick:()=>void uploadFile()});
    const drop=el('div',{className:'cf-attachment-drop'},el('div',{className:'cf-attachment-drop-inner'},el('span',{className:'cf-attachment-upload-icon',attrs:{'aria-hidden':'true'},text:'↑'}),el('strong',{text:'Drag and drop a file here'}),el('label',{className:'cf-attachment-picker cf-button cf-button--outline',attrs:{for:fieldId},text:'Choose file'}),input,el('p',{className:'cf-muted',attrs:{id:fieldId+'-hint'},text:'DOCX, XLSX, PDF, PNG, JPG, TXT or CSV · up to 20 MB'})),el('div',{className:'cf-attachment-selection'},selectedLabel,el('div',{className:'cf-page-actions'},clear,upload)));
    if(rights.upload)panel.append(drop);
    panel.append(files);
    let selected=null,data=null,loading=false,busy=false,needsRefresh=false,currentPage=1,downloadButtons=[];
    const notice=(message,tone='danger')=>feedback.replaceChildren(createAlert({tone,message}));
    const usable=()=>access.active()&&!loading&&!busy&&!needsRefresh;
    function updateControls(){
        if(!access.active())return;
        const locked=loading||busy||needsRefresh;
        input.disabled=locked;clear.disabled=locked||!selected;upload.disabled=locked||!selected;
        drop.dataset.disabled=String(locked);
        refresh.disabled=loading||busy;
        for(const [button,enabled] of downloadButtons)button.disabled=locked||!enabled;
        files.setAttribute('aria-busy',String(loading||busy));
    }
    function choose(file){
        if(!usable()||!rights.upload)return;
        selected=null;input.value='';selectedLabel.textContent='';feedback.replaceChildren();
        if(file){
            try{const info=validateAttachmentFile(file);selected=file;selectedLabel.textContent=info.name+' · '+attachmentSize(info.size);}
            catch(error){notice(error.message);}
        }
        updateControls();
    }
    if(rights.upload){
        scope.listen(input,'change',()=>choose(input.files?.[0]??null));
        scope.listen(drop,'dragover',event=>{event.preventDefault();if(usable())drop.dataset.dragging='true';if(event.dataTransfer)event.dataTransfer.dropEffect=usable()?'copy':'none';});
        scope.listen(drop,'dragleave',event=>{if(!event.relatedTarget||!(event.relatedTarget instanceof Node)||!drop.contains(event.relatedTarget))delete drop.dataset.dragging;});
        scope.listen(drop,'drop',event=>{
            event.preventDefault();delete drop.dataset.dragging;if(!usable())return;
            const dropped=event.dataTransfer?.files;
            if(dropped?.length!==1){choose(null);notice('Select one file at a time.');return;}
            choose(dropped[0]);
        });
    }
    scope.onCleanup(()=>{selected=null;data=null;downloadButtons=[];input.value='';});
    function action(label,row,onClick,variant='outline'){
        const button=createButton({label,ariaLabel:label+' '+row.original_filename,variant,onClick});
        downloadButtons.push([button,true]);return button;
    }
    function render(){
        if(!access.active()||!data)return;
        downloadButtons=[];count.textContent=data.count+' '+(data.count===1?'file':'files');
        const list=data.rows.length?el('ul',{className:'cf-attachment-list'},data.rows.map(row=>{
            const extension=attachmentExtension(row.original_filename).slice(1).toUpperCase();
            const initials=row.uploaded_by_id===userId?'You':'User · '+row.uploaded_by_id.slice(0,8);
            return el('li',{className:'cf-attachment-row'},el('span',{className:'cf-attachment-file-type',attrs:{'aria-hidden':'true'},text:extension}),
                el('div',{className:'cf-attachment-info'},el('strong',{text:row.original_filename}),el('span',{className:'cf-muted',text:attachmentTypeLabel(row.original_filename)+' · '+attachmentSize(row.file_size)}),el('span',{className:'cf-muted',text:'Uploaded by '+initials+' · '+campaignTimestampLabel(row.created_at,access.timezone)})),
                el('div',{className:'cf-attachment-actions'},action('Download',row,()=>void download(row)),rights.canDelete(row)&&action('Delete',row,()=>void remove(row),'ghost')));
        })):createEmptyState({title:'No attachments yet',message:rights.upload?'Upload a file to attach it to this task.':'There are no files attached to this task.'});
        const pager=taskPager(data,next=>void load(next),'Attachment pages');
        for(const button of pager.querySelectorAll('button'))downloadButtons.push([button,!button.disabled]);
        files.replaceChildren(list,...(data.count>TASK_PAGE_SIZE?[pager]:[]));updateControls();
    }
    async function load(page=1,{preserveFeedback=false,afterMutation=false}={}){
        if(!access.active()||loading||busy&&!afterMutation)return false;
        loading=true;currentPage=page;data=null;downloadButtons=[];count.textContent='';
        if(!preserveFeedback)feedback.replaceChildren();
        files.replaceChildren(createSpinner({label:'Loading attachments…'}));updateControls();
        let fallback=false;
        try{
            const result=await scope.runLatest('task-attachments',signal=>api.list(workspaceId,task.id,page,{signal}),value=>{data=value;needsRefresh=false;render();});
            return result.status==='success';
        }catch(error){
            if(!access.active())return false;
            if(error?.status===404&&page>1){fallback=true;}
            else{needsRefresh=true;notice(attachmentError(error).message);files.replaceChildren(el('p',{className:'cf-muted',text:'Refresh attachments to try again.'}));}
            return false;
        }finally{
            loading=false;if(access.active())updateControls();
            if(fallback&&access.active())void load(1,{preserveFeedback,afterMutation});
        }
    }
    async function download(row){
        if(!usable()||!data?.rows.includes(row))return;
        busy=true;feedback.replaceChildren();updateControls();notice('Preparing download…','info');
        try{
            const blob=await api.download(workspaceId,task.id,row,{signal:scope.signal});
            if(access.active()&&saveBlob(blob,row.original_filename,scope))notice('Download started.','success');
        }catch(error){if(access.active()){
            const info=attachmentError(error);notice(info.message);
            if(info.requiresRefresh){needsRefresh=true;data=null;files.replaceChildren(el('p',{className:'cf-muted',text:'Refresh attachments to check the current files.'}));count.textContent='';}
        }}finally{busy=false;updateControls();}
    }
    async function write({confirmation,action:perform,onSuccess}){
        if(!usable()||!rights.upload)return;
        busy=true;feedback.replaceChildren();updateControls();
        try{
            const outcome=await mutate({confirmation,
                action:async()=>{if(!access.active())throw new Error('Task access changed');return perform(scope.signal);},
                onSuccess:async()=>{if(access.active())await onSuccess();},
                onError:(error)=>{
                    if(!access.active())return;
                    const info=attachmentError(error,{mutation:true});notice(info.message);
                    if(info.requiresRefresh){needsRefresh=true;selected=null;selectedLabel.textContent='';input.value='';data=null;count.textContent='';files.replaceChildren(el('p',{className:'cf-muted',text:'Refresh attachments to check the current files.'}));}
                }
            });
            if(outcome==='busy'&&access.active())notice('Another task update is running. Wait and try again.','warning');
        }finally{busy=false;updateControls();}
    }
    async function uploadFile(){
        if(!usable()||!selected||!rights.upload)return;
        const file=selected;
        try{validateAttachmentFile(file);}catch(error){notice(error.message);return;}
        await write({action:signal=>{notice('Uploading file…','info');return api.upload(workspaceId,task.id,userId,file,{signal});},onSuccess:async()=>{
            selected=null;selectedLabel.textContent='';input.value='';
            notice('File uploaded.','success');await load(1,{preserveFeedback:true,afterMutation:true});
        }});
    }
    async function remove(row){
        if(!usable()||!data?.rows.includes(row)||!rights.canDelete(row))return;
        const targetPage=Math.max(1,Math.min(currentPage,Math.ceil((data.count-1)/TASK_PAGE_SIZE)));
        await write({confirmation:{title:'Delete attachment?',message:'Remove '+row.original_filename+' from this task? The backend retains the deletion record.',confirmLabel:'Delete attachment',danger:true},action:signal=>{notice('Deleting attachment…','info');return api.remove(workspaceId,task.id,row.id,{signal});},onSuccess:async()=>{
            notice('Attachment deleted.','success');await load(targetPage,{preserveFeedback:true,afterMutation:true});
        }});
    }
    void load();
    return panel;
}
