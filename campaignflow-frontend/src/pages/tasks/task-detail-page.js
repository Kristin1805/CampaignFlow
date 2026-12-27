import { el } from '../../utils/ui-dom.js';
import { createAlert,createBadge,createButton,createSelect,setButtonLoading } from '../../components/ui.js';
import { campaignTimestampLabel } from '../../utils/campaign-data.js';
import { allowedTaskTransitions,taskStatusLabel,taskStatusTone,priorityLabel,priorityTone,taskError,memberLabel } from '../../utils/task-data.js';
import { taskApi } from '../../services/tasks.js';
import { bindTaskContext,verifiedTaskRoute } from './task-context.js';
import { taskLink,taskAction,taskCard,taskHeading,taskPage,confirmTask,renderFailure,renderLoading } from './task-ui.js';
import { createTaskSections } from './task-sections.js';

export function mount(context){
    const access=bindTaskContext(context),{scope,workspaceId}=access,{campaignId,taskId}=context.params;
    const back=taskLink(context,'campaign-tasks',campaignId),heading=el('div'),feedback=el('div',{attrs:{'aria-live':'polite'}}),body=el('div',{className:'cf-task-results'});
    let busy=false,blocked=false,sections=null;
    context.root.replaceChildren(taskPage(heading,feedback,body));
    scope.onCleanup(()=>sections?.dispose());
    function disposeSections(){sections?.dispose();sections=null;}
    function setHeading(campaign,task){heading.replaceChildren(taskHeading(task?.title||'Task details',campaign?.name,[taskAction('Back to tasks',back),task&&access.canManage&&taskAction('Edit task',taskLink(context,'task-edit',campaignId,taskId),'primary')]));}
    function hideActions(message){
        blocked=true;disposeSections();setHeading(null,null);body.replaceChildren(taskCard(createButton({label:'Check current task',variant:'outline',onClick:()=>void load()})));
        feedback.replaceChildren(createAlert({tone:'danger',message}));feedback.scrollIntoView({block:'nearest'});
    }
    async function mutate({button,confirmation,action,onSuccess,onError}){
        if(busy||blocked||!access.active())return 'busy';
        busy=true;
        try{
            if(confirmation&&!await confirmTask(access,confirmation))return;
            if(!access.active())return;
            feedback.replaceChildren();if(button)setButtonLoading(button,true);
            await action(scope.signal);
            if(!access.active())return;
            await onSuccess?.();
        }catch(error){
            if(!access.active())return;
            if(onError){onError(error);return;}
            const info=taskError(error,{mutation:true});
            if(info.uncertain||error?.status===403||error?.status===404||(error?.status===400&&info.fields.status))hideActions(info.message);
            else {feedback.replaceChildren(createAlert({tone:'danger',message:info.message}));feedback.scrollIntoView({block:'nearest'});}
        }finally{busy=false;if(access.active()&&button)setButtonLoading(button,false);}
    }
    function render(campaign,task){
        if(!access.active())return;disposeSections();blocked=false;setHeading(campaign,task);
        const assignee=el('span',{text:task.assignee_id?'Member · '+task.assignee_id:'Unassigned'});
        const date=value=>campaignTimestampLabel(value,access.timezone);
        const metadata=[['Assignee',assignee],['Required skill',task.required_skill_code||'—'],['Deadline',date(task.due_at)],['Estimated hours',task.estimated_hours],['Actual hours',task.actual_hours],['Created',date(task.created_at)],['Updated',date(task.updated_at)]];
        const plan=[['Planned start',date(task.planned_start)],['Planned end',date(task.planned_end)],['Latest start',date(task.latest_start_at)],['Critical',task.is_critical?'Yes':'No'],['Slack hours',task.slack_hours??'—']];
        const dl=items=>el('dl',{className:'cf-task-metadata'},items.map(([label,value])=>el('div',{},el('dt',{text:label}),el('dd',{},value))));
        const cards=[taskCard(el('div',{className:'cf-task-header'},el('h2',{text:'Task information'}),el('div',{className:'cf-page-actions'},createBadge({label:taskStatusLabel(task.status),tone:taskStatusTone(task.status)}),createBadge({label:priorityLabel(task.priority),tone:priorityTone(task.priority)}))),el('div',{className:'cf-task-description'},el('h3',{text:'Description'}),el('p',{text:task.description||'No description provided.'})),dl(metadata)),
            taskCard(el('h2',{text:'Optimizer plan'}),dl(plan))];
        if(task.assignee_id&&access.role!=='guest')void scope.runLatest('task-detail-member',signal=>taskApi.member(workspaceId,task.assignee_id,{signal}),member=>{if(access.active()&&assignee.isConnected)assignee.textContent=memberLabel(member,access.userId);}).catch(()=>{});
        if(access.canContribute){
            const transitions=allowedTaskTransitions(task.status),select=transitions.length?createSelect({label:'Next status',name:'status',options:transitions.map(value=>({value,label:taskStatusLabel(value)})),value:transitions[0]}):null;
            const button=select&&createButton({label:'Update status',onClick:()=>{
                const next=select.control.value;if(!allowedTaskTransitions(task.status).includes(next))return;
                void mutate({button,confirmation:{title:'Change task status?',message:'Change '+taskStatusLabel(task.status)+' to '+taskStatusLabel(next)+'?',confirmLabel:'Change status',danger:next==='cancelled'},action:signal=>taskApi.changeStatus(workspaceId,taskId,next,{signal}),onSuccess:()=>load('Task status updated.')});
            }});
            const hint=task.status==='in_review'?'Review decisions must use the Approval module.':['in_progress','approved'].includes(task.status)?'Approval-related transitions must use the Approval module.':!transitions.length?'No further status transitions are available.':null;
            cards.push(taskCard(el('h2',{text:'Task status'}),select&&el('div',{className:'cf-task-inline-form'},select.element,button),hint&&el('p',{className:'cf-muted',text:hint})));
        }
        sections=createTaskSections(context,access,campaign,task,mutate);cards.push(...sections.elements);
        if(access.canManage){
            const button=createButton({label:'Delete task',variant:'danger',onClick:()=>void mutate({button,confirmation:{title:'Permanently delete task?',message:'This permanently deletes the task and can remove its related records. There is no restore operation. Tasks with pending approvals cannot be deleted.',confirmLabel:'Delete task',danger:true},action:signal=>taskApi.delete(workspaceId,taskId,{signal}),onSuccess:()=>context.navigate(back,{replace:true})})});
            cards.push(taskCard(el('h2',{text:'Delete task'}),el('p',{className:'cf-muted',text:'Use Cancelled status instead if you need to keep the task and its history.'}),el('div',{className:'cf-page-actions'},button)));
        }
        body.replaceChildren(...cards);
    }
    async function load(success){
        if(!access.active())return;disposeSections();setHeading(null,null);feedback.replaceChildren();renderLoading(body,'Loading task…');
        try{await scope.runLatest('task-detail-route',signal=>verifiedTaskRoute(access,campaignId,taskId,signal),({campaign,task})=>{render(campaign,task);if(success)feedback.replaceChildren(createAlert({tone:'success',message:success}));});}
        catch(error){if(access.active())renderFailure(body,error,load);}
    }void load();
}
