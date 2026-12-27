import { el } from '../../utils/ui-dom.js';
import { bindTaskContext,verifiedTaskRoute } from './task-context.js';
import { createTaskForm } from './task-form.js';
import { taskApi } from '../../services/tasks.js';
import { taskLink,taskAction,taskCard,taskHeading,taskPage,renderFailure,renderLoading } from './task-ui.js';

export function mountTaskForm(context,{edit=false}={}){
    const access=bindTaskContext(context,{manage:true}),{scope,workspaceId}=access,{campaignId,taskId}=context.params;
    const back=edit?taskLink(context,'task-detail',campaignId,taskId):taskLink(context,'campaign-tasks',campaignId);
    const heading=el('div'),body=taskCard();body.classList.add('cf-task-form-card');
    const label=edit?'Edit task':'New task';
    context.root.replaceChildren(taskPage(heading,body));
    async function load(){
        heading.replaceChildren(taskHeading(label,null,taskAction('Back',back)));renderLoading(body,'Loading campaign…');
        try{await scope.runLatest('task-form-route',signal=>verifiedTaskRoute(access,campaignId,edit?taskId:null,signal),({campaign,task})=>{
            if(!access.active())return;
            heading.replaceChildren(taskHeading(label,campaign.name,taskAction('Back',back)));
            body.replaceChildren(createTaskForm({access,initial:task,submitLabel:edit?'Save changes':'Create task',cancel:taskAction('Cancel',back),onSubmit:async values=>{
                if(edit){if(Object.keys(values).length)await taskApi.update(workspaceId,campaignId,taskId,values,{signal:scope.signal});if(access.active())await context.navigate(back,{replace:true});}
                else{const result=await taskApi.create(workspaceId,campaignId,values,{signal:scope.signal});if(access.active())await context.navigate(taskLink(context,'task-detail',campaignId,result.id),{replace:true});}
            }}));
        });}catch(error){if(access.active())renderFailure(body,error,load);}
    }void load();
}
