import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createInput,createTable,createEmptyState } from '../../components/ui.js';
import { createPageScope } from '../../core/page-lifecycle.js';
import { campaignTimestampLabel } from '../../utils/campaign-data.js';
import { taskApi } from '../../services/tasks.js';
import { TASK_PAGE_SIZE,taskStatusLabel,canModifyComment,commentPayload,normalizeHours } from '../../utils/task-data.js';
import { createReferencePicker } from './reference-picker.js';
import { buildAttachments } from './task-attachments.js';
import { taskCard,taskLink,taskAnchor,taskPager,localPage,renderLoading,renderFailure } from './task-ui.js';

const actorLabel=(id,userId)=>id===userId?'You':'User · '+id;
const commentLabel=(row,access)=>actorLabel(row.author_id,access.userId);
function noRecords(title){return createEmptyState({title,message:'No records have been added.'});}
const timestamp=(value,access)=>campaignTimestampLabel(value,access.timezone);

// Lazy section content has its own lifecycle. Disposing a detail render cancels all
// subsection requests, form handlers and reference loaders before a new record mounts.
function lazyPanel(title,load){
    const content=el('div',{className:'cf-task-panel-content'}),button=createButton({label:'Load '+title.toLowerCase(),variant:'outline',onClick:()=>void load(content,1)});
    content.append(button);return taskCard(el('h2',{text:title}),content);
}
function paginatedPanel({access,key,title,fetch,render,after}){
    async function load(host,page=1){
        if(!access.active())return;renderLoading(host,'Loading '+title.toLowerCase()+'…');
        try{await access.scope.runLatest(key,signal=>fetch(page,signal),data=>{
            if(!access.active())return;
            host.replaceChildren(render(data,host,page),taskPager(data,next=>load(host,next),title+' pages'));
            const additional=after?.(host,page,data);if(additional)host.append(additional);
        });}catch(error){if(access.active())renderFailure(host,error,()=>load(host,page),page>1&&createButton({label:'First page',variant:'outline',onClick:()=>void load(host,1)}));}
    }
    return {element:lazyPanel(title,load),load};
}
function buildHistory(access,task){
    const load=async host=>{
        if(!access.active())return;renderLoading(host,'Loading status history…');
        try{await access.scope.runLatest('task-history',signal=>taskApi.history(access.workspaceId,task.id,{signal}),rows=>{
            const render=page=>{
                if(!access.active())return;const data=localPage(rows,page);
                host.replaceChildren(rows.length?createTable({caption:'Status history',rows:data.rows,columns:[
                    {label:'Previous',render:row=>taskStatusLabel(row.previous_status)},
                    {label:'New status',render:row=>taskStatusLabel(row.new_status)},
                    {label:'Changed by',render:row=>actorLabel(row.changed_by_id,access.userId)},
                    {label:'Date',render:row=>timestamp(row.created_at,access)}
                ]}):noRecords('No status changes yet'),taskPager(data,render,'History pages'));
            };render(1);
        });}catch(error){if(access.active())renderFailure(host,error,()=>load(host));}
    };return lazyPanel('Status history',load);
}
function buildActivity(access,task){
    return paginatedPanel({access,key:'task-activity',title:'Activity',fetch:(page,signal)=>taskApi.activity(access.workspaceId,task.id,page,{signal}),render:data=>data.rows.length?createTable({caption:'Task activity',rows:data.rows,columns:[
        {label:'Action',render:row=>row.action.replaceAll('_',' ')},
        {label:'Actor',render:row=>actorLabel(row.actor_id,access.userId)},
        {label:'Date',render:row=>timestamp(row.created_at,access)}
    ]}):noRecords('No activity yet')}).element;
}
function buildComments(access,task,mutate){
    const {workspaceId}=access;
    function commentForm(host,page,row=null,onCancel,total=0){
        const field=createInput({label:row?'Edit comment':'New comment',name:'content',type:'textarea',rows:3,value:row?.content||'',required:true,maxLength:10000,hint:'Up to 5,000 characters.'});
        const submit=createButton({label:row?'Save comment':'Post comment',type:'submit'}),form=el('form',{className:'cf-task-form'},field.element,el('div',{className:'cf-page-actions'},submit,row&&createButton({label:'Cancel',variant:'ghost',onClick:()=>onCancel()})));
        // Form is removed when comments reload. Native node listeners can be collected.
        form.addEventListener('submit',event=>{
            event.preventDefault();if(!access.active())return;field.setError(null);
            let payload;try{payload=commentPayload(field.control.value);}catch{field.setError('Enter a comment of 1–5,000 characters.');return;}
            void mutate({button:submit,action:signal=>row?taskApi.updateComment(workspaceId,task.id,row.id,payload.content,{signal}):taskApi.createComment(workspaceId,task.id,payload.content,{signal}),onSuccess:()=>panel.load(host,row?page:Math.max(1,Math.ceil((total+1)/TASK_PAGE_SIZE)))});
        });return form;
    }
    const panel=paginatedPanel({access,key:'task-comments',title:'Comments',fetch:(page,signal)=>taskApi.comments(workspaceId,task.id,page,{signal}),render:(data,host,page)=>{
        if(!data.rows.length)return noRecords('No comments yet');
        return el('div',{className:'cf-task-comments'},data.rows.map(row=>{
            const content=el('div',{className:'cf-task-comment-content'},el('p',{text:row.content}));
            function show(){content.replaceChildren(el('p',{text:row.content}));}
            const actions=canModifyComment(access,row)&&el('div',{className:'cf-page-actions'},
                createButton({label:'Edit comment',variant:'ghost',onClick:()=>{if(access.active())content.replaceChildren(commentForm(host,page,row,show));}}),
                createButton({label:'Delete comment',variant:'ghost',onClick:event=>void mutate({button:event.currentTarget,confirmation:{title:'Delete comment?',message:'This removes the comment from the conversation. The backend retains its deletion history.',confirmLabel:'Delete comment',danger:true},action:signal=>taskApi.deleteComment(workspaceId,task.id,row.id,{signal}),onSuccess:()=>panel.load(host,Math.max(1,Math.min(page,Math.ceil((data.count-1)/TASK_PAGE_SIZE))))})}));
            return el('article',{className:'cf-task-comment'},el('div',{className:'cf-task-comment-header'},el('strong',{text:commentLabel(row,access)}),el('span',{className:'cf-muted',text:timestamp(row.created_at,access)})),content,actions);
        }));
    },after:(host,page,data)=>access.canContribute&&commentForm(host,page,null,null,data.count)});
    return panel.element;
}
function buildDependencies(context,access,task,mutate){
    const {scope,workspaceId}=access,campaignId=task.campaign_id;
    let pickerScope=null;scope.onCleanup(()=>pickerScope?.dispose());
    async function load(host){
        if(!access.active())return;pickerScope?.dispose();pickerScope=null;renderLoading(host,'Loading dependencies…');
        try{await scope.runLatest('task-dependencies',signal=>taskApi.dependencies(workspaceId,task.id,{signal}),data=>{
            if(!access.active())return;
            const formHost=el('div'),out=el('div',{className:'cf-task-results'}),incoming=el('div',{className:'cf-task-results'});
            // Separate local pages because the backend returns unpaginated arrays.
            function renderGroup(container,rows,page,dependent){
                const current=localPage(rows,page);
                container.replaceChildren(el('h3',{text:dependent?'Dependent tasks':'Prerequisites'}),rows.length?createTable({caption:dependent?'Dependent tasks':'Prerequisites',rows:current.rows,columns:[
                    {label:'Task',render:row=>{const target=dependent?row.task_id:row.depends_on_task_id;return taskAnchor('Task · '+target,taskLink(context,'task-detail',campaignId,target));}},
                    {label:'Lag (h)',key:'lag_hours'},
                    ...(!dependent&&access.canManage?[{label:'Actions',render:row=>createButton({label:'Remove dependency',variant:'ghost',onClick:event=>void mutate({button:event.currentTarget,confirmation:{title:'Remove prerequisite?',message:'The dependency will be removed from this task. The task itself will remain.',confirmLabel:'Remove dependency',danger:true},action:signal=>taskApi.removeDependency(workspaceId,task.id,row.id,{signal}),onSuccess:()=>load(host)})})}]:[])
                ]}):noRecords(dependent?'No dependent tasks':'No prerequisites'),taskPager(current,next=>renderGroup(container,rows,next,dependent),dependent?'Dependent pages':'Prerequisite pages'));
            }
            renderGroup(out,data.dependencies,1,false);renderGroup(incoming,data.dependents,1,true);
            if(access.canManage){
                pickerScope=createPageScope();const childScope=pickerScope;
                const pickerAccess={...access,scope:childScope,active:()=>access.active()&&childScope.active()};
                const picker=createReferencePicker({access:pickerAccess,key:'depends_on_task_id',label:'Prerequisite task',emptyLabel:'Select task',loadPage:(page,signal)=>taskApi.list(workspaceId,campaignId,{page},{signal}),labelFor:row=>row.title+' · '+row.id.slice(0,8),accept:row=>row.id!==task.id&&!data.dependencies.some(dep=>dep.depends_on_task_id===row.id)});
                const lag=createInput({label:'Lag hours',name:'lag_hours',value:'0.00',maxLength:32});lag.control.inputMode='decimal';
                const add=createButton({label:'Add prerequisite',type:'submit'}),form=el('form',{className:'cf-task-form',attrs:{novalidate:true}},picker.element,lag.element,el('div',{className:'cf-page-actions'},add));
                form.addEventListener('submit',event=>{
                    event.preventDefault();if(!pickerAccess.active())return;
                    picker.setError(null);lag.setError(null);const target=picker.getValue();let hours;
                    if(!target||!picker.isVerified()){picker.setError('Select a verified task from this campaign.');return;}
                    try{hours=normalizeHours(lag.control.value.trim());}catch{lag.setError('Enter non-negative lag hours, up to 2 decimals.');return;}
                    void mutate({button:add,action:signal=>taskApi.addDependency(workspaceId,task.id,target,hours,{signal}),onSuccess:()=>load(host)});
                });formHost.append(form);
            }
            host.replaceChildren(out,incoming,formHost);
        });}catch(error){if(access.active())renderFailure(host,error,()=>load(host));}
    }return lazyPanel('Dependencies',load);
}
export function createTaskSections(context,parent,campaign,task,mutate){
    const scope=createPageScope(),untrack=parent.scope.onCleanup(()=>scope.dispose());
    const access={...parent,scope,active:()=>scope.active()&&parent.active()};
    return {elements:[buildAttachments(access,campaign,task,mutate),buildDependencies(context,access,task,mutate),buildComments(access,task,mutate),buildHistory(access,task),buildActivity(access,task)],dispose:()=>{untrack();scope.dispose();}};
}
