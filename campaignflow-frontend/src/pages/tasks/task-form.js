import { el } from '../../utils/ui-dom.js';
import { createAlert,createButton,createInput,createSelect,setButtonLoading,setButtonDisabled } from '../../components/ui.js';
import { TASK_PRIORITIES,priorityLabel,validateTaskForm,taskPayload,taskPatch,taskError,memberLabel } from '../../utils/task-data.js';
import { utcInputValue } from '../../utils/campaign-data.js';
import { taskApi } from '../../services/tasks.js';
import { createReferencePicker } from './reference-picker.js';

export function createTaskForm({access,initial=null,submitLabel,cancel,onSubmit}){
    const data=initial||{}, {scope,workspaceId}=access;
    const title=createInput({label:'Task title',name:'title',required:true,value:data.title||'',maxLength:510,placeholder:'e.g. Prepare campaign brief'});
    const description=createInput({label:'Description',name:'description',type:'textarea',rows:5,value:data.description||''});
    const priority=createSelect({label:'Priority',name:'priority',value:data.priority||'medium',options:TASK_PRIORITIES.map(value=>({value,label:priorityLabel(value)}))});
    const hours=(label,name)=>{const field=createInput({label,name,value:data[name]??'0.00',maxLength:32,hint:'Non-negative hours, up to 2 decimal places.'});field.control.inputMode='decimal';return field;};
    const estimated=hours('Estimated hours','estimated_hours'),actual=hours('Actual hours','actual_hours');
    const due=createInput({label:'Due date and time (UTC)',name:'due_at',type:'datetime-local',step:1,value:utcInputValue(data.due_at),hint:'Optional. Enter UTC time; task details display the agency time zone.'});
    const assignee=createReferencePicker({access,key:'assignee_id',label:'Assignee',emptyLabel:'Unassigned',hint:'Choose a verified agency membership. The API exposes IDs and roles, not names.',initialId:data.assignee_id||null,loadPage:(page,signal)=>taskApi.members(workspaceId,page,{signal}),labelFor:row=>memberLabel(row,access.userId),accept:row=>row.role!=='guest'});
    const skill=createReferencePicker({access,key:'required_skill_id',label:'Required skill',emptyLabel:'No required skill',initialId:data.required_skill_id||null,initialLabel:data.required_skill_code,loadPage:(page,signal)=>taskApi.skills(page,{signal}),labelFor:row=>row.name+' ('+row.code+')'});
    const fields={title,description,priority,estimated_hours:estimated,actual_hours:actual,due_at:due,assignee_id:assignee,required_skill_id:skill};
    const feedback=el('div',{attrs:{'aria-live':'polite'}}),submit=createButton({label:submitLabel,type:'submit'});
    const form=el('form',{className:'cf-task-form',attrs:{novalidate:true}},feedback,title.element,description.element,el('div',{className:'cf-task-grid'},priority.element,due.element,estimated.element,actual.element),assignee.element,skill.element,el('div',{className:'cf-page-actions'},submit,cancel));
    let busy=false,blocked=false;
    function lock(value){busy=value;for(const field of Object.values(fields))field.setDisabled(value||blocked);setButtonDisabled(submit,blocked);setButtonLoading(submit,value);}
    scope.listen(form,'submit',async event=>{
        event.preventDefault();if(!access.active()||busy||blocked)return;
        feedback.replaceChildren();Object.values(fields).forEach(field=>field.setError(null));
        const raw=Object.fromEntries(Object.entries(fields).map(([key,field])=>[key,field.getValue?field.getValue():field.control.value]));
        const {values,fields:errors}=validateTaskForm(raw);
        if(due.control.validity.badInput)errors.due_at='Enter a valid UTC deadline.';
        for(const [key,picker] of [['assignee_id',assignee],['required_skill_id',skill]])if(raw[key]&&raw[key]!==initial?.[key]&&!picker.isVerified())errors[key]='Choose a verified option.';
        if(Object.keys(errors).length){for(const [key,message] of Object.entries(errors))fields[key]?.setError(message);feedback.replaceChildren(createAlert({tone:'danger',message:'Check the highlighted fields.'}));return;}
        lock(true);
        try{await onSubmit(initial?taskPatch(initial,values):taskPayload(values));}
        catch(error){if(!access.active())return;const info=taskError(error,{mutation:true});blocked=info.uncertain||error?.status===403||error?.status===404;
            for(const [key,message] of Object.entries(info.fields))fields[key]?.setError(message);
            feedback.replaceChildren(createAlert({tone:'danger',message:info.message}));
            if(blocked)feedback.append(el('p',{className:'cf-muted',text:'Return to the list or details to verify current task data before retrying.'}));
        }finally{if(access.active())lock(false);}
    });return form;
}
